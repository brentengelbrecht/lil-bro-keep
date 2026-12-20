"""Packaging (stage 4): desktop/build.js builds the app for this computer into a temporary folder; this checks what is inside, and runs the packaged app.
Inside: the shell's code and the web files, in one archive, and nothing else (no tests, docs, .git, test stand-ins, node_modules, build script); every script the page
loads is there; the package.json names the right entry and carries no dev tools. Running it: the packaged binary opens the page from the archive, serves only the web
files (not its own code), has the desktop bridges, and its folder backend works from inside the archive (a file written through the page reaches a real folder).
With LBK_TEST_CROSS=1 it also builds the macOS and Windows packages (unsigned, they are only inspected: Info.plist keys, icon, executable, archive).
Needs Electron and @electron/packager (npm install in desktop/): SKIPs without them. Takes about half a minute."""
import os,sys,re,json,time,shutil,tempfile,subprocess,plistlib
from harness import ok,finish
import desktop_support as D
D.skip_unless_installed()
if not os.path.isdir(os.path.join(D.desk,'node_modules','@electron','packager')):
    print("SKIP packaging: @electron/packager is not installed (run 'npm install' in desktop/)"); sys.exit(0)
from playwright.sync_api import sync_playwright
work=tempfile.mkdtemp(prefix='lbk-package-'); out=os.path.join(work,'dist'); profile=os.path.join(work,'profile'); notes=os.path.join(work,'notes')
os.makedirs(profile); os.makedirs(notes)
def build(*extra):
    r=subprocess.run(['node',os.path.join(D.desk,'build.js'),f'--out={out}',*extra],capture_output=True,text=True,timeout=280)
    return r
def asar_list(path):
    r=subprocess.run(['node','-e',"console.log(require('@electron/asar').listPackage(process.argv[1]).join('\\n'))",path],cwd=D.desk,capture_output=True,text=True)
    return [l.replace('\\','/') for l in r.stdout.split('\n') if l]
def asar_read(path,inner):
    r=subprocess.run(['node','-e',"process.stdout.write(require('@electron/asar').extractFile(process.argv[1],process.argv[2]))",path,inner],cwd=D.desk,capture_output=True)
    return r.stdout.decode()
procs=[]
try:
    # ---------------- build for this computer
    r=build(); ok(r.returncode==0 and 'Built:' in r.stdout,f"the build succeeds ({r.stdout.strip().splitlines()[-1:] or r.stderr[-200:]})")
    plat={'linux':'linux','darwin':'darwin','win32':'win32'}[sys.platform if sys.platform in('linux','darwin','win32') else 'linux']
    arch=subprocess.run(['node','-e','console.log(process.arch)'],capture_output=True,text=True).stdout.strip()
    pdir=os.path.join(out,f'Lil Bro Keep-{plat}-{arch}')
    if plat=='darwin': app=os.path.join(pdir,'Lil Bro Keep.app'); exe=os.path.join(app,'Contents','MacOS','Lil Bro Keep'); asar=os.path.join(app,'Contents','Resources','app.asar')
    elif plat=='win32': exe=os.path.join(pdir,'lil-bro-keep.exe'); asar=os.path.join(pdir,'resources','app.asar')
    else: exe=os.path.join(pdir,'lil-bro-keep'); asar=os.path.join(pdir,'resources','app.asar')
    ok(os.path.exists(exe) and os.path.exists(asar),"the app and its archive are where they should be")
    files=asar_list(asar)
    need=['/main.js','/preload.js','/keystore.js','/folders.js','/folderfs.js','/package.json','/web/index.html','/web/css/styles.css','/web/js/desk.js','/web/js/remember.js','/web/js/folder-io.js','/web/icons/icon-512.png']
    ok([n for n in need if n not in files]==[],f"the archive has the shell's code and the web files; missing: {[n for n in need if n not in files]}")
    bad=[f for f in files if re.search(r'(^|/)(tests?|\.git|\.idea|node_modules|test-support|__MACOSX)(/|$)|\.md$|build\.js$|\.DS_Store|package-lock|fake-safe|HUMAN_CHECKLIST|\.zip$|\.py$',f)]
    ok(bad==[],f"and nothing that does not belong (tests, docs, .git, stand-ins, build script): {bad[:5]}")
    top=sorted({f.split('/')[1] for f in files if f.count('/')>=1})
    ok(top==['folderfs.js','folders.js','keystore.js','main.js','package.json','preload.js','web'],f"the top level of the archive is just the shell's files and web/: {top}")
    html=asar_read(asar,'web/index.html')
    scripts=re.findall(r'<script src="(js/[^"?]+)',html)
    ok(len(scripts)>=30 and all('/web/'+s in files for s in scripts),f"every script the page loads is in the archive ({len(scripts)} scripts)")
    pj=json.loads(asar_read(asar,'package.json'))
    ok(pj['main']=='main.js' and pj['productName']=='Lil Bro Keep' and 'devDependencies' not in pj and 'scripts' not in pj,f"the package.json names main.js and carries no dev tools ({pj})")
    # ---------------- run the packaged app
    def run(fake):
        outl=[]; port=D.free_port(); pr=D.launch(profile,port,outl,fake_keystore=fake,pick_dir=notes,binary=exe); procs.append(pr); D.wait_ready(port,outl); return pr,port
    pr,port=run(False)
    with sync_playwright() as p:
        br=p.chromium.connect_over_cdp(f'http://127.0.0.1:{port}'); ctx=br.contexts[0]
        for _ in range(100):
            if ctx.pages: break
            time.sleep(0.2)
        pg=ctx.pages[0]; ev=pg.evaluate; D.until(pg,"typeof Store!=='undefined'&&typeof Desk!=='undefined'")
        ok(pg.url=='app://keep/index.html' and pg.title()=='Lil Bro Keep',f"the packaged app opens the page from its archive ({pg.url})")
        ok(ev("Desk.present&&lbkDesktop.stage===3&&!!lbkDesktop.keystore&&!!lbkDesktop.folder"),"with the folder and key store bridges")
        get=lambda u: ev("async u=>{try{const r=await fetch(u);return r.status}catch(e){return 'error'}}",u)
        ok(get('app://keep/js/desk.js')==200 and get('app://keep/css/styles.css')==200,"web files are served")
        ok(all(get('app://keep/'+f)==404 for f in ['main.js','preload.js','keystore.js','folderfs.js','folders.js','package.json','web/index.html','../main.js']),"but the shell's own code and package.json are not")
        errs=ev("performance.getEntriesByType('resource').filter(e=>e.responseStatus&&e.responseStatus>=400).map(e=>e.name)")
        ok(errs==[],f"no file the page asked for is missing: {errs}")
        r=ev("async()=>{const h=await showDirectoryPicker();const f=await h.getFileHandle('probe.txt',{create:true}),w=await f.createWritable();await w.write('written from inside the archive');await w.close();return await(await f.getFile()).text()}")
        ok(r=='written from inside the archive' and open(os.path.join(notes,'probe.txt')).read()=='written from inside the archive',"the folder backend works from inside the archive: a file written through the page is in the real folder")
        ok(not [f for f in os.listdir(notes) if f.startswith('.lbk-')],"with no temporary file left")
        real=ev("lbkDesktop.keystore.status()")
        br.close()
    D.stop(pr); time.sleep(1)
    # the test stand-in for the key store is not in the package, so asking for it changes nothing (the app must not crash, and must not get weaker)
    pr,port=run(True)
    with sync_playwright() as p:
        br=p.chromium.connect_over_cdp(f'http://127.0.0.1:{port}'); ctx=br.contexts[0]
        for _ in range(100):
            if ctx.pages: break
            time.sleep(0.2)
        pg=ctx.pages[0]; D.until(pg,"typeof Store!=='undefined'&&typeof Desk!=='undefined'")
        again=pg.evaluate("lbkDesktop.keystore.status()")
        ok(pg.url=='app://keep/index.html' and again['available']==real['available'] and again['backend']==real['backend'],f"LBK_FAKE_SAFE_STORAGE has no effect in a built app: the real key store is used (available: {again['available']})")
        br.close()
    D.stop(pr)
    # ---------------- the other platforms (only when asked: it downloads their Electron builds)
    if os.environ.get('LBK_TEST_CROSS')=='1':
        r=build('--platform=darwin','--arch=arm64'); mapp=os.path.join(out,'Lil Bro Keep-darwin-arm64','Lil Bro Keep.app')
        ok(r.returncode==0 and os.path.isdir(mapp),"macOS: builds (unsigned off a Mac; it says to sign it there)")
        if os.path.isdir(mapp):
            pl=plistlib.load(open(os.path.join(mapp,'Contents','Info.plist'),'rb'))
            ok(pl['CFBundleName']=='Lil Bro Keep' and pl['CFBundleDisplayName']=='Lil Bro Keep' and pl['CFBundleExecutable']=='Lil Bro Keep' and pl['CFBundleIdentifier']=='app.lilbrokeep.desktop',"macOS: the app's names and identifier")
            ok('camera' in pl.get('NSCameraUsageDescription','').lower() and 'microphone' in pl.get('NSMicrophoneUsageDescription','').lower(),"macOS: the camera and microphone explanations macOS needs to ask for permission")
            ok(os.path.getsize(os.path.join(mapp,'Contents','Resources','electron.icns'))==os.path.getsize(os.path.join(D.desk,'build-resources','icon.icns')) and os.path.exists(os.path.join(mapp,'Contents','Resources','app.asar')),"macOS: our icon and our archive are in it")
        r=build('--platform=win32','--arch=x64'); wdir=os.path.join(out,'Lil Bro Keep-win32-x64')
        ok(r.returncode==0 and os.path.exists(os.path.join(wdir,'lil-bro-keep.exe')) and os.path.exists(os.path.join(wdir,'resources','app.asar')),"Windows: builds, with lil-bro-keep.exe and the archive")
        wf=asar_list(os.path.join(wdir,'resources','app.asar')); ok('/web/index.html' in wf and '/folderfs.js' in wf,"Windows: and the same content")
finally:
    for x in procs: D.stop(x)
    shutil.rmtree(work,ignore_errors=True)
finish()
