"""The notes folder in the real desktop app (stage 2): the page's folder handles over the bridge to the main process, on a real folder on disk.
1. Conformance: the same sequence of file operations is run on the browser's own storage and on the desktop folder, and must give the same results (contents, sizes,
   listings, and the error names the app's code checks for).
2. A real session: choose the folder through the app's own dialog (the native dialog answers with a test folder), set up encryption, make notes with pictures; what is on
   disk is what it should be (encrypted notes and pictures hold no plain text, no temporary files are left); then quit.
3. A real restart: the folder reconnects with NO click and unlocks from the remembered key; notes and pictures read back; a change made outside the app is picked up.
4. The folder is not there at the next start (a drive not connected): the app waits on the Reconnect page instead of dropping back to browser mode, and reconnects when it is back.
5. The page cannot get outside the folder, and disconnecting leaves the folder's files alone.
Uses the unprotected stand-in for the system key store, and a test switch that makes the folder dialog answer with a given folder. SKIPs without Electron."""
import os,sys,json,time,shutil,tempfile,base64
from harness import ok,finish
import desktop_support as D
D.skip_unless_installed()
from playwright.sync_api import sync_playwright
PW='orbit lantern velvet mosaic harbor'
DLG='.dlg[aria-label="Unlock encrypted notes"]'
PNG=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
work=tempfile.mkdtemp(prefix='lbk-folder-'); profile=os.path.join(work,'profile'); notes=os.path.join(work,'My Notes'); away=os.path.join(work,'My Notes (away)')
os.makedirs(profile); os.makedirs(notes)
procs=[]
def start():
    out=[]; port=D.free_port(); pr=D.launch(profile,port,out,fake_keystore=True,pick_dir=notes); procs.append(pr); D.wait_ready(port,out); return pr,port,out
def quit_app(pr,pg):
    try: pg.evaluate("setTimeout(()=>window.close(),0)")
    except Exception: pass
    try: pr.wait(timeout=30)
    except Exception: D.stop(pr)
    time.sleep(0.5)
def page(p,port):
    br=p.chromium.connect_over_cdp(f'http://127.0.0.1:{port}'); ctx=br.contexts[0]
    for _ in range(100):
        if ctx.pages: break
        time.sleep(0.2)
    pg=ctx.pages[0]; D.until(pg,"typeof Store!=='undefined'&&typeof Desk!=='undefined'"); return br,pg
def tree(base):
    out=[]
    for d,ds,fs in os.walk(base):
        for f in fs: out.append(os.path.relpath(os.path.join(d,f),base).replace(os.sep,'/'))
    return sorted(out)
def blob_of(base):
    return b''.join(open(os.path.join(base,f),'rb').read() for f in tree(base))

SCENARIO="""async root=>{
  const log=[],rec=async(label,fn)=>{try{log.push([label,await fn()])}catch(e){log.push([label,'ERR '+(e&&e.name)])}};
  const names=async d=>{const o=[];for await(const[n,e]of d.entries())o.push(n+(e.kind==='directory'?'/':''));return o.sort()};
  const text=async fh=>(await fh.getFile()).text();
  const put=async(d,name,data,opts)=>{const fh=await d.getFileHandle(name,{create:true}),w=await fh.createWritable(opts);await w.write(data);await w.close();return fh};
  const d=await root.getDirectoryHandle('conf',{create:true});
  await rec('missing dir',()=>d.getDirectoryHandle('nope'));
  await rec('missing file',()=>d.getFileHandle('nope.txt'));
  await rec('create + write + read',async()=>{const fh=await put(d,'a.txt','hello world');const f=await fh.getFile();return[await f.text(),f.size,fh.name,fh.kind,typeof f.lastModified,Math.abs(f.lastModified-Date.now())<120000]});
  await rec('empty file on create',async()=>{const fh=await d.getFileHandle('empty.txt',{create:true});return(await fh.getFile()).size});
  await rec('overwrite replaces',async()=>{await put(d,'a.txt','HI');return text(await d.getFileHandle('a.txt'))});
  await rec('abort keeps the file',async()=>{const fh=await d.getFileHandle('a.txt'),w=await fh.createWritable();await w.write('never written');await w.abort();return text(fh)});
  await rec('unclosed writes are invisible',async()=>{const fh=await d.getFileHandle('a.txt'),w=await fh.createWritable();await w.write('pending');const t=await text(fh);await w.abort();return t});
  await rec('append like the action log',async()=>{await put(d,'log.txt','line one\\n');const fh=await d.getFileHandle('log.txt'),f=await fh.getFile(),size=f.size;const last=await f.slice(size-1,size).text();const w=await fh.createWritable({keepExistingData:true});await w.seek(size);await w.write('line two\\n');await w.close();return[last,await text(fh)]});
  await rec('write at a position',async()=>{await put(d,'p.txt','0123456789');const fh=await d.getFileHandle('p.txt'),w=await fh.createWritable({keepExistingData:true});await w.write({type:'write',position:3,data:'abc'});await w.close();return text(fh)});
  await rec('truncate',async()=>{const fh=await d.getFileHandle('p.txt'),w=await fh.createWritable({keepExistingData:true});await w.truncate(5);await w.close();return text(fh)});
  await rec('write kinds',async()=>{const fh=await d.getFileHandle('k.bin',{create:true}),w=await fh.createWritable();await w.write('A');await w.write(new Blob(['B','C']));await w.write(new Uint8Array([68,69]));await w.write(new Uint8Array([70,71,72]).buffer);await w.write(new DataView(new Uint8Array([73]).buffer));await w.close();return text(fh)});
  await rec('slice',async()=>{const f=await(await d.getFileHandle('k.bin')).getFile();return[await f.slice(2,5).text(),(await f.slice(7).arrayBuffer()).byteLength,f.size]});
  await rec('non-ASCII name and text',async()=>{const fh=await put(d,'café ☕.txt','déjà vu ✓');return[fh.name,await text(fh),(await names(d)).includes('café ☕.txt')]});
  await rec('sub folder + listing',async()=>{const s=await d.getDirectoryHandle('sub',{create:true});await put(s,'x.html','<p>x</p>');await d.getDirectoryHandle('sub');return[await names(d),await names(s)]});
  await rec('same folder twice',async()=>{const a=await d.getDirectoryHandle('sub'),b=await d.getDirectoryHandle('sub');return[a.name,b.name,a.kind]});
  await rec('wrong kind: file as folder',()=>d.getDirectoryHandle('a.txt'));
  await rec('wrong kind: folder as file',()=>d.getFileHandle('sub'));
  await rec('remove a file',async()=>{await d.removeEntry('empty.txt');return names(d)});
  await rec('remove a missing file',()=>d.removeEntry('gone.txt'));
  await rec('remove a non-empty folder',()=>d.removeEntry('sub'));
  await rec('remove a folder recursively',async()=>{await d.removeEntry('sub',{recursive:true});return names(d)});
  await rec('big file in pieces',async()=>{const fh=await d.getFileHandle('big.bin',{create:true}),w=await fh.createWritable();for(let i=0;i<12;i++)await w.write(new Uint8Array(1<<20).fill(i+1));await w.close();const f=await fh.getFile();const a=new Uint8Array(await f.slice(5<<20,(5<<20)+3).arrayBuffer()),z=new Uint8Array(await f.slice(f.size-2).arrayBuffer());return[f.size,[...a],[...z]]});
  await rec('same entry',async()=>{const a=await d.getFileHandle('a.txt'),b=await d.getFileHandle('a.txt'),c=await d.getFileHandle('p.txt');return[await a.isSameEntry(b),await a.isSameEntry(c)]});
  await rec('final listing',()=>names(d));
  await root.removeEntry('conf',{recursive:true});
  return log;
}"""

try:
    with sync_playwright() as p:
        # ============ run 1: conformance, then a real session
        pr,port,out=start(); br,pg=page(p,port); ev=pg.evaluate
        ok(ev("Desk.present&&typeof showDirectoryPicker==='function'&&Store.canUseFolder"),"in the desktop app the app finds a folder backend (Desk) and a folder picker")
        mine=ev("async()=>{const r=await showDirectoryPicker();window.__H=r;return[r.kind,r.name,Object.keys(r).includes('path')]}")
        ok(mine[0]=='directory' and mine[1]=='My Notes' and mine[2]==False,f"the picker gives a directory handle named after the folder, and no path ({mine[:2]})")
        ok(not os.path.exists(os.path.join(profile,'folder.json')),"choosing a folder does not remember it yet (that is deliberate: the person may still cancel)")
        a=ev("async()=>{const o=await navigator.storage.getDirectory();return await("+SCENARIO+")(o)}")
        b=ev("async()=>await("+SCENARIO+")(window.__H)")
        diffs=[(x,y) for x,y in zip(a,b) if x!=y]
        ok(len(a)==len(b) and len(a)>=24,f"the scenario ran on both sides ({len(a)} steps)")
        ok(diffs==[],f"every operation gives the same result on the desktop folder as on the browser's storage; differences: {diffs[:3]}")
        ok(os.listdir(notes)==[],"and the scenario left the real folder empty, with no temporary files")
        # a real session through the app's own dialogs
        pg.click('#setbtn'); pg.wait_for_selector('.dlg[aria-label="Settings"] [data-s=choose]',timeout=15000); pg.click('[data-s=choose]')
        pg.wait_for_selector('.dlg[aria-label="Set up encryption"]',timeout=20000)
        pg.fill('#p1',PW); pg.fill('#p2',PW); pg.keyboard.press('Enter'); pg.wait_for_selector('.dlg .rkey',timeout=20000); pg.check('#ack'); pg.click('.dlg [data-c=fin]')
        D.until(pg,"Store.mode==='folder'&&Store.state==='ok'&&Store.crypto.unlocked",60); time.sleep(1.5)
        ok(ev("Store.folderName")=='My Notes',"choosing the folder through the app's dialogs works and shows its name")
        ids=ev("""async()=>{const png=new Blob([Uint8Array.from(atob('%s'),c=>c.charCodeAt(0))],{type:'image/png'});
          const a=blank();a.title='Plain note';a.body='plain body text';notes.unshift(a);const ra=await Store.addMedia(a,png,'image','p.png');a.att=(a.att||[]).concat([ra]);
          const b=blank();b.title='Secret note';b.body='hidden secret body';b.enc=true;notes.unshift(b);const rb=await Store.addMedia(b,png,'image','q.png');b.att=[rb];
          save();await Store.flush();return[a.id,b.id,ra.id,rb.id]}"""%base64.b64encode(PNG).decode()); time.sleep(1.5)
        pid,sid,pmedia,smedia=ids
        files=tree(notes)
        ok(f'0/{pid}.html' in files and f'0/{sid}.html' in files and 'index.html' in files and 'vault.json' in files and 'styles.css' in files,f"the notes' pages, the index, the vault and the stylesheet are on disk ({len(files)} files)")
        ok(pmedia in files and smedia in files and smedia.endswith('.enc') and pmedia.endswith('.png'),f"the pictures are on disk: plain for the plain note, encrypted (.enc) for the secret one ({pmedia}, {smedia})")
        allbytes=blob_of(notes)
        ok(b'hidden secret body' not in allbytes and b'plain body text' in allbytes,"the secret note's text is nowhere on disk in the clear; the plain note's text is")
        ok(open(os.path.join(notes,pmedia),'rb').read()==PNG and open(os.path.join(notes,smedia),'rb').read()!=PNG and PNG not in open(os.path.join(notes,smedia),'rb').read(),"the plain picture is byte for byte what was attached; the encrypted one holds no trace of it")
        ok([f for f in files if '.lbk-' in f or f.endswith('.tmp')]==[],"no temporary files are left behind")
        j=json.load(open(os.path.join(profile,'folder.json')))
        ok(j=={'v':1,'path':os.path.realpath(notes)},"the folder was remembered as a path in the app's own data folder (and only a path)")
        ev("async()=>{await Remember.enable(true);await Store.rememberUnlock('%s')}"%PW)
        # confinement from the page
        root=ev("window.__H.root")
        def op(tok,name,args): return ev("async([t,n,a])=>{try{await lbkDesktop.folder.op(t,n,a);return 'accepted'}catch(e){return (e.message.match(/LBKFS:(\\w+)/)||[0,'refused'])[1]}}",[tok,name,args])
        ok(op(root,'read',[['..','secret'],0,5])=='TypeError' and op(root,'file',[['a','..','..','x'],True])=='TypeError' and op(root,'remove',[['..'],True])=='TypeError',"names that climb out of the folder are refused by the main process")
        ok(op('0'*32,'list',[[]])=='NotAllowedError' and op(root,'format',[[]])=='TypeError' and op(root,'list',['..'])=='TypeError',"a token the page was never given, an unknown operation and a malformed path are refused")
        ok(os.path.exists(os.path.join(work,'secret'))==False and os.listdir(work).count('x')==0,"and nothing was created outside the folder")
        br.close(); quit_app(pr,pg); ok(pr.poll() is not None,"the app quits")
        ok([f for f in tree(notes) if '.lbk-' in f]==[],"quitting leaves no temporary files")

        # ============ run 2: a real restart
        pr,port,out=start(); br,pg=page(p,port); ev=pg.evaluate
        D.until(pg,"Store.mode==='folder'&&Store.state==='ok'",40); time.sleep(1.0)
        ok(ev("Store.state")=='ok' and ev("Store.gesturePending")==False,"after a restart the folder is open at once: no 'click to reconnect'")
        D.until(pg,"Store.crypto.unlocked",30)
        ok(pg.locator(DLG).count()==0,"and unlocked from the remembered key: no passphrase")
        ok(ev("notes.some(n=>n.title==='Plain note')&&notes.some(n=>n.title==='Secret note')"),"the notes are there")
        ok(ev("async()=>{await Store.loadAll(notes);return notes.find(n=>n.title==='Secret note').body}")=='hidden secret body',"the secret note reads back")
        sizes=ev("async([a,b])=>{const x=await getBlob(a),y=await getBlob(b);return[x.size,y.size]}",[pmedia,smedia])
        ok(sizes==[len(PNG),len(PNG)],f"both pictures read back at their full size ({sizes})")
        # a change made outside the app, by another program or a sync service
        pagefile=os.path.join(notes,'0',f'{pid}.html'); txt=open(pagefile,encoding='utf-8').read()
        ok('Plain note' in txt,"(the plain note's page holds its title)")
        open(pagefile,'w',encoding='utf-8').write(txt.replace('Plain note','Plain EDITED outside')); os.utime(pagefile,(time.time()+30,time.time()+30))
        ev("async()=>{await runReconcile()}"); time.sleep(1.0); D.until(pg,"notes.some(n=>n.title==='Plain EDITED outside')",20)
        ok(ev("notes.some(n=>n.title==='Plain EDITED outside')&&!notes.some(n=>n.title==='Plain note')"),"a page changed outside the app is picked up by the background check")
        os.remove(pagefile); ev("async()=>{await runReconcile()}"); time.sleep(1.0); D.until(pg,"!notes.some(n=>n.title==='Plain EDITED outside')",20)
        ok(ev("!notes.some(n=>n.title==='Plain EDITED outside')"),"a page deleted outside the app disappears from it")
        # an edit inside the app reaches the disk
        ev("async()=>{const n=notes.find(n=>n.title==='Secret note');n.body='edited in the app';save();await Store.flush()}"); time.sleep(1.0)
        ok(b'edited in the app' not in blob_of(notes),"an edit to the encrypted note reaches the disk only as ciphertext")
        br.close(); quit_app(pr,pg)

        # ============ run 3: the folder is not there (a drive not connected)
        os.rename(notes,away)
        pr,port,out=start(); br,pg=page(p,port); ev=pg.evaluate
        D.until(pg,"Store.state==='perm'||Store.state==='cached'",30); time.sleep(0.5)
        ok(ev("Store.mode")!='browser' or ev("localStorage.getItem('keep-mode')")=='folder',"with the folder missing, the app does not fall back to browser mode")
        ok(ev("localStorage.getItem('keep-mode')")=='folder' and os.path.exists(os.path.join(profile,'folder.json')),"and it still remembers which folder it is waiting for")
        txt=pg.inner_text('#out'); ok('Reconnect your notes folder' in txt or 'saved copy' in txt.lower() or ev("Store.state")=='cached',f"it says the folder needs reconnecting")
        os.rename(away,notes)
        if ev("Store.state")=='cached': pg.mouse.click(400,400)
        else: pg.click('[data-act=reconnect]')
        D.until(pg,"Store.state==='ok'",30); D.until(pg,"Store.crypto.unlocked",30)
        ok(ev("Store.state")=='ok' and pg.locator(DLG).count()==0 and ev("notes.some(n=>n.title==='Secret note')"),"with the folder back, one click reconnects it, unlocked, with its notes")
        # ============ disconnect leaves the files alone
        before=tree(notes)
        pg.click('#setbtn'); pg.wait_for_selector('.dlg[aria-label="Settings"] [role=tab]',timeout=15000); pg.click('[data-tab=advanced]'); pg.wait_for_selector('.dlg[aria-label="Settings"] [data-s=disc]',timeout=15000); ev("window.confirm=()=>true")
        with pg.expect_navigation(): pg.click('[data-s=disc]')
        time.sleep(1.0)
        ok(tree(notes)==before and not os.path.exists(os.path.join(profile,'folder.json')),"disconnecting forgets the folder but does not touch a file in it")
        br.close(); quit_app(pr,pg)
        pr,port,out=start(); br,pg=page(p,port); ev=pg.evaluate; time.sleep(1.0)
        ok(ev("Store.mode")=='browser',"and the next start is in browser mode again")
        br.close(); quit_app(pr,pg)
finally:
    for x in procs: D.stop(x)
    shutil.rmtree(work,ignore_errors=True)
finish()
