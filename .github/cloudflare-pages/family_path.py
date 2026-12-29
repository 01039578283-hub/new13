"""Connect published guides and local practice pages, without generating routes."""
from pathlib import Path
from html import escape, unescape
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from collections import defaultdict
import json, re
from local_facts import dates

HERE = Path(__file__).parent
def load(filename):
    return json.loads((HERE/filename).read_text('utf-8-sig'))

PLANS = load('family-materials.json')
UNITS = {row['street']:row['unit'] for row in PLANS['address'].values()}
STREETS = re.compile('(?:'+'|'.join(r'\s+'.join(map(re.escape,row.split())) for row in UNITS)+r')(?![\d층호-]|\s*[층호])')
LINK = re.compile(r'<a\b[^>]*?\bhref=["\']([^"\']+)["\']',re.I)
PRACTICE = re.compile(r'(<p data-family-focus="practice"[^>]*>).*?(</p>)',re.S)
TAG = re.compile(r'<(?:style|script(?![^>]*application/ld\+json))\b[^>]*>.*?</(?:style|script)>|<[^>]+>',re.S|re.I)
META = re.compile(r'(<meta\b[^>]*(?:description|og:title|twitter:title)[^>]*\bcontent=")([^"]*)(")',re.I)

def units(s):
    def add(text):
        return STREETS.sub(lambda m:m[0]+UNITS[' '.join(m[0].split())],text)
    if not STREETS.search(s):
        return s
    # Leave media tags, text attributes, map payloads and executable scripts untouched.
    out=[]
    end=0
    for tag in TAG.finditer(s):
        out.append(add(s[end:tag.start()]))
        val=tag[0]
        if val[:5].lower()=='<meta':
            val=META.sub(lambda m:m[1]+add(m[2])+m[3],val)
        out.append(val)
        end=tag.end()
    return ''.join(out)+add(s[end:])

def link(p,label):
    return (f'<a href="{escape(p)}" style="display:inline-block;padding:8px 11px;'
            'border:1px solid #c3d7e3;border-radius:8px;background:#fff;color:#163e5e;'
            f'font-size:15px;font-weight:650;line-height:1.55;margin:3px 4px 3px 0">{escape(label)}</a>')

def block(title,content):
    return ('<section data-study-route="1" style="max-width:920px;margin:20px auto;padding:16px;'
            'box-sizing:border-box;text-align:left;line-height:1.65;color:#17324a;'
            'border:1px solid #d3e3eb;border-radius:14px;background:#f6fafc;overflow-wrap:anywhere">'
            f'<h2 style="font-size:19px;color:#17324a;margin:0 0 8px">{escape(title)}</h2>{content}</section>')

def apply(p,source,urls):
    text=units(source)
    index=PLANS['lessons'].get(p)
    choices=PLANS['links'].get(p,[])
    if index is None and not choices:
        return text
    # Keep every media element in place. Only update the existing exercise text.
    matches=list(PRACTICE.finditer(text))
    extra=''
    if index is not None:
        title,tip=PLANS['messages'][index]
        if len(matches)!=1:
            raise ValueError(('Exercise not found',p,len(matches)))
        text=PRACTICE.sub(lambda m:m[1]+'<b>'+escape(title)+'</b> '+escape(tip)+m[2],text)
    if not choices:
        return text
    used={unquote(urlsplit(unescape(h)).path) for h in LINK.findall(text)}
    used.add(p)
    groups=defaultdict(list)
    for q,label in choices:
        if q not in urls:
            raise ValueError(('Missing destination',p,q))
        if q in used:
            continue
        used.add(q)
        group=label.split(' ')[0] if len(choices)>7 else ''
        groups[group].append(link(q,label))
    if not groups:
        return text
    for group,items in groups.items():
        chunk=''.join(items)
        if group:
            chunk=(f'<details style="padding:5px 0"><summary style="cursor:pointer;font-weight:650">'
                   f'{escape(group)} 안내 {len(items)}건</summary>{chunk}</details>')
        extra+=chunk
    if matches and len(choices)<=2:
        def follow(m):
            return (m[0]+'<div data-study-route="1" style="margin:8px 0 14px">'
                    '<strong style="display:block;font-size:15px;color:#183754">함께 살펴볼 안내</strong>'+extra+'</div>')
        return PRACTICE.sub(follow,text)
    if text.count('</main>')!=1:
        raise ValueError(('Expected main',p))
    heading='시군구별 안내' if PLANS['site']==4 and p.startswith('/전국센터/') else '동네와 학년별로 살펴보기'
    note='아래에서 필요한 지역을 선택하세요.' if heading=='시군구별 안내' else '학습 준비를 위한 자료입니다. 실제 수업 가능 여부와 시간은 방문할 지점에 확인해 주세요.'
    return text.replace('</main>',block(heading,'<p style="margin:0 0 8px">'+note+'</p>'+extra)+'</main>',1)

def publish(output):
    sitemap=output/'sitemap.xml'
    raw=sitemap.read_text('utf-8')
    urls={unquote(urlsplit(el.text).path) for el in ET.fromstring(raw).findall('{*}url/{*}loc')}
    if not (set(PLANS['lessons']) | set(PLANS['links'])) <= urls:
        raise ValueError('Check course paths')
    changed=set()
    for p in urls:
        if not p.startswith('/') or '..' in p.split('/'):
            raise ValueError(p)
        file=output/p.lstrip('/')/'index.html'
        old=file.read_bytes().decode()
        current=apply(p,old,urls)
        if current!=old:
            changed.add(p)
            file.write_bytes(current.encode())
    updated=dates(raw,changed,PLANS['updated'])
    if re.findall(r'<loc>(.*?)</loc>',updated)!=re.findall(r'<loc>(.*?)</loc>',raw):
        raise ValueError('Published addresses changed')
    if updated!=raw:
        sitemap.write_bytes(updated.encode())
    print('Verified family reading paths:',len(changed))
