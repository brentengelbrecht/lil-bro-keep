"""Shared helpers for the tests that start the real Electron app (t54, t57): find it, launch it with a throwaway profile, wait for its debugging port, stop it.
Without Electron installed (npm install in desktop/) a suite says SKIP and passes. On Linux without a display the launch goes through xvfb-run."""
import os,sys,time,signal,socket,threading,subprocess,urllib.request
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
desk=os.path.join(root,'desktop')
cli=os.path.join(desk,'node_modules','electron','cli.js')
dist=os.path.join(desk,'node_modules','electron','dist')
def skip_unless_installed():
    if not (os.path.exists(cli) and os.path.isdir(dist)):
        print("SKIP desktop shell: Electron is not installed (run 'npm install' in desktop/)"); sys.exit(0)
def free_port():
    s=socket.socket(); s.bind(('127.0.0.1',0)); p=s.getsockname()[1]; s.close(); return p
def launch(profile,port,lines,fake_keystore=False,pick_dir=None,binary=None):
    flags=['--no-sandbox','--disable-gpu',f'--remote-debugging-port={port}']
    cmd=[binary]+flags if binary else ['node',cli,desk]+flags
    if sys.platform.startswith('linux') and not os.environ.get('DISPLAY'): cmd=['xvfb-run','-a']+cmd
    env=dict(os.environ,LBK_USER_DATA=profile,LBK_NO_EXTERNAL='1')
    if fake_keystore: env['LBK_FAKE_SAFE_STORAGE']='1'
    else: env.pop('LBK_FAKE_SAFE_STORAGE',None)
    if pick_dir: env['LBK_TEST_PICK_DIR']=pick_dir
    else: env.pop('LBK_TEST_PICK_DIR',None)
    pr=subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True)
    threading.Thread(target=lambda:[lines.append(l.rstrip()) for l in pr.stdout],daemon=True).start()
    return pr
def wait_ready(port,out):
    for _ in range(150):
        try: urllib.request.urlopen(f'http://127.0.0.1:{port}/json/version',timeout=1); return
        except Exception: time.sleep(0.2)
    raise SystemExit('FAIL Electron did not start: '+'\n'.join(out[-10:]))
def stop(pr):
    try: os.killpg(os.getpgid(pr.pid),signal.SIGTERM)
    except Exception: pass
    try: pr.wait(timeout=10)
    except Exception:
        try: os.killpg(os.getpgid(pr.pid),signal.SIGKILL)
        except Exception: pass

def until(pg,js,timeout=30):
    """Polls with evaluate (the debugger): Playwright's wait_for_function evaluates inside the page, which the app's content-security policy forbids."""
    end=time.time()+timeout
    while time.time()<end:
        try:
            if pg.evaluate(js): return
        except Exception: pass
        time.sleep(0.2)
    raise SystemExit('FAIL timed out waiting for: '+js)
