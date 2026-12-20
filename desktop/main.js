/* main.js: the desktop shell for Lil Bro Keep (stage 1 hosts the app; stage 3 adds "remember this computer": the notes' key sealed by the operating system, see keystore.js).
   The app is served from the parent folder over app://keep/ (a secure, standard scheme with its own storage), never from file://.
   Only the app's own files are served, and the window is locked down: no Node in the page, no navigation away, no remote content. */
'use strict';
const { app, BrowserWindow, protocol, session, shell, safeStorage, ipcMain, dialog } = require('electron');
const path = require('path');
const fs = require('fs');
const { createKeystore } = require('./keystore');
const { createFolders } = require('./folders');
const { openRoot } = require('./folderfs');

/* The app's files: in a packaged app they are the web/ folder next to this file (build.js puts them there); run from the project (npm start) they are the project folder above desktop/. */
const PACKED = path.join(__dirname, 'web');
const APP_ROOT = fs.existsSync(path.join(PACKED, 'index.html')) ? PACKED : path.resolve(__dirname, '..');
const SCHEME = 'app', HOST = 'keep', ORIGIN = `${SCHEME}://${HOST}`;
/* Only these top-level entries of the project are ever served; desktop/, tests/, .git, the docs and the rest are not. */
const SERVED = new Set(['index.html', 'css', 'js', 'icons']);
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon', '.json': 'application/json; charset=utf-8', '.woff2': 'font/woff2' };
/* The page has no inline scripts, so scripts may only come from the app itself. (Inline style attributes are used, hence 'unsafe-inline' for styles.) */
const CSP = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self' data:; connect-src 'self' blob: data:; worker-src 'self' blob:; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'";

/* Test hooks (set only by the tests): a separate profile folder, links logged instead of opened, and LBK_FAKE_SAFE_STORAGE=1, which swaps the system key store for
   an unprotected stand-in so the whole remember path can be tested on a machine without a keychain, and LBK_TEST_PICK_DIR=<folder>, which makes "choose a folder" answer
   with that folder instead of opening the dialog. Never set them in real use. */
if (process.env.LBK_USER_DATA) app.setPath('userData', process.env.LBK_USER_DATA);
const openExternal = url => {
  if (process.env.LBK_NO_EXTERNAL) { console.log('external:' + url); return; }
  shell.openExternal(url).catch(() => {});
};
const isWebLink = url => /^(https?:|mailto:)/i.test(url);
/* Not `new URL(x).origin`: for a custom scheme like app:// it is the text "null". The scheme and the host are compared instead. */
const isAppUrl = url => { try { const u = new URL(url); return u.protocol === SCHEME + ':' && u.host === HOST; } catch (e) { return false; } };

protocol.registerSchemesAsPrivileged([{ scheme: SCHEME, privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true } }]);

const notFound = () => new Response('Not found', { status: 404, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
async function serve(request) {
  if (request.method !== 'GET' && request.method !== 'HEAD') return new Response('Method not allowed', { status: 405 });
  let url;
  try { url = new URL(request.url); } catch (e) { return notFound(); }
  if (url.host !== HOST) return notFound();
  let rel;
  try { rel = decodeURIComponent(url.pathname); } catch (e) { return notFound(); }
  if (rel === '/' || rel === '') rel = '/index.html';
  if (rel.includes('\0') || rel.includes('\\')) return notFound();
  const abs = path.resolve(APP_ROOT, '.' + rel);
  const inside = path.relative(APP_ROOT, abs);
  if (!inside || inside.startsWith('..') || path.isAbsolute(inside)) return notFound();
  if (!SERVED.has(inside.split(path.sep)[0])) return notFound();
  let data;
  try {
    if (!(await fs.promises.stat(abs)).isFile()) return notFound();
    data = await fs.promises.readFile(abs);
  } catch (e) { return notFound(); }
  const type = MIME[path.extname(abs).toLowerCase()] || 'application/octet-stream';
  const headers = { 'Content-Type': type, 'Cache-Control': 'no-cache', 'X-Content-Type-Options': 'nosniff' };
  if (inside === 'index.html') headers['Content-Security-Policy'] = CSP;
  return new Response(request.method === 'HEAD' ? null : data, { status: 200, headers });
}

/* ---------- remember this computer (stage 3) ----------
   The page can ask only these six things, and only from the app's own address. The sealed key lives in remember.json in the app's data folder. */
let keystore = null;
const trusted = event => { try { return isAppUrl(event.senderFrame.url); } catch (e) { return false; } };
function handle(name, check, run) {
  ipcMain.handle('lbk:keystore:' + name, (event, ...args) => {
    if (!trusted(event)) throw new Error('Not allowed.');
    if (!check(...args)) throw new Error('Bad request.');
    return run(...args);
  });
}
const isText = (x, max) => typeof x === 'string' && x.length > 0 && x.length <= max;
function setUpKeystore() {
  /* The unprotected stand-in exists only in the project (test-support/ is not packaged), so in a built app this variable changes nothing: the real key store is used. */
  let store = safeStorage;
  if (process.env.LBK_FAKE_SAFE_STORAGE === '1') { try { store = require('./test-support/fake-safe-storage'); } catch (e) { /* a packaged app: not there */ } }
  keystore = createKeystore({ file: path.join(app.getPath('userData'), 'remember.json'), safeStorage: store });
  handle('status', () => true, () => keystore.status());
  handle('enable', on => typeof on === 'boolean', on => keystore.enable(on));
  handle('save', (id, key) => isText(id, 200) && isText(key, 44), (id, key) => keystore.save(id, key));
  handle('restore', id => isText(id, 200), id => keystore.restore(id));
  handle('touch', () => true, () => keystore.touch());
  handle('forget', () => true, () => keystore.forget());
}

/* ---------- the notes folder (stage 2) ----------
   The page is given tokens for folders, never paths; every operation is a name relative to one token (folders.js, folderfs.js). An error crosses the bridge as
   "LBKFS:<name>:<message>", which the page turns back into the browser's own error names. */
let folders = null;
function setUpFolders() {
  folders = createFolders({
    file: path.join(app.getPath('userData'), 'folder.json'),
    openRoot,
    pickDirectory: async () => {
      if (process.env.LBK_TEST_PICK_DIR) return process.env.LBK_TEST_PICK_DIR;
      const r = await dialog.showOpenDialog(win, { title: 'Choose your notes folder', buttonLabel: 'Use this folder', properties: ['openDirectory', 'createDirectory'] });
      return r.canceled || !r.filePaths.length ? null : r.filePaths[0];
    }
  });
  const answer = (name, run) => ipcMain.handle('lbk:folder:' + name, async (event, ...args) => {
    if (!trusted(event)) throw new Error('Not allowed.');
    try { return await run(...args); }
    catch (e) { throw new Error('LBKFS:' + ((e && e.fsName) || 'UnknownError') + ':' + ((e && e.message) || 'The file operation failed.')); }
  });
  answer('pick', () => folders.pick());
  answer('saved', () => folders.saved());
  answer('check', id => folders.check(id));
  answer('remember', id => folders.remember(id));
  answer('forget', () => folders.forget());
  answer('op', (id, name, args) => folders.op(id, name, args));
}

let win = null;
function createWindow() {
  const iconFile = path.join(APP_ROOT, 'icons', 'icon-512.png');
  win = new BrowserWindow({
    width: 1200, height: 850, minWidth: 420, minHeight: 500, show: false, backgroundColor: '#ffffff', title: 'Lil Bro Keep',
    ...(fs.existsSync(iconFile) ? { icon: iconFile } : {}),
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true, webSecurity: true, preload: path.join(__dirname, 'preload.js') }
  });
  win.once('ready-to-show', () => win.show());
  win.on('closed', () => { win = null; });
  const wc = win.webContents;
  /* Links the app opens (notes' links use window.open): web links go to the system browser, nothing opens a second app window. */
  wc.setWindowOpenHandler(({ url }) => { if (isWebLink(url)) openExternal(url); return { action: 'deny' }; });
  /* The window never leaves the app: a navigation elsewhere is refused (a web link is handed to the browser instead). */
  wc.on('will-navigate', (event, url) => {
    if (isAppUrl(url)) return;
    event.preventDefault();
    if (isWebLink(url)) openExternal(url);
  });
  wc.on('will-attach-webview', event => event.preventDefault());
  win.loadURL(`${ORIGIN}/index.html`);
}

function lockDownPermissions() {
  /* Only the app itself may ask, and only for the camera and microphone, the folder picker and copying to the clipboard. */
  const allowed = new Set(['media', 'fileSystem', 'clipboard-sanitized-write']);
  const fromApp = origin => !!origin && origin.startsWith(ORIGIN);
  session.defaultSession.setPermissionRequestHandler((wc, permission, callback, details) => callback(allowed.has(permission) && fromApp(details.requestingUrl)));
  session.defaultSession.setPermissionCheckHandler((wc, permission, requestingOrigin) => allowed.has(permission) && fromApp(requestingOrigin));
}

/* One copy at a time: a second launch brings the first window forward (two copies would share one profile and one notes folder). */
if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); } });
  app.whenReady().then(() => {
    protocol.handle(SCHEME, serve);
    setUpKeystore();
    setUpFolders();
    lockDownPermissions();
    createWindow();
    app.on('activate', () => { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });
  });
  /* a write to remember.json that is still on its way is finished before the app quits, and files half written are thrown away (the real files are as they were) */
  let flushed = false;
  app.on('before-quit', event => { if (flushed || !keystore) return; event.preventDefault(); flushed = true; Promise.all([keystore.flush(), folders ? folders.closeAll() : null]).catch(() => {}).finally(() => app.quit()); });
  app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
}
