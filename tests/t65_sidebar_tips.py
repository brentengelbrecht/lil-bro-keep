"""A collapsed sidebar shows only icons, so hovering a button (a label's checkbox, All notes, Trash, Import, Export, Lock, Settings) gives a tooltip with its name.
Checked: the tooltip is the label's own text (also with characters like & < > "), it follows a rename and Lock turning into Unlock, it is only there while collapsed (not in the
open sidebar, not in the narrow layout where the text always shows), a button that has a title of its own keeps it, the checkboxes still have a name for screen readers when
collapsed, and the collapsed (and open) layout did not move."""
from harness import ok,finish,session
PW='orbit lantern velvet mosaic harbor'
NASTY='Q & A <b>"x"</b>'
with session(folder=True) as s:
    pg,ev=s.pg,s.evaluate
    pg.set_viewport_size({'width':1200,'height':800})
    s.boot(); ev(f"Store.setupEncryption('{PW}')"); s.settle()
    ev("(x)=>{LB=['Home ideas','Work',x];renderNav()}",NASTY); pg.wait_for_timeout(200)
    names=['All notes','Home ideas',NASTY,'Work']                      # the label list is sorted by the app
    btns=lambda: pg.locator('#nav button:not(.la)')
    def tip(sel_or_loc):
        loc=pg.locator(sel_or_loc) if isinstance(sel_or_loc,str) else sel_or_loc
        loc.hover(); pg.wait_for_timeout(120); return loc.get_attribute('title')
    def navbuttons():
        return [(b.inner_text().strip() if b.is_visible() else None, b) for b in btns().all()]
    # ---------- the sidebar is open: no tooltips on top of the visible text
    ok(not ev("document.body.classList.contains('min')"),"(the sidebar starts open)")
    first=[tip(btns().nth(i)) for i in range(btns().count()) if btns().nth(i).is_visible()]
    OWN='Lock encrypted notes'                                           # the Lock button already has a title of its own, whatever the sidebar looks like
    ok(all(t in (None,OWN) for t in first) and sum(t is None for t in first)>=8,f"open sidebar: no tooltips added, the text is already there ({first})")
    pen=pg.locator('#lbls .la').first; pen.dispatch_event('mouseover'); pg.wait_for_timeout(100)
    ok(pen.get_attribute('title')=='Rename label',"a button with a title of its own (the rename pencil) is left alone")
    # ---------- collapse it
    pg.click('#menu'); pg.wait_for_timeout(350)
    ok(ev("document.body.classList.contains('min')")==True and ev("document.querySelector('#nav').getBoundingClientRect().width")==72,"collapsed: 72 pixels wide, icons only")
    ok(all(not b.locator('span').last.is_visible() or b.locator('span').last.bounding_box()['width']<=1 for _,b in navbuttons() if b.locator('span').count()),"the text is not shown")
    got={}
    for i in range(btns().count()):
        b=btns().nth(i); txt=b.text_content().strip()
        if not txt or not b.is_visible(): continue
        got[txt]=tip(b)
    ok(all(got.get(n)==n for n in names),f"hovering a checkbox shows the label's name: {[got.get(n) for n in names]}")
    stray=ev("()=>[...document.querySelectorAll('#nav button')].filter(b=>b.hasAttribute('data-tip')||!['none','normal'].includes(getComputedStyle(b,'::after').content)).map(b=>b.textContent.trim()+'='+b.getAttribute('data-tip'))")
    ok(stray==[],f"no sidebar button gets the app's own dark data-tip tooltip as well (a stray \"1\" once did): {stray}")
    ok(ev("(()=>{const p=document.createElement('button');p.dataset.tip='Pin note';document.body.append(p);const c=getComputedStyle(p,'::after').content;p.remove();return c})()")=='"Pin note"',"(and the app's own tooltips elsewhere still work: a data-tip element does draw one)")
    ok(got.get('Trash')=='Trash' and got.get('Import')=='Import' and got.get('Export')=='Export' and got.get('Settings')=='Settings',f"and the other sidebar buttons say what they are: {[got.get(n) for n in ['Trash','Import','Export','Settings']]}")
    ok(got.get('Lock')==OWN,"Lock keeps its own, fuller title (it is only there once a passphrase is set)")
    odd=pg.get_by_role('checkbox',name=NASTY)
    ok(odd.count()==1,"a collapsed checkbox can be found by its label's name")
    ok(odd.count()==1 and tip(odd)==NASTY,"a label with & < > and quotes shows exactly as it is written")
    # a rename shows in the tooltip at once (the list was redrawn, so these are new elements)
    ev("renameLabel('Work','Job')"); pg.wait_for_timeout(500)
    job=pg.locator('#lbls button[data-lf="Job"]')
    ok(tip(job)=='Job' and pg.locator('#lbls button[data-lf="Work"]').count()==0,"a renamed label's tooltip is its new name")
    # Lock turns into Unlock
    pg.click('#lockbtn'); pg.wait_for_timeout(600)
    ok(tip('#lockbtn')=='Unlock encrypted notes',"after locking, the button's own tooltip says Unlock")
    # ---------- accessible names while collapsed
    ok(pg.get_by_role('checkbox',name='Job').count()==1 and pg.get_by_role('checkbox',name='All notes').count()==1 and pg.get_by_role('checkbox',name=NASTY).count()==1,"collapsed checkboxes still have their names for screen readers")
    ok(pg.get_by_role('button',name='Settings').count()>=1 and pg.get_by_role('button',name='Trash').count()==1,"and so do the other buttons")
    # ---------- the layout did not move (icons at x=20, rows 48 apart)
    rects=ev("()=>[...document.querySelectorAll('#nav button:not(.la)')].filter(b=>b.offsetParent).map(b=>{const i=b.querySelector('svg').getBoundingClientRect();return [Math.round(i.left),Math.round(b.getBoundingClientRect().height)]})")
    ok(all(r==[20,48] for r in rects),f"collapsed layout: every icon 20 pixels in, every row 48 high ({len(rects)} rows)")
    # ---------- narrow window: the text is always shown, so no tooltips there
    pg.set_viewport_size({'width':600,'height':800}); pg.wait_for_timeout(250)
    pg.click('#menu'); pg.wait_for_timeout(450)                          # opens the sidebar overlay
    ok(ev("document.body.classList.contains('open')"),"(narrow: the menu opens the sidebar)")
    t=[tip(btns().nth(i)) for i in range(btns().count()) if btns().nth(i).is_visible()]
    ok(all(x in (None,'Unlock encrypted notes') for x in t) and sum(x is None for x in t)>=8 and all(v>20 for v in ev("[...document.querySelectorAll('#nav button:not(.la) > span:last-child')].filter(s=>s.offsetParent).map(s=>s.getBoundingClientRect().width)")),f"narrow layout: the text shows and there are no tooltips ({t[:3]}...)")
    pg.click('#menu'); pg.wait_for_timeout(300)
    # ---------- open it again on a wide window: the tooltips we added are taken away
    pg.set_viewport_size({'width':1200,'height':800}); pg.wait_for_timeout(250)
    pg.click('#menu'); pg.wait_for_timeout(350)
    ok(not ev("document.body.classList.contains('min')"),"(the sidebar is open again)")
    t=[tip(btns().nth(i)) for i in range(btns().count()) if btns().nth(i).is_visible()]
    ok(all(x in (None,'Unlock encrypted notes') for x in t) and sum(x is None for x in t)>=8,f"open again: the tooltips we added are gone, the text says it ({t})")
    ok(ev("document.querySelector('#nav').getBoundingClientRect().width")==256 and ev("[...document.querySelectorAll('#nav button:not(.la) > span:last-child')].filter(s=>s.offsetParent).every(s=>s.getBoundingClientRect().width>20)"),"and the open sidebar is 256 wide with all its text visible")
finish()
