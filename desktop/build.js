/* build.js: builds Lil Bro Keep as a desktop app you can double-click (stage 4, see ../AGENTS.md 3.7).
     npm run build                          for this computer
     npm run build -- --platform=win32      another system (see the notes below on what that cannot do)
     npm run build -- --identity="Lil Bro Keep Local"     macOS: sign with this certificate from your keychain (default: an ad-hoc signature)
   It copies only what the app needs (the shell's code and the web files, never the tests, the docs or .git) into a staging folder, has @electron/packager
   put them into an Electron app, and on a Mac signs the result. The output is in desktop/dist/ (a .app on macOS, a folder with an .exe on Windows, a folder on Linux).
   Nothing is uploaded and nothing is notarized or signed for other people: this is for your own computers. */
'use strict';
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const { packager } = require('@electron/packager');
const pkg = require('./package.json');

const HERE = __dirname;
const PROJECT = path.resolve(HERE, '..');
const STAGE = path.join(HERE, 'build', 'stage');
const SHELL = ['main.js', 'preload.js', 'keystore.js', 'folders.js', 'folderfs.js'];     // what the shell needs (not test-support/, not build.js)
const WEB = ['index.html', 'css', 'js', 'icons'];                                        // what main.js serves
const APP_NAME = 'Lil Bro Keep';
const EXTRA_INFO = {
  NSCameraUsageDescription: 'Lil Bro Keep uses the camera when you take a photo for a note.',
  NSMicrophoneUsageDescription: 'Lil Bro Keep uses the microphone when you record audio for a note.'
};

function parseArgs(argv, env = process.env) {
  const a = { platform: process.platform, arch: process.arch, out: path.join(HERE, 'dist'), identity: env.LBK_MAC_IDENTITY || '-' };
  for (const x of argv) {
    const m = /^--(platform|arch|out|identity)=(.*)$/.exec(x);
    if (!m) throw new Error(`Unknown option: ${x}`);
    a[m[1]] = m[1] === 'out' ? path.resolve(m[2]) : m[2];
  }
  if (!['darwin', 'win32', 'linux'].includes(a.platform)) throw new Error(`Unknown platform: ${a.platform} (darwin, win32 or linux)`);
  if (!['x64', 'arm64'].includes(a.arch)) throw new Error(`Unknown architecture: ${a.arch} (x64 or arm64)`);
  return a;
}

/* The staging folder: the shell's code, a package.json that names main.js, and the web files under web/. */
function stage(stageDir = STAGE) {
  fs.rmSync(stageDir, { recursive: true, force: true });
  fs.mkdirSync(path.join(stageDir, 'web'), { recursive: true });
  for (const f of SHELL) fs.copyFileSync(path.join(HERE, f), path.join(stageDir, f));
  const keep = src => path.basename(src) !== '.DS_Store';
  for (const f of WEB) fs.cpSync(path.join(PROJECT, f), path.join(stageDir, 'web', f), { recursive: true, filter: keep });
  fs.writeFileSync(path.join(stageDir, 'package.json'), JSON.stringify({
    name: 'lil-bro-keep', productName: APP_NAME, version: pkg.version, description: 'Notes you keep in a folder you control.', main: 'main.js', private: true
  }, null, 2) + '\n');
  return stageDir;
}

function sign(appPath, identity) {
  const run = args => execFileSync('codesign', args, { stdio: 'pipe' });
  run(['--force', '--deep', '--sign', identity, appPath]);
  run(['--verify', '--deep', '--strict', appPath]);
}

async function build(args) {
  const stageDir = stage();
  const cross = args.platform !== process.platform;
  const opts = {
    dir: stageDir, out: args.out, overwrite: true, quiet: true, prune: false, asar: true,
    // on a Mac the executable's name is also what Finder and the Dock show, so it is the app's name there
    name: APP_NAME, executableName: args.platform === 'darwin' ? APP_NAME : 'lil-bro-keep',
    appBundleId: 'app.lilbrokeep.desktop', appCategoryType: 'public.app-category.productivity',
    platform: args.platform, arch: args.arch, electronVersion: pkg.devDependencies.electron,
    extendInfo: EXTRA_INFO
  };
  const notes = [];
  if (args.platform === 'darwin') opts.icon = path.join(HERE, 'build-resources', 'icon.icns');
  if (args.platform === 'win32') {
    if (cross) notes.push('Windows icon and version details are only added when building on Windows (they need rcedit, which needs Wine elsewhere); this build has the default icon.');
    else { opts.icon = path.join(HERE, 'build-resources', 'icon.ico'); opts.win32metadata = { ProductName: APP_NAME, FileDescription: APP_NAME }; }
  }
  const [dir] = await packager(opts);
  let app = dir;
  if (args.platform === 'darwin') {
    app = path.join(dir, APP_NAME + '.app');
    if (process.platform === 'darwin') {
      sign(app, args.identity);
      notes.push(args.identity === '-'
        ? 'Signed ad-hoc: it runs on this Mac, but the Keychain may ask for permission again after every rebuild. Make a self-signed code signing certificate in Keychain Access and pass --identity="its name" to keep the same identity.'
        : `Signed with "${args.identity}".`);
    } else notes.push('Not signed (codesign only exists on macOS): build on the Mac, or run `codesign --force --deep --sign - "' + app + '"` there. On Apple silicon an unsigned app will not start.');
  }
  return { dir, app, notes };
}

module.exports = { parseArgs, stage, build, SHELL, WEB, EXTRA_INFO };

if (require.main === module) {
  (async () => {
    const args = parseArgs(process.argv.slice(2));
    console.log(`Building ${APP_NAME} for ${args.platform}-${args.arch} ...`);
    const r = await build(args);
    console.log('Built: ' + r.app);
    for (const n of r.notes) console.log('Note: ' + n);
  })().catch(e => { console.error('Build failed: ' + (e && e.message || e)); process.exit(1); });
}
