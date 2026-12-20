/* keystore.js: "remember this computer", the main-process half (stage 3, see ../AGENTS.md 3.7).
   Keeps the notes' data key sealed by the operating system (macOS Keychain, Windows DPAPI, a Linux secret store) in one small file in the app's own data folder
   (never in the notes folder, never anywhere that syncs), for a sliding time (default 36 hours: every start and every stretch of use moves it on).
   The page hands over the raw key right after the person typed the passphrase, and gets it back at the next start. Everything else (when to ask, the idle lock,
   proving that a restored key opens the vault) is in the page's own code; this file only seals, stores, expires and deletes.
   Written so that it can be tested without Electron: the system key store (`safeStorage`) is passed in. */
'use strict';
const fs = require('fs');
const path = require('path');

const HOURS = 3600 * 1000;
const DEFAULT_TTL_MS = 36 * HOURS;
const SLIDE_MIN_MS = 60 * 1000;                      // a stretch of use moves the expiry on at most once a minute (and writes the file at most that often)

/* The raw key travels as base64 text of exactly 32 bytes. Anything else is refused. */
function cleanKey(text) {
  if (typeof text !== 'string' || text.length !== 44) return null;
  const buf = Buffer.from(text, 'base64');
  return buf.length === 32 && buf.toString('base64') === text ? text : null;
}

function createKeystore({ file, safeStorage, platform = process.platform, now = Date.now, ttlMs = DEFAULT_TTL_MS }) {
  let rec = null;                                    // { v:1, enabled, vaultId, sealed (base64), expiresAt (ms) }
  let chain = Promise.resolve();                     // writes happen one after another
  let lastRestore = 'none';                          // why the last restore gave nothing back (or 'ok'), so that the page can tell the person: none | expired | other-vault | unreadable | ok

  function load() {
    if (rec) return rec;
    rec = { v: 1, enabled: false, vaultId: '', sealed: '', expiresAt: 0 };
    try {
      const j = JSON.parse(fs.readFileSync(file, 'utf8'));
      if (j && j.v === 1 && typeof j.enabled === 'boolean') {
        rec.enabled = j.enabled;
        if (typeof j.vaultId === 'string' && typeof j.sealed === 'string' && Number.isFinite(j.expiresAt)) Object.assign(rec, { vaultId: j.vaultId, sealed: j.sealed, expiresAt: j.expiresAt });
      }
    } catch (e) { /* no file yet, or one that cannot be read: nothing is remembered */ }
    return rec;
  }
  function write() {
    const text = JSON.stringify(load());
    chain = chain.then(async () => {
      await fs.promises.mkdir(path.dirname(file), { recursive: true });
      const tmp = `${file}.${process.pid}.tmp`;
      await fs.promises.writeFile(tmp, text, { mode: 0o600 });
      await fs.promises.rename(tmp, file);
    }).catch(() => {});
    return chain;
  }
  const live = r => !!r.sealed && r.expiresAt > now();
  function clearKey() { const r = load(); r.vaultId = ''; r.sealed = ''; r.expiresAt = 0; return write(); }

  async function availability() {
    let ok = false;
    try { ok = await safeStorage.isAsyncEncryptionAvailable(); } catch (e) { ok = false; }
    if (!ok) return { available: false, backend: null, reason: 'The operating system’s key store is not available here.' };
    let backend = null;
    if (platform === 'linux' && typeof safeStorage.getSelectedStorageBackend === 'function') {
      backend = safeStorage.getSelectedStorageBackend();
      if (backend === 'basic_text' || backend === 'unknown') return { available: false, backend, reason: 'No secret store (GNOME Keyring or KWallet) was found, so a remembered key would not really be protected.' };
    }
    return { available: true, backend, reason: '' };
  }
  function noteFor(a) {
    if (!a.available) return a.reason;
    if (platform === 'darwin') return 'The key is kept in the macOS Keychain, on this Mac only.';
    if (platform === 'win32') return 'The key is protected by your Windows account (DPAPI). Other programs running as you could read it, so use this only on a computer you trust.';
    return 'The key is kept in your desktop’s secret store' + (a.backend ? ' (' + a.backend + ')' : '') + ', on this computer only.';
  }

  async function status() {
    const a = await availability(), r = load();
    return { available: a.available, reason: a.reason, platform, backend: a.backend, note: noteFor(a), setting: r.enabled, lastRestore, enabled: r.enabled && a.available, hasKey: a.available && live(r), expiresAt: live(r) ? r.expiresAt : 0, ttlMs };
  }
  async function enable(on) {
    const r = load();
    if (on) {
      const a = await availability();
      if (!a.available) throw new Error(a.reason);
      r.enabled = true;
    } else { r.enabled = false; r.vaultId = ''; r.sealed = ''; r.expiresAt = 0; }
    await write();
    return true;
  }
  /* Seals the key for one vault. The vault's id (any short text the page chooses to identify the vault) is kept beside it, so that a key is only ever given back for the vault it came from. */
  async function save(vaultId, keyText) {
    const r = load(), key = cleanKey(keyText);
    if (typeof vaultId !== 'string' || !vaultId || vaultId.length > 200) throw new Error('Bad vault id.');
    if (!key) throw new Error('Bad key.');
    if (!r.enabled) throw new Error('Remembering is switched off.');
    const a = await availability();
    if (!a.available) throw new Error(a.reason);
    const sealed = await safeStorage.encryptStringAsync(key);
    r.vaultId = vaultId; r.sealed = Buffer.from(sealed).toString('base64'); r.expiresAt = now() + ttlMs;
    await write();
    return true;
  }
  /* Gives the key back (and moves the expiry on) only when it is switched on, for this vault, not expired and still readable. Anything else deletes it and returns null. */
  async function restore(vaultId) {
    const r = load();
    if (!r.enabled || !r.sealed) { lastRestore = 'none'; return null; }
    if (!live(r)) { lastRestore = 'expired'; await clearKey(); return null; }
    if (r.vaultId !== vaultId) { lastRestore = 'other-vault'; await clearKey(); return null; }
    let out;
    try {
      const d = await safeStorage.decryptStringAsync(Buffer.from(r.sealed, 'base64'));
      out = cleanKey(d && d.result);
      if (out && d.shouldReEncrypt) r.sealed = Buffer.from(await safeStorage.encryptStringAsync(out)).toString('base64');
    } catch (e) { out = null; }
    if (!out) { lastRestore = 'unreadable'; await clearKey(); return null; }
    lastRestore = 'ok';
    r.expiresAt = now() + ttlMs;
    await write();
    return out;
  }
  /* A stretch of use: the remembered key lasts the full time from now (at most one write a minute). */
  async function touch() {
    const r = load();
    if (!r.enabled || !live(r)) return false;
    const next = now() + ttlMs;
    if (next - r.expiresAt < SLIDE_MIN_MS) return true;
    r.expiresAt = next;
    await write();
    return true;
  }
  async function forget() { const r = load(); if (r.sealed) await clearKey(); return true; }

  return { status, enable, save, restore, touch, forget, flush: () => chain };
}

module.exports = { createKeystore, cleanKey, DEFAULT_TTL_MS };
