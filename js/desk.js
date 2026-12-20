/* desk.js: the notes folder in the desktop app (stage 2, see AGENTS.md 3.7). In the desktop app the preload script gives the page `lbkDesktop.folder`, a few calls
   to the main process, which holds the real folder (desktop/folderfs.js). This file wraps those calls in objects that look like the browser's folder handles
   (getDirectoryHandle, getFileHandle, removeEntry, entries(), getFile(), createWritable(), the errors by their browser names), so that the rest of the app
   (folder-io.js and everything above it) does not know the difference. It also stands in for showDirectoryPicker (the native dialog) and for the remembered
   folder handle (the main process remembers the folder's path, so the browser's "click to reconnect" never comes up).
   In a browser, or in the desktop app without a folder bridge, `Desk.present` is false and nothing here is used. The page never holds a path, only a token. */
'use strict';
const Desk=(()=>{
  const bridge=()=>{const d=window.lbkDesktop;return d&&d.folder||null};
  const present=!!bridge();
  const PIECE=8*1024*1024;                          // bytes per call over the bridge
  const MIME={jpg:'image/jpeg',jpeg:'image/jpeg',png:'image/png',gif:'image/gif',webp:'image/webp',svg:'image/svg+xml',bmp:'image/bmp',avif:'image/avif',heic:'image/heic',
    mp4:'video/mp4',m4v:'video/mp4',mov:'video/quicktime',webm:'video/webm',ogv:'video/ogg',mp3:'audio/mpeg',m4a:'audio/mp4',aac:'audio/aac',wav:'audio/wav',ogg:'audio/ogg',
    opus:'audio/ogg',weba:'audio/webm',flac:'audio/flac',pdf:'application/pdf',html:'text/html',htm:'text/html',txt:'text/plain',json:'application/json',log:'text/plain'};
  const mimeOf=name=>MIME[(/\.([^.]+)$/.exec(name)||[])[1]?.toLowerCase()]||'';
  /* An error from the main process arrives as "...LBKFS:<name>:<message>"; the app's code looks for the browser's own names. */
  const asError=e=>{const m=/LBKFS:(\w+):([\s\S]*)$/.exec((e&&e.message)||'');return m?new DOMException(m[2],m[1]):e};
  const call=async(root,name,args)=>{try{return await bridge().op(root,name,args)}catch(e){throw asError(e)}};
  const wrongKind=what=>new DOMException(`That is not ${what}.`,'TypeMismatchError');

  class DeskWritable{
    constructor(root,wid){this.root=root;this.wid=wid;this.pos=0;this.done=false}
    #open(){if(this.done)throw new DOMException('This file is no longer being written.','InvalidStateError')}
    async #put(bytes){                              // one piece, at the cursor
      let o=0;
      while(o<bytes.length){const part=bytes.subarray(o,o+PIECE);await call(this.root,'write',[this.wid,this.pos,part]);this.pos+=part.length;o+=part.length}
    }
    async write(chunk){
      this.#open();
      let data=chunk;
      if(chunk&&typeof chunk==='object'&&!(chunk instanceof Blob)&&!(chunk instanceof ArrayBuffer)&&!ArrayBuffer.isView(chunk)&&typeof chunk.type==='string'){
        if(chunk.type==='seek')return this.seek(chunk.position);
        if(chunk.type==='truncate')return this.truncate(chunk.size);
        if(chunk.type!=='write')throw new TypeError('Not something that can be written.');
        if(chunk.position!=null)this.pos=chunk.position;
        data=chunk.data;
      }
      if(typeof data==='string')return this.#put(new TextEncoder().encode(data));
      if(data instanceof Blob){for(let o=0;o<data.size;o+=PIECE)await this.#put(new Uint8Array(await data.slice(o,o+PIECE).arrayBuffer()));return}
      if(data instanceof ArrayBuffer)return this.#put(new Uint8Array(data));
      if(ArrayBuffer.isView(data))return this.#put(new Uint8Array(data.buffer,data.byteOffset,data.byteLength));
      throw new TypeError('Not something that can be written.');
    }
    async seek(position){this.#open();if(!Number.isInteger(position)||position<0)throw new TypeError('Not a position.');this.pos=position}
    async truncate(size){this.#open();await call(this.root,'truncate',[this.wid,size]);if(this.pos>size)this.pos=size}
    async close(){this.#open();this.done=true;await call(this.root,'close',[this.wid])}
    async abort(){if(this.done)return;this.done=true;await call(this.root,'abort',[this.wid])}
  }

  class DeskFileHandle{
    constructor(root,parts){this.root=root;this.parts=parts;this.kind='file';this.name=parts[parts.length-1]}
    /* {lastModified,size} without reading the file (the browser's File is lazy; over the bridge a read is a transfer, so callers that only need these use this). */
    async stat(){const i=await call(this.root,'info',[this.parts]);if(i.kind!=='file')throw wrongKind('a file');return{lastModified:i.lastModified,size:i.size}}
    async getFile(){
      const st=await this.stat(),parts=[];
      for(let o=0;;){
        const b=await call(this.root,'read',[this.parts,o,PIECE]);
        if(!b.length)break;
        parts.push(b);o+=b.length;
        if(b.length<PIECE)break;
      }
      return new File(parts,this.name,{lastModified:st.lastModified,type:mimeOf(this.name)});
    }
    async createWritable(opts){
      const wid=await call(this.root,'openWrite',[this.parts,!!(opts&&opts.keepExistingData)]);
      return new DeskWritable(this.root,wid);
    }
    async isSameEntry(o){return !!o&&o.kind==='file'&&o.root===this.root&&o.parts.join('/')===this.parts.join('/')}
  }

  class DeskDirHandle{
    /* root is null for a remembered folder that cannot be reached right now (a drive not connected): it reports 'prompt' until it can be. */
    constructor(root,parts,name){this.root=root;this.parts=parts;this.kind='directory';this.name=name}
    async getDirectoryHandle(name,opts){await call(this.root,'dir',[[...this.parts,name],!!(opts&&opts.create)]);return new DeskDirHandle(this.root,[...this.parts,name],name)}
    async getFileHandle(name,opts){await call(this.root,'file',[[...this.parts,name],!!(opts&&opts.create)]);return new DeskFileHandle(this.root,[...this.parts,name])}
    async removeEntry(name,opts){await call(this.root,'remove',[[...this.parts,name],!!(opts&&opts.recursive)])}
    async*entries(){
      for(const e of await call(this.root,'list',[this.parts]))
        yield[e.name,e.kind==='directory'?new DeskDirHandle(this.root,[...this.parts,e.name],e.name):new DeskFileHandle(this.root,[...this.parts,e.name])];
    }
    async*keys(){for await(const[n]of this.entries())yield n}
    async*values(){for await(const[,h]of this.entries())yield h}
    [Symbol.asyncIterator](){return this.entries()}
    async isSameEntry(o){return !!o&&o.kind==='directory'&&o.root===this.root&&o.parts.join('/')===this.parts.join('/')}
    async #reachable(){
      if(!this.root){const r=await bridge().saved();if(!r||!r.id)return false;this.root=r.id;this.name=r.name}
      return(await bridge().check(this.root))==='granted';
    }
    async queryPermission(){return await this.#reachable()?'granted':'prompt'}
    async requestPermission(){return await this.#reachable()?'granted':'denied'}
  }

  const api={
    present,DeskDirHandle,DeskFileHandle,
    /* The native "choose a folder" dialog, as showDirectoryPicker (cancelling is an AbortError, as in the browser). */
    async pick(){
      let r;try{r=await bridge().pick()}catch(e){throw asError(e)}
      if(!r)throw new DOMException('The user aborted a request.','AbortError');
      return new DeskDirHandle(r.id,[],r.name);
    },
    /* The remembered folder, or null if none was kept. */
    async savedHandle(){
      const r=await bridge().saved();
      return r?new DeskDirHandle(r.id||null,[],r.name):null;
    },
    async remember(h){
      if(!(h instanceof DeskDirHandle)||!h.root||h.parts.length)throw new DOMException('That folder cannot be remembered.','NotAllowedError');
      await bridge().remember(h.root);
    },
    async forget(){await bridge().forget()}
  };
  if(present)window.showDirectoryPicker=()=>api.pick();           // the app's own check (canUseFolder) and its folder dialog then work unchanged
  return api;
})();
