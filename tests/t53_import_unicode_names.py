"""Import: an attachment is found whatever Unicode form its file name is in. macOS often writes a name like "café photo.png" decomposed (e + combining accent) while the note's HTML says it composed (one character), or the other way round. Both must match; plain ASCII names still match; a name that is really different is still reported as missing."""
import base64
from harness import ok,finish,session
PNG=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
NFC=lambda s:__import__('unicodedata').normalize('NFC',s)
NFD=lambda s:__import__('unicodedata').normalize('NFD',s)
def page(title,img):
    return f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{title}</title></head><body><div class="note"><div class="title">{title}</div><div class="content">text of {title}</div><div class="attachments"><div class="attachment"><img src="{img}" alt="Image"></div></div></div></body></html>'
def F(name,data,mime='text/html'): return {'name':name,'mimeType':mime,'buffer':data if isinstance(data,bytes) else data.encode()}
name='café photo.png'
assert NFC(name)!=NFD(name)
with session() as s:
    pg,ev=s.pg,s.evaluate
    ev("window.confirm=()=>true")
    files=[
      F('a.html',page('A: html composed, file decomposed',NFC(name))),   F(NFD('a-'+name),PNG,'image/png'),
      F('b.html',page('B: html decomposed, file composed',NFD('b-'+name))), F(NFC('b-'+name),PNG,'image/png'),
      F('c.html',page('C: both composed',NFC('c-'+name))),               F(NFC('c-'+name),PNG,'image/png'),
      F('d.html',page('D: plain ASCII','plain.png')),                    F('plain.png',PNG,'image/png'),
      F('e.html',page('E: really different name',NFC('e-café.png'))),    F('e-cafe.png',PNG,'image/png'),
    ]
    # the HTML refers to a-<name> etc., so put the prefix in the references too
    files[0]=F('a.html',page('A: html composed, file decomposed',NFC('a-'+name)))
    files[2]=F('b.html',page('B: html decomposed, file composed',NFD('b-'+name)))
    files[4]=F('c.html',page('C: both composed',NFC('c-'+name)))
    pg.click('#impbtn'); pg.wait_for_selector('#fi',state='attached'); pg.set_input_files('#fi',files); s.settle()
    s.until("notes.filter(n=>/^[A-E]:/.test(n.title)).length===5",timeout=20000); s.settle()
    att=lambda L: ev(f"(notes.find(n=>n.title.startsWith('{L}:')).att||[]).length")
    ok(att('A')==1,f"A: composed in the page, decomposed on disk: attachment found ({att('A')})")
    ok(att('B')==1,f"B: decomposed in the page, composed on disk: attachment found ({att('B')})")
    ok(att('C')==1,f"C: both composed: attachment found ({att('C')})")
    ok(att('D')==1,f"D: plain ASCII name: attachment found ({att('D')})")
    ok(att('E')==0,f"E: a genuinely different name (cafe vs café) is still not matched ({att('E')})")
    res=pg.locator('.toast .tm').last.inner_text()
    ok('1 attachment file was not found' in res,f"only E is reported missing: {res!r}")
    # importing the same files again creates no duplicates and no extra attachments
    n0=ev("notes.length"); a0=ev("notes.reduce((t,n)=>t+(n.att||[]).length,0)")
    pg.click('#impbtn'); pg.wait_for_selector('#fi',state='attached'); pg.set_input_files('#fi',files); s.settle(); s.pause(800); s.settle()
    ok(ev("notes.length")==n0 and ev("notes.reduce((t,n)=>t+(n.att||[]).length,0)")==a0,"a second import changes nothing")
finish()
