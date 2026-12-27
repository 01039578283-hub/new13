"""Update the text of existing location pages after the verified public build."""
import json, re, sys, hashlib
from pathlib import Path
from html import escape, unescape
from urllib.parse import urlsplit, unquote
from xml.etree import ElementTree as ET

# Use the complete road address or its district, never a global replacement of 서구.
DIST = re.compile(r'(인천(?:광역시)?(?:\s*[·ㆍ/]\s*|\s+))서구(?=$|[ ,.:·ㆍ/|"\])<>]|의|에서|에|를|와|로|는)')
ADDRESS = re.compile(r'인천(?:광역시)?\s*서구\s*(?=중봉대로\s*588|새오개로|가정동|청라|신현동|루원시티)')
LOCATION = re.compile(r'("addressLocality"\s*:\s*")서구(")')
ADMIT = re.compile(r'(<p\b[^>]*>)([^<]{12,450})(</p>)')
IMAGE = re.compile(r'<(?:img|source|picture|iframe|video|input|form|textarea|button)\b[^>]*>', re.I)
POSITION = re.compile(r'<(?:img|image|picture|source|iframe|svg|video|figure|form|button|h1|h2|h3)\b', re.I)
LINK = re.compile(r'<a\b[^>]*?\bhref=["\']([^"\']+)["\']', re.I)
SENSITIVE = re.compile(r'<!--.*?-->|<(?:script|style|textarea|noscript)\b[^>]*>.*?</(?:script|style|textarea|noscript)>|<[^>]+>',re.S|re.I)
BASE = re.compile(r'(?:중봉대로\s*588|새오개로\s*11)')
WIRYE = re.compile(r'위례광장로\s*300\b')
CHAPTER = re.compile(r'<url\b[^>]*>.*?</url>',re.S)
SHORT = {
 '이미지는 그대로 읽을 수 있으며, 이미지를 누르면 확대됩니다. 작은 글씨는 확대 화면의 원본 크기로 확인하세요.':'작은 글씨는 이미지를 눌러 원본 크기로 읽으세요.',
 '방문 전 층·호실과 상담 가능 시간을 지점에 확인해 주세요.':'방문 전 층·호실을 살피고 상담 시간을 정하세요.',
 '동네 이름은 상담 대상 생활권이며, 방문할 건물과 층은 실제 지점 주소로 확인해 주세요.':'통학 지역과 수업 장소는 다를 수 있습니다. 방문할 때는 지점 주소를 이용하세요.',
 '지점별 수업 범위는 각 지점 안내에서, 학습코칭의 공통 원리와 과목별 점검 방법은 아래 안내에서 확인할 수 있습니다.':'수업 범위는 지점 안내에, 과목별 학습 방법은 아래에 정리했습니다.',
 '배울 내용과 확인 과제를 보고, 현재 수준에 맞는 공부 방법을 골라 보세요.':'배운 단원에서 혼자 풀 수 있는 과제부터 고르세요.',
 '이미지를 누르면 원본 크기로 확대해 작은 글씨를 읽을 수 있습니다. 공통 수업 안내이며, 실제 과목·학년·시간은 지점 정보와 함께 확인해 주세요.':'누르면 원본 크기로 열립니다. 공통 안내 이미지이므로 과목·학년·시간은 지점별로 다를 수 있습니다.',
 '지금의 공부 고민과 연결되는 글을 읽고, 직접 해 볼 일과 상담에서 확인할 질문을 준비해 보세요.':'지금 필요한 글을 골라 오늘 해 볼 일과 상담 질문을 하나씩 적어 보세요.',
 '학습 중점과 확인 과제를 읽고 학생의 학교 범위와 현재 이해에 맞게 계획해 보세요.':'학교 진도와 맞는 과제에서 혼자 풀기 어려운 부분을 찾으세요.',
 '학습 순서와 확인 과제, 기초·표준·심화 예시를 살펴보고 학교 진도와 상담 질문에 연결해 보세요.':'기초·표준·심화 예시 중 학교 진도에 맞는 과제를 고르세요.',
 '학습 예시와 지점의 개설 수업은 다를 수 있으므로 수강 조건도 함께 확인하세요.':'학습 예시는 실제 개설 과정과 다를 수 있습니다.',
 '실제 반 편성·모집 여부·수업 시간은 상담에서 확인해 주세요.':'반 편성과 모집 일정, 수업 시간은 지점에 문의하세요.',
 '표의 학년 범위는 과목마다 다릅니다. 표시가 없는 학년을 자동으로 수강 가능하다고 해석하지 말고, 위 별도 조건도 함께 확인하세요.':'학년과 수강 조건은 과목마다 다릅니다. 표에 없는 학년은 별도 문의가 필요합니다.',
 '지점 직통 전화가 아닌 공통 상담 번호입니다. 방문 시간과 현재 수강 조건은 상담에서 확인해 주세요.':'공통 상담 번호입니다. 지점명과 희망 방문 시간을 알려 주세요.',
 '안내에 없는 학년은 수강 가능 여부를 확인해 주세요. 아래 학년은 현재 모집 중인 시간표를 뜻하지 않습니다.':'안내 학년과 현재 모집은 다를 수 있습니다. 표에 없는 학년은 지점에 문의하세요.',
 '계획·복습·상담의 질문을 정리하고, 학년과 과목에 맞는 학습 중점을 확인해 보세요.':'학년과 과목에 맞춰 복습할 내용과 상담 질문을 나눠 보세요.',
 '담당 과목·학년·시간표와 방문 주소는 지점 상담에서 확인해 주세요.':'담당 과목과 학년별 시간표는 변동될 수 있습니다.',
}
FOCUS={
 '하계점':'하계중학교 바로 옆에 있습니다. 중1~중3은 영어와 수학을 안내합니다.',
 '명일점':'중1~중3은 국어·영어·수학 모두 안내 대상입니다. 세 과목의 수업 요일은 개별 상담이 필요합니다.',
 '상현점':'고등 수학 안내 대상은 고1·고2입니다. 고3 과정은 별도 문의가 필요합니다.',
 '청라점':'중1~중3 국어·영어·수학을 안내합니다. 희망 과목과 요일을 각각 적어 주세요.',
 '갈매점':'고등 수학은 고1~고3이 안내 대상입니다. 학교 시험과 모의고사에서 막힌 문제를 하나씩 골라 오세요.',
 '송파위례점':'초등 영어·수학 안내 범위는 초4~초6입니다. 성남 위례점과 학년 범위가 다릅니다.',
 '위례점':'초등 영어·수학은 초3~초6을 안내합니다. 서울 송파위례점과 시작 학년이 다릅니다.',
}
# Advice covers a student's preparation, not a timetable or a claim about an individual school.
STUDY={
 '하계점':'수업이 끝나는 시각과 하계중 옆 건물까지 이동하는 시간을 먼저 적으세요. 첫 수업 전에 식사와 숙제에 쓸 시간도 남는지 살펴보세요.',
 '명일점':'학교 시험 범위표를 과목별로 펼치고, 암기가 끝난 부분과 답을 직접 써 봐야 하는 부분을 표시하세요. 수행평가가 빠른 과목부터 연습 날짜를 잡으세요.',
 '상현점':'고등 수학 문제에서 주어진 조건을 식으로 옮긴 줄을 표시하세요. 풀이가 막혔다면 첫 식을 고를 때와 식을 변형할 때 중 어느 쪽에 시간이 걸렸는지 구별해 보세요.',
 '청라점':'중간고사 범위와 수행평가 제출일을 한 주 단위로 적으세요. 같은 주에 과제가 두 개라면, 도움 없이 끝낼 수 있는 분량을 먼저 정하면 상담할 과목이 분명해집니다.',
 '갈매점':'내신과 모의고사에서 틀린 수학 문제를 하나씩 골라 첫 식을 가리고 다시 써 보세요. 두 문제 모두 식을 고르기 어렵다면 시간을 재기 전에 조건을 해석하는 연습부터 시작하세요.',
}
# Site-specific purposes for the two routes. Keep the admission page factual.
ANGLE = {
0:'처음 상담할 때는 최근 답안에서 혼자 푼 부분과 도움을 받은 부분의 경계를 한 줄로 표시해 보세요.',
1:'시험일까지 남은 날을 달력에 표시하고 첫 복습과 다시 풀 날짜를 다른 날로 잡으세요.',
2:'일주일 뒤에도 같은 순서로 풀 수 있는지, 해설을 덮고 첫 단계만 말로 설명해 보세요.',
3:'도움을 받기 전과 후의 풀이를 한 장에 놓고 어느 질문이 실마리가 됐는지 표시하세요.',
4:'등록 전에는 수업을 마친 날 받을 과제와 다음 시간에 피드백을 받는 방식을 함께 물어보세요.',
5:'교과서 예제와 처음 보는 응용 문제에 공통으로 쓰인 조건을 찾아 한 줄로 적어 보세요.',
6:'이번 주에 혼자 끝낸 분량과 도움이 필요했던 분량을 나눠 적으면 무리 없는 수업 횟수를 상담하기 쉽습니다.',
7:'요일별 귀가 시간과 과제 시작 시간을 나란히 적어 가장 자주 미뤄지는 요일을 찾으세요.',
8:'답은 맞았지만 풀이 점수를 잃었다면 선생님이 표시한 줄과 빠진 근거를 함께 가져오세요.',
9:'어느 단계에서 어떤 설명이 필요했는지 적고, 선생님 소개에서 그 부분을 지도하는 방법을 비교해 보세요.',
10:'영어와 수학의 과제를 끝내는 데 드는 시간을 따로 재면 두 과목을 같은 날 공부해도 될지 판단하기 쉽습니다.',
11:'상담 전 실제로 막힌 한 문제를 골라 읽을 때, 식을 쓸 때, 계산할 때 중 언제 멈췄는지 표시하세요.',
12:'숫자를 가린 채 문제에서 구하려는 값과 처음 주어진 정보를 말로 설명해 보세요.',
13:'여럿이 함께 공부할 때 내가 쓴 풀이의 어느 부분까지 개별로 설명을 받을 수 있는지 물어보세요.',
14:'국어 지문 읽기, 영어 단어 복습, 수학 재풀이 중 다른 과목에 밀린 과제가 있는지 시간표에서 찾아보세요.',
15:'서로 다른 날에 작성한 풀이 두 개를 비교해 다시 틀린 단계만 다음 복습 과제로 남기세요.',
}
def study_task(site, name, path):
    title=path.replace('/','')
    if '영어' in title and '수학' not in title:
        task='모르는 단어에 동그라미를 치고, 뜻을 알면서도 해석이 어려운 문장에는 주어와 동사를 표시하세요.'
    elif '수학' in title and '영어' not in title:
        task=('학교 시험과 모의고사에서 처음 식을 잘못 세운 문제를 하나씩 고르세요. 조건과 식을 선으로 이어 보면 놓친 정보가 보입니다.'
              if ('고등'in title or '고1'in title or '고2'in title) else '서술형 답안의 각 식 옆에 사용한 조건을 써 보세요. 근거를 쓰기 어려운 줄이 질문할 부분입니다.')
    elif '국영수'in title:
        task='국어는 지문 근거, 영어는 문장 구조, 수학은 첫 식을 기준으로 최근 답안을 세 칸에 정리해 보세요.'
    else:task=STUDY[name]
    if site==11:task='교과서 예제를 해설 없이 풀고 풀이가 멈춘 줄에 표시하세요. 식을 고르기 전이라면 주어진 정보와 구할 값을 다시 나눠 보세요.' if '수학' in title else task
    if site==13 and name=='갈매점':task=STUDY[name]
    if site in (11,12,13,15,8) and '영어'in title and '수학' not in title:
        return name+' 영어 상담에는 채점한 지문과 다시 쓴 해석을 한 장씩 준비해 보세요. '+task
    return task+' '+ANGLE[site]


def label(path, name):
    if name=='위례점':return '서울 송파구 아이온스퀘어의 송파위례점'
    if name=='송파위례점':return '성남시 중앙타워의 위례점'
    bits=path.strip('/').split('/')
    return (' · '.join(bits[3:]) if bits[0]=='지점안내' else bits[-1]+' '+bits[-2])+' 안내'

def grades(row,path):
    suffix='/'.join(path.strip('/').split('/')[3:])
    names=['국어','영어','수학'] if '국영수' in suffix else ['영어','수학'] if any(v in suffix for v in ('영수','영어수학')) else [s for s in ('영어','수학','국어')if s in suffix]
    stage=re.search(r'([초중고])([1-6]|등|학생)',suffix)
    if not names or not stage:return ''
    out=[]
    for s in names:
        levels=[g for g in row['grades'][s] if g.startswith(stage[1]) and (not stage[2].isdigit() or g==stage[0])]
        if not levels:continue
        result='·'.join(levels)
        if len(levels)>=3 and list(map(lambda z:int(z[1]),levels))==list(range(int(levels[0][1]),int(levels[-1][1])+1)):
            result=levels[0]+'~'+levels[-1]
        out.append(s+' '+result)
    if len(out)!=len(names):return ''
    return ' / '.join(out)



def geography(source, path):
    """Keep paths, map targets, images and non-address contact fields byte-identical."""
    target_w = bool(WIRYE.search(source) and ('위례점/' in path or '위례' in path or '창곡' in path)
                    and '송파위례점/' not in path and '위례창곡점/' not in path)
    target_c = ('인천' in source and '서구' in source and
                (BASE.search(source) or any(z in path for z in ('인천','청라','가정동','신현동','루원시티'))))
    if not target_c and not target_w and not ('서구' in source and '인천' in source):return source
    def words(s):
        if '서구' in s and '인천' in s:
            s=ADDRESS.sub(lambda m:m[0].replace('서구','서해구'),s)
            if target_c and not ('검단' in s or 'http' in s or '/' in s and '인천/' in s):
                s=DIST.sub(r'\1서해구',s)
            s=re.sub(r'인천\s*·\s*서구(?=\s*·?\s*(?:청라|신현|가정동|루원))','인천 · 서해구',s)
        if target_w:
            s=re.sub(r'서울(?:특별시)?[ ·]+송파구(?=\s*(?:[·/]|$|위례|지점안내))','경기 성남시 수정구',s)
            s=s.replace('같은 송파구의 다른 지점','송파구의 다른 지점')
        return s
    def record(match):
        block=match[0]
        if not ('서구' in block and ('인천'in block or target_c) or target_w and '송파구' in block):return block
        def transform(v):
            if isinstance(v,dict):
                street=v.get('streetAddress','')
                if isinstance(street,str):
                    if WIRYE.search(street) and '성남' in street and v.get('addressLocality')=='송파구':
                        v.update(addressRegion='경기',addressLocality='성남시 수정구')
                    if BASE.search(street)and '인천'in street and v.get('addressLocality')=='서구':v['addressLocality']='서해구'
                for k in v:
                    if k not in ('url','image','@id','item','contentUrl','thumbnailUrl','sameAs','logo','hasMap','identifier'):
                        v[k]=transform(v[k])
                return v
            if isinstance(v,list):return list(map(transform,v))
            if isinstance(v,str) and not v.startswith(('http','/','#')):return words(v)
            return v
        a=block.index('>')+1;b=block.rindex('</');raw=block[a:b];data=json.loads(raw)
        after=transform(data)
        if json.loads(raw)==after:return block
        return block[:a]+json.dumps(after,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+block[b:]
    pieces=[];end=0
    for m in SENSITIVE.finditer(source):
        pieces.append(words(source[end:m.start()]));tag=m[0]
        if tag.startswith('<script')and 'application/ld+json' in tag[:190]:tag=record(m)
        elif tag.startswith('<meta ') and any(s in tag for s in ('description','og:title','twitter:title')):
            tag=re.sub(r'content="([^"]*)"',lambda q:'content="'+words(q[1])+'"',tag)
        elif tag.startswith(('<a ', '<img ', '<button ', '<iframe ')) and '인천 서구' in tag:
            tag=re.sub(r'(?:alt|aria-label|title)="[^"]*"',lambda x:ADDRESS.sub(lambda y:y[0].replace('서구','서해구'),x[0]),tag)
        pieces.append(tag);end=m.end()
    return ''.join(pieces)+words(source[end:])

def plain(s):
    return ' '.join(unescape(re.sub(r'<[^>]+>',' ',s)).split())

def prepare(plan):
    plan['by_path']={v:k for k,v in plan['hubs'].items()}
    return plan

def revise(s,path,plan):
    site=plan['site'];parts=path.strip('/').split('/')
    hub=plan['by_path'].get(path)
    sample=plan['samples'].get(path)
    alt=plan['study'].get(path)
    sub=parts[2] if len(parts)>=4 and parts[0]=='지점안내' else None
    branch=hub or sample or alt or sub
    old=s;s=geography(s,path)
    def finish(doc):
        if doc!=old:
            assert [ADDRESS.sub(lambda m:m[0].replace('서구','서해구'),v) for v in IMAGE.findall(old)]==IMAGE.findall(doc) or [ADDRESS.sub(lambda m:m[0].replace('서구','서해구'),v) for v in IMAGE.findall(old)]==[ADDRESS.sub(lambda m:m[0].replace('서구','서해구'),v) for v in IMAGE.findall(doc)],path
            assert POSITION.findall(old)==POSITION.findall(doc),path
            # Existing navigation and every form action stay intact.
            earlier=LINK.findall(old);now=iter(LINK.findall(doc))
            assert all(x in now for x in earlier),path
        return doc
    loc=parts[0] in ('지점안내','전국센터','전국학원','과목별학원')
    if not (loc or hub or alt or sample) or 'data-center-facts=' in s:return finish(s)
    si=s.find('<main');ei=s.rfind('</main>')
    if si<0 or ei<=si:return finish(s)
    main=s[si:ei];changed=False
    if site!=0 or branch in FOCUS or any(b in path for b in ('반여동','가경동','다산동','중계동')):
        for f,t in SHORT.items():
            if f in main:main=main.replace('>'+f+'<','>'+t+'<')
    if site==0 and branch not in FOCUS and not any(z in path for z in ('반여동','가경동','다산동','중계동')):return finish(s[:si]+main+s[ei:])
    if not branch or branch not in plan['centers']:return finish(s[:si]+main+s[ei:])
    row=plan['centers'][branch]
    addr=row['address'];anchor='';focus=branch in FOCUS
    same=addr.replace(' ','')in main.replace(' ','')
    if branch=='청라점':addr='인천 서해구 중봉대로 588 청라센트럴프라자 609호'
    if not same and not focus:return finish(s[:si]+main+s[ei:])
    # On a teacher page preserve the introduction, photo notice and all biographies.
    teacher=parts[0]=='선생님찾기'
    if teacher and not focus:return finish(s[:si]+main+s[ei:])
    if parts[0]=='지점안내' and not hub and not sub:return finish(s[:si]+main+s[ei:])
    if hub and branch in plan['links']:
        dest=plan['links'][branch]
        if not any(unquote(v.split('#')[0])==dest for v in LINK.findall(main)):
            anchor='<a href="'+escape(dest,quote=True)+'" style="display:inline-block;max-width:100%;padding:7px 0;color:inherit;text-decoration:underline;text-underline-offset:3px;font-weight:700">'+escape(label(dest,branch))+' →</a>'
    if alt and branch in plan['links']:
        dest=plan['links'][branch]
        if dest!=path and not any(unquote(v.split('#')[0])==dest for v in LINK.findall(main)):
            anchor='<a href="'+escape(dest,quote=True)+'" style="display:inline-block;padding:7px 0;color:inherit;text-decoration:underline">'+escape(branch+' · '+label(dest,branch))+' →</a>'
    if branch=='하계점' and '4층' not in addr:addr=addr.replace('401호','4층 401호')
    public_name=branch
    if sample or hub:
        verified_name=re.search(r'와와학습코칭(?:센터|학원)\s?'+re.escape(branch),s)
        if verified_name:public_name=verified_name[0]
    g=grades(row,path)
    if not focus and not g and not hub:return finish(s[:si]+main+s[ei:])
    h=re.search(r'</h1\s*>',main)
    if not h:return finish(s[:si]+main+s[ei:])
    intro=main[h.end():h.end()+2200]
    first=next((m for m in ADMIT.finditer(intro)if not re.search('kicker|eyebrow|number|date|stamp|media-|fee-|ls-condition|^<p[^>]*(?:notice|warning)',m[1]) and len(m[2])>=27),None)
    info=''
    if hub and focus:
        info=public_name+' · '+addr+'. '+FOCUS[branch]
        if site in (1,2,3,5,7,8,10,11,13,14,15) and branch not in ('위례점','송파위례점'):info+=' '+ANGLE[site]
    elif alt and branch in STUDY:
        info=study_task(site,branch,path)
    elif sub and g and (sample or (site not in (3,5,10) and first and ('확인' in first[2] or '상담' in first[2]))):
        info=public_name+' · '+g+' · '+addr
        if branch=='하계점':info=public_name+' · '+g+' · 하계중학교 옆 '+addr
        if branch=='위례점':info=public_name+' · '+g+' · '+addr
    elif sub and sample:
        info=public_name+' · '+addr+'. '+FOCUS[branch]
    elif hub and first and not teacher and '확인' in first[2] and '주소' not in first[2] and len(first[2])<100:
        info=branch+' 방문 위치는 '+addr+'입니다.'
    elif sample and site==9:info=branch+' · '+addr+'. '+ANGLE[9]
    elif sample:info=public_name+' · '+addr+'. '+FOCUS[branch]
    if sample and info and info[-1] not in '.?!':info+='.'
    if sample and not alt and site not in (1,10,15) and not info.endswith(ANGLE[site]):info+=' '+ANGLE[site]
    if not info and not anchor:return finish(s[:si]+main+s[ei:])
    if first and first.start()<450 and not re.search(r'<(?:img|a |section|nav|dl|button|table|picture|aside|h2)\b',intro[:first.start()]):
        before=first[2].strip();ok=not teacher and not re.search(r'미기재|모집하지|문의가 필요|미개설|제한|불가|수강 불|안내되지|모집 중단|오류|주소가 다|변경 예정|교습비는',before)
        # Keep distinct advice or qualifications that are not repeated in the replacement.
        if not focus and not ok:return finish(s[:si]+main+s[ei:])
        if not focus and any(z in before for z in ('~','–','학년은','교습','내신','“','‘','시간표')):return finish(s[:si]+main+s[ei:])
        if not focus and site in (2,8,12,15) and not hub:return finish(s[:si]+main+s[ei:])
        if not focus and hub and len(before)>70:return finish(s[:si]+main+s[ei:])
        if ok and info and (hub or sub or alt) and not any(z in first[1] for z in ('availability','teacher-','fee','course-note','condition')):
            body=escape(info)
            if hub and site in (1,4,12) and len(before)<190 and '과목별' not in before and branch not in before:body+=' '+before
            if branch=='상현점' and g and '고' in g and '고3' not in g and '고3'not in body:body+=('' if body.endswith('.') else '.')+' 고3 과정은 지점에 별도로 문의하세요.'
            if site==1 and sample and branch=='명일점' and '국영수'in path and '중등'in path:body+=' 수행평가 제출일을 나란히 적고 복습 일정을 정해 보세요.'
            if site==15 and sample and branch=='갈매점' and '고1'in path:body+=' 처음 식을 세운 이유를 한 줄로 적은 고1 답안을 지참하세요.'
            repl=first[1][:-1]+' data-center-facts="lead">'+body+('<br>'+anchor if anchor else '')+'</p>'
            u=h.end()+first.start();v=h.end()+first.end()
            main=main[:u]+repl+main[v:];changed=True
    if not changed and (focus and (hub or alt or sample or anchor)):
        infohtml=escape(info)
        if teacher and branch=='송파위례점':
            main=main.replace('방문 위치는 지점명을 알려 상담에서 확인해 주세요.','방문 전 아이온스퀘어 8층 816호를 찾아주세요.')
        if site==10 and sample and '청라점'==branch:infohtml='국어도 필요하다면 청라점의 중1~중3 국어 안내를 함께 살펴보세요.'
        if site==10 and sample and branch not in ('청라점','하계점'):infohtml=''
        if not infohtml and not anchor:return finish(s[:si]+main+s[ei:])
        line='<p data-center-facts="visit" style="max-width:68ch;line-height:1.65;word-break:keep-all;overflow-wrap:anywhere">'+infohtml+('<br>'if infohtml and anchor else '')+anchor+'</p>'
        main=main[:h.end()]+line+main[h.end():]
    return finish(s[:si]+main+s[ei:])

def dates(raw,changes,day):
    def update(m):
        path=unquote(urlsplit(unescape(re.search(r'<loc>([^<]+)',m[0])[1])).path)
        if path not in changes:return m[0]
        if '<lastmod>' in m[0]:
            return re.sub(r'<lastmod>[^<]*</lastmod>',f'<lastmod>{day}</lastmod>',m[0])
        return m[0].replace('</loc>',f'<lastmod>{day}</lastmod></loc>')
    return CHAPTER.sub(update,raw)

def publish(output,host):
    plan=prepare(json.loads(Path(__file__).with_suffix('.json').read_text('utf8')))
    assert plan['host']==host
    xml=output/'sitemap.xml';raw=xml.read_bytes().decode('utf8')
    urls=[u.text for u in ET.fromstring(raw).findall('{*}url/{*}loc')]
    paths={unquote(urlsplit(u).path)for u in urls}
    assert len(paths)==len(urls) and all(urlsplit(u).hostname==host for u in urls)
    assert set(plan['links'].values())|set(plan['study'])|set(plan['hubs'].values())<=paths
    changes=set()
    for path in sorted(paths):
        assert path.startswith('/') and '..' not in path.split('/')
        file=output/path.lstrip('/')/'index.html'
        src=file.read_bytes().decode('utf8')
        updated=revise(src,path,plan)
        if src!=updated:
            assert len(updated.encode())<25*1024**2
            file.write_bytes(updated.encode('utf8'));changes.add(path)
    assert changes
    from visit import run as branch_questions
    changes.update(branch_questions(output,host))
    result=dates(raw,changes,plan['day'])
    from route_guide import publish as connect
    guides=connect(output,paths)
    result=dates(result,guides,'2026-12-24')
    from family_answers import publish as family_answers
    reviewed=family_answers(output,paths)
    result=dates(result,reviewed,'2026-12-24')
    from visit_details import publish as add_locations
    locations=add_locations(output,paths)
    result=dates(result,locations,'2026-12-27')
    assert [u.text for u in ET.fromstring(result).findall('{*}url/{*}loc')]==urls
    xml.write_bytes(result.encode('utf8'))
    print('Local facts reviewed',len(paths),'edited',len(changes))

if __name__=='__main__':publish(Path(sys.argv[1]),sys.argv[2])
