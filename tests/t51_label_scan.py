"""After unlocking, every encrypted note is looked at once in the background so the sidebar lists all the labels there are, not only those of the notes on screen.
The notes stay unread (not held decrypted in memory) and no page is rewritten by the scan."""
import re
from harness import ok,finish,session
PW='orbit lantern velvet mosaic harbor'
with session(folder=True) as s:
    pg,ev,rd=s.pg,s.evaluate,s.rd
    s.boot()
    ev(f"Store.setupEncryption('{PW}')"); s.settle()
    ev("""async()=>{for(let i=0;i<70;i++){const x=blank();x.title='Enc '+i;x.body='text '+i;x.enc=true;x.ts=Date.now()-i*60000;x.labels=i===69?['OnlyOnLastNote']:['Group'+(i%7)];
        for(const l of x.labels)if(!LB.includes(l))LB.push(l);notes.push(x)}
      const p=blank();p.title='Plain';p.body='p';p.labels=['PlainLabel'];LB.push('PlainLabel');notes.push(p);save();await __A.flush()}""")
    s.settle()
    side=lambda: pg.inner_text('#lbls')
    last=ev("notes.find(n=>n.title==='Enc 69').id")
    ct=lambda: re.search(r'<pre class="ct">(.*?)</pre>',rd(f'{int(last)//100}/{last}.html')).group(1)
    before=ct()
    s.boot()                                   # a fresh start: locked, every encrypted note unread
    ok('PlainLabel' in side() and 'Group0' not in side() and 'OnlyOnLastNote' not in side(),"locked: only the plain note's label is in the sidebar")
    ev(f"Store.unlock('{PW}')")
    s.until("document.querySelector('#lbls').innerText.includes('OnlyOnLastNote')",timeout=60000); s.settle()
    labels=side()
    ok(all(f'Group{i}' in labels for i in range(7)) and 'OnlyOnLastNote' in labels and 'PlainLabel' in labels,f"unlocked: every label of every encrypted note is listed, including one on a note far off screen")
    ok(ev("notes.filter(n=>n.enc&&n.stub).length")>=30,f"the notes were read and let go: {ev('notes.filter(n=>n.enc&&n.stub).length')} of 70 are still unread")
    ok(ct()==before,"no page was rewritten by the scan")
    ev("Store.lock()"); s.settle()
    ok('Group0' not in side() and 'OnlyOnLastNote' not in side() and 'PlainLabel' in side(),"locking takes them out of the sidebar again")
    ok(ev("notes.filter(n=>n.enc&&n.labels.length).length")==0,"and no encrypted note keeps a label in memory once locked")
    ev(f"Store.unlock('{PW}')"); s.until("document.querySelector('#lbls').innerText.includes('OnlyOnLastNote')",timeout=60000); s.settle()
    ok('OnlyOnLastNote' in side() and 'Group6' in side(),"and unlocking brings them all back")
    # a label that exists only in an encrypted note filters correctly once listed
    pg.click('#lbls >> text=OnlyOnLastNote'); s.settle()
    ok(ev("[...document.querySelectorAll('.vg>.card h3')].map(h=>h.textContent)")==['Enc 69'],"clicking such a label shows its note")
finish()
