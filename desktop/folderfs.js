/* folderfs.js: the notes folder, as the desktop app's main process sees it (stage 2, see ../AGENTS.md 3.7).
   The page never gets a path. It gets a root (a token for one folder the person chose) and names relative to it, and this file does the reading and writing.
   What it guarantees, whatever the page asks:
   - nothing outside the root: every name is one plain file or folder name (no "..", no separators, no NUL), and nothing is followed through a symbolic link;
   - a file is never half written: a write goes to a hidden temporary file in the same folder and replaces the real file only when it is closed (abort deletes it),
     which is how the browser's own folder API behaves, so the app's code does not have to know the difference;
   - the temporary files are never listed or addressable.
   Errors carry the same names the browser's API uses (NotFoundError, TypeMismatchError, ...), which the app's code already checks for.
   Written so that it can be tested without Electron. */
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const MAX_CHUNK = 64 * 1024 * 1024;                  // one read or write call
const MAX_OPEN_WRITES = 64;
const TEMP = /^\.lbk-[0-9a-f]{16}\.tmp$/;

class FsError extends Error {
  constructor(name, message) { super(message); this.fsName = name; }
}
const bad = (name, msg) => new FsError(name, msg);

/* Node's error codes, as the names the browser's API would give. */
function translate(e) {
  if (e instanceof FsError) return e;
  switch (e && e.code) {
    case 'ENOENT': case 'ENOTDIR': return bad('NotFoundError', 'A file or folder could not be found.');
    case 'EISDIR': return bad('TypeMismatchError', 'That is a folder, not a file.');
    case 'EEXIST': case 'ENOTEMPTY': return bad('InvalidModificationError', 'That folder is not empty, or the name is taken.');
    case 'EACCES': case 'EPERM': case 'EROFS': return bad('NotAllowedError', 'The operating system does not allow that.');
    case 'ENOSPC': case 'EDQUOT': return bad('QuotaExceededError', 'There is no space left.');
    default: return bad('UnknownError', (e && e.message) || 'The file operation failed.');
  }
}

function checkName(name) {
  if (typeof name !== 'string' || !name || name === '.' || name === '..' || name.length > 255 || /[\/\\\0]/.test(name) || TEMP.test(name)) throw bad('TypeError', 'Not a usable file or folder name.');
  return name;
}
function checkParts(parts) {
  if (!Array.isArray(parts) || parts.length > 16) throw bad('TypeError', 'Not a usable path.');
  return parts.map(checkName);
}
const checkLength = n => { if (!Number.isInteger(n) || n < 0 || n > MAX_CHUNK) throw bad('TypeError', 'Not a usable length.'); return n; };
const checkPos = n => { if (!Number.isInteger(n) || n < 0 || n > Number.MAX_SAFE_INTEGER) throw bad('TypeError', 'Not a usable position.'); return n; };

async function openRoot(rootPath) {
  let real;
  try {
    real = await fs.promises.realpath(rootPath);
    if (!(await fs.promises.stat(real)).isDirectory()) throw bad('TypeMismatchError', 'That is not a folder.');
  } catch (e) { throw translate(e); }
  const writes = new Map();                          // id -> { target, tmp, fh, pos }
  const name = path.basename(real) || real;

  /* The absolute path of root + parts, refusing any step that is a symbolic link (checked each time: a link can appear later). */
  async function resolve(parts) {
    let cur = real, missing = false;
    for (const p of checkParts(parts)) {
      cur = path.join(cur, p);
      if (missing) continue;                           // below a folder that does not exist there is nothing to check (and nothing that could be a link)
      let st;
      try { st = await fs.promises.lstat(cur); } catch (e) { if (e.code === 'ENOENT' || e.code === 'ENOTDIR') { missing = true; continue; } throw translate(e); }
      if (st.isSymbolicLink()) throw bad('NotFoundError', 'A link is not followed.');
    }
    return cur;
  }
  async function lstatOrNull(p) {
    try { return await fs.promises.lstat(p); } catch (e) { if (e.code === 'ENOENT' || e.code === 'ENOTDIR') return null; throw translate(e); }
  }
  const kindOf = st => st.isSymbolicLink() ? null : st.isDirectory() ? 'directory' : st.isFile() ? 'file' : null;

  const api = {
    name,
    path: real,                                      // for the main process only (remembering the folder); it is never sent to the page
    /* {kind,size,lastModified} of a file or folder; NotFoundError if there is none. */
    async info(parts) {
      try {
        const p = await resolve(parts), st = await lstatOrNull(p);
        if (!st || !kindOf(st)) throw bad('NotFoundError', 'Not found.');
        return { kind: kindOf(st), size: st.isFile() ? st.size : 0, lastModified: Math.floor(st.mtimeMs) };
      } catch (e) { throw translate(e); }
    },
    /* [{name,kind}] of the files and folders directly inside a folder (not temporary files, not links, not special files). */
    async list(parts) {
      try {
        const p = await resolve(parts), st = await lstatOrNull(p);
        if (!st) throw bad('NotFoundError', 'Not found.');
        if (!st.isDirectory()) throw bad('TypeMismatchError', 'Not a folder.');
        const out = [];
        for (const e of await fs.promises.readdir(p, { withFileTypes: true })) {
          if (TEMP.test(e.name) || e.isSymbolicLink()) continue;
          if (e.isDirectory()) out.push({ name: e.name, kind: 'directory' });
          else if (e.isFile()) out.push({ name: e.name, kind: 'file' });
        }
        return out;
      } catch (e) { throw translate(e); }
    },
    /* One folder inside `parts` (created when asked); NotFoundError / TypeMismatchError as the browser's getDirectoryHandle. */
    async dir(parts, create) {
      try {
        const p = await resolve(parts), st = await lstatOrNull(p);
        if (st) { if (!st.isDirectory()) throw bad('TypeMismatchError', 'That is a file, not a folder.'); return true; }
        if (!create) throw bad('NotFoundError', 'Not found.');
        const parent = await lstatOrNull(path.dirname(p));
        if (!parent || !parent.isDirectory()) throw bad('NotFoundError', 'Not found.');
        try { await fs.promises.mkdir(p); } catch (e) { if (e.code !== 'EEXIST') throw e; }
        return true;
      } catch (e) { throw translate(e); }
    },
    /* A file inside a folder (created empty when asked), as getFileHandle. */
    async file(parts, create) {
      try {
        const p = await resolve(parts), st = await lstatOrNull(p);
        if (st) { if (!st.isFile()) throw bad('TypeMismatchError', 'That is a folder, not a file.'); return true; }
        if (!create) throw bad('NotFoundError', 'Not found.');
        const parent = await lstatOrNull(path.dirname(p));
        if (!parent || !parent.isDirectory()) throw bad('NotFoundError', 'Not found.');
        try { await (await fs.promises.open(p, 'wx')).close(); } catch (e) { if (e.code !== 'EEXIST') throw e; }
        return true;
      } catch (e) { throw translate(e); }
    },
    /* Up to `length` bytes of a file from `offset`, as a Buffer (shorter at the end of the file). */
    async read(parts, offset, length) {
      checkPos(offset); checkLength(length);
      try {
        const p = await resolve(parts), st = await lstatOrNull(p);
        if (!st) throw bad('NotFoundError', 'Not found.');
        if (!st.isFile()) throw bad('TypeMismatchError', 'Not a file.');
        const fh = await fs.promises.open(p, 'r');
        try {
          const buf = Buffer.alloc(Math.min(length, Math.max(0, st.size - offset)));
          const { bytesRead } = await fh.read(buf, 0, buf.length, offset);
          return bytesRead === buf.length ? buf : buf.subarray(0, bytesRead);
        } finally { await fh.close(); }
      } catch (e) { throw translate(e); }
    },
    /* Starts a write to a file (which must exist: file(parts,true) first). Nothing touches the real file until close(). */
    async openWrite(parts, keepExisting) {
      try {
        if (writes.size >= MAX_OPEN_WRITES) throw bad('InvalidStateError', 'Too many files are being written.');
        const target = await resolve(parts), st = await lstatOrNull(target);
        if (!st) throw bad('NotFoundError', 'Not found.');
        if (!st.isFile()) throw bad('TypeMismatchError', 'Not a file.');
        const tmp = path.join(path.dirname(target), '.lbk-' + crypto.randomBytes(8).toString('hex') + '.tmp');
        if (keepExisting) await fs.promises.copyFile(target, tmp, fs.constants.COPYFILE_EXCL);
        const fh = await fs.promises.open(tmp, keepExisting ? 'r+' : 'wx', 0o600);
        const id = crypto.randomBytes(12).toString('hex');
        writes.set(id, { target, tmp, fh, pos: 0, mode: st.mode & 0o777 });
        return id;
      } catch (e) { throw translate(e); }
    },
    /* Writes at `position` (or after the last write when it is null). */
    async write(id, position, buf) {
      const w = writes.get(id);
      if (!w) throw bad('InvalidStateError', 'That write is finished.');
      if (!Buffer.isBuffer(buf) && !(buf instanceof Uint8Array)) throw bad('TypeError', 'Not data.');
      if (buf.length > MAX_CHUNK) throw bad('TypeError', 'Too much data at once.');
      const at = position === null ? w.pos : checkPos(position);
      try {
        const b = Buffer.isBuffer(buf) ? buf : Buffer.from(buf.buffer, buf.byteOffset, buf.byteLength);
        let done = 0;
        while (done < b.length) { const { bytesWritten } = await w.fh.write(b, done, b.length - done, at + done); done += bytesWritten; }
        w.pos = at + b.length;
        return w.pos;
      } catch (e) { throw translate(e); }
    },
    async truncate(id, size) {
      const w = writes.get(id);
      if (!w) throw bad('InvalidStateError', 'That write is finished.');
      try { await w.fh.truncate(checkPos(size)); if (w.pos > size) w.pos = size; return true; } catch (e) { throw translate(e); }
    },
    /* Makes the written data the file: flushed to disk, then renamed over the original (retried a few times: a sync service or a virus scanner can hold the file for a moment). */
    async close(id) {
      const w = writes.get(id);
      if (!w) throw bad('InvalidStateError', 'That write is finished.');
      writes.delete(id);
      try {
        await w.fh.sync(); await w.fh.close();
        let last;
        for (let i = 0; i < 8; i++) {
          try { await fs.promises.rename(w.tmp, w.target); last = null; break; }
          catch (e) { last = e; if (!['EPERM', 'EBUSY', 'EACCES'].includes(e.code)) break; await new Promise(r => setTimeout(r, 40 * (i + 1))); }
        }
        if (last) throw last;
        return true;
      } catch (e) {
        try { await fs.promises.unlink(w.tmp); } catch (_) { /* already gone */ }
        throw translate(e);
      }
    },
    /* Throws the written data away; the real file is as it was. */
    async abort(id) {
      const w = writes.get(id);
      if (!w) return true;
      writes.delete(id);
      try { await w.fh.close(); } catch (_) { /* closed already */ }
      try { await fs.promises.unlink(w.tmp); } catch (_) { /* never created, or gone */ }
      return true;
    },
    /* Deletes a file or folder (a folder only if empty, unless recursive). The root itself cannot be removed. */
    async remove(parts, recursive) {
      try {
        if (!parts.length) throw bad('InvalidModificationError', 'The notes folder itself is not removed from here.');
        const p = await resolve(parts), st = await lstatOrNull(p);
        if (!st) throw bad('NotFoundError', 'Not found.');
        if (st.isDirectory()) { if (recursive) await fs.promises.rm(p, { recursive: true }); else await fs.promises.rmdir(p); }
        else await fs.promises.unlink(p);
        return true;
      } catch (e) { throw translate(e); }
    },
    /* Everything still being written is thrown away (the app is closing). */
    async closeAll() { for (const id of [...writes.keys()]) await api.abort(id); },
    get openWrites() { return writes.size; }
  };
  return api;
}

module.exports = { openRoot, FsError, translate, TEMP };
