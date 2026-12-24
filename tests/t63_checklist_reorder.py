"""Re-arranging checklist items in the note editor, by the handle at the far left of each item: mouse drag (preview, insertion line, nothing reflows, Escape cancels, drop beside
itself changes nothing), a touch drag without press-and-hold, auto-scroll in a long list, the arrow keys on the handle (and a spoken message), that ticks and typed text travel with the
item, that the order is saved, and that a click on the handle ticks or removes nothing."""
from playwright.sync_api import sync_playwright
from harness import ok,finish
ITEMS=[('one',False),('two',True),('three',False),('four',False),('five',True)]
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={'width':1200,'height':900},has_touch=True); pg=ctx.new_page()
    errs=[]; pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('console',lambda m: errs.append(m.text) if m.type=='error' else None)
    cdp=ctx.new_cdp_session(pg)
    pg.goto('http://localhost:8765/index.html'); pg.wait_for_timeout(600)
    ev=lambda js,*a: pg.evaluate(js,*a)
    def fresh(items=ITEMS,title='List note'):
        if ev("!!document.querySelector('.ov [data-e=done]')"): pg.click('.ov [data-e=done]'); pg.wait_for_timeout(400)
        ev("""([items,title])=>{const n=blank();n.title=title;n.isList=true;n.items=items.map(([t,d])=>({t,d}));notes=[n];commit();window.__n=n;openModal(n)}""",[[list(i) for i in items],title]); pg.wait_for_timeout(700)
    def done(): pg.click('.ov [data-e=done]'); pg.wait_for_timeout(500)
    texts=lambda: ev("[...document.querySelectorAll('.ov .editor .li .x')].map(x=>x.value)")
    stored=lambda: ev("__n.items.map(i=>i.t)")
    ticks=lambda: ev("__n.items.map(i=>[i.t,!!i.d])")
    cnt=lambda s: ev("s=>document.querySelectorAll(s).length",s)
    hbox=lambda i: ev("i=>{const r=document.querySelectorAll('.ov .editor .li .lh')[i].getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2,r.width,r.height]}",i)
    rbox=lambda i: ev("i=>{const r=document.querySelectorAll('.ov .editor .li')[i].getBoundingClientRect();return [r.left,r.top,r.width,r.height]}",i)
    def mdrag(i,dx=0):                                           # press the handle of item i and start dragging
        x,y,_,_=hbox(i); pg.mouse.move(x,y); pg.mouse.down(); pg.mouse.move(x+dx,y+8,steps=3)
    def over(gap):                                               # move the pointer to where gap `gap` is (just under the row above it, or just above row 0)
        n=cnt('.ov .editor .li')
        if gap==0: X,Y,W,H=rbox(0); y=Y+2
        else: X,Y,W,H=rbox(gap-1); y=Y+H-2 if gap<n else Y+H+6
        pg.mouse.move(X+W/2,y,steps=8); pg.wait_for_timeout(120)
    # ---------- the handle is there, at the far left
    fresh()
    ok(texts()==['one','two','three','four','five'] and cnt('.ov .editor .li .lh')==5,"every checklist item has a handle")
    pos=ev("()=>{const r=document.querySelector('.ov .editor .li');const q=s=>r.querySelector(s).getBoundingClientRect();return [q('.lh').left,q('.lh').right,q('.ck[data-e=tick]').left,q('.x').left]}")
    ok(pos[0]<pos[2] and pos[1]<=pos[2]+1 and pos[2]<pos[3],f"the handle is the leftmost thing on the row, before the tick box and the text ({[round(v) for v in pos]})")
    ok(ev("getComputedStyle(document.querySelector('.ov .editor .li .lh')).visibility")=='visible' and 'Move item' in ev("document.querySelector('.ov .editor .li .lh').getAttribute('aria-label')"),"visible, with a name for screen readers")
    ok(ev("getComputedStyle(document.querySelector('.ov .editor .li .lh')).touchAction")=='none',"and a touch on it can never be a scroll")
    ok(cnt('.ov .editor .rt')==0,"(it is a checklist)")
    # ---------- a click on the handle does nothing
    x,y,_,_=hbox(2); pg.mouse.click(x,y); pg.wait_for_timeout(150)
    ok(ticks()==[[t,d] for t,d in ITEMS] and cnt('.ov .editor .li')==5,"a click on the handle ticks nothing and removes nothing")
    # ---------- mouse drag
    mdrag(0); over(3); 
    ok(cnt('.ldrag')==1 and cnt('.lins')==1 and cnt('.ov .editor .li.dragging')==1,"while dragging: a preview, an insertion line and a dimmed origin")
    ok(texts()==['one','two','three','four','five'],"the list does not reflow while dragging")
    ok(ev("document.querySelector('.ldrag').textContent.trim()")=='one',"the preview shows the item's text")
    pg.mouse.up(); pg.wait_for_timeout(300)
    ok(texts()==['two','three','one','four','five'] and stored()==['two','three','one','four','five'],f"item 1 dropped between 'three' and 'four': {texts()}")
    ok(ticks()==[['two',True],['three',False],['one',False],['four',False],['five',True]],"ticked items stay ticked; each item keeps its own state")
    ok(cnt('.ldrag')==0 and cnt('.lins')==0 and cnt('.ov .editor .li.dragging')==0 and cnt('.ov .editor')==1,"preview and line are gone; the note is still open")
    # to the very top and the very bottom
    mdrag(3); over(0); pg.mouse.up(); pg.wait_for_timeout(300)
    ok(stored()==['four','two','three','one','five'],f"dropped above the first item: {stored()}")
    mdrag(0); over(5); pg.mouse.up(); pg.wait_for_timeout(300)
    ok(stored()==['two','three','one','five','four'],f"dropped below the last item: {stored()}")
    # beside itself: nothing changes
    cur=stored(); mdrag(2); over(2); ok(cnt('.lins')==0,"right above itself: no line is shown (nothing would change)"); pg.mouse.up(); pg.wait_for_timeout(250)
    mdrag(2); over(3); pg.mouse.up(); pg.wait_for_timeout(250)
    ok(stored()==cur and cnt('.ov .editor')==1,"dropped right above or right below itself: nothing changes")
    # Escape cancels
    mdrag(1); over(4); pg.keyboard.press('Escape'); pg.mouse.up(); pg.wait_for_timeout(250)
    ok(stored()==cur and cnt('.ldrag')==0 and cnt('.lins')==0 and cnt('.ov .editor')==1,"Escape cancels the drag, leaves the order alone and keeps the note open")
    # a few pixels is not a drag
    x,y,_,_=hbox(1); pg.mouse.move(x,y); pg.mouse.down(); pg.mouse.move(x+1,y+2); pg.mouse.up(); pg.wait_for_timeout(200)
    ok(stored()==cur and cnt('.ldrag')==0,"a press with hardly any movement is not a drag")
    # ---------- typed text and special characters travel with the item
    fresh([('a',False),('b',False),('<b>x</b> & "q"',False),('d',True)])
    pg.click('.ov .editor .li:nth-child(2) .x'); pg.keyboard.press('End'); pg.keyboard.type(' typed')
    mdrag(1); over(0); pg.mouse.up(); pg.wait_for_timeout(300)
    ok(stored()==['b typed','a','<b>x</b> & "q"','d'],f"text typed just before the drag is kept: {stored()}")
    mdrag(2); pg.wait_for_timeout(80)
    ok(cnt('.ldrag b')==0 and 'x' in ev("document.querySelector('.ldrag').textContent") and '<b>' in ev("document.querySelector('.ldrag').textContent"),"the preview shows text as text, never as markup")
    pg.keyboard.press('Escape'); pg.mouse.up(); pg.wait_for_timeout(200)
    # ---------- keyboard
    fresh()
    pg.focus('.ov .editor .li:nth-child(1) .lh'); pg.keyboard.press('ArrowDown'); pg.wait_for_timeout(250)
    ok(stored()==['two','one','three','four','five'],f"ArrowDown on the first handle moves the item down one place: {stored()}")
    ok(ev("document.activeElement.classList.contains('lh')&&document.activeElement.dataset.i")=='1',"and focus stays on that item's handle")
    ok('position 2 of 5' in ev("document.querySelector('.ov .emsg').textContent"),"and it says where the item went (a live region)")
    pg.keyboard.press('ArrowDown'); pg.keyboard.press('ArrowDown'); pg.wait_for_timeout(250)
    ok(stored()==['two','three','four','one','five'],f"it can be moved again and again: {stored()}")
    pg.keyboard.press('Alt+ArrowUp'); pg.wait_for_timeout(250)
    ok(stored()==['two','three','one','four','five'],"Alt+Up works too")
    pg.focus('.ov .editor .li:nth-child(1) .lh'); pg.keyboard.press('ArrowUp'); pg.wait_for_timeout(200)
    ok(stored()==['two','three','one','four','five'],"Up on the first item does nothing")
    pg.focus('.ov .editor .li:nth-child(5) .lh'); pg.keyboard.press('ArrowDown'); pg.wait_for_timeout(200)
    ok(stored()==['two','three','one','four','five'],"Down on the last item does nothing")
    ok(ticks()==[['two',True],['three',False],['one',False],['four',False],['five',True]],"ticks travelled with their items")
    # ---------- saved
    done(); ok(ev("JSON.parse(localStorage.getItem('keep-notes'))[0].items.map(i=>i.t)")==['two','three','one','four','five'],"Done saves the new order")
    ev("openModal(notes[0])"); pg.wait_for_timeout(600)
    ok(texts()==['two','three','one','four','five'],"and reopening the note shows it")
    done()
    # ---------- the card in the grid has no handle; one item has nothing to move
    ok(cnt('.card .lh')==0,"the card in the grid has no handles")
    fresh([('only',False)])
    ok(ev("getComputedStyle(document.querySelector('.ov .editor .li .lh')).visibility")=='hidden',"a list of one item hides its handle")
    x,y,_,_=hbox(0); pg.mouse.move(x,y); pg.mouse.down(); pg.mouse.move(x,y+40,steps=4); ok(cnt('.ldrag')==0,"and cannot be dragged"); pg.mouse.up()
    done()
    # ---------- touch: press the handle and move, no waiting; the text field is not a drag
    fresh()
    def touch(t,x=0,y=0): cdp.send('Input.dispatchTouchEvent',{'type':t,'touchPoints':[] if t=='touchEnd' else [{'x':x,'y':y,'id':1,'radiusX':1,'radiusY':1}]})
    def tdrag(i,gap,wait=0,steps=10):
        x,y,_,_=hbox(i); n=cnt('.ov .editor .li')
        if gap==0: X,Y,W,H=rbox(0); ty=Y+2
        else: X,Y,W,H=rbox(gap-1); ty=Y+H-2 if gap<n else Y+H+6
        touch('touchStart',x,y); pg.wait_for_timeout(wait)
        for k in range(1,steps+1): touch('touchMove',x,y+(ty-y)*k/steps); pg.wait_for_timeout(25)
        pg.wait_for_timeout(150); mid=[cnt('.ldrag'),cnt('.lins')]; touch('touchEnd'); pg.wait_for_timeout(400); return mid
    mid=tdrag(4,1)
    ok(mid==[1,1] and stored()==['one','five','two','three','four'],f"touch: press the handle and move, no press-and-hold needed ({stored()}, preview+line {mid})")
    ok(ticks()[1]==['five',True],"the ticked item stayed ticked")
    x,y=ev("()=>{const r=document.querySelectorAll('.ov .editor .li .x')[2].getBoundingClientRect();return [r.left+20,r.top+r.height/2]}")
    touch('touchStart',x,y)
    for k in range(1,6): touch('touchMove',x,y+30*k/5); pg.wait_for_timeout(20)
    ok(cnt('.ldrag')==0,"touch on the text of an item never starts a drag"); touch('touchEnd'); pg.wait_for_timeout(200)
    done()
    # ---------- a long list in a short window: the editor scrolls while dragging
    pg.set_viewport_size({'width':900,'height':520})
    fresh([(f'item {i:02d}',False) for i in range(40)],'Long')
    ok(ev("(()=>{const s=document.querySelector('.ov .escroll');return s.scrollHeight>s.clientHeight+300})()"),"(the list is longer than the window)")
    mdrag(0); pg.wait_for_timeout(60)
    sc=ev("()=>{const r=document.querySelector('.ov .escroll').getBoundingClientRect();return [r.left+r.width/2,r.bottom]}")
    pg.mouse.move(sc[0],sc[1]-10,steps=6); pg.wait_for_timeout(1500)
    st=ev("document.querySelector('.ov .escroll').scrollTop")
    ok(st>150,f"holding the pointer near the bottom edge scrolls the editor ({st})")
    pg.mouse.up(); pg.wait_for_timeout(350)
    new=stored().index('item 00')
    ok(new>8 and len(stored())==40 and sorted(stored())==[f'item {i:02d}' for i in range(40)],f"and the item lands far down the list: index {new}, nothing lost")
    ok(not errs,f"no page errors: {errs[:2]}")
    b.close()
finish()
