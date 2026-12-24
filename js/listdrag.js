/* listdrag.js: re-arranging the items of a checklist in the note editor, by their handle (the grip at the far left of each item).
     - mouse / pen: press the handle and move a few pixels; touch: press the handle and move (the handle has touch-action:none, so it cannot be a scroll);
     - while dragging: the item is dimmed where it is, a small preview follows the pointer, and a line shows the gap where it would land; Escape cancels;
       the list is never reflowed during the drag, and the editor scrolls when the pointer nears its top or bottom edge;
     - keyboard: on a focused handle, Up / Down (or Alt+Up / Alt+Down) move the item one place and say where it went.
   The gesture (when a press becomes a drag, Escape, scrolling, the swallowed click) is drag.js; the arithmetic is moveItemTo / stepItem in order.js.
   This file only decides *which gap* the pointer is over and tells the editor to move the item:
     o.count()          how many items the list has (a list of one has nothing to move)
     o.sync()           copy what is typed on screen into the note (before a drag starts)
     o.commit(from,gap) move item `from` into `gap` (see order.js)
     o.step(from,dir)   move it one place up (-1) or down (+1) */
'use strict';

const LDRAG={edge:56};                                   // px from the top / bottom of the editor's scroll area where dragging scrolls it

function checklistEditor(root,o){
  const rowsOf=g=>[...g.list.querySelectorAll(':scope > .li')];

  function lift(g){                                      // the drag starts: dim the row, show a preview
    o.sync();
    g.row=g.el.closest('.li');g.list=g.row.parentElement;g.from=+g.el.dataset.i;g.gap=null;
    const r=g.row.getBoundingClientRect();
    g.grab=g.y0-r.top;g.left=r.left;g.w=r.width;
    g.row.classList.add('dragging');root.classList.add('ldragging');
    const text=g.row.querySelector('.x').value,cs=getComputedStyle(g.row.querySelector('.x')),rs=getComputedStyle(root);
    const pv=document.createElement('div');pv.className='ldrag';
    pv.style.maxWidth=Math.round(g.w*.6)+'px';pv.style.background=rs.backgroundColor;pv.style.color=cs.color;pv.style.fontSize=cs.fontSize;pv.style.fontFamily=cs.fontFamily;
    pv.innerHTML=`${ic('grip',18)}<span></span>`;pv.lastChild.textContent=text||'List item';
    document.body.append(pv);g.pv=pv;
    track(g);
  }
  /* The gap under the pointer: the number of rows whose middle is above it. Gap n (the row count) is below the last row. */
  function gapAt(g){
    const rows=rowsOf(g);let gap=0;
    for(const r of rows){const b=r.getBoundingClientRect();if(g.y>b.top+b.height/2)gap++;else break}
    return{gap,rows};
  }
  function track(g){                                     // move the preview and the insertion line
    g.pv.style.transform=`translate(${g.left+4}px,${g.y-g.grab}px)`;
    const{gap,rows}=gapAt(g);
    g.gap=(gap===g.from||gap===g.from+1)?null:gap;       // right above or right below itself: nothing would change
    if(g.gap===null){if(g.ins){g.ins.remove();g.ins=null}return}
    /* the line spans the whole list, just under the preview, which is a chip that covers only the left part of it: the line shows to its right and never crosses its text */
    if(!g.ins){g.ins=document.createElement('div');g.ins.className='lins';document.body.append(g.ins)}
    const lr=g.list.getBoundingClientRect(),y=gap<rows.length?rows[gap].getBoundingClientRect().top:rows[rows.length-1].getBoundingClientRect().bottom;
    g.ins.style.left=lr.left+'px';g.ins.style.width=lr.width+'px';g.ins.style.top=(y-1.5)+'px';
  }
  function drop(g,ok){
    g.row.classList.remove('dragging');root.classList.remove('ldragging');
    if(g.pv)g.pv.remove();if(g.ins)g.ins.remove();
    if(ok&&g.gap!==null)o.commit(g.from,g.gap);
  }
  dragGesture(root,{
    touchNow:true,
    pick:e=>{const h=e.target.closest&&e.target.closest('.li .lh');return h&&o.count()>1?h:null},
    begin:lift,move:track,end:drop,
    scroll:g=>{const sc=g.el.closest('.escroll');if(!sc)return null;const r=sc.getBoundingClientRect();return{el:sc,top:r.top+LDRAG.edge,bottom:r.bottom-LDRAG.edge}}
  });

  root.addEventListener('keydown',e=>{                   // on a focused handle
    const h=e.target.closest&&e.target.closest('.li .lh');if(!h)return;
    if(e.key!=='ArrowUp'&&e.key!=='ArrowDown')return;
    e.preventDefault();o.step(+h.dataset.i,e.key==='ArrowUp'?-1:1);
  });
}
