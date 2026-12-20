/* keystore.js (the desktop shell's "remember this computer" store), tested without Electron: a fake system key store and a fake clock.
   Covers: availability (including a Linux without a real secret store), opt-in, sealing, the sliding 36 hours, expiry, binding to one vault,
   tampering, forgetting, a restart (new store, same file), a damaged file, and many writes at once. */
const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createKeystore, cleanKey, DEFAULT_TTL_MS } = require('../desktop/keystore.js');
const fake = require('../desktop/test-support/fake-safe-storage.js');
let passed = 0;
async function t(name, fn) { try { await fn(); passed++; console.log('ok  ', name); } catch (e) { console.log('FAIL', name, '\n    ', e.stack || e.message); process.exitCode = 1; } }
const H = 3600 * 1000;
const KEY = Buffer.alloc(32, 7).toString('base64'), KEY2 = Buffer.alloc(32, 9).toString('base64');
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'lbk-ks-'));
let n = 0; const newFile = () => path.join(dir, `remember-${++n}.json`);
let clock = 1_000_000_000_000; const now = () => clock;
const make = (file, extra) => createKeystore({ file, safeStorage: fake, platform: 'darwin', now, ...extra });
const rejects = async (p, re) => { try { await p; } catch (e) { assert.match(e.message, re); return; } throw new Error('did not reject'); };

(async () => {
  await t('the default is 36 hours; only 32 bytes of base64 count as a key', () => {
    assert.strictEqual(DEFAULT_TTL_MS, 36 * H);
    assert.strictEqual(cleanKey(KEY), KEY);
    for (const bad of ['', 'abc', KEY.slice(1), KEY + 'A', Buffer.alloc(31).toString('base64'), Buffer.alloc(33).toString('base64'), null, 5, undefined]) assert.strictEqual(cleanKey(bad), null, String(bad));
  });
  await t('status: off by default, nothing kept, and says what protects the key on each system', async () => {
    const s = await make(newFile()).status();
    assert.deepStrictEqual([s.available, s.enabled, s.hasKey, s.expiresAt, s.ttlMs], [true, false, false, 0, 36 * H]);
    assert.match(s.note, /Keychain/);
    assert.match((await make(newFile(), { platform: 'win32' }).status()).note, /DPAPI.*Other programs running as you/);
    assert.match((await make(newFile(), { platform: 'linux' }).status()).note, /secret store.*gnome_libsecret/);
  });
  await t('no key store, or a Linux without a real secret store: not available, cannot be switched on', async () => {
    const none = { ...fake, isAsyncEncryptionAvailable: async () => false };
    const a = make(newFile(), { safeStorage: none });
    assert.strictEqual((await a.status()).available, false);
    await rejects(a.enable(true), /not available/);
    for (const backend of ['basic_text', 'unknown']) {
      const b = make(newFile(), { platform: 'linux', safeStorage: { ...fake, getSelectedStorageBackend: () => backend } });
      const s = await b.status(); assert.strictEqual(s.available, false, backend); assert.match(s.reason, /not really be protected/);
      await rejects(b.enable(true), /not really be protected/);
    }
    for (const backend of ['gnome_libsecret', 'kwallet5', 'kwallet6']) assert.strictEqual((await make(newFile(), { platform: 'linux', safeStorage: { ...fake, getSelectedStorageBackend: () => backend } }).status()).available, true, backend);
    const throws = { ...fake, isAsyncEncryptionAvailable: async () => { throw new Error('boom'); } };
    assert.strictEqual((await make(newFile(), { safeStorage: throws }).status()).available, false);
  });
  await t('opt-in: nothing is sealed until it is switched on; then save and restore work, and the file never holds the key in the clear', async () => {
    const f = newFile(), k = make(f);
    await rejects(k.save('vault-A', KEY), /switched off/);
    assert.strictEqual(await k.restore('vault-A'), null);
    await k.enable(true); await k.save('vault-A', KEY); await k.flush();
    const s = await k.status(); assert.deepStrictEqual([s.enabled, s.hasKey, s.expiresAt], [true, true, clock + 36 * H]);
    assert.strictEqual(await k.restore('vault-A'), KEY);
    const text = fs.readFileSync(f, 'utf8');
    assert.ok(!text.includes(KEY) && !text.includes(Buffer.from(KEY, 'base64').toString('hex')), 'the key is not in the file');
    if (process.platform !== 'win32') assert.strictEqual(fs.statSync(f).mode & 0o777, 0o600, 'the file is private to the user');
  });
  await t('only a good key and a sensible vault id are accepted', async () => {
    const k = make(newFile()); await k.enable(true);
    await rejects(k.save('v', 'not a key'), /Bad key/); await rejects(k.save('v', Buffer.alloc(24).toString('base64')), /Bad key/);
    await rejects(k.save('', KEY), /Bad vault/); await rejects(k.save('x'.repeat(201), KEY), /Bad vault/); await rejects(k.save(5, KEY), /Bad vault/);
    assert.strictEqual((await k.status()).hasKey, false);
  });
  await t('sliding 36 hours: each restore moves the expiry on; 36 hours of nothing ends it', async () => {
    const k = make(newFile()); await k.enable(true); await k.save('v', KEY);
    clock += 30 * H; assert.strictEqual(await k.restore('v'), KEY);          // opened after 30 h: the 36 h start again
    clock += 30 * H; assert.strictEqual(await k.restore('v'), KEY);          // 60 h after the first save, still alive
    clock += 35 * H; assert.strictEqual((await k.status()).hasKey, true);
    clock += 2 * H;  assert.strictEqual((await k.status()).hasKey, false, 'expired: 37 h without being opened');
    assert.strictEqual(await k.restore('v'), null);
    assert.strictEqual((await k.status()).enabled, true, 'expiry does not switch the setting off');
  });
  await t('use moves the expiry on (at most once a minute); an expired key is not revived', async () => {
    const f = newFile(), k = make(f); await k.enable(true); await k.save('v', KEY);
    clock += 20 * H; assert.strictEqual(await k.touch(), true); assert.strictEqual((await k.status()).expiresAt, clock + 36 * H);
    const before = (await k.status()).expiresAt; clock += 10 * 1000; await k.touch(); assert.strictEqual((await k.status()).expiresAt, before, 'less than a minute later: unchanged');
    clock += 2 * 60 * 1000; await k.touch(); assert.strictEqual((await k.status()).expiresAt, clock + 36 * H);
    clock += 40 * H; assert.strictEqual(await k.touch(), false); assert.strictEqual((await k.status()).hasKey, false);
  });
  await t('a key is given back only for the vault it was sealed for; a different vault deletes it', async () => {
    const k = make(newFile()); await k.enable(true); await k.save('vault-A', KEY);
    assert.strictEqual(await k.restore('vault-B'), null);
    assert.strictEqual(await k.restore('vault-A'), null, 'gone for good, not just refused once');
    assert.strictEqual((await k.status()).hasKey, false);
  });
  await t('forget deletes the key but keeps the setting; switching off deletes both', async () => {
    const k = make(newFile()); await k.enable(true); await k.save('v', KEY);
    await k.forget(); let s = await k.status(); assert.deepStrictEqual([s.enabled, s.hasKey], [true, false]);
    assert.strictEqual(await k.restore('v'), null);
    await k.save('v', KEY2); assert.strictEqual(await k.restore('v'), KEY2, 'it can be remembered again after a Lock');
    await k.enable(false); s = await k.status(); assert.deepStrictEqual([s.enabled, s.hasKey], [false, false]);
    await rejects(k.save('v', KEY), /switched off/);
  });
  await t('a restart (a new store on the same file) still remembers; a damaged file remembers nothing and does not throw', async () => {
    const f = newFile(), a = make(f); await a.enable(true); await a.save('v', KEY); await a.flush();
    const b = make(f); assert.strictEqual(await b.restore('v'), KEY);
    for (const junk of ['', '{', 'null', '[]', '{"v":2,"enabled":true}', '{"v":1,"enabled":"yes"}', '\u0000\u0001']) {
      fs.writeFileSync(f, junk); const c = make(f), s = await c.status();
      assert.deepStrictEqual([s.enabled, s.hasKey], [false, false], JSON.stringify(junk));
      assert.strictEqual(await c.restore('v'), null);
    }
    fs.writeFileSync(f, JSON.stringify({ v: 1, enabled: true, vaultId: 'v', sealed: 12, expiresAt: 'soon' }));
    assert.strictEqual(await make(f).restore('v'), null, 'a record with the wrong types is ignored');
  });
  await t('a sealed value that was altered, or that does not open to a key, is deleted and not used', async () => {
    const f = newFile(), a = make(f); await a.enable(true); await a.save('v', KEY); await a.flush();
    const j = JSON.parse(fs.readFileSync(f, 'utf8')); j.sealed = Buffer.from('not what was sealed, but 32 bytes long!!').toString('base64'); fs.writeFileSync(f, JSON.stringify(j));
    const b = make(f); assert.strictEqual(await b.restore('v'), null); assert.strictEqual((await b.status()).hasKey, false);
    const failing = make(newFile(), { safeStorage: { ...fake, decryptStringAsync: async () => { throw new Error('keychain says no'); } } });
    await failing.enable(true); await failing.save('v', KEY); assert.strictEqual(await failing.restore('v'), null); assert.strictEqual((await failing.status()).hasKey, false);
  });
  await t('when the system asks for re-sealing, the key is sealed again and still comes back', async () => {
    let seals = 0; const re = { ...fake, encryptStringAsync: async x => { seals++; return fake.encryptStringAsync(x); }, decryptStringAsync: async b => ({ ...(await fake.decryptStringAsync(b)), shouldReEncrypt: true }) };
    const k = make(newFile(), { safeStorage: re }); await k.enable(true); await k.save('v', KEY);
    assert.strictEqual(await k.restore('v'), KEY); assert.strictEqual(seals, 2); assert.strictEqual(await k.restore('v'), KEY);
  });
  await t('if the system key store goes away, the setting reads as off and nothing is returned', async () => {
    let up = true; const s = { ...fake, isAsyncEncryptionAvailable: async () => up };
    const k = make(newFile(), { safeStorage: s }); await k.enable(true); await k.save('v', KEY);
    up = false; const st = await k.status(); assert.deepStrictEqual([st.available, st.enabled, st.hasKey], [false, false, false]);
    await rejects(k.save('v', KEY), /not available/);
  });
  await t('many writes at once leave one valid file', async () => {
    const f = newFile(), k = make(f); await k.enable(true);
    await Promise.all([...Array(40)].map((_, i) => i % 3 ? k.touch() : k.save('v', i % 2 ? KEY : KEY2))); await k.flush();
    const j = JSON.parse(fs.readFileSync(f, 'utf8')); assert.strictEqual(j.v, 1); assert.strictEqual(j.enabled, true);
    assert.deepStrictEqual(fs.readdirSync(dir).filter(x => x.startsWith(path.basename(f)) && x.endsWith('.tmp')), [], 'no temporary file is left behind');
    assert.ok([KEY, KEY2].includes(await make(f).restore('v')));
  });
  await t('status says why the last restore gave nothing, so the page can tell the person', async () => {
    const k = make(newFile());
    let st = await k.status(); assert.deepStrictEqual([st.setting, st.lastRestore], [false, 'none']);
    await k.enable(true); assert.strictEqual((await k.status()).setting, true);
    assert.strictEqual(await k.restore('v'), null); assert.strictEqual((await k.status()).lastRestore, 'none', 'nothing sealed yet');
    await k.save('v', KEY); clock += 37 * H; assert.strictEqual(await k.restore('v'), null); assert.strictEqual((await k.status()).lastRestore, 'expired');
    await k.save('v', KEY); assert.strictEqual(await k.restore('other'), null); assert.strictEqual((await k.status()).lastRestore, 'other-vault');
    const bad = make(newFile(), { safeStorage: { ...fake, decryptStringAsync: async () => { throw new Error('no'); } } });
    await bad.enable(true); await bad.save('v', KEY); await bad.restore('v'); assert.strictEqual((await bad.status()).lastRestore, 'unreadable');
    await k.save('v', KEY); assert.strictEqual(await k.restore('v'), KEY); assert.strictEqual((await k.status()).lastRestore, 'ok');
    const down = make(newFile(), { safeStorage: { ...fake, isAsyncEncryptionAvailable: async () => false } });
    assert.deepStrictEqual([(await down.status()).setting, (await down.status()).enabled], [false, false]);
  });
  fs.rmSync(dir, { recursive: true, force: true });
  console.log(`\n${passed} passed`);
})();
