/* remember.js: "remember this computer", the page's half (desktop app only; stage 3, see AGENTS.md 3.7).
   In the desktop app (desktop/preload.js gives the page `lbkDesktop.keystore`) the notes' key can be kept sealed by the operating system, so the passphrase is not
   asked at every start. In a browser there is no such thing: `present` is false and every call here does nothing.
   The key itself is only ever handled as 32 raw bytes for a moment (encrypt.js: unlockAndExport / useRawKey) and is zeroed right after it has been handed over.
   A restored key is accepted only if it opens the vault (useRawKey checks), and a key that does not is deleted. The vault is identified by the salt of its
   recovery wrapper, which a passphrase change does not touch and a replaced vault always does. */
'use strict';
const Remember=(()=>{
  const ks=()=>{const d=window.lbkDesktop;return d&&d.keystore||null};
  const NONE={available:false,enabled:false,hasKey:false,expiresAt:0,note:'',reason:'',ttlMs:36*3600*1000};
  let st={...NONE},lastTouch=0,lastError='';
  const toB64=u8=>btoa(String.fromCharCode(...u8));
  const fromB64=t=>Uint8Array.from(atob(t),c=>c.charCodeAt(0));
  const vaultId=v=>v&&v.recovery&&typeof v.recovery.salt==='string'?v.recovery.salt:'';
  async function refresh(){
    const k=ks();
    if(!k){st={...NONE};return st}
    try{st=await k.status()}catch(e){quiet('the key store did not answer',e);st={...NONE}}
    return st;
  }
  const api={
    get present(){return !!ks()},                    // is this the desktop app?
    get status(){return st},                         // the last answer: { available, reason, note, enabled, hasKey, expiresAt, ttlMs, … }
    refresh,
    /* Should an unlock be kept? (it is switched on, and the system can protect it) */
    async wanted(){if(!ks())return false;await refresh();return st.available&&st.enabled},
    async enable(on){await ks().enable(!!on);await refresh()},
    /* Seals the raw key (a Uint8Array of 32) for this vault, then zeroes it. Resolves false if that did not work (the unlock itself is not affected). */
    async save(vault,raw){
      try{await ks().save(vaultId(vault),toB64(raw));return true}
      catch(e){quiet('the key could not be remembered',e);return false}
      finally{raw.fill(0)}
    },
    /* Unlocks with the remembered key if there is a good one for this vault. true: the app is unlocked. false: nothing changed (a key that does not fit is deleted). */
    async restore(vault){
      const k=ks(),id=vaultId(vault);
      lastError='';
      if(!k||!id)return false;
      let text;
      try{text=await k.restore(id)}catch(e){quiet('the key store did not give a key back',e);lastError='The desktop key store did not answer: '+String((e&&e.message)||e).replace(/^Error invoking remote method[^:]*: (Error: )?/,'');return false}
      if(!text)return false;
      let raw=null;
      try{raw=fromB64(text);await window.LilBroEncrypt.useRawKey(raw,vault);return true}
      catch(e){quiet('a remembered key that does not open this vault is deleted',e);lastError='The remembered key did not open this vault, so it was deleted.';try{await k.forget()}catch(_){quiet('and could not be deleted',_)}return false}
      finally{if(raw)raw.fill(0)}
    },
    /* After a start that asked for the passphrase although remembering is switched on: one sentence saying why ('' when it was never switched on). */
    async why(){
      const s=await refresh();
      if(lastError)return lastError;
      if(!s.setting)return '';
      if(!s.available)return 'Remembered unlock is switched on, but the system key store isn’t available here. '+(s.reason||'');
      switch(s.lastRestore){
        case 'expired':return 'Your remembered unlock expired: it lasts '+Math.round((s.ttlMs||36*3600e3)/3600e3)+' hours from the last time you used the app.';
        case 'other-vault':return 'The remembered unlock was for a different notes folder, so it was deleted.';
        case 'unreadable':return 'The system key store would not give the remembered key back, so it was deleted.';
        case 'none':return 'Nothing is remembered yet. Your unlock is remembered when you unlock with your passphrase (it is deleted by Lock and by the idle lock).';
      }
      return '';
    },
    /* A stretch of use: the remembered key lasts the full time again (asked at most every five minutes; the key store limits the writes itself). */
    touch(){
      const k=ks();if(!k)return;
      const n=Date.now();if(n-lastTouch<5*60*1000)return;lastTouch=n;
      k.touch().catch(e=>quiet('the key store did not answer',e));
    },
    /* Lock, the idle lock, a folder change: the sealed key is deleted (the setting stays on, so the next unlock is remembered again). */
    async forget(){
      const k=ks();if(!k)return;
      try{await k.forget();st={...st,hasKey:false,expiresAt:0}}catch(e){quiet('the key store did not answer',e)}
    }
  };
  if(ks())refresh();
  return api;
})();
