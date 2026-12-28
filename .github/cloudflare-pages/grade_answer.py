"""Attach a visible, subject-specific answer inside the current consultation card."""
from pathlib import Path
from html import escape,unescape
from urllib.parse import unquote,urlsplit
from xml.etree import ElementTree as ET
import re,json
from course_scope import catalogue,describe,split,sibling

HERE=Path(__file__).parent
CARD=re.compile(r'<aside [^>]*data-study-advice="[^"]*"[^>]*>.*?</aside>',re.S)
LINE=re.compile(r'<p style="margin:10px 0;font-size:15px;color:#354e63">(.*?)</p>',re.S)
def load(name):
    return json.loads((HERE/name).read_text('utf-8-sig'))

def exercise(site,path,intent):
    stage,subject=split(intent)
    if site==0:
        if path.startswith('/center/') and not intent:
            return '평일 하교 시각과 귀가할 시각 사이에서 이동과 식사 시간을 빼 보세요. 두 과목을 같은 날 배울지 나눠서 배울지 판단하기 쉽습니다.'
        if path.startswith('/학년별학원/'):
            return '지난 학년의 마지막 평가에서 틀린 문제와 올해 첫 단원의 예제를 나란히 놓고, 공통으로 쓰인 개념을 찾아보세요.'
        if subject==('영어',):
            return '교과서에서 주어를 바꾼 문장을 한 줄 써 보세요. 뜻은 맞지만 어순이나 동사가 틀렸다면 그 답안을 상담 자료로 준비하세요.'
        if subject==('수학',):
            return '같은 단원의 기본 문제와 문장제를 한 개씩 풀어 보세요. 계산은 맞아도 식을 세우기 어렵다면 문제에서 빠뜨린 조건을 표시하세요.'
        return '최근 과제를 과목별로 한 장씩 고르고, 설명을 들은 뒤 혼자 고쳐 쓴 부분을 표시해 보세요. 다음 주에 먼저 복습할 과목을 정하는 데 도움이 됩니다.'
    if '내신' in path:
        return '시험 범위표에서 가장 걱정되는 단원을 학생이 고르게 하세요. 그 단원에서 혼자 풀어낸 문제도 한 개 찾아 함께 보여 주세요.'
    if subject==('수학',):
        return '“왜 틀렸어?” 대신 “어디까지는 혼자 풀 수 있었어?”라고 물어보세요. 다음 한 줄에 필요한 조건을 아이가 직접 찾을 때까지 기다려 주세요.'
    if subject==('영어',):
        return '해석을 바로 알려 주기 전에 아이가 이해한 단어끼리 묶게 해 보세요. 뜻이 연결되지 않는 부분을 함께 읽고 질문을 한 개만 남겨 보세요.'
    if stage.startswith('고'):
        return '공부 시간이 부족한 과목과 시작하기 두려운 과목을 구분해 보세요. 두 번째 과목은 오늘 끝낼 수 있는 가장 작은 과제부터 고릅니다.'
    return '오늘 도움 없이 해낸 부분을 아이가 먼저 설명하게 해 보세요. 다음에 직접 해 볼 일과 어른의 도움이 필요한 일을 한 가지씩 정합니다.'

class Register:
    def __init__(self):
        self.info=load('inquiry-topics.json')
        self.site=load('local_facts.json')['site']
        grades=load('course-grades.json')
        self.grades=grades.get('courses',grades)
        self.pool=catalogue(self.info) if self.site in (0,11) else None
    def revise(self,path,raw):
        key,num=self.info['routes'][path]
        area,name,hub=self.info['areas'][key]
        intent=self.info['topics'][num][4]
        rows=self.grades.get(name,[])
        label,value=describe(name,intent,rows)
        marker=raw.index('data-study-advice=')
        start=raw.rindex('<aside ',0,marker)
        card=CARD.match(raw,start)
        assert card and 'data-grade-source=' not in raw,path
        match=LINE.search(raw,card.start(),card.end())
        assert match,path
        prior=unescape(match[1])
        caution='현재 모집 여부와 가능한 요일은 상담할 때 확인하세요.'
        if '. ' in prior and ('학년' in prior or '학년표' in prior):
            suffix=prior.split('. ',1)[1]
            if '<' not in suffix and suffix and not re.search(r'국어 |수학 |영어 ',suffix):caution=suffix
        if '공통 학년' in label:
            caution='과목별 학년표를 대조한 결과입니다. 함께 들을 수 있는 요일은 따로 확인하세요.'
            if name in ('상현점','광장점','내발산점') and ('주말' in prior or '토요일' in prior):caution+=' '+prior.split('. ')[-1]
        elif '확인하기 어렵' in value:caution=''
        else:caution='지점 학년표 기준입니다. '+caution
        block='<section data-grade-source="register" style="margin:14px 0 4px;padding:12px 14px;background:#fff;border-left:3px solid '+escape(self.info['accent'])+';border-radius:6;text-align:left;line-height:1.6">'
        block+='<h3 style="font-size:16px;margin:0;color:#183048">'+escape(label)+'</h3>'
        block+='<p style="margin:4px 0;font-size:16px;color:#193149">'+escape(value)+'</p>'
        if caution:block+='<p style="margin:0;font-size:14px;color:#405369">'+escape(caution)+'</p>'
        block+='</section>'
        target=''
        if self.pool:
            target,topic=sibling(self.pool,path,key,intent)
            block+='<p style="margin:8px 0;font-size:15px"><b>가정에서 해 볼 일</b> '+escape(exercise(self.site,path,intent))+'</p>'
            if target:
                assert self.info['routes'][target][0]==key and target!=path
                block+='<a style="display:inline-block;padding:8px 14px 8px 0;text-decoration:underline;color:inherit" href="'+escape(target)+'">'+escape(area+' '+topic+' 안내')+'</a>'
        return raw[:match.start()]+block+raw[match.end():], (label,value,target)

def publish(output):
    from local_facts import dates
    from family_focus import Focus
    from place_guide import PlaceGuide
    places=PlaceGuide()
    config=Register()
    focus=Focus()
    files=[output/'sitemap.xml',*sorted((output/'sitemaps').glob('*.xml'))]
    paths=set(config.info['routes'])
    urls={unquote(urlsplit(el.text).path) for el in ET.fromstring(files[0].read_bytes()).findall('{*}url/{*}loc')}
    assert paths<=urls
    for path in sorted(paths):
        assert path.startswith('/') and '..' not in path.split('/')
        file=output/path.lstrip('/')/'index.html'
        raw=file.read_bytes().decode('utf8')
        revised,_=config.revise(path,raw)
        file.write_bytes(places.apply(path,focus.apply(path,revised)).encode())
    for path in places.hubs:
        assert path in urls and path not in paths and path.startswith('/') and '..' not in path.split('/')
        file=output/path.lstrip('/')/'index.html'
        file.write_bytes(places.apply(path,file.read_bytes().decode('utf8')).encode())
    paths.update(places.hubs)
    for f in files:
        raw=f.read_bytes().decode('utf8')
        new=dates(raw,paths,'2026-12-28')
        assert re.findall(r'<loc>([^<]*)</loc>',new)==re.findall(r'<loc>([^<]*)</loc>',raw)
        if new!=raw:f.write_bytes(new.encode())
    print('Checked grade guidance',len(paths))
    from study_paths import publish as publish_study_paths
    publish_study_paths(output)
