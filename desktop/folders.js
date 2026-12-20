/* folders.js: which notes folders the desktop app has handed out, and which one it remembers (stage 2, see ../AGENTS.md 3.7).
   The page never holds a path. Choosing a folder (native dialog) or reopening the remembered one gives the page a root id, a random token for one folder, and
   every file operation names that token plus names relative to it (folderfs.js does the work, and cannot leave the folder).
   A folder chosen but not yet kept (the person may still cancel at the encryption step) is usable but is not remembered until `remember(id)`.
   The remembered path is the single line in folder.json in the app's data folder: it replaces the browser's "reconnect your folder" click.
   Written so that it can be tested without Electron: the dialog and the folder service are passed in. */
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const OPS = new Set(['info', 'list', 'dir', 'file', 'read', 'openWrite', 'write', 'truncate', 'close', 'abort', 'remove']);

function createFolders({ file, pickDirectory, openRoot }) {
  const roots = new Map();                           // id -> folder service
  let savedPath = null;
  function loadSaved() {
    if (savedPath !== null) return savedPath;
    savedPath = '';
    try {
      const j = JSON.parse(fs.readFileSync(file, 'utf8'));
      if (j && j.v === 1 && typeof j.path === 'string' && path.isAbsolute(j.path)) savedPath = j.path;
    } catch (e) { /* none remembered yet, or a file that cannot be read */ }
    return savedPath;
  }
  async function writeSaved(p) {
    savedPath = p;
    await fs.promises.mkdir(path.dirname(file), { recursive: true });
    const tmp = `${file}.${process.pid}.tmp`;
    await fs.promises.writeFile(tmp, JSON.stringify({ v: 1, path: p }), { mode: 0o600 });
    await fs.promises.rename(tmp, file);
  }
  async function register(dirPath) {
    const service = await openRoot(dirPath);
    for (const [id, r] of roots) if (r.path === service.path) return { id, name: r.name };      // the same folder again: the same token
    const id = crypto.randomBytes(16).toString('hex');
    roots.set(id, service);
    return { id, name: service.name };
  }
  const need = id => { const r = typeof id === 'string' && roots.get(id); if (!r) { const e = new Error('Unknown folder.'); e.fsName = 'NotAllowedError'; throw e; } return r; };

  return {
    /* The native folder dialog. null when the person cancels. */
    async pick() {
      const dir = await pickDirectory();
      return dir ? register(dir) : null;
    },
    /* The remembered folder, if it is still there. */
    async saved() {
      const p = loadSaved();
      if (!p) return null;
      try { return await register(p); } catch (e) { return { id: null, name: path.basename(p) || p, missing: true }; }      // remembered, but not reachable now (a drive not connected): the page asks again later
    },
    /* 'granted' while the folder can be reached, 'prompt' when it cannot (a drive that is not connected yet, a folder that was moved). */
    async check(id) {
      const r = need(id);
      try { await r.info([]); return 'granted'; } catch (e) { return 'prompt'; }
    },
    async remember(id) { await writeSaved(need(id).path); return true; },
    async forget() { savedPath = ''; try { await fs.promises.unlink(file); } catch (e) { /* none */ } return true; },
    async op(id, name, args) {
      if (!OPS.has(name) || !Array.isArray(args)) { const e = new Error('Unknown operation.'); e.fsName = 'TypeError'; throw e; }
      const r = need(id);
      return r[name](...args);
    },
    async closeAll() { for (const r of roots.values()) await r.closeAll(); },
    get count() { return roots.size; }
  };
}

module.exports = { createFolders, OPS };
