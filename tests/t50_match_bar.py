"""The bar under the repeat-passphrase field (set-up, change, and set-a-new-passphrase dialogs): plain while both fields are empty, green while they are the
same, red while they are not, with words under it as well."""
from harness import ok,finish,session
PW='orbit lantern velvet mosaic harbor'
GREEN,RED,PLAIN='rgb(24, 128, 56)','rgb(197, 34, 31)','rgba(0, 0, 0, 0)'
with session(folder=True) as s:
    pg,ev=s.pg,s.evaluate
    s.boot()
    pg.add_style_tag(content='*,*::before,*::after{transition:none!important}')      # colours are read at once, not part-way through the fade
    def state():
        return ev("""()=>{const d=document.querySelector('.dlg[aria-label]:last-of-type')||document.querySelector('.dlg');const bar=d.querySelector('.meter.match'),i=bar.querySelector('i');
          return {color:getComputedStyle(i).backgroundColor,width:Math.round(i.getBoundingClientRect().width),barW:Math.round(bar.getBoundingClientRect().width),txt:d.querySelector('.matchtxt').textContent,
                  after:document.querySelector('.dlg #p2').nextElementSibling===bar}}""")
    def run(name):
        st=state()
        ok(st['after'],f"{name}: the bar is directly under the repeat field")
        ok(st['color']==PLAIN and st['txt']=='',f"{name}: plain while both fields are empty: {st['color']}")
        pg.fill('#p1','abc'); st=state()
        ok(st['color']==RED and st['width']==st['barW'] and 'different' in st['txt'],f"{name}: red as soon as the first field has something the second does not: {st['color']} {st['txt']}")
        pg.fill('#p2','abc'); st=state()
        ok(st['color']==GREEN and 'match' in st['txt'],f"{name}: green while the two are the same: {st['color']} {st['txt']}")
        pg.fill('#p2','abd'); ok(state()['color']==RED,f"{name}: red again when they differ")
        pg.fill('#p2','abc'); pg.fill('#p1','abcd'); ok(state()['color']==RED,f"{name}: and when the first one is changed afterwards")
        pg.fill('#p1',''); pg.fill('#p2',''); ok(state()['color']==PLAIN,f"{name}: plain again when both are cleared")
    ev("void(window.__d=Crypt.setupDialog())"); pg.wait_for_selector('.dlg[aria-label="Set up encryption"]'); run('set-up dialog')
    pg.keyboard.press('Escape'); s.settle()
    ev(f"Store.setupEncryption('{PW}')"); s.settle()
    ev("void(window.__d=Crypt.changeDialog())"); pg.wait_for_selector('.dlg[aria-label="Change passphrase"]')
    pg.fill('#p0','whatever the current passphrase is')            # the current passphrase is not part of the match
    run('change dialog'); pg.keyboard.press('Escape'); s.settle()
    ev("void(window.__d=Crypt.resetDialog({}))"); pg.wait_for_selector('.dlg[aria-label="Set a new passphrase"]')
    pg.fill('#rk','AAAA-AAAA-AAAA-AAAA-AAAA-AAAA-AAAA-AAAA')       # nor is the recovery key
    run('new-passphrase dialog'); pg.keyboard.press('Escape'); s.settle()
    ev("void(window.__d=Crypt.resetDialog({key:'AAAA-AAAA-AAAA-AAAA-AAAA-AAAA-AAAA-AAAA'}))"); pg.wait_for_selector('.dlg[aria-label="Set a new passphrase"]')
    run('new-passphrase dialog after a recovery-key unlock'); pg.keyboard.press('Escape'); s.settle()
    # dialogs with a single passphrase field have no bar
    ev("Store.lock()"); s.settle(); ev("void(window.__d=Crypt.promptUnlock())"); pg.wait_for_selector('.dlg[aria-label="Unlock encrypted notes"]')
    ok(pg.locator('.dlg .meter.match').count()==0,"the unlock dialog, which has one field, has no match bar")
finish()
