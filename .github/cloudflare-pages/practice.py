"""Publish the reviewed examples as visible, crawlable HTML without client scripts."""
from pathlib import Path
from html import escape,unescape
from urllib.parse import urlsplit,quote,unquote
import json,re,sys
from xml.etree import ElementTree as ET

CSS="""<style id="practice-layout">
main .practice-card{box-sizing:border-box;display:block;position:relative;width:calc(100% - 32px);max-width:850px;margin:1.6rem auto;padding:clamp(16px,3vw,28px);border:1px solid #cbdeda;border-radius:16px;background:#f6faf9;text-align:left;overflow-wrap:anywhere;color:#193d42;font-size:16px;line-height:1.78;word-break:keep-all}
main .practice-card h2{margin:0 0 .6em;font:inherit;font-weight:750;font-size:clamp(19px,2.3vw,24px);line-height:1.42;letter-spacing:-.03em;color:#103e43}
main .practice-card p{display:block;font:inherit;margin:.7em 0;color:#254049;line-height:1.75}
main .practice-card p+p{padding:12px 14px;border-left:3px solid #248073;background:white;border-radius:0 8px 8px 0}
main .practice-card .practice-links{display:flex;position:static;flex-wrap:wrap;gap:8px;margin:16px 0 0;max-width:100%;padding:0}
main .practice-card .practice-links a{display:inline-flex;position:static;align-items:center;box-sizing:border-box;max-width:100%;white-space:normal;scroll-margin-block:100px;min-height:44px;padding:9px 13px;font-size:15px;font-weight:650;text-decoration:underline;text-underline-offset:3px;border:1px solid #b7d6cf;border-radius:10px;background:#fff;color:#095950;line-height:1.5}
main .practice-card a:focus-visible{outline:3px solid #116e62;outline-offset:2px}
main .practice-card a:hover{background:#e3f3ee}
</style>"""

def require(ok,reason):
    if not ok: raise ValueError(reason)

def pathof(s):
    return unquote(urlsplit(unescape(s)).path) or '/'

def change(source,path,record,allowed,date):
    title,activity,check,targets=record
    require(targets and len({u for u,_ in targets})==len(targets),path)
    require(all(t in allowed and t!=path and label.strip() for t,label in targets),path)
    require(source.count('</main>')==source.count('</head>')==1 and 'practice-card' not in source,path)
    require(not re.search(r'<meta\b[^>]*\bnoindex\b',source,re.I),path)
    canonical=re.findall(r'<link\b(?=[^>]*\brel=["\x27]canonical["\x27])[^>]*?\bhref=["\x27]([^"\x27]+)',source,re.I)
    require(len(canonical)==1 and pathof(canonical[0])==path,(path,canonical))
    links=''.join(f'<a href="{quote(t)}">{escape(label)}</a>' for t,label in targets)
    card=('<section class="practice-card" aria-labelledby="practice-topic"><h2 id="practice-topic">'+
        escape(title)+'</h2><p>'+escape(activity)+'</p><p>'+escape(check)+
        '</p><div class="practice-links">'+links+'</div></section>')
    # Work examples belong after the introduction. Keep landing images and maps first.
    point=source.index('</main>')
    start=source.index('<main')
    if '커리큘럼' in path:
        hero=re.search(r'<header\b[^>]*>[\s\S]*?</header>',source[start:point])
        if hero and '<h1' in hero[0]:point=start+hero.end()
    elif path=='/':
        # Add a reading route after a complete section, outside any navigation or form.
        openings=list(re.finditer(r'<section\b[^>]*>|</section>',source[start:point]))
        depth=0
        for match in openings:
            depth+=(-1 if match[0]=='</section>' else 1)
            if depth==0 and '</h1>' in source[start:start+match.end()]:
                point=start+match.end()
                break
    out=(source[:point]+card+source[point:]).replace('</head>',CSS+'</head>',1)
    require(out.replace(CSS,'',1).replace(card,'',1)==source,path)
    def schema(m):
        def update(obj):
            if isinstance(obj,list):
                for x in obj:update(x)
            elif isinstance(obj,dict):
                if obj.get('@type') in ('WebPage','Article','CollectionPage','BlogPosting') and 'dateModified' in obj and pathof(str(obj.get('url') or obj.get('@id') or path))==path:obj['dateModified']=date
                if '@graph' in obj:update(obj['@graph'])
        data=json.loads(m[2])
        before=json.dumps(data)
        update(data)
        if before==json.dumps(data):return m[0]
        return m[1]+json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+m[3]
    out=re.sub(r'(<script\b[^>]*type=["\x27]application/ld\+json["\x27][^>]*>)([\s\S]*?)(</script>)',schema,out,flags=re.I)
    out=re.sub(r'(<meta\b[^>]*property="article:modified_time"[^>]*content=")[^"]+(")',lambda m:m[1]+date+m[2],out)
    return out

def apply(folder,host,config):
    require(host==config['host'],host)
    day=config['day'];rows=config['rows']
    xml=folder/'sitemap.xml'; raw=xml.read_bytes().decode('utf8')
    locs=[n.text for n in ET.fromstring(raw).findall('{*}url/{*}loc')]
    allowed={pathof(u) for u in locs}
    require(all(urlsplit(u).hostname==host for u in locs) and len(allowed)==len(locs) and rows.keys()<=allowed,rows.keys()-allowed)
    seen=set()
    def url(m):
        path=pathof(re.search(r'<loc>([^<]+)',m[0])[1])
        if path not in rows:return m[0]
        seen.add(path)
        if '<lastmod>' in m[0]:return re.sub('<lastmod>[^<]+</lastmod>',f'<lastmod>{day}</lastmod>',m[0])
        return m[0].replace('</loc>',f'</loc><lastmod>{day}</lastmod>')
    after=re.sub(r'<url\b[^>]*>[\s\S]*?</url>',url,raw)
    require(seen==rows.keys() and [n.text for n in ET.fromstring(after).findall('{*}url/{*}loc')]==locs,'sitemap')
    updates={}
    for p,row in rows.items():
        file=folder/p.lstrip('/')/'index.html'
        doc=file.read_bytes().decode('utf8')
        edited=change(doc,p,row,allowed,day)
        require(edited.count('id="practice-topic"')==1 and edited.count('<img')==doc.count('<img'),p)
        updates[file]=edited
    for f,s in updates.items():f.write_bytes(s.encode('utf8'))
    xml.write_bytes(after.encode('utf8'))
    print(f'{len(updates)} reviewed pages. {len(locs)} original sitemap locations retained.')

def publish(folder,host):
    apply(folder,host,json.loads(Path(__file__).with_name('practice.json').read_text(encoding='utf8')))
