"""Publish the reviewed visit, topic and public-record notes in the initial HTML."""
from html import escape, unescape
from pathlib import Path
import json
import re

_TITLE = re.compile(r'(<title\b[^>]*>)(.*?)(</title>)', re.I | re.S)
_FIRST = re.compile(r'</h1\s*>',re.I)
_ART = re.compile(r'<meta\b(?=[^>]*(?:property|name)=["\'](?:og:title|twitter:title)["\'])[^>]*>',re.I)
_DATA = re.compile(r'(<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>)(.*?)(</script>)',re.S|re.I)

def set_title(raw, name):
    match = _TITLE.search(raw)
    assert match and name and len(name) <= 90
    old = unescape(match[2].strip())
    raw = raw[:match.start(2)] + escape(name) + raw[match.end(2):]
    def social(m):
        return re.sub(r'(\bcontent=)(["\'])(.*?)\2', lambda z:z[1]+z[2]+escape(name)+z[2],m[0],flags=re.S|re.I)
    raw = _ART.sub(social,raw)
    def structured(m):
        text = m[2]
        for ascii_only in (False,True):
            previous = json.dumps(old,ensure_ascii=ascii_only)
            if previous in text:
                text = text.replace(previous,json.dumps(name,ensure_ascii=ascii_only))
        return m[1]+text+m[3]
    return _DATA.sub(structured,raw)

def link(url, text, kind):
    assert url.startswith('/') and not url.startswith('//') and '..' not in url.split('/')
    return '<a data-place-link="'+kind+'" href="'+escape(url)+'" style="color:inherit;text-decoration:underline;text-underline-offset:3px;overflow-wrap:anywhere">'+escape(text)+'</a>'

def source(name):
    return ('<details data-place-source="address" style="margin:10px 0;font-size:14px;line-height:1.65;text-align:left">'
            '<summary style="cursor:pointer;padding:6px 0">학원 등록 정보를 찾는 방법</summary>'
            '<p style="margin:4px 0">2026년 12월 28일에 대조한 도로명과 건물번호 기준입니다. '
            '<a href="https://hakwon.neis.go.kr/" style="color:inherit;text-decoration:underline">나이스 학원·교습소 정보</a>에서 지역을 고르고 ‘'
            +escape(name)+'’을 검색하세요. 방문할 층과 수업 시간은 지점에 문의하세요.</p></details>')

class PlaceGuide:
    def __init__(self, data=None):
        db=data if data is not None else json.loads(Path(__file__).with_name('place-answers.json').read_bytes())
        self.words=db['words']
        self.paths=db['paths']
        self.hubs=db['hubs']
        self.revisions=db['revisions']
        self.paragraphs=db['paragraphs']

    def apply(self,path,raw):
        if path not in self.paths and path not in self.hubs:
            return raw
        assert 'data-place-guide=' not in raw,path
        if path in self.hubs:
            title,legal,refs=self.hubs[path]
            if title:
                raw=set_title(raw,title)
            block='<section data-place-guide="area" style="box-sizing:border-box;max-width:760px;margin:20px auto;padding:14px 18px;line-height:1.7;color:#1e4054;text-align:left;border:1px solid #d8e5eb;border-radius:13px;background:#f7fafb;word-break:keep-all">'
            block+='<h2 style="margin:0 0 6px;font-size:17px;color:inherit">출발 지역별 수업 안내</h2>'
            block+='<div style="display:flex;flex-wrap:wrap;gap:8px 18px;font-size:15px">'+''.join(link(q,l,'area') for q,l in refs)+'</div>'
            block+=(source(legal) if legal else '')+'</section>'
            j=raw.rfind('</main>')
            assert j>0,path
            return raw[:j]+block+raw[j:]
        name,hub,road,grade,second,other,dest,label,record,heading,body,title,prompt = [self.words[k] for k in self.paths[path]]
        for pair in self.revisions.get(path, []):
            before,after=(self.paragraphs[j] for j in pair)
            assert raw.count(before)==1,path
            raw=raw.replace(before,after,1)
        if title:
            raw=set_title(raw,title)
        raw=raw.replace('운천초 재학생이라면 영어 읽기와 수학 연산을 마친 뒤 각각 혼자 설명할 수 있는 내용 한 가지를 골라 보세요. 두 과목 중 어느 쪽에 질문 시간이 더 필요한가요?', '운천초 재학생이라면 영어 문장을 혼자 읽다가 멈춘 단어와 수학 풀이에서 도움받은 한 줄을 골라 보세요. 어떤 설명을 듣고 스스로 이어 갈 수 있었나요?')
        if name or second or prompt:
            where=_FIRST.search(raw)
            assert where,path
            line=[]
            if name and hub:line.append(link(hub,name,'location'))
            if road:line.append(escape(road))
            if grade:line.append(escape(grade))
            if second:line.append(link(second,other,'other'))
            item='<div data-place-guide="visit" style="margin:10px auto;max-width:780px;line-height:1.65;font-size:16px;word-break:keep-all;overflow-wrap:anywhere;letter-spacing:normal">'
            item+=' · '.join(line)
            if prompt:item+='<div style="font-weight:500;margin-top:5px">'+escape(prompt)+'</div>'
            item+='</div>'
            j=where.end()
            raw=raw[:j]+item+raw[j:]
        start=raw.index('<h2 ',raw.index('data-study-advice='))
        end=raw.index('<p data-family-focus=',start)
        card=raw[start:end]
        if heading:
            card,n=re.subn(r'(<h2 [^>]*>).*?</h2>',lambda m:m[1]+escape(heading)+'</h2>',card)
            assert n==1,path
            card,n=re.subn(r'(<p itemprop="text"[^>]*>).*?</p>',lambda m:m[1]+escape(body)+'</p>',card)
            assert n==1,path
        if record:card+=source(record)
        if dest:card+='<div style="padding:6px 0">'+link(dest,label,'related')+'</div>'
        return raw[:start]+card+raw[end:]
