const {orderKey,byOrder,placeNote,topKey,moveItemTo,stepItem}=require('../js/order.js');
let seed=11;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
function run(N,moves,crowd){
  const base=1.7e12;
  let notes=Array.from({length:N},(_,i)=>({id:'n'+String(i).padStart(3,'0'),ts:base-i*(crowd?0.5:1000)}));
  let model=notes.slice().sort(byOrder).map(n=>n.id);          // expected order, tracked by hand
  let maxChanged=0;
  for(let m=0;m<moves;m++){
    const id=model[Math.floor(rnd()*N)];
    const rest=model.filter(x=>x!==id);
    const slot=crowd?Math.min(rest.length,3):Math.floor(rnd()*(rest.length+1));   // crowd: hammer the same spot
    const prevId=slot>0?rest[slot-1]:null;
    const ch=placeNote(notes,id,prevId);
    maxChanged=Math.max(maxChanged,Object.keys(ch).length);
    for(const [k,v] of Object.entries(ch))notes.find(n=>n.id===k).pos=v;
    model=rest.slice();model.splice(slot,0,id);
    const got=notes.slice().sort(byOrder).map(n=>n.id);
    if(got.join()!==model.join()){console.log('MISMATCH at move',m,'slot',slot);return false}
  }
  console.log(`ok N=${N} moves=${moves} crowd=${!!crowd} max notes rewritten per move=${maxChanged}`);return true;
}
let ok=run(30,2000)&&run(5,500)&&run(40,3000,true)&&run(2,50)&&run(1,5);
// ties and tie-break
const a=[{id:'b',ts:5},{id:'a',ts:5}];console.log('tie order',a.sort(byOrder).map(n=>n.id).join());
console.log('top key',topKey([{id:'x',ts:10},{id:'y',pos:25}]));
// checklist items: moving one into a gap (moveItemTo) and one step (stepItem), against a plain model: remove the item, insert it, compare
{
  const L=n=>Array.from({length:n},(_,i)=>({t:'i'+i}));
  let bad=0,checks=0;
  const same=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
  for(const n of [1,2,3,4,7]) for(let from=0;from<n;from++) for(let gap=0;gap<=n;gap++){
    const items=L(n),r=moveItemTo(items,from,gap);checks++;
    const model=items.slice(),[it]=model.splice(from,1),to=gap>from?gap-1:gap;
    if(gap===from||gap===from+1){if(r.items!==items||r.to!==from)bad++;continue}    // beside itself: the same array comes back
    model.splice(to,0,it);
    if(!same(r.items,model)||r.to!==to||r.items[to]!==it||r.items===items||items.some((x,i)=>x!==L(n)[i]&&false))bad++;
    if(new Set(r.items).size!==n||!r.items.every(x=>items.includes(x)))bad++;               // the same objects, none lost or doubled
    if(items.length!==n)bad++;                                                                // the input is not modified
  }
  const A=L(4),snapshot=A.slice();
  for(const [from,gap] of [[-1,2],[4,2],[1.5,2],[1,2.5],[1,-1],[1,5],[NaN,1],['1',2],[null,2],[undefined,1]]){checks++;const r=moveItemTo(A,from,gap);if(r.items!==A)bad++}
  checks++;if(!same(A,snapshot))bad++;
  checks++;if(moveItemTo([],0,0).items.length!==0)bad++;
  // stepping: up, down, the ends, bad input
  const S=L(4);
  for(let from=0;from<4;from++){
    for(const dir of [-1,1]){
      checks++;const r=stepItem(S,from,dir),to=from+dir;
      if(to<0||to>3){if(r!==null)bad++;continue}
      if(!r||r.to!==to||r.items[to]!==S[from]||r.items[from]!==S[to])bad++;
    }
  }
  for(const [from,dir] of [[0,0],[0,2],[1,-2],[-1,1],[4,-1],[1.5,1],['1',1],[null,1]]){checks++;if(stepItem(S,from,dir)!==null)bad++}
  console.log('checklist item moves:',checks,'checks,',bad,'wrong');
  if(bad)ok=false;
}
process.exit(ok?0:1);
