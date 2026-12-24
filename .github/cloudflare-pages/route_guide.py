"""Connect each area to existing guides and verified grade data."""
import json
import re
from collections import defaultdict
from html import escape, unescape
from pathlib import Path
from urllib.parse import unquote, urlsplit

HERE = Path(__file__).parent
ANCHOR = re.compile(r"""<a\b[^>]*?\bhref\s*=\s*["']([^"']+)["']""",re.I)
EDGES = re.compile(r'<!--.*?-->|<(script|template|style)\b[^>]*>.*?</\1\s*>|</(main|body)\s*>|<footer\b',re.I|re.S)
PROTECTED = re.compile(r'<(?:img|source|picture|video|iframe|input|form|button|textarea|map|canvas|h1|title|meta|link)\b[^>]*>|<script\b[^>]*>.*?</script>',re.I|re.S)

def data(name):
    return json.loads((HERE/name).read_text('utf8'))

def known_links(doc,host):
    for ref in ANCHOR.findall(doc):
        link=urlsplit(unescape(ref))
        if not link.netloc or link.hostname == host:
            yield unquote(link.path)

def tail(doc,block):
    slots={}
    for m in EDGES.finditer(doc):
        if m[2]:slots[m[2].lower()]=m.start()
        elif m[0].lower().startswith('<footer'):slots.setdefault('footer',m.start())
    pos=next(slots[x] for x in ('main','footer','body') if x in slots)
    return doc[:pos]+block+doc[pos:]

def link(href,label,color):
    return (f'<a data-branch-link="guide" href="{escape(href)}" style="display:inline-block;max-width:100%;'
            'box-sizing:border-box;border:1px solid #cedce4;border-radius:10px;padding:11px 14px;background:#fff;'
            f'color:{color};font-size:15px;font-weight:700;line-height:1.5;text-decoration:underline;text-underline-offset:3px">{escape(label)}</a>')

def panel(kind,heading,line,items,color):
    actions=''.join(link(h,l,color) for h,l in items)
    return (f'<section data-branch-guide="{kind}" style="box-sizing:border-box;width:min(100%,860px);margin:24px auto;padding:clamp(16px,3vw,26px);'
            'border-radius:16px;border:1px solid #d8e3ea;background:#f6f9fb;text-align:left;color:#183349;word-break:keep-all;overflow-wrap:anywhere">'
            f'<h2 style="margin:0 0 8px;color:{color};font-size:21px;line-height:1.4">{escape(heading)}</h2>'
            f'<p style="margin:0 0 14px;font-size:16px;line-height:1.65;color:#294352">{escape(line)}</p>'
            f'<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">{actions}</div></section>')

def build_index(info,config,courses,paths):
    branches=defaultdict(dict)
    articles={}
    groups=defaultdict(list)
    for path,(key,j) in info['routes'].items():
        town,branch,hub=info['areas'][key]
        intent=info['topics'][j][4]
        if not town or not hub or hub not in paths or branch not in courses:continue
        if intent not in config['topics']:continue
        grades={subject:span for subject,span,_ in courses[branch]}
        subjects=intent.split(' ')[-1].split('·')
        if not all(s in grades for s in subjects):continue
        if ' ' in intent and not all(intent[0] in grades[s] for s in subjects):continue
        assert path in paths
        groups[key,intent].append(path)
        articles[path]=(town,branch,hub,intent)
    for (key,intent),candidates in groups.items():
        destination=min(candidates,key=lambda p:(not p.startswith('/지점안내/'),p.count('/'),len(p),p))
        town,branch,hub,_=articles[destination]
        branches[hub].setdefault(town,{})[intent]=destination
    return branches,articles,groups

def revise(plan,source,path):
    config,info,courses,branches,articles,groups=plan
    if 'data-branch-guide=' in source:return source
    color=info['accent']
    site=config['site']
    doc=source
    seen=set(known_links(doc,courses['host']))
    if path=='/':
        choices=[(p,t)for p,t in config['guides'] if p not in seen]
        if choices:doc=tail(doc,panel('home',config['heading'],config['intro'],choices,color))
    elif path=='/지점안내/' and site==4:
        if 'id="regions"' in doc and 'id="branch-finder"' in doc:
            pos=doc.rindex('<section',0,doc.index('id="branch-finder"'))
            assert doc.index('id="branch-finder"')<doc.index('>',pos)
            shortcut=('<div data-branch-guide="region" style="margin:14px 0;display:flex;gap:10px;align-items:center;flex-wrap:wrap">'
                      +link('#regions','시·도별 지점 목록 바로 보기',color)+'<span>지역을 선택한 다음 가까운 지점을 찾아보세요.</span></div>')
            doc=doc[:pos]+shortcut+doc[pos:]
    elif path in branches:
        links=[]
        for town,subjects in sorted(branches[path].items()):
            for intent in config['topics']:
                p=subjects.get(intent)
                if p and p not in seen:
                    links.append((p,town+' '+intent+' 안내'))
        if links:
            branch=articles[links[0][0]][1]
            spans={s:label for s,label,_ in courses['courses'][branch]}
            grade=' / '.join(s+' '+spans[s] for s in ['영어','수학'] if s in spans)
            heading=branch+(' 선생님과 상담할 과목' if info['teacher'] else ' · 동네별 과목 안내')
            note='안내 학년 · '+grade+'. 희망 학년의 수업 시간과 모집 여부는 상담할 때 확인해 주세요.'
            doc=tail(doc,panel('subjects',heading,note,links,color))
    elif path in articles:
        town,branch,hub,intent=articles[path]
        key,idx=info['routes'][path]
        if hub not in seen or doc.count('data-study-advice=')!=1:raise ValueError(path)
        start=doc.index('data-study-advice=')
        stop=doc.index('</aside>',start)
        card=doc[start:stop]
        old=escape(info['topics'][idx][2])
        prefix='학년표 기준  '
        if old.startswith(prefix) and old in card:
            grade,_,rest=old[len(prefix):].partition('. ')
            if rest:
                message=rest
                if rest=='개설 여부와 잔여 자리는 상담 시 확인해 주세요.':
                    message=escape(config['condition'])
                    if path.startswith('/지점안내/') and site in (3,4,7,13):
                        message=rest
                card=card.replace(old,escape(branch)+' 안내 학년 · '+grade+'. '+message,1)
        choices=[]
        for dst in groups[key,intent]:
            if dst==path or dst in seen:continue
            if dst.startswith('/지점안내/'):label=branch+' '+intent+' 수강 안내'
            elif site==7:label=town+' '+intent+' 상담 준비'
            elif site==4 and '/고등학생학원/' in dst:label=town+' '+intent+' 학습 계획'
            else:label=town+' '+intent+' 학습 점검'
            choices.append((dst,label))
        for guide,label in config['guides']:
            if choices:break
            if guide in seen:continue
            if '영어' in label and '영어' not in intent:continue
            if any(s in label for s in ('수학','계산','함수','방정식','문장제','서술형')) and '수학'not in intent:continue
            if site==3 and '영어' not in intent:continue
            if site in (10,15) and '수학'not in intent:continue
            if any(g in label and g not in intent for g in ['초3','초4','초5','고1','중1','중2','중3']):continue
            if any(g in label and intent[:1]!=g[0] for g in ['초등','중학교','고등','고1','중1','중2','중3']):continue
            if site==8 and '입학' in label:continue
            if site==9 and '학습 습관' in label:continue
            choices.append((guide,label))
        if choices:
            card+='<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:12px">'+''.join(link(p,n,color)for p,n in choices[:2])+'</div>'
        doc=doc[:start]+card+doc[stop:]
        if site==10 and intent.endswith(('수학','영어')):
            irrelevant='<p class="ls-condition">고2 이상 과학은 화학만 가능합니다. 역사·한국사는 운영하지 않습니다.</p>'
            if irrelevant in doc and doc.count(irrelevant.split('>')[1].split('<')[0])>=3:
                doc=doc.replace(irrelevant,'',1)
        for a,b in config.get('reduce',[]):
            if a in doc:
                doc=re.sub(r'(<p(?:\s+[^>]*)?>)'+re.escape(a)+r'(</p>)',lambda m:m[1]+b+m[2],doc)
    return doc

def make_plan(paths):
    guide=data('route_guide.json')
    info=data('inquiry-topics.json')
    courses=data('course-grades.json')
    assert all(p in paths for p,t in guide['guides'])
    return guide,info,courses,*build_index(info,guide,courses['courses'],paths)

def publish(output,paths,review=None):
    plan=make_plan(paths)
    edited={}
    keys={'/'}|set(plan[3])|set(plan[4])
    if plan[0]['site']==4:keys.add('/지점안내/')
    for path in sorted(keys):
        file=output/path.lstrip('/')/'index.html'
        source=file.read_bytes().decode('utf8')
        doc=revise(plan,source,path)
        if doc==source:continue
        assert PROTECTED.findall(source)==PROTECTED.findall(doc),path
        assert len(doc.encode())<25*1024**2
        links=set(known_links(doc,plan[2]['host']))-set(known_links(source,plan[2]['host']))
        assert links-{''}<=paths,(path,links)
        if review:review(path,source,doc)
        edited[path]=sorted(links-{''})
        file.write_bytes(doc.encode('utf8'))
    assert '/' in edited and set(edited)&set(plan[4])
    print('Guides reviewed',len(keys),'updated',len(edited),'new destinations',sum(map(len,edited.values())))
    return edited
