"""Remembered unlock inside the real desktop app (stage 3): page, preload bridge, main process, the sealed file and a real quit and restart.
Uses the unprotected stand-in for the system key store (LBK_FAKE_SAFE_STORAGE), because a test machine has no Keychain; what it proves is the whole path and the
file, not the protection itself (that is the Keychain / DPAPI check in tests/HUMAN_CHECKLIST.md, section I). Needs Electron: SKIPs without it."""
import os,sys,json,time,shutil,tempfile,stat
from harness import ok,finish
import desktop_support as D
D.skip_unless_installed()
from playwright.sync_api import sync_playwright
PW='orbit lantern velvet mosaic harbor'
DLG='.dlg[aria-label="Unlock encrypted notes"]'
RDLG='.dlg[aria-label="Remember unlock"]'
profile=tempfile.mkdtemp(prefix='lbk-remember-'); notes_dir=tempfile.mkdtemp(prefix='lbk-remember-notes-')
rec=lambda: json.load(open(os.path.join(profile,'remember.json'))) if os.path.exists(os.path.join(profile,'remember.json')) else None
procs=[]
def start():
    out=[]; port=D.free_port(); pr=D.launch(profile,port,out,fake_keystore=True,pick_dir=notes_dir); procs.append(pr); D.wait_ready(port,out); return pr,port,out
def quit_app(pr,pg):
    try: pg.evaluate("setTimeout(()=>window.close(),0)")
    except Exception: pass
    try: pr.wait(timeout=30)
    except Exception: D.stop(pr)
    time.sleep(0.5)
def until(pg,js,timeout=30):
    """Polls with evaluate (the debugger): Playwright's wait_for_function evaluates inside the page, which the app's content-security policy forbids."""
    end=time.time()+timeout
    while time.time()<end:
        try:
            if pg.evaluate(js): return
        except Exception: pass
        time.sleep(0.2)
    raise SystemExit('FAIL timed out waiting for: '+js)
def page(p,port):
    br=p.chromium.connect_over_cdp(f'http://127.0.0.1:{port}'); ctx=br.contexts[0]
    for _ in range(100):
        if ctx.pages: break
        time.sleep(0.2)
    pg=ctx.pages[0]; until(pg,"typeof Store!=='undefined'&&typeof Remember!=='undefined'"); return br,pg
try:
    with sync_playwright() as p:
        # ---------- first run: set up a vault in a notes folder, switch remembering on from settings
        pr,port,out=start(); br,pg=page(p,port); ev=pg.evaluate
        ok(ev("lbkDesktop.stage")==3 and ev("Object.isFrozen(lbkDesktop)&&Object.isFrozen(lbkDesktop.keystore)"),"the shell offers the key store bridge, frozen")
        ok(sorted(ev("Object.keys(lbkDesktop.keystore)"))==['enable','forget','restore','save','status','touch'],"and exactly six calls")
        st=ev("lbkDesktop.keystore.status()")
        ok(st['available']==True and st['enabled']==False and st['hasKey']==False and st['ttlMs']==36*3600*1000,f"the main process reports: available, off, nothing kept, 36 hours ({st['available']},{st['enabled']},{st['ttlMs']})")
        ok(rec() is None,"nothing is written to disk before it is switched on")
        # a real notes folder (chosen through the desktop folder backend and remembered by path, so a restart finds it again)
        ev("async()=>{ROOT=await showDirectoryPicker();await kvSet('dir',ROOT);await loadFolder()}"); pg.wait_for_timeout(500)
        salt=None
        rk=ev(f"Store.setupEncryption('{PW}')"); pg.wait_for_timeout(500); salt=ev("VAULT.recovery.salt")
        ev("""async()=>{const x=blank();x.title='Hidden title';x.body='hidden text';x.enc=true;notes.push(x);save();await Store.flush()}"""); pg.wait_for_timeout(800)
        pg.click('#setbtn'); pg.wait_for_selector('.dlg[aria-label="Settings"] [role=tab]',timeout=20000); pg.click('.dlg[aria-label="Settings"] [data-tab=security]'); pg.wait_for_selector('.dlg[aria-label="Settings"] [data-s=enc-remember]',timeout=20000)
        t=pg.inner_text('.dlg[aria-label="Settings"]')
        ok('Remember unlock on this computer' in t and 'secret store' in t,f"settings show the switch with the platform's note")
        pg.click('[data-s=enc-remember]'); pg.wait_for_selector(RDLG,timeout=15000)
        pg.fill(f'{RDLG} #pw',PW); pg.keyboard.press('Enter'); pg.wait_for_selector(RDLG,state='detached',timeout=20000); pg.wait_for_timeout(800)
        r=rec()
        ok(r is not None and r['enabled']==True and r['vaultId']==salt and len(r['sealed'])>20 and r['expiresAt']>time.time()*1000+35*3600*1000,"the main process wrote remember.json: on, tied to this vault, sealed, about 36 hours ahead")
        ok(PW not in json.dumps(r) and set(r)=={'v','enabled','vaultId','sealed','expiresAt'},"it holds no passphrase and nothing else")
        if sys.platform!='win32': ok(stat.S_IMODE(os.stat(os.path.join(profile,'remember.json')).st_mode)==0o600,"and is private to the user (600)")
        # the bridge refuses bad requests
        bad=lambda js: ev("async()=>{try{await "+js+";return 'accepted'}catch(e){return 'refused'}}")
        ok(bad("lbkDesktop.keystore.save('x'.repeat(201),'a'.repeat(44))")=='refused' and bad("lbkDesktop.keystore.save('v','short')")=='refused' and bad("lbkDesktop.keystore.restore('')")=='refused',"oversized or malformed requests are refused by the main process")
        ok(rec()['vaultId']==salt,"and changed nothing")
        br.close(); quit_app(pr,pg)
        ok(pr.poll() is not None,"the app quits")
        # ---------- second run: a real restart, no passphrase
        pr,port,out=start(); br,pg=page(p,port); ev=pg.evaluate
        until(pg,"Store.crypto.unlocked"); pg.wait_for_timeout(500)
        ok(pg.locator(DLG).count()==0,"after a real quit and start: no passphrase prompt")
        ok(ev("Store.crypto.hasVault")==True and 'Hidden title' in pg.inner_text('.vg'),"the encrypted note is open, read with the key the operating system gave back")
        r2=rec(); ok(r2['expiresAt']>=r['expiresAt'] and r2['enabled'],"starting moved the 36 hours on")
        # ---------- Lock deletes the sealed key
        pg.click('#lockbtn'); until(pg,"!Store.crypto.unlocked"); pg.wait_for_timeout(800)
        r3=rec(); ok(r3['enabled']==True and r3['sealed']=='' and r3['vaultId']=='',"Lock deletes the sealed key from the file and keeps the setting")
        br.close(); quit_app(pr,pg)
        # ---------- third run: asks again, and remembers again after that
        pr,port,out=start(); br,pg=page(p,port); ev=pg.evaluate
        pg.wait_for_selector(DLG,timeout=30000)
        ok(ev("Store.crypto.unlocked")==False,"the next start asks for the passphrase")
        pg.fill('#pw',PW); pg.keyboard.press('Enter'); until(pg,"Store.crypto.unlocked"); pg.wait_for_timeout(800)
        ok(rec()['sealed']!='' and rec()['vaultId']==salt,"unlocking by hand seals it again, because the setting is on")
        # ---------- expiry is enforced by the main process, whatever the page says
        br.close(); quit_app(pr,pg)
        j=rec(); j['expiresAt']=int(time.time()*1000)-1000; json.dump(j,open(os.path.join(profile,'remember.json'),'w'))
        pr,port,out=start(); br,pg=page(p,port); ev=pg.evaluate
        pg.wait_for_selector(DLG,timeout=30000)
        ok(ev("Store.crypto.unlocked")==False and rec()['sealed']=='',"an expired key is refused and deleted by the main process")
        br.close(); quit_app(pr,pg)
        # ---------- a file that was tampered with is not trusted
        pr,port,out=start(); br,pg=page(p,port); ev=pg.evaluate
        pg.wait_for_selector(DLG,timeout=30000); pg.fill('#pw',PW); pg.keyboard.press('Enter'); until(pg,"Store.crypto.unlocked"); pg.wait_for_timeout(800)
        br.close(); quit_app(pr,pg)
        j=rec(); import base64; j['sealed']=base64.b64encode(os.urandom(44)).decode(); json.dump(j,open(os.path.join(profile,'remember.json'),'w'))
        pr,port,out=start(); br,pg=page(p,port); ev=pg.evaluate
        pg.wait_for_selector(DLG,timeout=30000)
        ok(ev("Store.crypto.unlocked")==False and rec()['sealed']=='',"a sealed value that was altered on disk is refused and deleted; the passphrase is asked")
        br.close(); quit_app(pr,pg)
finally:
    for x in procs: D.stop(x)
    shutil.rmtree(profile,ignore_errors=True); shutil.rmtree(notes_dir,ignore_errors=True)
finish()
