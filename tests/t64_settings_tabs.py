"""The settings dialog is split into tabs: Storage (where notes are kept), Security (encryption, locking) and Advanced (folder maintenance).
In a browser, with no folder, there is one group and no tab bar. With a folder: three tabs in that order, Storage first; only the selected panel is shown; the controls are in the
right panels; switching does not redraw the dialog (focus stays on the tab); the tabs follow the ARIA pattern (roles, selected, controls, a single tab stop, arrow keys, Home, End,
wrapping); an action that redraws the dialog leaves you on the same tab; reopening starts on Storage; and it all fits a phone-width window."""
from harness import ok,finish,session
PW='orbit lantern velvet mosaic harbor'
SET='.dlg[aria-label="Settings"]'
with session() as b:
    bp,bv=b.pg,b.evaluate
    bp.click('#setbtn'); bp.wait_for_selector(SET,timeout=15000); b.settle()
    ok(bp.locator(f'{SET} [role=tablist]').count()==0 and bp.locator(f'{SET} [role=tab]').count()==0,"in a browser with no folder there is only one group of settings, so no tab bar")
    ok(bp.locator(f'{SET} [data-s=choose]').is_visible() and 'This browser only' in bp.inner_text(SET),"its content (where notes are kept, choose a folder) is simply shown")
    ok(bp.locator(f'{SET} [data-s=enc-lock]').count()==0 and bp.locator(f'{SET} [data-s=disc]').count()==0,"and there is nothing about encryption or folder maintenance without a folder")
with session(folder=True) as s:
    pg,ev=s.pg,s.evaluate
    s.boot(); ev(f"Store.setupEncryption('{PW}')"); s.settle()
    def open_settings():
        pg.click('#setbtn'); pg.wait_for_selector(f'{SET} [role=tab]',timeout=15000); s.settle()
    open_settings()
    tabs=ev("[...document.querySelectorAll('.dlg [role=tab]')].map(t=>[t.textContent,t.getAttribute('aria-selected'),t.tabIndex])")
    ok([t[0] for t in tabs]==['Storage','Security','Advanced'],f"three tabs, in the order Storage, Security, Advanced: {[t[0] for t in tabs]}")
    ok([t[1] for t in tabs]==['true','false','false'] and [t[2] for t in tabs]==[0,-1,-1],"Storage is selected to begin with, and is the only tab stop")
    ok(ev("document.querySelector('.dlg [role=tablist]').getAttribute('aria-label')")=='Settings sections',"the tab bar has a name")
    wired=ev("[...document.querySelectorAll('.dlg [role=tab]')].every(t=>{const p=document.getElementById(t.getAttribute('aria-controls'));return p&&p.getAttribute('role')==='tabpanel'&&p.getAttribute('aria-labelledby')===t.id})")
    ok(wired,"each tab names its panel, and each panel names its tab")
    vis=lambda: ev("[...document.querySelectorAll('.dlg [role=tabpanel]')].map(p=>!p.hidden&&getComputedStyle(p).display!=='none')")
    ok(vis()==[True,False,False],"only the selected panel is shown")
    inside=lambda panel,sel: ev("([p,s])=>!!document.querySelector('#sp-'+p+' '+s)",[panel,sel])
    ok(inside('storage','[data-s=choose]') and not inside('storage','[data-s=enc-lock]') and not inside('storage','[data-s=disc]'),"Storage holds where the notes are kept and the folder choice, and nothing else")
    ok(all(inside('security',x) for x in ['[data-s=enc-lock]','[data-s=enc-change]','#idlesel']) and not inside('security','[data-s=choose]') and not inside('security','[data-s=disc]'),"Security holds encryption, changing the passphrase and the idle lock")
    ok(ev("[...document.querySelectorAll('#sp-security .cap')].map(c=>c.textContent)")==['Encryption','Locking'],"split into Encryption and Locking")
    ok(all(inside('advanced',x) for x in ['[data-s=rebuild]','[data-s=css]','[data-s=disc]']) and not inside('advanced','[data-s=enc-lock]'),"Advanced holds rescan, rewrite stylesheet and disconnect")
    ok(pg.locator(f'{SET} [data-s=choose]').is_visible() and not pg.locator(f'{SET} [data-s=enc-lock]').is_visible() and not pg.locator(f'{SET} [data-s=disc]').is_visible(),"what is on another tab cannot be seen or reached")
    # switching: no redraw, and focus stays
    ev("window.__mark=document.querySelector('.dlg [data-s=choose]')")
    pg.click('[data-tab=security]'); s.settle()
    ok(vis()==[False,True,False] and pg.locator(f'{SET} [data-s=enc-lock]').is_visible() and not pg.locator(f'{SET} [data-s=choose]').is_visible(),"clicking Security shows its panel and hides the other")
    ok(ev("[...document.querySelectorAll('.dlg [role=tab]')].map(t=>t.getAttribute('aria-selected')+t.tabIndex).join()")=='false-1,true0,false-1',"and moves the selection and the single tab stop")
    pg.click('[data-tab=advanced]'); pg.click('[data-tab=storage]')
    ok(ev("document.querySelector('.dlg [data-s=choose]')===window.__mark"),"switching does not redraw the dialog (the same elements are still there)")
    # keyboard
    pg.focus('[role=tab][aria-selected=true]'); act=lambda: ev("document.activeElement.dataset.tab")
    pg.keyboard.press('ArrowRight'); ok(act()=='security' and vis()==[False,True,False],"ArrowRight moves to the next tab, focuses it and shows it")
    pg.keyboard.press('End'); ok(act()=='advanced' and vis()==[False,False,True],"End goes to the last tab")
    pg.keyboard.press('ArrowRight'); ok(act()=='storage',"ArrowRight on the last tab wraps to the first")
    pg.keyboard.press('ArrowLeft'); ok(act()=='advanced',"ArrowLeft on the first tab wraps to the last")
    pg.keyboard.press('Home'); ok(act()=='storage' and vis()==[True,False,False],"Home goes to the first tab")
    pg.keyboard.press('ArrowDown'); pg.keyboard.press('a'); ok(act()=='storage' and vis()==[True,False,False],"other keys do nothing")
    pg.keyboard.press('Tab'); ok(ev("!!document.activeElement.closest('#sp-storage')&&!document.activeElement.closest('[role=tablist]')"),"Tab from the tab bar goes into the shown panel, not into the hidden ones")
    # an action that redraws the dialog keeps the tab
    pg.click('[data-tab=security]'); s.settle()
    pg.click('[data-s=enc-lock]'); s.settle(); pg.wait_for_timeout(300)
    ok(ev("document.querySelector('.dlg [role=tab][aria-selected=true]').dataset.tab")=='security' and pg.locator(f'{SET} [data-s=enc-lock]').is_visible(),"after an action that redraws the dialog (Lock now) you are still on Security")
    ok('Unlock' in pg.inner_text(f'{SET} [data-s=enc-lock]'),"(and the panel shows the new state)")
    pg.click(f'{SET} [data-s=x]'); pg.wait_for_selector(SET,state='detached',timeout=5000); s.settle()
    open_settings()
    ok(ev("document.querySelector('.dlg [role=tab][aria-selected=true]').dataset.tab")=='storage',"reopening the dialog starts on Storage again")
    # a phone-width window
    pg.set_viewport_size({'width':360,'height':640}); pg.wait_for_timeout(300)
    boxes=ev("[...document.querySelectorAll('.dlg [role=tab]')].map(t=>{const r=t.getBoundingClientRect();return [Math.round(r.left),Math.round(r.right),Math.round(r.width)]})")
    dlg=ev("(()=>{const r=document.querySelector('.dlg').getBoundingClientRect();return [r.left,r.right,innerWidth]})()")
    ok(all(w>60 for _,_,w in boxes) and boxes[0][0]>=dlg[0]-1 and boxes[-1][1]<=dlg[1]+1,f"at 360 pixels wide the three tabs fit inside the dialog ({boxes})")
    ok(ev("(()=>{const d=document.querySelector('.dlg');return d.scrollWidth<=d.clientWidth+1})()"),"and nothing scrolls sideways")
    for t in ['security','advanced','storage']:
        pg.click(f'[data-tab={t}]'); pg.wait_for_timeout(100)
        ok(ev("(()=>{const r=document.querySelector('.dlg').getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight})()"),f"the {t} tab fits the window height")
finish()
