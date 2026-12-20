/* preload.js: the only thing the page can see of the desktop shell: a frozen marker, the six "remember this computer" calls (stage 3) and the folder calls (stage 2).
   Each call is one message to main.js, which answers only the app's own address and checks every argument. Nothing else of Electron or Node reaches the page. */
'use strict';
const { contextBridge, ipcRenderer } = require('electron');
const ask = (name, ...args) => ipcRenderer.invoke('lbk:keystore:' + name, ...args);
const folder = (name, ...args) => ipcRenderer.invoke('lbk:folder:' + name, ...args);
contextBridge.exposeInMainWorld('lbkDesktop', Object.freeze({
  platform: process.platform,
  stage: 3,
  folder: Object.freeze({
    pick: () => folder('pick'),                              // the native folder dialog: { id, name } or null
    saved: () => folder('saved'),                            // the remembered folder, if it is still there: { id, name } or null
    check: id => folder('check', String(id)),                // 'granted' while it can be reached
    remember: id => folder('remember', String(id)),          // keep this folder for the next start
    forget: () => folder('forget'),
    op: (id, name, args) => folder('op', String(id), String(name), args)   // one file operation on a folder (see desktop/folderfs.js)
  }),
  keystore: Object.freeze({
    status: () => ask('status'),            // { available, reason, platform, backend, note, enabled, hasKey, expiresAt, ttlMs }
    enable: on => ask('enable', !!on),      // switch remembering on or off (off also deletes the sealed key)
    save: (vaultId, key) => ask('save', String(vaultId), String(key)),
    restore: vaultId => ask('restore', String(vaultId)),     // the sealed key (base64 text) or null; moves the expiry on
    touch: () => ask('touch'),               // a stretch of use: moves the expiry on
    forget: () => ask('forget')              // deletes the sealed key, keeps the setting
  })
}));
