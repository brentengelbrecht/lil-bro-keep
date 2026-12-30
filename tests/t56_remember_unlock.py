"""Remembered unlock (desktop app, stage 3), tested in the browser with a fake key store standing in for the desktop shell (window.lbkDesktop.keystore).
The fake keeps the real key bytes the page hands it, so every restore really has to open the vault. Covers: off by default; switching it on (locked and unlocked);
starting without a prompt; the 36 hours running out; Lock, the idle lock and a disconnect deleting the key; a wrong key and another vault's key falling back to the
passphrase; the recovery key being remembered too; no key store; use moving the expiry on; the idle setting; and that a browser (no desktop shell) is unchanged."""
import base64,os
from harness import ok,finish,session
PW='orbit lantern velvet mosaic harbor'
DLG='.dlg[aria-label="Unlock encrypted notes"]'
RDLG='.dlg[aria-label="Remember unlock"]'
FAKE="""(()=>{
 const K='fake-ks',H=36*3600e3;
 const get=()=>{try{return JSON.parse(localStorage.getItem(K))||{}}catch(e){return {}}};
 const put=s=>localStorage.setItem(K,JSON.stringify(s));
 const log=x=>{const s=get();(s.log=s.log||[]).push(x);put(s)};
 window.lbkDesktop=Object.freeze({platform:'darwin',stage:3,keystore:Object.freeze({
  status:async()=>{const s=get(),av=s.avail!==false,live=!!s.key&&s.exp>Date.now();return {available:av,reason:av?'':'No secret store was found.',platform:'darwin',backend:null,note:'The key is kept in the macOS Keychain, on this Mac only.',setting:!!s.enabled,lastRestore:s.lr||'none',enabled:!!s.enabled&&av,hasKey:av&&live,expiresAt:live?s.exp:0,ttlMs:H}},
  enable:async on=>{const s=get();if(on&&s.avail===false)throw new Error('not available');s.enabled=on;if(!on){s.key='';s.id='';s.exp=0}put(s);log('enable:'+on);return true},
  save:async(id,k)=>{const s=get();if(!s.enabled)throw new Error('switched off');if(typeof k!=='string'||k.length!==44)throw new Error('bad key');s.id=id;s.key=k;s.exp=Date.now()+H;put(s);log('save');return true},
  restore:async id=>{const s=get();if(!s.enabled||!s.key){s.lr='none';put(s);return null}if(s.exp<=Date.now()){s.key='';s.id='';s.exp=0;s.lr='expired';put(s);log('drop');return null}if(s.id!==id){s.key='';s.id='';s.exp=0;s.lr='other-vault';put(s);log('drop');return null}s.exp=Date.now()+H;s.lr='ok';put(s);log('restore');return s.key},
  touch:async()=>{log('touch');return true},
  forget:async()=>{const s=get();s.key='';s.id='';s.exp=0;put(s);log('forget');return true}
 })});
})();"""
with session(folder=True) as s:
    pg,ev=s.pg,s.evaluate
    s.boot()
    rk=ev(f"Store.setupEncryption('{PW}')"); s.settle()
    ev("""async()=>{const x=blank();x.title='Hidden title';x.body='hidden text';x.enc=true;notes.push(x);const y=blank();y.title='Plain one';y.body='open text';notes.push(y);save();await __A.flush()}"""); s.settle()
    ks=lambda: ev("JSON.parse(localStorage.getItem('fake-ks')||'{}')")
    log=lambda: ks().get('log',[])
    def restart():
        ev("async()=>{await kvSet('dir',await navigator.storage.getDirectory());localStorage.setItem('keep-mode','folder')}")
        pg.reload()
    def settings():
        pg.click('#setbtn'); pg.wait_for_selector('.dlg[aria-label="Settings"] [role=tab]',timeout=15000); pg.click('.dlg[aria-label="Settings"] [data-tab=security]'); pg.wait_for_selector('.dlg[aria-label="Settings"] [data-s=enc-lock]',timeout=15000); s.settle()
    pg.context.add_init_script(FAKE)
    # ---- off by default: nothing is kept, the passphrase is asked
    restart(); pg.wait_for_selector(DLG,timeout=20000)
    ok(ev("Remember.present")==True and ev("Store.crypto.unlocked")==False,"in the desktop shell, with remembering never switched on, the start-up prompt still appears")
    pg.fill('#pw',PW); pg.keyboard.press('Enter'); s.settle()
    ok(ev("Store.crypto.unlocked")==True and ks().get('key','')=='' and 'save' not in log(),"unlocking by hand keeps nothing while it is switched off")
    # ---- the settings rows
    settings()
    t=pg.inner_text('.dlg[aria-label="Settings"]')
    ok('Remember unlock on this computer' in t and 'Off' in t and 'Keychain' in t and '36 hours' in t,"settings offer the switch, say it is off, what protects the key and how long it lasts")
    ok(pg.locator('#idlesel').count()==1 and pg.eval_on_selector('#idlesel','e=>e.value')=='240',"the idle lock defaults to 4 hours in the desktop app")
    ok(ev("Crypt.idleMs")==4*3600*1000,"and the timer uses it")
    # ---- switching on while unlocked asks for the passphrase again
    pg.click('[data-s=enc-remember]'); pg.wait_for_selector(RDLG,timeout=15000)
    pg.fill(f'{RDLG} #pw','not the passphrase at all'); pg.keyboard.press('Enter')
    s.until("[...document.querySelectorAll('.dlg .res')].some(r=>r.textContent.includes('Wrong passphrase'))",timeout=20000)
    ok(ks().get('enabled',False)==False and ks().get('key','')=='',"a wrong passphrase switches nothing on")
    pg.fill(f'{RDLG} #pw',PW); pg.keyboard.press('Enter'); pg.wait_for_selector(RDLG,state='detached',timeout=20000); s.settle()
    st=ks()
    ok(st.get('enabled')==True and len(st.get('key',''))==44 and st.get('id')==ev("VAULT.recovery.salt"),"the right passphrase switches it on and seals the key, tied to this vault")
    ok(base64.b64decode(st['key']).__len__()==32 and PW not in str(st),"it is 32 raw bytes, and the passphrase itself is never handed over")
    ok('On' in pg.inner_text('.dlg[aria-label="Settings"] [data-s=enc-remember]') and ev("Store.crypto.unlocked")==True,"the row now says On and the app stays unlocked")
    pg.keyboard.press('Escape'); s.settle()
    # ---- the next start needs no passphrase
    restart(); s.until("Store.crypto.unlocked",timeout=20000); s.settle()
    ok(pg.locator(DLG).count()==0,"starting again: no passphrase prompt")
    ok('Hidden title' in pg.inner_text('.vg') and 'hidden text' in pg.inner_text('.vg'),"the encrypted note is open at once, read with the restored key")
    ok(log().count('restore')==1 and ks().get('exp',0)>0,"the key was restored once and its time moved on")
    ev("async()=>{await Store.loadAll(notes);const n=notes.find(n=>n.title==='Hidden title');n.body='edited with the restored key';save();await Store.flush()}"); s.settle()
    restart(); s.until("Store.crypto.unlocked",timeout=20000); s.settle()
    ok(ev("async()=>{await Store.loadAll(notes);return notes.find(n=>n.title==='Hidden title').body}")=='edited with the restored key',"a note written with the restored key is read back after another restart")
    # ---- the usual case in a real folder: permission is pending at start, one click reconnects, and that click unlocks too
    pg.context.add_init_script("FileSystemHandle.prototype.queryPermission=async()=>localStorage.getItem('__perm')||'granted'")
    ev("async()=>{await writeCache();localStorage.setItem('__perm','prompt')}")       # a saved copy exists: the app shows it with "Click anywhere to reconnect"
    restart(); s.until("Store.state==='cached'",timeout=20000); s.settle()
    ok(ev("Store.gesturePending")==True and ev("Store.crypto.unlocked")==False and pg.locator(DLG).count()==0,"folder permission pending, saved copy showing: nothing is asked yet")
    pg.mouse.click(300,300); s.until("Store.state==='ok'&&Store.crypto.unlocked",timeout=20000); s.settle()
    ok(pg.locator(DLG).count()==0,"the click that reconnects the folder also unlocks it from the remembered key: no passphrase")
    # the same with no saved copy: the "Reconnect folder" page and its button
    ev("async()=>{await kvDel('cache');localStorage.setItem('__perm','prompt')}")
    restart(); s.until("Store.state==='perm'",timeout=20000); s.settle()
    pg.click('[data-act=reconnect]'); s.until("Store.state==='ok'&&Store.crypto.unlocked",timeout=20000); s.settle()
    ok(pg.locator(DLG).count()==0,"and from the Reconnect folder page: no passphrase")
    ev("localStorage.removeItem('__perm')")
    # ---- use moves the expiry on
    pg.mouse.move(100,100); pg.mouse.move(200,200); pg.wait_for_timeout(600)
    ok('touch' in log(),"using the app tells the key store, so the 36 hours start again")
    # ---- the 36 hours run out
    ev("()=>{const k=JSON.parse(localStorage.getItem('fake-ks'));k.exp=Date.now()-1000;localStorage.setItem('fake-ks',JSON.stringify(k))}")
    restart(); pg.wait_for_selector(DLG,timeout=20000)
    ok(ev("Store.crypto.unlocked")==False and ks().get('key','')=='' and ks().get('enabled')==True,"after 36 hours unused the prompt is back, the key is deleted, the setting stays on")
    ok('expired' in pg.locator('.toast .tm').last.inner_text(),"and a message says it expired")
    pg.fill('#pw',PW); pg.keyboard.press('Enter'); s.settle()
    ok(ev("Store.crypto.unlocked")==True and len(ks().get('key',''))==44,"unlocking by hand remembers it again, since the setting is on")
    # ---- Lock deletes it
    pg.click('#lockbtn'); s.settle(); s.until("!Store.crypto.unlocked",timeout=10000); pg.wait_for_timeout(300)
    ok(ks().get('key','')=='' and ks().get('enabled')==True,"the Lock button deletes the remembered key and keeps the setting")
    restart(); pg.wait_for_selector(DLG,timeout=20000)
    ok(ev("Store.crypto.unlocked")==False and 'Nothing is remembered yet' in pg.locator('.toast .tm').last.inner_text(),"so the next start asks for the passphrase, and says nothing was kept")
    pg.fill('#pw',PW); pg.keyboard.press('Enter'); s.settle()
    # ---- the idle lock deletes it too
    ok(len(ks().get('key',''))==44,"(remembered again)")
    ev("Crypt.idleMs=500;Crypt.changed()"); s.until("!Store.crypto.unlocked",timeout=8000); pg.wait_for_timeout(300)
    ok(ks().get('key','')=='',"the idle lock deletes the remembered key too")
    ev("Crypt.idleMs=4*3600*1000")
    # ---- a key that does not open the vault, or belongs to another vault
    pg.click('#lockbtn'); s.settle(); pg.wait_for_selector(DLG,timeout=15000); pg.fill('#pw',PW); pg.keyboard.press('Enter'); s.settle()
    ev("()=>{const k=JSON.parse(localStorage.getItem('fake-ks'));k.key=btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(32))));localStorage.setItem('fake-ks',JSON.stringify(k))}")
    restart(); pg.wait_for_selector(DLG,timeout=20000)
    ok(ev("Store.crypto.unlocked")==False and ks().get('key','')=='',"a remembered key that does not open the vault is refused, deleted, and the passphrase asked")
    ok('did not open this vault' in pg.locator('.toast .tm').last.inner_text(),"and a message says why")
    pg.fill('#pw',PW); pg.keyboard.press('Enter'); s.settle()
    ev("()=>{const k=JSON.parse(localStorage.getItem('fake-ks'));k.id='some other vault';localStorage.setItem('fake-ks',JSON.stringify(k))}")
    restart(); pg.wait_for_selector(DLG,timeout=20000)
    ok(ev("Store.crypto.unlocked")==False and ks().get('key','')=='',"a key sealed for another vault is not used")
    ok('different notes folder' in pg.locator('.toast .tm').last.inner_text(),"and a message says why")
    pg.fill('#pw',PW); pg.keyboard.press('Enter'); s.settle()
    # ---- the recovery key is remembered too
    ev("Store.lock()"); s.settle(); pg.wait_for_timeout(300)
    ev(f"Store.unlockWithRecoveryKey('{rk}')"); s.settle()
    ok(ev("Store.crypto.unlocked")==True and len(ks().get('key',''))==44,"unlocking with the recovery key is remembered too")
    restart(); s.until("Store.crypto.unlocked",timeout=20000)
    ok(pg.locator(DLG).count()==0,"and works at the next start (the key is the same)")
    # ---- a passphrase change keeps the remembered key valid
    ev("Store.changePassphrase('%s','a brand new passphrase for testing')"%PW); s.settle()
    restart(); s.until("Store.crypto.unlocked",timeout=20000)
    ok(pg.locator(DLG).count()==0,"changing the passphrase does not lose the remembered unlock (the data key is the same)")
    # ---- switching off
    settings(); pg.click('[data-s=enc-remember]'); s.settle()
    ok(ks().get('enabled')==False and ks().get('key','')=='' and 'Off' in pg.inner_text('[data-s=enc-remember]'),"switching it off deletes the key and the row says Off")
    pg.keyboard.press('Escape'); s.settle()
    restart(); pg.wait_for_selector(DLG,timeout=20000)
    ok(ev("Store.crypto.unlocked")==False,"after that every start asks for the passphrase again")
    # ---- switching on while locked: the normal unlock seals it; cancelling switches it off again
    pg.keyboard.press('Escape'); s.settle()
    settings(); pg.click('[data-s=enc-remember]'); pg.wait_for_selector(DLG,timeout=15000)
    ok(ks().get('enabled')==True,"switching it on while locked turns it on and asks for the passphrase")
    pg.click(f'{DLG} [data-c=cancel]'); s.settle()
    ok(ks().get('enabled')==False,"cancelling that prompt switches it off again")
    pg.click('[data-s=enc-remember]'); pg.wait_for_selector(DLG,timeout=15000); pg.fill('#pw','a brand new passphrase for testing'); pg.keyboard.press('Enter'); s.settle()
    ok(ks().get('enabled')==True and len(ks().get('key',''))==44 and ev("Store.crypto.unlocked")==True,"unlocking there seals the key")
    pg.keyboard.press('Escape'); s.settle()
    # ---- the idle setting
    settings(); pg.select_option('#idlesel','60'); s.settle()
    ok(ev("Crypt.idleMs")==3600*1000 and ev("localStorage.getItem('keep-idle')")=='60',"choosing 1 hour in settings sets the idle lock and remembers the choice")
    pg.keyboard.press('Escape'); s.settle()
    restart(); s.until("Store.crypto.unlocked",timeout=20000)
    ok(ev("Crypt.idleMs")==3600*1000,"the choice survives a restart")
    ev("Crypt.setIdle(240)")
    # ---- no key store on this computer (a Linux without a secret store)
    ev("()=>{const k=JSON.parse(localStorage.getItem('fake-ks')||'{}');k.avail=false;localStorage.setItem('fake-ks',JSON.stringify(k))}")
    ok(ev("Remember.refresh().then(x=>[x.available,x.enabled])")==[False,False],"with no key store the setting reads as unavailable and off")
    ok(ev("Remember.wanted()")==False,"and nothing would be kept")
    settings(); t=pg.inner_text('.dlg[aria-label="Settings"]')
    ok('isn’t available here' in t and 'No secret store was found' in t and pg.locator('[data-s=enc-remember]').count()==0,"settings explain why and offer no switch")
    pg.keyboard.press('Escape'); s.settle()
    before=len(log()); restart(); pg.wait_for_selector(DLG,timeout=20000)
    ok(ev("Store.crypto.unlocked")==False and 'restore' not in log()[before:],"and every start asks for the passphrase, with no restore attempted")
    ok("isn’t available here" in pg.locator('.toast .tm').last.inner_text(),"and a message says the key store isn't available")
    pg.fill('#pw','a brand new passphrase for testing'); pg.keyboard.press('Enter'); s.settle()
    ev("()=>{const k=JSON.parse(localStorage.getItem('fake-ks')||'{}');delete k.avail;localStorage.setItem('fake-ks',JSON.stringify(k))}")
    # ---- disconnecting forgets it
    ev("Remember.refresh()"); ev("Store.lock()"); s.settle()
    pg.click('#lockbtn'); pg.wait_for_selector(DLG,timeout=15000); pg.fill('#pw','a brand new passphrase for testing'); pg.keyboard.press('Enter'); s.settle()
    ok(len(ks().get('key',''))==44,"(remembered again)")
    settings(); ev("window.confirm=()=>true")
    with pg.expect_navigation(): pg.click('[data-tab=advanced]'); pg.click('[data-s=disc]')
    pg.wait_for_timeout(800)
    ok(ks().get('key','')=='' and log()[-1]=='forget',"disconnecting the folder deletes the remembered key")


# ---- a plain browser (no desktop shell): nothing changes
with session(folder=True) as b:
    bp,bv=b.pg,b.evaluate
    b.boot(); bv(f"Store.setupEncryption('{PW}')"); b.settle()
    ok(bv("Remember.present")==False and bv("Crypt.idleMs")==5*60*1000,"in a browser there is no key store and the idle lock stays 5 minutes")
    bp.click('#setbtn'); bp.wait_for_selector('.dlg[aria-label="Settings"] [role=tab]',timeout=15000); bp.click('.dlg[aria-label="Settings"] [data-tab=security]'); bp.wait_for_selector('.dlg[aria-label="Settings"] [data-s=enc-lock]',timeout=15000); b.settle()
    ok(bp.locator('#idlesel').count()==1 and bp.locator('[data-s=enc-remember]').count()==0 and 'Remember unlock' not in bp.inner_text('.dlg[aria-label="Settings"]'),"settings show the idle choice but no remember switch")
    ok(bv("Remember.wanted()")==False and bv("Remember.restore(VAULT)")==False,"remember calls do nothing")
    bp.select_option('#idlesel','15'); b.settle()
    ok(bv("Crypt.idleMs")==15*60*1000,"the idle choice works in a browser too")
finish()
