"""Import: web addresses in a note's text (http:// or https://) become clickable links, as if typed in the editor; trailing punctuation stays outside the link,
the text itself is unchanged, text without addresses is left alone, checklist items (plain text) are not touched, and doing it twice changes nothing."""
import base64
from harness import ok,finish,session
def page(title='',content='',items=None):
    body='<div class="note">'+f'<div class="title">{title}</div>'
    if items is not None:
        body+='<div class="content"><ul class="list">'+''.join(f'<li class="listitem"><span class="bullet">&#9744;</span><span class="text">{t}</span></li>' for t in items)+'</ul></div>'
    else: body+=f'<div class="content">{content}</div>'
    return f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{title}</title></head><body>{body}</div></body></html>'
def F(name,text): return {'name':name,'mimeType':'text/html','buffer':text.encode()}
with session() as s:
    pg,ev=s.pg,s.evaluate
    ev("window.confirm=()=>true")
    files=[
      F('links.html',page('Links','See https://example.com/a, and (http://x.org/b). Plain text.<br>Second line https://example.com/path?q=1&amp;r=2.')),
      F('plain.html',page('No addresses','Just words, www.example.com and ftp://host/file are not web addresses here.')),
      F('list.html',page('Checklist',items=['buy milk','read https://example.com/list'])),
      F('upper.html',page('Mixed case','HTTPS://EXAMPLE.COM/Up and https://a.b/c')),
    ]
    pg.click('#impbtn'); pg.wait_for_selector('#fi',state='attached'); pg.set_input_files('#fi',files); s.settle()
    s.until("notes.filter(n=>['Links','No addresses','Checklist','Mixed case'].includes(n.title)).length===4",timeout=20000); s.settle()
    get=lambda t,f: ev(f"notes.find(n=>n.title==='{t}').{f}")
    html=get('Links','html'); body=get('Links','body')
    ok(html.count('<a ')==3,f"three addresses became three links: {html}")
    ok('href="https://example.com/a"' in html and 'href="http://x.org/b"' in html and 'href="https://example.com/path?q=1&amp;r=2"' in html,"each link points at its address")
    ok('target="_blank"' in html and 'noopener' in html,"and opens in a new tab, like links made in the editor")
    ok('https://example.com/a</a>,' in html and 'http://x.org/b</a>)' in html and 'r=2</a>.' in html,"trailing punctuation stays outside the link")
    ok(body=='See https://example.com/a, and (http://x.org/b). Plain text.\nSecond line https://example.com/path?q=1&r=2.',f"the text itself is unchanged: {body!r}")
    ok(get('No addresses','html')=='' and 'www.example.com' in get('No addresses','body'),"a note with no http(s) address is left as it was (www. and ftp:// are not linked)")
    ok(get('Checklist','isList')==True and get('Checklist','html')=='' and get('Checklist','items')[1]['t']=='read https://example.com/list',"checklist items are plain text and are not touched")
    ok(get('Mixed case','html').count('<a ')==2,"an address in capital letters is found too")
    ok(ev("(()=>{const n=notes.find(x=>x.title==='Links');return linkifiedNote(n.body,n.html)})()") is None,"doing it again changes nothing (text already in a link is left alone)")
    # the card shows real links
    s.settle()
    ev("document.querySelector('#q')&&(document.querySelector('#q').value='')")
    cnt=ev("[...document.querySelectorAll('.vg>.card')].find(c=>c.textContent.includes('See https://example.com/a'))?.querySelectorAll('a[href]').length")
    ok(cnt==3,f"the card on screen shows three clickable links: {cnt}")
    # it survives a reload (it was saved as links)
    pg.reload(); s.settle()
    ok(ev("notes.find(n=>n.title==='Links').html.split('<a ').length-1")==3,"and the links are still there after a reload")
finish()
