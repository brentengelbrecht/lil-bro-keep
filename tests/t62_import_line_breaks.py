"""Import keeps a note's line breaks, whatever shape the export gives them: <br>, one <div> or <p> per line, nested blocks, blank lines, literal newlines, a page with no text
(the .json's plain text is used), a .json whose rich text would lose them (the plain text wins), and notes with web links. A note imported earlier with its lines glued together
is repaired by importing again (matched by its text, ignoring white space, and not duplicated)."""
import json
from harness import ok,finish,session
def page(title,content_html):
    return f'<!DOCTYPE html><html><head><meta charset="UTF-8"><title>{title}</title></head><body class="DEFAULT"><div class="heading"><div class="meta-icons"></div>Jan 2, 2020, 1:00:00 PM</div><div class="title">{title}</div><div class="content">{content_html}</div></body></html>'
def js(title,text,html=None):
    d={"color":"DEFAULT","isTrashed":False,"isPinned":False,"isArchived":False,"textContent":text,"title":title,"userEditedTimestampUsec":1577970000000000,"createdTimestampUsec":1577970000000000}
    if html is not None: d["textContentHtml"]=html
    return json.dumps(d)
F=lambda n,d,m='text/html':{'name':n,'mimeType':m,'buffer':d.encode()}
P=lambda t:f'<p dir="ltr" style="line-height:1.38;margin-top:0pt;margin-bottom:0pt;"><span style="font-size:11pt;">{t}</span></p>'
BR_P='<p dir="ltr" style="line-height:1.38;margin-top:0pt;margin-bottom:0pt;"><br></p>'
cases=[   # (title, page content, json text, json rich html or None, expected body, expect rich html?)
 ('L01 br',            'Line one<br>Line two<br><br>Line four',           'Line one\nLine two\n\nLine four', None, 'Line one\nLine two\n\nLine four', False),
 ('L02 blank lines',   'a<br><br><br>b',                                  'a\n\n\nb',                        None, 'a\n\n\nb', False),
 ('L03 one div a line','<div>line one</div><div>line two</div><div>line three</div>','line one\nline two\nline three',None,'line one\nline two\nline three',False),
 ('L04 one p a line',  '<p>line one</p><p>line two</p>',                  'line one\nline two',              None, 'line one\nline two', False),
 ('L05 nested',        '<div>one<br>two</div><div>three</div>',           'one\ntwo\nthree',                 None, 'one\ntwo\nthree', False),
 ('L06 literal nl',    'one\ntwo\nthree',                                 'one\ntwo\nthree',                 None, 'one\ntwo\nthree', False),
 ('L07 page empty',    '',                                                'from the json\nsecond line',      None, 'from the json\nsecond line', False),
 ('L08 json p rich',   'Line one<br>Line two<br><br>Line four',           'Line one\nLine two\n\nLine four', P('Line one')+P('Line two')+BR_P+P('Line four'), 'Line one\nLine two\n\nLine four', False),
 ('L09 json bold',     'Line one<br>Line two',                            'Line one\nLine two',              '<span style="font-weight:700;">Line one</span><br>Line two', 'Line one\nLine two', True),
 ('L10 rich loses',    'one<br>two',                                      'one\ntwo',                        '<span style="font-weight:700;">one</span><span>two</span>', 'one\ntwo', False),
 ('L11 glued in page', '<span>one</span><span>two</span>',                'one\ntwo',                        None, 'one\ntwo', False),
 ('L12 link',          'See https://example.com/a<br>second line<br>third','See https://example.com/a\nsecond line\nthird',None,'See https://example.com/a\nsecond line\nthird',True),
 ('L13 nbsp',          'a&nbsp;b<br>c<br>d',                              'a b\nc\nd',                       None, 'a b\nc\nd', False),
 ('L14 html only',     'one<br>two<br>three',                             None,                              None, 'one\ntwo\nthree', False),
 ('L15 br between p',  '<p>A</p><br><p>B</p>',                            None,                              None, 'A\n\nB', False),             # how Keep writes a blank line: one empty line
 ('L16 two br between','<p>A</p><br><br><p>B</p>',                       None,                              None, 'A\n\n\nB', False),
 ('L17 br then text',  '<div>A</div><br>text',                            None,                              None, 'A\n\ntext', False),
 ('L18 br inside p',   '<p>A<br>B</p><br><p>C</p>',                       None,                              None, 'A\nB\n\nC', False),
]
with session() as s:
    pg,ev=s.pg,s.evaluate
    ev("window.confirm=()=>true")
    files=[]
    for t,h,jt,jh,_,_ in cases:
        files.append(F(t+'.html',page(t,h)))
        if jt is not None: files.append(F(t+'.json',js(t,jt,jh),'application/json'))
    def do_import():
        pg.click('#impbtn'); pg.wait_for_selector('#fi',state='attached'); pg.set_input_files('#fi',files); s.settle(); s.pause(1200); s.settle()
    do_import(); s.until("notes.filter(n=>/^L\\d\\d /.test(n.title)).length==%d"%len(cases),timeout=30000); s.settle()
    body=lambda t: ev("t=>{const n=notes.find(n=>n.title===t);return n?[n.body,n.html||'']:null}",t)
    for t,_,_,_,exp,rich in cases:
        r=body(t)
        ok(r is not None and r[0]==exp,f"{t}: {r[0]!r} (wanted {exp!r})" if r else f"{t}: missing")
        if rich: ok(r is not None and '<br>' in r[1],f"{t}: its links or formatting are kept, with the line breaks")
        elif t in('L10 rich loses',): ok(r is not None and r[1]=='',f"{t}: the rich text that would have lost the breaks is not used")
    # an earlier import that glued the lines together is repaired by importing again, and nothing is duplicated
    n0=ev("notes.length")
    ev("""()=>{for(const n of notes){if(n.title==='L03 one div a line'||n.title==='L04 one p a line'||n.title==='L01 br'){n.body=n.body.replace(/\\n/g,'');n.html='';n.sig='v2:'+n.title+'|'+n.body}}}""")
    ok(ev("notes.find(n=>n.title==='L03 one div a line').body")=='line oneline twoline three',"(set up: three notes as an earlier import would have left them, lines glued)")
    do_import(); s.settle()
    ok(ev("notes.length")==n0,"importing again adds no duplicates")
    ok(body('L03 one div a line')[0]=='line one\nline two\nline three' and body('L04 one p a line')[0]=='line one\nline two' and body('L01 br')[0]=='Line one\nLine two\n\nLine four',"and puts the line breaks back in the glued notes")
    ev("()=>{const n=notes.find(n=>n.title==='L06 literal nl');n.body='one two three edited'}")
    c1=ev("notes.length"); do_import(); s.settle()
    ok(ev("notes.length")>=c1 and body('L06 literal nl') is not None,"a note whose text was really changed is not mistaken for a glued one")
    # ---- the real Takeout format, from a note supplied by the owner (28 Oct 2026): a pinned checklist, verbatim; and a text note in the same style (one <p> per line)
    SPAN="font-size:11.0pt;font-family:&#39;Google Sans Text&#39;;color:#000000;background-color:transparent;font-weight:400;font-style:normal;font-variant:normal;text-decoration:none;vertical-align:baseline;white-space:pre;white-space:pre-wrap"
    LI=lambda t,box='&#9744;',cls='listitem': f'<li class="{cls}"><span class="bullet">{box}</span>\n<div class="text"><p dir="ltr" style="line-height:1.38;margin-top:0.0pt;margin-bottom:0.0pt"><span style="{SPAN}">{t}</span></p></div>\n</li>'
    PP=lambda t: f'<p dir="ltr" style="line-height:1.38;margin-top:0.0pt;margin-bottom:0.0pt"><span style="{SPAN}">{t}</span></p>'
    WRAP=lambda t,pin,content: ('<!DOCTYPE html><html><head><meta http-equiv="content-type" content="text/html; charset=UTF-8"><title>'+t+'</title></head><body><div class="note DEFAULT"><div class="heading"><div class="meta-icons">'+pin+'\n\n</div>\n28 Oct 2026, 19:20:23</div>\n<div class="title">'+t+'</div>\n<div class="content">'+content+'</div>\n\n\n</div></body></html>')
    PIN='<span class="pinned" title="Note pinned"></span>'
    real=[F('Speak.html',WRAP('Speak',PIN,'<ul class="list">'+LI('Slowly')+' '+LI('Quietly')+'</ul>')),
          F('Mixed.html',WRAP('Mixed','','<ul class="list">'+LI('Done thing','&#9745;','listitem checked')+' '+LI('Open thing')+'</ul>')),
          F('Prose.html',WRAP('Prose','',PP('First line')+PP('Second line')+PP('')+PP('Fourth line')))]
    pg.click('#impbtn'); pg.wait_for_selector('#fi',state='attached'); pg.set_input_files('#fi',real); s.settle(); s.pause(1200); s.settle()
    s.until("['Speak','Mixed','Prose'].every(t=>notes.some(n=>n.title===t))",timeout=20000); s.settle()
    g=lambda t: ev("t=>{const n=notes.find(n=>n.title===t);return {list:!!n.isList,pin:!!n.pinned,items:n.items.map(i=>[i.t,!!i.d]),body:n.body,ts:n.ts}}",t)
    sp=g('Speak'); ok(sp['list'] and sp['items']==[['Slowly',False],['Quietly',False]] and sp['pin'],f"a real checklist note: both items, unticked, pinned ({sp['items']})")
    ok(sp['ts']==ev("new Date(2026,9,28,19,20,23).getTime()"),"and its date and time (28 Oct 2026, 19:20:23, local time)")
    mx=g('Mixed'); ok(mx['items']==[['Done thing',True],['Open thing',False]],f"ticked and unticked items keep their state ({mx['items']})")
    pr=g('Prose'); ok(pr['body']=='First line\nSecond line\n\nFourth line',f"a real text note, one <p> per line: {pr['body']!r}")
    # a whole real note supplied by the owner (9 Jun 2025): <p> per line, <br> between paragraphs as the blank lines, indented lines, an em dash, colour YELLOW
    PB=lambda t: PP(t)
    FOCUS=(PB('Pray parable of the sower')+'<br>'+PB('Luke 8:12-15')+PB('Along the road: Word snatched from the heart, so that they would not believe')
      +PB('On rocky places: receive the Word with joy when they hear, but have no root, fall away in the time of testing')
      +PB('Among the thorns: hear the Word, but choked by the cares, riches, pleasures of life, and do not mature')
      +PB('In the good soil: hear the Word and keep it in a heart good and worthy, and bear fruit through endurance, perseverance, patience, steadfastness (hupomoné)')
      +'<br>'+PB('—')+'<br>'+PB('To pray for the people in the Monksland group:')+PB('    More of the Spirit')+PB('    More revelation')+PB('    More healing')+'<br>'+PB('What about Barley Fields?')+PB('    Opportunity'))
    FOCUS_PAGE='<body><div class="note YELLOW"><div class="heading"><div class="meta-icons">\n\n</div>\n9 Jun 2025, 08:20:12</div>\n<div class="title">You asked for a focus</div>\n<div class="content">'+FOCUS+'</div>\n\n\n</div></body>'
    WANT=("Pray parable of the sower\n\nLuke 8:12-15\nAlong the road: Word snatched from the heart, so that they would not believe\n"
      "On rocky places: receive the Word with joy when they hear, but have no root, fall away in the time of testing\n"
      "Among the thorns: hear the Word, but choked by the cares, riches, pleasures of life, and do not mature\n"
      "In the good soil: hear the Word and keep it in a heart good and worthy, and bear fruit through endurance, perseverance, patience, steadfastness (hupomoné)\n"
      "\n—\n\nTo pray for the people in the Monksland group:\n    More of the Spirit\n    More revelation\n    More healing\n\nWhat about Barley Fields?\n    Opportunity")
    pg.click('#impbtn'); pg.wait_for_selector('#fi',state='attached'); pg.set_input_files('#fi',[F('focus.html',FOCUS_PAGE)]); s.settle(); s.pause(1200); s.settle()
    s.until("notes.some(n=>n.title==='You asked for a focus')",timeout=20000); s.settle()
    fo=ev("()=>{const n=notes.find(n=>n.title==='You asked for a focus');return {body:n.body,color:n.color,ts:n.ts,list:!!n.isList,pin:!!n.pinned,html:n.html||''}}")
    ok(fo['body']==WANT,f"the owner's real note: every line, one blank line where Keep has a <br> between paragraphs, indentation kept")
    ok(fo['color']==3 and fo['ts']==ev("new Date(2025,5,9,8,20,12).getTime()") and not fo['list'] and not fo['pin'],"and its colour (YELLOW), its date (9 Jun 2025, 08:20:12) and that it is a plain note")
finish()
