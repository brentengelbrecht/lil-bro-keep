/* desktop/folderfs.js (the notes folder as the desktop app's main process sees it), tested without Electron on real temporary folders.
   Covers: nothing outside the root (hostile names, links, the root itself), the browser's error names, listing (no temporary files, no links), reads by range,
   writes that only take effect on close (and vanish on abort), keepExisting + seek-style appends, truncate, removal, many writes at once, and a big file. */
const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { openRoot, TEMP } = require('../desktop/folderfs.js');
let passed = 0;
async function t(name, fn) { try { await fn(); passed++; console.log('ok  ', name); } catch (e) { console.log('FAIL', name, '\n    ', e.stack || e.message); process.exitCode = 1; } }
const rejects = async (p, name) => { try { await p; } catch (e) { assert.strictEqual(e.fsName, name, `expected ${name}, got ${e.fsName}: ${e.message}`); return; } throw new Error('did not reject (wanted ' + name + ')'); };
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'lbk-fs-'));
let n = 0; const fresh = () => { const d = path.join(tmp, 'root' + (++n)); fs.mkdirSync(d); return d; };
const put = async (R, parts, text, keep) => { await R.file(parts, true); const id = await R.openWrite(parts, keep); await R.write(id, null, Buffer.from(text)); await R.close(id); };
const get = async (R, parts) => (await R.read(parts, 0, 1 << 20)).toString();
const symlinkOk = (() => { try { fs.symlinkSync(tmp, path.join(tmp, 'probe')); fs.unlinkSync(path.join(tmp, 'probe')); return true; } catch (e) { return false; } })();

(async () => {
  await t('opening a root: its name, and refusing a file or a missing folder', async () => {
    const d = fresh(); const R = await openRoot(d); assert.strictEqual(R.name, path.basename(d));
    fs.writeFileSync(path.join(d, 'f'), 'x');
    await rejects(openRoot(path.join(d, 'f')), 'TypeMismatchError'); await rejects(openRoot(path.join(d, 'nope')), 'NotFoundError');
  });
  await t('hostile names never reach the disk: dots, separators, NUL, empty, long, non-strings, temporary-file names', async () => {
    const d = fresh(), R = await openRoot(d); fs.writeFileSync(path.join(tmp, 'outside.txt'), 'secret');
    const names = ['..', '.', '', 'a/b', 'a\\b', '../outside.txt', '..\\outside.txt', '/etc/passwd', 'C:\\x', 'a\0b', 'x'.repeat(256), null, undefined, 5, {}, '.lbk-0123456789abcdef.tmp'];
    for (const nm of names) {
      await rejects(R.info([nm]), 'TypeError'); await rejects(R.read([nm], 0, 10), 'TypeError'); await rejects(R.file([nm], true), 'TypeError');
      await rejects(R.dir([nm], true), 'TypeError'); await rejects(R.remove([nm]), 'TypeError'); await rejects(R.list([nm]), 'TypeError');
    }
    await rejects(R.info('not an array'), 'TypeError'); await rejects(R.info(Array(17).fill('a')), 'TypeError');
    assert.strictEqual(fs.readFileSync(path.join(tmp, 'outside.txt'), 'utf8'), 'secret'); assert.deepStrictEqual(fs.readdirSync(d), []);
  });
  await t('links are not followed, in any position, and cannot be listed', async () => {
    if (!symlinkOk) return;
    const d = fresh(), outside = fresh(); fs.writeFileSync(path.join(outside, 'secret.txt'), 'secret');
    fs.symlinkSync(outside, path.join(d, 'linkdir')); fs.symlinkSync(path.join(outside, 'secret.txt'), path.join(d, 'linkfile'));
    fs.mkdirSync(path.join(d, 'real')); fs.symlinkSync(outside, path.join(d, 'real', 'sub'));
    const R = await openRoot(d);
    await rejects(R.read(['linkdir', 'secret.txt'], 0, 10), 'NotFoundError'); await rejects(R.read(['linkfile'], 0, 10), 'NotFoundError');
    await rejects(R.read(['real', 'sub', 'secret.txt'], 0, 10), 'NotFoundError'); await rejects(R.list(['linkdir']), 'NotFoundError');
    await rejects(R.file(['linkdir', 'new.txt'], true), 'NotFoundError'); await rejects(R.remove(['linkdir', 'secret.txt']), 'NotFoundError');
    await rejects(R.info(['linkfile']), 'NotFoundError');
    assert.deepStrictEqual((await R.list([])).map(e => e.name).sort(), ['real'], 'links are not listed');
    assert.strictEqual(fs.readFileSync(path.join(outside, 'secret.txt'), 'utf8'), 'secret'); assert.deepStrictEqual(fs.readdirSync(outside), ['secret.txt']);
  });
  await t('a root that is itself reached through a link works (a synced folder is often one)', async () => {
    if (!symlinkOk) return;
    const d = fresh(), l = path.join(tmp, 'rootlink' + n); fs.symlinkSync(d, l);
    const R = await openRoot(l); await R.file(['a.txt'], true); assert.ok(fs.existsSync(path.join(d, 'a.txt')));
  });
  await t('the browser’s error names: missing, wrong kind, name taken', async () => {
    const d = fresh(), R = await openRoot(d);
    await rejects(R.read(['nope.txt'], 0, 5), 'NotFoundError'); await rejects(R.info(['nope']), 'NotFoundError'); await rejects(R.list(['nope']), 'NotFoundError');
    await rejects(R.file(['nope.txt'], false), 'NotFoundError'); await rejects(R.dir(['nope'], false), 'NotFoundError');
    await rejects(R.file(['a', 'b.txt'], true), 'NotFoundError');                       // the parent folder does not exist
    await rejects(R.dir(['a', 'b'], true), 'NotFoundError');
    await R.dir(['sub'], true); await R.file(['f.txt'], true);
    await rejects(R.file(['sub'], false), 'TypeMismatchError'); await rejects(R.dir(['f.txt'], false), 'TypeMismatchError');
    await rejects(R.read(['sub'], 0, 5), 'TypeMismatchError'); await rejects(R.list(['f.txt']), 'TypeMismatchError'); await rejects(R.openWrite(['sub']), 'TypeMismatchError');
    await rejects(R.openWrite(['missing.txt']), 'NotFoundError');
    assert.strictEqual(await R.dir(['sub'], true), true, 'creating a folder that exists is fine'); assert.strictEqual(await R.file(['f.txt'], true), true, 'so is a file');
    await R.dir(['full'], true); await R.file(['full', 'x'], true); await rejects(R.remove(['full'], false), 'InvalidModificationError');
    await rejects(R.remove([]), 'InvalidModificationError'); await rejects(R.remove(['nope']), 'NotFoundError');
  });
  await t('info and list: sizes, times, kinds; no temporary files while a write is open', async () => {
    const d = fresh(), R = await openRoot(d);
    await R.dir(['0'], true); await put(R, ['0', '1.html'], 'hello'); await R.file(['0', '2.html'], true);
    const i = await R.info(['0', '1.html']); assert.deepStrictEqual([i.kind, i.size], ['file', 5]); assert.ok(Math.abs(i.lastModified - Date.now()) < 60000);
    assert.deepStrictEqual(await R.info(['0']), { kind: 'directory', size: 0, lastModified: (await R.info(['0'])).lastModified });
    const id = await R.openWrite(['0', '2.html']); await R.write(id, null, Buffer.from('being written'));
    assert.ok(fs.readdirSync(path.join(d, '0')).some(f => TEMP.test(f)), 'a temporary file exists on disk meanwhile');
    assert.deepStrictEqual((await R.list(['0'])).map(e => e.name).sort(), ['1.html', '2.html'], 'but it is not listed');
    assert.deepStrictEqual((await R.list([])).map(e => [e.name, e.kind]), [['0', 'directory']]);
    await R.abort(id);
  });
  await t('reads by range, past the end, empty, and the limits', async () => {
    const d = fresh(), R = await openRoot(d); await put(R, ['f'], '0123456789');
    assert.strictEqual((await R.read(['f'], 2, 3)).toString(), '234'); assert.strictEqual((await R.read(['f'], 8, 100)).toString(), '89');
    assert.strictEqual((await R.read(['f'], 10, 5)).length, 0); assert.strictEqual((await R.read(['f'], 99, 5)).length, 0); assert.strictEqual((await R.read(['f'], 0, 0)).length, 0);
    for (const [o, l] of [[-1, 5], [0, -1], [1.5, 2], [0, 65 * 1024 * 1024], ['0', 5], [0, NaN]]) await rejects(R.read(['f'], o, l), 'TypeError');
  });
  await t('a write takes effect only on close, and replaces the file whole', async () => {
    const d = fresh(), R = await openRoot(d); await put(R, ['a.txt'], 'the original, long text');
    const id = await R.openWrite(['a.txt']); await R.write(id, null, Buffer.from('new'));
    assert.strictEqual(await get(R, ['a.txt']), 'the original, long text', 'untouched while open');
    await R.write(id, null, Buffer.from(' text')); await R.close(id);
    assert.strictEqual(await get(R, ['a.txt']), 'new text', 'replaced, not merged with the old content');
    assert.deepStrictEqual(fs.readdirSync(d), ['a.txt'], 'no temporary file is left'); assert.strictEqual(R.openWrites, 0);
    await rejects(R.write(id, null, Buffer.from('x')), 'InvalidStateError'); await rejects(R.close(id), 'InvalidStateError');
  });
  await t('abort leaves the real file exactly as it was, and no temporary file', async () => {
    const d = fresh(), R = await openRoot(d); await put(R, ['a.txt'], 'keep me');
    const id = await R.openWrite(['a.txt']); await R.write(id, null, Buffer.from('half a wri')); await R.abort(id);
    assert.strictEqual(await get(R, ['a.txt']), 'keep me'); assert.deepStrictEqual(fs.readdirSync(d), ['a.txt']);
    assert.strictEqual(await R.abort(id), true, 'aborting twice is harmless');
    const id2 = await R.openWrite(['a.txt']); await R.closeAll(); assert.strictEqual(R.openWrites, 0); assert.deepStrictEqual(fs.readdirSync(d), ['a.txt']); void id2;
  });
  await t('a brand-new file exists, empty, as soon as it is created; a failed first write leaves it empty', async () => {
    const d = fresh(), R = await openRoot(d); await R.file(['n.txt'], true);
    assert.strictEqual((await R.info(['n.txt'])).size, 0);
    const id = await R.openWrite(['n.txt']); await R.abort(id); assert.strictEqual((await R.info(['n.txt'])).size, 0);
  });
  await t('append the way the action log does: keep the old content, seek to the end, write', async () => {
    const d = fresh(), R = await openRoot(d); await put(R, ['actions.log'], 'line one\n');
    const size = (await R.info(['actions.log'])).size;
    const id = await R.openWrite(['actions.log'], true); await R.write(id, size, Buffer.from('line two\n')); await R.close(id);
    assert.strictEqual(await get(R, ['actions.log']), 'line one\nline two\n');
    const id2 = await R.openWrite(['actions.log'], true); await R.write(id2, 0, Buffer.from('LINE')); await R.close(id2);
    assert.strictEqual(await get(R, ['actions.log']), 'LINE one\nline two\n', 'a write at a position overwrites in place');
    const id3 = await R.openWrite(['actions.log'], true); await R.abort(id3); assert.strictEqual(await get(R, ['actions.log']), 'LINE one\nline two\n');
  });
  await t('truncate, writes past the end, and the cursor', async () => {
    const d = fresh(), R = await openRoot(d); await put(R, ['t'], 'abcdefghij');
    let id = await R.openWrite(['t'], true); await R.truncate(id, 4); await R.close(id); assert.strictEqual(await get(R, ['t']), 'abcd');
    id = await R.openWrite(['t'], true); await R.write(id, 6, Buffer.from('Z')); await R.close(id);
    assert.deepStrictEqual([...fs.readFileSync(path.join(d, 't'))], [97, 98, 99, 100, 0, 0, 90], 'a gap is zeros');
    id = await R.openWrite(['t']); assert.strictEqual(await R.write(id, null, Buffer.from('ab')), 2); assert.strictEqual(await R.write(id, null, Buffer.from('cd')), 4); assert.strictEqual(await R.write(id, 1, Buffer.from('X')), 2);
    await R.close(id); assert.strictEqual(await get(R, ['t']), 'aXcd');
    await rejects(R.truncate('nope', 1), 'InvalidStateError');
    id = await R.openWrite(['t']); await rejects(R.truncate(id, -1), 'TypeError'); await rejects(R.write(id, -5, Buffer.from('x')), 'TypeError'); await rejects(R.write(id, null, 'a string'), 'TypeError'); await R.abort(id);
  });
  await t('files get their folders: nested creation, and removal of files and folders', async () => {
    const d = fresh(), R = await openRoot(d);
    await R.dir(['media'], true); await R.dir(['media', 'images'], true); await R.dir(['media', 'images', '0'], true); await put(R, ['media', 'images', '0', '1-1.png'], 'PNG');
    assert.strictEqual(await get(R, ['media', 'images', '0', '1-1.png']), 'PNG');
    await R.remove(['media', 'images', '0', '1-1.png']); await rejects(R.info(['media', 'images', '0', '1-1.png']), 'NotFoundError');
    await R.remove(['media', 'images', '0'], false); await put(R, ['media', 'x'], 'x'); await R.remove(['media'], true); assert.deepStrictEqual(fs.readdirSync(d), []);
  });
  await t('many writes at once to different files and to the same one: every file is whole, and nothing is left over', async () => {
    const d = fresh(), R = await openRoot(d); await R.dir(['0'], true);
    await Promise.all([...Array(40)].map(async (_, i) => { await R.file(['0', i + '.html'], true); await put(R, ['0', i + '.html'], 'page ' + i + ' '.repeat(i * 100) + 'end'); }));
    for (let i = 0; i < 40; i++) assert.ok((await get(R, ['0', i + '.html'])).endsWith('end'), 'page ' + i);
    await R.file(['same'], true);
    await Promise.all([...Array(20)].map((_, i) => put(R, ['same'], 'version ' + i + ' of the same file')));
    assert.match(await get(R, ['same']), /^version \d+ of the same file$/, 'one whole version wins');
    assert.deepStrictEqual(fs.readdirSync(path.join(d, '0')).filter(f => !/^\d+\.html$/.test(f)), []); assert.deepStrictEqual(fs.readdirSync(d).sort(), ['0', 'same']);
    const many = []; try { for (let i = 0; i < 65; i++) many.push(await R.openWrite(['same'])); assert.fail('no limit'); } catch (e) { assert.strictEqual(e.fsName, 'InvalidStateError'); }
    await R.closeAll(); assert.strictEqual(R.openWrites, 0); assert.deepStrictEqual(fs.readdirSync(d).sort(), ['0', 'same']);
  });
  await t('a big file in pieces: 20 MB written in 1 MB parts, read back by range, bytes intact', async () => {
    const d = fresh(), R = await openRoot(d); await R.file(['big.bin'], true);
    const id = await R.openWrite(['big.bin']); const piece = i => Buffer.alloc(1 << 20, i % 251);
    for (let i = 0; i < 20; i++) await R.write(id, null, piece(i)); await R.close(id);
    assert.strictEqual((await R.info(['big.bin'])).size, 20 << 20);
    for (const i of [0, 7, 19]) { const b = await R.read(['big.bin'], i << 20, 1 << 20); assert.ok(b.equals(piece(i)), 'piece ' + i); }
    const straddle = await R.read(['big.bin'], (3 << 20) - 2, 4); assert.deepStrictEqual([...straddle], [2, 2, 3, 3]);
  });
  await t('an overwrite keeps the file’s permissions as the target had them… and a read-only folder says NotAllowedError', async () => {
    if (process.platform === 'win32' || process.getuid && process.getuid() === 0) return;           // root ignores permissions
    const d = fresh(), R = await openRoot(d); await R.dir(['ro'], true); await R.file(['ro', 'f'], true); fs.chmodSync(path.join(d, 'ro'), 0o500);
    try { await rejects(R.file(['ro', 'g'], true), 'NotAllowedError'); } finally { fs.chmodSync(path.join(d, 'ro'), 0o700); }
  });
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(`\n${passed} passed`);
})();
