/* folder-ui.js: everything the person sees about the notes folder: the status line, the reconnect prompt, choosing a folder, the settings dialog. */
'use strict';
function setStatus(t,err){
  const s=document.getElementById('st');if(!s)return;
  s.textContent=(Store.mode==='folder'||err)?t:'';s.classList.toggle('err',!!err);
}

/* While only the saved copy is showing, any click or key press asks Chrome for folder access instead. */
const gate=e=>{
  if(Store.state!=='cached')return;
  if(e.target&&e.target.closest&&e.target.closest('#cachebar'))return;
  e.stopPropagation();e.preventDefault();
  if(Store.gesturePending)Store.reconnect();
};
document.addEventListener('click',gate,true);
document.addEventListener('keydown',e=>{if(e.key==='Tab'||e.key==='Escape'||e.key.startsWith('Arrow')||e.key==='Shift')return;gate(e)},true);

/* ---------- choosing a folder ---------- */
async function pickFolder(out,started){          // started() is called once the long part begins (the dialog can close then); returns the result message
  const say=t=>{out.textContent=t;return t};
  let hd;
  try{hd=await showDirectoryPicker({id:'keep-notes',mode:'readwrite'})}catch(e){return ''}
  say('Checking folder…');
  const working=async f=>{busyStart();try{return await f()}finally{busyEnd()}};       // the spinner runs only while something is being done, not while a question is waiting
  try{
    const existing=await working(()=>Store.inspect(hd));
    /* A folder without encryption gets it set up first, before anything else is done with it. Cancelling stops the whole change. */
    const hadVault=await Store.vaultIn(hd);
    /* A folder with a vault but no notes has nothing left that the vault protects: it starts over, and its old vault is replaced when the change goes ahead. */
    if((!hadVault||!existing)&&!(await Crypt.setupDialog({pending:true,folder:hd.name,replacing:hadVault&&!existing}))){say('');return ''}
    /* No question follows the encryption step: choosing the folder and setting its passphrase was the decision. A folder that holds notes is loaded (the notes in the app are not merged
       into it; the browser's copy stays as a backup). An empty folder gets the browser's notes copied in. When the app is already on another folder, the new empty one starts empty. */
    if(existing){
      started&&started();
      await working(()=>Store.attach(hd,{load:true}));
      return say(`Loaded ${notes.length} note${notes.length===1?'':'s'} from “${hd.name}”.`);
    }
    /* "On browser storage" means no folder is in use and none is remembered either (a remembered folder that is not reconnected yet shows its saved copy, which is not copied anywhere). */
    const onBrowser=Store.mode==='browser'&&(()=>{try{return localStorage.getItem('keep-mode')!=='folder'}catch(e){return true}})();
    const copy=onBrowser&&Store.copyable().length>0;
    started&&started();
    await working(()=>Store.attach(hd,{copy,report:t=>{out.textContent=t}}));
    return say(`Saving to “${hd.name}”. ${notes.length} note${notes.length===1?'':'s'} written.`);
  }finally{Store.discardPendingEncryption()}                                           // encryption prepared for a folder that was not used leaves no trace
}

/* ---------- settings dialog ---------- */
function settingsDialog(){
  /* Settings are grouped into tabs: Storage (where the notes are kept), Security (encryption, locking, remembered unlock) and Advanced (folder maintenance). Security and Advanced
     only exist once a folder is connected, so in a browser, or while waiting for the folder, there is one group and no tab bar. All the panels are in the page; switching only
     shows one and hides the others (no redraw, so keyboard focus stays on the tab). `tab` outlives a redraw, so an action in a panel leaves you where you were. */
  let tab='storage';
  const TABS=[['storage','Storage'],['security','Security'],['advanced','Advanced']];
  const body=msg=>{
    const ok=Store.canUseFolder,inF=Store.mode==='folder'||Store.state==='perm';     // worked out each time, so the dialog is right after a folder is chosen
    const conn=Store.mode==='folder',name=inF&&Store.folderName;
    const panels={
      storage:`<div class="tile${name?' on':''}">${ic('folder',26)}<span><b>${name?h(Store.folderName):'This browser only'}</b><span class="sub"><i class="dot${conn?'':name?' warn':' off'}"></i>${name?(conn?'Connected: each note is saved as a web page in this folder.':'Waiting for folder access: each note is saved as a web page in this folder.'):'Notes are kept in this browser only. Choose a folder to save them as web pages that a sync service can back up.'}</span></span></div>
        ${name?'<p class="hint">Point Dropbox, Google Drive or iCloud at that folder to sync.</p>':''}
        ${ok?'':'<p class="hint">Folder storage needs desktop Chrome.</p>'}
        ${inF&&!Desk.present?'<p class="hint">If Chrome asks about folder access when you open the app, choose “Allow on every visit” so it reconnects by itself.</p>':''}
        <button class="big${inF?' out':''}" data-s="choose"${ok?'':' disabled'}>${inF?'Change folder…':'Choose notes folder…'}</button>`,
      security:conn?Crypt.settingsHTML():'',
      advanced:conn?`<div class="alist"><button class="arow" data-s="rebuild" title="Read every note page in the folder and rebuild the list">Rescan folder<u>›</u></button><button class="arow" data-s="css" title="Write a fresh styles.css into the folder">Rewrite stylesheet<u>›</u></button><button class="arow x" data-s="disc" title="Stop saving to the folder and go back to this browser only">Disconnect folder<u>›</u></button></div>
        <p class="hint">Rescan reads every note page in the folder again. Rewrite stylesheet replaces the folder's styles.css. Disconnect stops saving to the folder (its files stay where they are).</p>`:''
    };
    const shown=TABS.filter(([id])=>panels[id]);
    if(!shown.some(([id])=>id===tab))tab='storage';
    const bar=shown.length>1?`<div class="tabs" role="tablist" aria-label="Settings sections">${shown.map(([id,label])=>`<button role="tab" id="st-${id}" data-tab="${id}" aria-selected="${id===tab}" aria-controls="sp-${id}" tabindex="${id===tab?0:-1}">${label}</button>`).join('')}</div>`:'';
    const part=([id])=>shown.length>1?`<div class="sp" role="tabpanel" id="sp-${id}" aria-labelledby="st-${id}"${id===tab?'':' hidden'}>${panels[id]}</div>`:`<div class="sp">${panels[id]}</div>`;
    return `<span class="dic">${ic('gear',22)}</span><h3>Settings</h3>
    ${bar}${shown.map(part).join('')}
    <p class="res" aria-live="polite">${h(msg||'')}</p>
    <div class="cl"><button class="done" data-s="x">Close</button></div>`;
  };
  const d=openDialog({label:'Settings',panelClass:'dlg2',html:body(),onClose:()=>Host.render()});
  const draw=msg=>d.redraw(body(msg));
  const say=t=>{const r=d.panel.querySelector('.res');if(r)r.textContent=t};
  if(Remember.present)Remember.refresh().then(()=>{if(!d.closed)draw()});            // the desktop app: what the key store says is shown, not what it said at start
  const showTab=(id,focus)=>{
    tab=id;
    d.panel.querySelectorAll('[role=tab]').forEach(t=>{const on=t.dataset.tab===id;t.setAttribute('aria-selected',on);t.tabIndex=on?0:-1;if(on&&focus)t.focus()});
    d.panel.querySelectorAll('[role=tabpanel]').forEach(p=>{p.hidden=p.id!=='sp-'+id});
  };
  d.panel.addEventListener('click',e=>{const t=e.target.closest('[role=tab]');if(t)showTab(t.dataset.tab,false)});
  d.panel.addEventListener('keydown',e=>{                                      // arrow keys, Home and End move between the tabs (the selected one follows the focus)
    const t=e.target.closest&&e.target.closest('[role=tab]');if(!t)return;
    const all=[...d.panel.querySelectorAll('[role=tab]')],i=all.indexOf(t);
    const to=e.key==='ArrowRight'?(i+1)%all.length:e.key==='ArrowLeft'?(i-1+all.length)%all.length:e.key==='Home'?0:e.key==='End'?all.length-1:-1;
    if(to<0)return;
    e.preventDefault();showTab(all[to].dataset.tab,true);
  });
  d.panel.addEventListener('change',e=>{const el=e.target.closest('[data-s=enc-idle]');if(el){Crypt.setIdle(+el.value);say('The app will lock itself after '+el.options[el.selectedIndex].text+' without use.')}});
  d.panel.addEventListener('click',async e=>{
    const b=e.target.closest('[data-s]');if(!b)return;
    const k=b.dataset.s,out=d.panel.querySelector('.res');
    try{
      if(k==='x')d.close();
      else if(k==='choose'){
        let closed=false;
        const t=await pickFolder(out,()=>{closed=true;d.close()});                  // once a folder is chosen and confirmed, the writing runs in the background
        if(closed){Host.render();if(t)toast(t,{ms:6000})}else draw(t)
      }
      else if(k==='enc-setup'){await Crypt.setupDialog();draw()}
      else if(k==='enc-lock'){if(Store.crypto.unlocked)await Store.lock();else await Crypt.promptUnlock();draw()}
      else if(k==='enc-change'){await Crypt.changeDialog();draw()}
      else if(k==='enc-remember'){await Crypt.toggleRemember();draw()}
      else if(k==='css'){await Store.rewriteStyles();say('Stylesheet rewritten.')}
      else if(k==='disc'){if(confirm('Stop using the folder? The files stay where they are.\n\nEverything this browser holds is cleared (the saved copy of your notes and any notes stored in this browser), and the app starts again with its two welcome notes.'))await Store.disconnect()}
      else if(k==='rebuild'){
        busyStart();try{
        say('Scanning…');
        const n=await Store.rescan(c=>say(`Scanning… ${c} notes found`));
        draw(`Rescanned: ${n} note${n===1?'':'s'} found.`);
        }finally{busyEnd()}
      }
    }catch(err){const m='Something went wrong: '+((err&&err.message)||err);if(d.closed)toast(m,{ms:8000});else say(m)}
  });
}

Host.status=setStatus;
