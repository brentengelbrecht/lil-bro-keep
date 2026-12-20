"""Desktop shell, stage 1 (desktop/main.js): the app runs unchanged inside Electron, served from app://keep/ and locked down.
Checks: the app boots and works in browser mode (a note survives a reload), the page is a secure context with its own storage, the page has no Node, only the app's own files are
served (no docs, tests, .git or desktop code; no path tricks), the content-security policy blocks eval and outside scripts, the window cannot navigate away or open windows (web links
go to the system browser), only the wanted permissions are allowed, and a second launch does not start a second copy.
Needs Electron: run `npm install` in desktop/ first; without it this suite says SKIP and passes. On Linux without a display it uses xvfb-run."""
import os,sys,time,json,shutil,signal,socket,tempfile,threading,subprocess,urllib.request
from harness import ok,finish
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
desk=os.path.join(root,'desktop')
cli=os.path.join(desk,'node_modules','electron','cli.js')
dist=os.path.join(desk,'node_modules','electron','dist')
if not (os.path.exists(cli) and os.path.isdir(dist)):
    print("SKIP desktop shell: Electron is not installed (run 'npm install' in desktop/)"); sys.exit(0)
from playwright.sync_api import sync_playwright

def free_port():
    s=socket.socket(); s.bind(('127.0.0.1',0)); p=s.getsockname()[1]; s.close(); return p
def launch(profile,port,lines):
    cmd=['node',cli,desk,'--no-sandbox','--disable-gpu',f'--remote-debugging-port={port}']
    if sys.platform.startswith('linux') and not os.environ.get('DISPLAY'): cmd=['xvfb-run','-a']+cmd
    env=dict(os.environ,LBK_USER_DATA=profile,LBK_NO_EXTERNAL='1')
    pr=subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True)
    threading.Thread(target=lambda:[lines.append(l.rstrip()) for l in pr.stdout],daemon=True).start()
    return pr
def stop(pr):
    try: os.killpg(os.getpgid(pr.pid),signal.SIGTERM)
    except Exception: pass
    try: pr.wait(timeout=10)
    except Exception:
        try: os.killpg(os.getpgid(pr.pid),signal.SIGKILL)
        except Exception: pass

profile=tempfile.mkdtemp(prefix='lbk-profile-'); port=free_port(); out=[]; pr=launch(profile,port,out); pr2=None
try:
    for _ in range(150):
        try: urllib.request.urlopen(f'http://127.0.0.1:{port}/json/version',timeout=1); break
        except Exception: time.sleep(0.2)
    else: raise SystemExit('FAIL Electron did not start: '+'\n'.join(out[-10:]))
    with sync_playwright() as p:
        br=p.chromium.connect_over_cdp(f'http://127.0.0.1:{port}')
        ctx=br.contexts[0]
        for _ in range(100):
            if ctx.pages: break
            time.sleep(0.2)
        pg=ctx.pages[0]; ev=pg.evaluate
        errs=[]; pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('console',lambda m: errs.append(m.text) if m.type=='error' else None)
        pg.reload(); pg.wait_for_function("typeof notes!=='undefined'&&typeof Store!=='undefined'",timeout=20000); pg.wait_for_timeout(500)
        # --- the app boots
        ok(pg.url=='app://keep/index.html',f"the app is served from app://keep/ ({pg.url})")
        ok(pg.title()=='Lil Bro Keep',"the window shows the app")
        ok(errs==[],f"nothing is reported as an error while it loads (scripts, styles, content-security policy): {errs}")
        ok(ev("typeof Store==='object'&&typeof commit==='function'&&typeof blank==='function'"),"every script loaded (the app's own objects exist)")
        ok(ev("isSecureContext&&!!crypto.subtle&&!!navigator.locks&&!!indexedDB&&typeof localStorage==='object'"),"a secure context with the Web Crypto, Web Locks, IndexedDB and localStorage the app needs")
        # --- browser mode works
        ev("(()=>{const n=Object.assign(blank(),{title:'Desktop smoke',body:'hello from the shell'});notes.unshift(n);commit()})()"); pg.wait_for_timeout(500)
        pg.reload(); pg.wait_for_function("typeof notes!=='undefined'&&notes.length>0",timeout=20000); pg.wait_for_timeout(500)
        ok(ev("notes.some(n=>n.title==='Desktop smoke'&&n.body==='hello from the shell')"),"a note made in browser mode is still there after a reload (storage works under app://)")
        ok(ev("document.querySelectorAll('#out .card, #out [class*=card]').length")>0,"and its card is drawn on screen")
        # --- the page is locked down
        ok(ev("typeof require==='undefined'&&typeof process==='undefined'&&typeof module==='undefined'"),"the page has no Node (no require, process or module)")
        ok(ev("lbkDesktop.stage===3&&typeof lbkDesktop.platform==='string'&&Object.isFrozen(lbkDesktop)&&Object.isFrozen(lbkDesktop.keystore)"),"the only things it can see of the shell are a frozen marker and the frozen key-store calls")
        ks=ev("lbkDesktop.keystore.status()")
        ok(isinstance(ks['available'],bool) and ks['enabled']==False and ks['hasKey']==False and (ks['available'] or ks['reason']),f"the real system key store answers (available here: {ks['available']}; if not, it says why)")
        if not ks['available']:
            r=ev("async()=>{try{await lbkDesktop.keystore.enable(true);return 'accepted'}catch(e){return 'refused'}}")
            ok(r=='refused' and not os.path.exists(os.path.join(profile,'remember.json')),"with no usable key store, remembering cannot be switched on and nothing is written")
        get=lambda path,method='GET': ev("async([u,m])=>{try{const r=await fetch(u,{method:m});return [r.status,r.headers.get('content-type')||'',r.headers.get('content-security-policy')||'']}catch(e){return ['error',String(e),'']}}",[path,method])
        r=get('app://keep/js/util.js'); ok(r[0]==200 and 'text/javascript' in r[1],f"a script is served with the right type: {r[:2]}")
        r=get('app://keep/css/styles.css'); ok(r[0]==200 and 'text/css' in r[1],f"the stylesheet is served with the right type: {r[:2]}")
        r=get('app://keep/index.html'); ok(r[0]==200 and "script-src 'self'" in r[2],"the page carries the content-security policy")
        r=get('app://keep/'); ok(r[0]==200 and 'text/html' in r[1],"the bare address serves the page")
        blocked=['AGENTS.md','README.md','desktop/main.js','desktop/package.json','tests/harness.py','.git/config','%2e%2e/AGENTS.md','js/%2e%2e/%2e%2e/AGENTS.md','js/..%5cAGENTS.md','js/../AGENTS.md','js/nothing.js','js/']
        bad=[b for b in blocked if get('app://keep/'+b)[0]!=404]
        ok(bad==[],f"only the app's own files are served; docs, tests, .git, the shell's code and path tricks give 404 (not 404: {bad})")
        ok(get('app://keep/js/util.js','POST')[0]==405,"nothing but GET and HEAD is accepted")
        ok(get('app://other/index.html')[0] in (404,'error'),"another host name on the app scheme serves nothing")
        r=ev("new Promise(res=>{document.addEventListener('securitypolicyviolation',e=>res(e.violatedDirective),{once:true});window.__ran=0;const s=document.createElement('script');s.textContent='window.__ran=1';document.head.append(s);setTimeout(()=>res('none'),3000)})")
        ok(str(r).startswith('script-src') and ev("window.__ran")==0,f"the policy blocks a script written into the page ({r})")
        r=ev("new Promise(res=>{document.addEventListener('securitypolicyviolation',e=>res(e.violatedDirective+' '+e.blockedURI),{once:true});window.__ev=0;try{setTimeout('window.__ev=1',0)}catch(e){res('threw')}setTimeout(()=>res('none'),3000)})")
        ok(r!='none' and ev("window.__ev")==0,f"and eval-style code (a string timer) is blocked ({r})")
        ok(ev("new Promise(res=>{document.addEventListener('securitypolicyviolation',e=>res(e.violatedDirective),{once:true});const s=document.createElement('script');s.src='https://example.com/x.js';document.head.append(s);setTimeout(()=>res('none'),3000)})").startswith('script-src'),"the policy blocks a script from outside the app")
        # --- the window stays in the app
        before=len(ctx.pages)
        r=ev("(()=>{const w=window.open('https://example.org/y','_blank','noopener,noreferrer');return w===null})()"); pg.wait_for_timeout(500)
        ok(len(ctx.pages)==before,"a link that wants a new window opens no window")
        ok('external:https://example.org/y' in out,"and is handed to the system browser instead")
        ev("window.open('javascript:alert(1)')"); ev("window.open('file:///etc/passwd')"); pg.wait_for_timeout(500)
        ok(len(ctx.pages)==before and not any('javascript:' in l or 'file:' in l for l in out if l.startswith('external:')),"javascript: and file: addresses are dropped, not opened anywhere")
        ev("setTimeout(()=>{location.href='https://example.com/away'},0)"); pg.wait_for_timeout(1000)
        ok(pg.url.startswith('app://keep/') and 'external:https://example.com/away' in out,f"the window cannot be navigated away (it stays on {pg.url}); the address goes to the browser")
        ev("setTimeout(()=>{location.href='app://keep/index.html?again=1'},0)"); pg.wait_for_timeout(1500)
        ok('again=1' in pg.url and not any('again=1' in l for l in out if l.startswith('external:')),f"but a move within the app itself is allowed ({pg.url})")
        # --- permissions
        st=ev("navigator.permissions.query({name:'geolocation'}).then(r=>r.state)")
        ok(st=='denied',f"a permission the app never needs (location) is denied: {st}")
        # --- one copy at a time
        out2=[]; pr2=launch(profile,free_port(),out2)
        try: pr2.wait(timeout=40); second_done=True
        except Exception: second_done=False
        ok(second_done and pr.poll() is None,"a second launch exits at once and the first copy keeps running")
        ok(len(ctx.pages)==1,"and still only one window exists")
        br.close()
finally:
    for x in (pr2,pr):
        if x: stop(x)
    shutil.rmtree(profile,ignore_errors=True)
finish()
