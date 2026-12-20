/* desktop/folders.js (which notes folders the desktop app has handed out and which one it remembers), tested without Electron: tokens instead of paths,
   cancelling, the remembered path (and a damaged or hostile file), a remembered folder that is not reachable, and the operation whitelist. */
const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createFolders, OPS } = require('../desktop/folders.js');
const { openRoot } = require('../desktop/folderfs.js');
let passed = 0;
async function t(name, fn) { try { await fn(); passed++; console.log('ok  ', name); } catch (e) { console.log('FAIL', name, '\n    ', e.stack || e.message); process.exitCode = 1; } }
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'lbk-folders-'));
const mk = n => { const d = path.join(tmp, n); fs.mkdirSync(d, { recursive: true }); return d; };
const rejects = async (p, name) => { try { await p; } catch (e) { assert.strictEqual(e.fsName, name, e.message); return; } throw new Error('did not reject'); };
const make = (file, answer) => createFolders({ file, openRoot, pickDirectory: async () => answer.dir });

(async () => {
  await t('picking gives a token and a name, never a path; cancelling gives null; the same folder gives the same token', async () => {
    const a = mk('My Notes'), ans = { dir: a }, F = make(path.join(tmp, 'f1.json'), ans);
    const r = await F.pick(); assert.deepStrictEqual(Object.keys(r).sort(), ['id', 'name']); assert.strictEqual(r.name, 'My Notes'); assert.match(r.id, /^[0-9a-f]{32}$/);
    assert.ok(!JSON.stringify(r).includes(tmp), 'no path in the answer');
    assert.strictEqual((await F.pick()).id, r.id); ans.dir = null; assert.strictEqual(await F.pick(), null); assert.strictEqual(F.count, 1);
    ans.dir = mk('Other'); assert.notStrictEqual((await F.pick()).id, r.id); assert.strictEqual(F.count, 2);
    ans.dir = path.join(tmp, 'does-not-exist'); await rejects(F.pick(), 'NotFoundError');
  });
  await t('operations need a token the main process issued, and a known operation name', async () => {
    const ans = { dir: mk('Ops') }, F = make(path.join(tmp, 'f2.json'), ans), r = await F.pick();
    assert.strictEqual(await F.op(r.id, 'file', [['a.txt'], true]), true);
    assert.deepStrictEqual((await F.op(r.id, 'list', [[]])).map(e => e.name), ['a.txt']);
    for (const bad of ['', '0'.repeat(32), 5, null, undefined, {}, r.id + 'x', r.id.toUpperCase()]) await rejects(F.op(bad, 'list', [[]]), 'NotAllowedError');
    for (const name of ['format', 'constructor', '__proto__', 'closeAll', 'openWrites', 'path', 'name', 'resolve', 'toString', '']) await rejects(F.op(r.id, name, [[]]), 'TypeError');
    await rejects(F.op(r.id, 'list', 'not an array'), 'TypeError');
    assert.deepStrictEqual([...OPS].sort(), ['abort', 'close', 'dir', 'file', 'info', 'list', 'openWrite', 'read', 'remove', 'truncate', 'write']);
    assert.strictEqual(await F.check(r.id), 'granted'); await rejects(F.check('nope'), 'NotAllowedError');
  });
  await t('remembering is deliberate: nothing is kept until remember(), then it is one line with the real path; forget removes it', async () => {
    const file = path.join(tmp, 'f3.json'), ans = { dir: mk('Keep') }, F = make(file, ans), r = await F.pick();
    assert.ok(!fs.existsSync(file), 'picking does not remember');
    assert.strictEqual(await F.saved(), null, 'nothing remembered yet');
    await F.remember(r.id); assert.deepStrictEqual(JSON.parse(fs.readFileSync(file, 'utf8')), { v: 1, path: fs.realpathSync(ans.dir) });
    if (process.platform !== 'win32') assert.strictEqual(fs.statSync(file).mode & 0o777, 0o600);
    await rejects(F.remember('not a token'), 'NotAllowedError');
    const G = make(file, { dir: null }), s = await G.saved();                             // a new start
    assert.deepStrictEqual([s.name, s.missing, typeof s.id], ['Keep', undefined, 'string']);
    assert.strictEqual(await G.check(s.id), 'granted'); assert.strictEqual((await G.op(s.id, 'info', [[]])).kind, 'directory');
    await G.forget(); assert.ok(!fs.existsSync(file)); assert.strictEqual(await G.saved(), null); await G.forget();   // forgetting twice is harmless
  });
  await t('a remembered folder that is not reachable is reported as missing (not forgotten), and is found again when it returns', async () => {
    const file = path.join(tmp, 'f4.json'), d = mk('Drive'), F = make(file, { dir: d }), r = await F.pick(); await F.remember(r.id);
    const gone = path.join(tmp, 'Drive-away'); fs.renameSync(d, gone);
    const G = make(file, { dir: null }), s = await G.saved();
    assert.deepStrictEqual([s.id, s.missing, s.name], [null, true, 'Drive']); assert.ok(fs.existsSync(file), 'still remembered');
    fs.renameSync(gone, d); const s2 = await G.saved(); assert.ok(s2.id && !s2.missing, 'found again');
  });
  await t('a damaged, foreign or hostile folder.json remembers nothing and does not throw', async () => {
    const file = path.join(tmp, 'f5.json');
    for (const junk of ['', '{', 'null', '[]', '{"v":2,"path":"/tmp"}', '{"v":1}', '{"v":1,"path":5}', '{"v":1,"path":"relative/dir"}', '{"v":1,"path":"../.."}', '\u0000']) {
      fs.writeFileSync(file, junk); assert.strictEqual(await make(file, { dir: null }).saved(), null, JSON.stringify(junk));
    }
  });
  await t('closing everything abandons writes in progress and leaves the files as they were', async () => {
    const d = mk('Close'), F = make(path.join(tmp, 'f6.json'), { dir: d }), r = await F.pick();
    await F.op(r.id, 'file', [['a'], true]); const w = await F.op(r.id, 'openWrite', [['a'], false]); await F.op(r.id, 'write', [w, null, Buffer.from('half')]);
    assert.ok(fs.readdirSync(d).some(f => f.startsWith('.lbk-'))); await F.closeAll(); assert.deepStrictEqual(fs.readdirSync(d), ['a']); assert.strictEqual(fs.readFileSync(path.join(d, 'a'), 'utf8'), '');
  });
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(`\n${passed} passed`);
})();
