/* A stand-in for Electron's safeStorage, used ONLY when the environment variable LBK_FAKE_SAFE_STORAGE=1 is set (tests/t54, t55). It does not protect anything:
   it only lets the whole path (page, preload, main process, file, restart) be tested on a machine that has no keychain. Never set that variable in real use. */
'use strict';
const MASK = Buffer.from('lbk-test-only');
const xor = b => Buffer.from(b.map((x, i) => x ^ MASK[i % MASK.length]));
module.exports = {
  isAsyncEncryptionAvailable: async () => true,
  getSelectedStorageBackend: () => 'gnome_libsecret',
  encryptStringAsync: async text => xor(Buffer.from(String(text), 'utf8')),
  decryptStringAsync: async buf => ({ shouldReEncrypt: false, result: xor(Buffer.from(buf)).toString('utf8') })
};
