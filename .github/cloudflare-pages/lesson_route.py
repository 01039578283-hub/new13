"""Render the existing neighborhood/grade routes, without creating new offerings."""
from html import escape, unescape
from pathlib import Path
from xml.etree import ElementTree as ET
from urllib.parse import urlsplit,unquote
import json,re

HERE=Path(__file__).parent
def read(name):
    return json.loads((HERE/name).read_text('utf8'))

# A question for the family, never a claim about a particular school's instruction.
TASKS={
 '초등 수학':('문장제의 구할 값과 주어진 수에 서로 다른 표시를 해 보세요.', '식은 맞지만 답이 다른 문제에서 계산이 처음 달라진 줄을 찾아보세요.'),
 '중등 수학':('내신 서술형 답안에서 점수를 잃은 줄을 찾고, 생략한 계산이나 이유를 보충해 보세요.', '학교 시험 범위표와 오답을 대조해 개념을 몰랐던 문제와 계산을 놓친 문제를 나눠 보세요.'),
 '고등 수학':('내신 시험과 모의고사에서 같은 단원의 오답을 하나씩 골라 첫 식을 세우는 데 걸린 시간을 비교하세요.', '내신 서술형에서 감점된 풀이에 빠진 조건을 적고, 풀이 시간이 길었던 문제와 구분해 보세요.'),
 '초등 영어':('아이가 소리 내어 읽을 수 있는 문장과 뜻까지 설명할 수 있는 문장을 나눠 보세요.', '그림 없이 읽을 때 멈춘 단어를 표시하고 소리를 들은 뒤 다시 읽어 보세요.'),
 '중등 영어':('내신 범위의 교과서 문장 하나를 골라 주어나 시제를 바꿔 쓰고 원문과 비교해 보세요.', '내신 서술형 답안에서 단어 선택과 어순 중 무엇 때문에 감점됐는지 표시하세요.'),
 '고등 영어':('학교 내신 지문과 모의고사 지문에서 답의 근거를 찾는 데 걸린 시간을 비교해 보세요.', '내신 시험에서 해석은 했지만 답을 고르지 못한 지문에 정답과 오답의 근거를 각각 표시하세요.'),
 '초등 영어·수학':('영어 읽기와 수학 연산을 마친 뒤 각각 혼자 설명할 수 있는 내용 한 가지를 골라 보세요.',),
 '중등 영어·수학':('내신을 준비할 때 영어 영작과 수학 서술형 중 어느 쪽에 복습 시간이 더 필요한지 기록해 보세요.',),
 '고등 영어·수학':('내신 대비가 급한 과목과 모의고사에서 시간이 부족한 과목을 구분하고 영어·수학 중 먼저 보완할 자료를 고르세요.',),
 '초등':('읽기와 계산 중 어느 활동에서 먼저 도움을 요청하는지 기록하세요.',),
 '중등':('학교 평가 계획표에서 수행평가와 내신 시험이 겹치는 주를 표시하고 과목별 준비량을 정하세요.',),
 '고등':('이번 내신 시험 범위와 최근 모의고사 오답이 겹치는 단원을 먼저 골라 보세요.',),
 '수학':('혼자 식을 세운 문제와 예시 풀이가 있어야 풀린 문제를 나눠 보세요.',),
 '영어':('단어를 몰라 읽지 못한 문장과 단어를 알아도 해석이 되지 않은 문장을 나눠 보세요.',),
 '영어·수학':('영어 지문 하나와 수학 문제 하나를 스스로 끝내는 데 걸린 시간을 따로 적어 보세요.',),
 '국어·영어·수학':('국어와 영어는 근거를 찾지 못한 지문, 수학은 풀이를 시작하지 못한 문제를 한 장씩 골라 보세요.',),
 '':('학교가 끝나는 시각부터 다음 일정까지 실제로 비는 시간을 요일별로 적어 보세요.',)
}

def apply_example(intent, topic, mode):
    if intent.endswith('수학') and '영어' not in intent:
        for term,example in [
            ('수열','수열 문제라면 첫 세 항을 직접 쓰고, 앞 항과 다음 항을 잇는 규칙을 식 옆에 적어 보세요.'),
            ('도형','도형 문제라면 그림에 주어진 조건을 표시하고 보조선을 그은 이유를 한 문장으로 설명해 보세요.'),
            ('함수','함수 문제라면 식을 그래프로 바꿀 때 놓친 조건을 표시하고, 그래프에서 읽은 값을 원래 식에 대입해 보세요.'),
            ('부호','부호 실수가 있었다면 괄호를 풀기 전과 후를 두 줄로 나누고 같은 수를 대입해 비교해 보세요.'),
            ('확률','확률 문제라면 가능한 경우를 직접 나열한 뒤 빠지거나 두 번 센 경우가 있는지 표시해 보세요.'),
            ('분수','분수 문제라면 먼저 크기를 그림으로 비교한 뒤 계산 결과와 맞는지 살펴보세요.'),
            ('방정식','방정식을 푼 뒤 구한 값이 처음 문장의 조건까지 만족하는지 확인해 보세요.')]:
            if term in topic:return example
    if intent.endswith('영어'):
        for term,example in [
            ('어순','기억나는 단어만 적고 문장을 다시 만든 뒤 원문과 달라진 단어 순서를 확인해 보세요.'),
            ('빈칸','빈칸 양쪽 문장에서 선택지 하나를 제외할 수 있는 근거에 밑줄을 그어 보세요.'),
            ('시제','문장의 시간 표현만 바꿔 쓴 뒤 동사에서 바뀌어야 하는 부분에 표시해 보세요.')]:
            if term in topic:return example
    options=TASKS[intent]
    return options[mode % len(options)]

def material(intent, is_fee, is_branch):
    if not is_branch:
        return ('준비한 자료를 혼자 복습할 때 걸린 시간까지 적으면 주당 수업 횟수를 비교하기 쉽습니다.' if is_fee else
                '같은 자료를 두고 학생이 먼저 설명하는지, 틀린 이유를 선생님이 어떻게 확인하는지 물어보세요.')
    if is_fee:
        if '영어·수학'in intent:return '두 과목을 같은 날 배울 때와 다른 날 배울 때의 귀가 시각과 월 총비용을 각각 물어보세요.'
        if '고등' in intent:return '시험 기간과 평소의 하교 시각을 나눠 적고, 수업 후 오답을 다시 풀 시간이 남는지 계산하세요.'
        if '중등' in intent:return '수행평가가 있는 주에도 복습이 가능한지, 수업이 끝나고 집에 도착할 시각을 기준으로 비교하세요.'
        return '하교 후 이동 시간과 식사 시간을 빼고, 과제까지 마칠 수 있는 요일을 골라 보세요.'
    if '영어·수학'in intent:return '영어와 수학에서 각각 어느 부분까지 개별 설명을 받을 수 있는지, 한 과목만 선택할 수 있는지 물어보세요.'
    if '수학'in intent:return '학생이 같은 유형을 혼자 다시 풀었을 때 누구에게 어떤 피드백을 받을 수 있는지 물어보세요.'
    if '영어'in intent:return '고쳐 쓴 문장이나 다시 읽은 지문에 대해 어떤 피드백을 받는지 물어보세요.'
    return '학생이 바로 질문하지 못했을 때 어떤 방법으로 이해 여부를 확인하는지 물어보세요.'

SCHEMA=re.compile(r'(<script\b[^>]*\btype="application/ld\+json"[^>]*>)(.*?)(</script>)',re.S|re.I)
def metadata(raw,title,description):
    assert len(description)<=80 and description.endswith('.'),description
    raw,n=re.subn(r'(<title>).*?(</title>)',lambda m:m[1]+escape(title)+m[2],raw,count=1,flags=re.S)
    assert n==1
    def replace(m):
        value=description if m[2].endswith('description')else title
        return m[1]+escape(value)+'"'
    raw=re.sub(r'(<meta (?:property|name)="((?:og:|twitter:)?(?:title|description))" content=")[^"]*"',replace,raw)
    def schema(m):
        data=json.loads(m[2])
        nodes=data if isinstance(data,list)else data.get('@graph',[data])
        changed=False
        for z in nodes:
            if z.get('@type') not in ('WebPage','Article','CollectionPage'):continue
            for field,value in [('name',title),('headline',title),('description',description),('dateModified','2026-12-27')]:
                if field in z and z[field]!=value:
                    z[field]=value
                    changed=True
        if not changed:return m[0]
        return m[1]+json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+m[3]
    return SCHEMA.sub(schema,raw)



class LessonRoutes:
    def __init__(self, paths):
        self.info=read('inquiry-topics.json')
        self.site=read('local_facts.json')['site']
        self.index={}
        self.schools={}
        for url,(key,n) in self.info['routes'].items():
            area,branch,hub=self.info['areas'][key]
            _,answer,note,_,intent=self.info['topics'][n]
            kind=url.split('/')[1]
            assert url in paths and hub in paths and (key,kind,intent) not in self.index
            self.index[key,kind,intent]=url
            school=re.match(r'([가-힣0-9·A-Za-z]{2,20}) 재학생이라면',answer)
            if school and intent.startswith(('고등','초등','중등')) and school[1].endswith(intent[0]):
                self.schools[key,intent[:2]]=school[1]

    def revise(self,raw,path):
        if path not in self.info['routes']:return raw
        key,n=self.info['routes'][path]
        area,name,hub=self.info['areas'][key]
        _,answer,note,_,intent=self.info['topics'][n]
        kind=path.split('/')[1]
        branch=kind=='지점안내'
        fee=self.site==6
        stage=intent[:2] if intent.startswith(('초등','중등','고등')) else ''
        subject=intent[len(stage):].strip()
        school=self.schools.get((key,stage),'')
        if school and school not in raw:school=''
        assert 'data-lesson-choice=' not in raw
        old=re.search(r'<h1\b[^>]*>(.*?)</h1>',raw,re.S)
        assert old,path
        head=' '.join(unescape(re.sub('<[^>]+>',' ',old[1])).split())
        heading=head.replace(' 선택과 학습 안내','').replace(' 학습과 수업 선택 안내','학원')
        is_pair=subject=='영어·수학'
        lookup=lambda kind,what:self.index.get((key,kind,what))
        routes=[]
        def add(url,label):
            if url and url!=path and url not in [u for u,_ in routes]:
                routes.append((url,label))
        if stage and (not subject or is_pair):
            for s in ('수학','영어'):
                add(lookup('지점안내',stage+' '+s),stage+' '+s+' 수강 안내')
        elif stage and branch:
            if fee:
                add(lookup('지점안내',stage),stage+' 과목 비교')
            else:
                add(lookup('전국학원',intent),intent+' 학습 점검')
        elif stage:
            add(lookup('지점안내',intent),name+' '+intent+' 수강 안내')
        elif subject in ('수학','영어'):
            for grade in ('초등','중등','고등'):
                add(lookup('지점안내',grade+' '+subject),grade+' '+subject+' 안내')
        elif subject:
            for grade in ('초등','중등','고등'):
                add(lookup('지점안내',grade),grade+' 과목 비교')
        else:
            add(hub,name+' 등록 정보와 위치')
        if len(routes)<2:add(hub,name+' 위치·상담')
        assert routes
        links=''.join('<a href="'+escape(dst)+'" style="color:#125767;text-decoration:underline;text-underline-offset:3px;font-size:15px;line-height:1.55;font-weight:700;display:inline-block;padding:8px 0;white-space:normal">'+escape(label)+' →</a>' for dst,label in routes)
        # Limit the new links to the same area and center. Preserve the original media and actions.
        direct='<span data-lesson-choice="'+escape(name)+'" style="display:flex;flex-wrap:wrap;gap:0 18px;align-items:center;margin:5px 0;word-break:keep-all;overflow-wrap:anywhere">'+links+'</span>'
        prefix=(school+' 재학생이라면 ' if school else '')
        school_task=TASKS[intent][int(not fee)%len(TASKS[intent])]
        if stage and subject in ('수학','영어'):
            # Use the actual example heading of this manuscript when one matches.
            hints=' '.join(re.findall(r'<h[23][^>]*>([^<]{4,75})</h[23]>',raw))
            focus=re.search(r'<strong>([^<>]{2,55})</strong>',raw[old.end():old.end()+360])
            task=apply_example(intent,focus[1] if focus else hints,1 if fee else 0)
            if task==school_task:task=TASKS[intent][-1 if fee else 0]
            opening=prefix+school_task
        else:
            opening=prefix+school_task
            task=''
        # Only use the grade note that is already printed on this exact page.
        grade_line=''
        if branch and stage:
            found=re.search(re.escape(name)+r' (?:안내 학년|학년표에 기재된 범위) · ([^<>.]{2,60})\.',raw)
            if found and re.fullmatch(r'[영어국수학고초중1-6·,~/ ]+',found[1]):
                grade_line=found[1]
        if branch and not fee:
            if is_pair:opening+=' 두 과목 중 어느 쪽에 질문 시간이 더 필요한가요?'
            elif not stage:opening+=' 과목마다 질문을 받는 방식과 오답을 확인하는 시점을 물어보세요.'
        if branch and fee and not stage:
            opening+=' 주당 횟수를 바꿀 때 월 교습비와 귀가 시각도 함께 비교하세요.'
        if kind=='전국센터':
            opening=('같은 날 두 과목을 공부한다면 수업 사이의 대기 시간까지 포함해 귀가 시각을 계산하세요.' if subject else
                     '학교에서 출발할 때와 집에서 출발할 때의 이동 시간을 따로 재 보고, 건물 입구와 도착할 층을 확인하세요.')
        summary=material(intent,fee,branch)
        if not task and not branch:
            summary=('방문 전에는 건물명과 층·호수를 주소와 대조하고 수업을 마친 뒤 돌아올 경로를 확인하세요.' if not subject else summary)
        # Keep grade statements when present. Never infer openings or class sizes.
        lead=re.search(r'\s*<p\b([^>]*)>(.*?)</p>',raw[old.end():],re.S)
        assert lead,path
        a,b=old.end()+lead.start(),old.end()+lead.end()
        saved=lead[2]
        existing='data-center-facts' in lead[1] or '<' in saved
        if fee and branch and '<strong>' in saved and '연결 지점은' in saved:
            focus=re.search(r'<strong>([^<>]{2,55})</strong>',saved)
            if focus:saved='학습 주제 · <strong>'+focus[1]+'</strong>.'
        if existing:
            saved=saved.replace('여럿이 함께 공부할 때 내가 쓴 풀이의 어느 부분까지 개별로 설명을 받을 수 있는지 물어보세요.','').replace('이번 주에 혼자 끝낸 분량과 도움이 필요했던 분량을 나눠 적으면 무리 없는 수업 횟수를 상담하기 쉽습니다.','').strip()
        if existing or ('자료' in saved and '학년표' in saved):
            intro=(saved+' ' if saved else '')+escape(opening)
        else:
            intro=escape(opening)
        if grade_line and 'data-center-facts' not in lead[1] and fee:
            intro='<strong>학년표 기준 · '+escape(grade_line)+'</strong> '+intro
        updated='<p'+lead[1]+'>'+intro+direct+'</p>'
        raw=raw[:a]+updated+raw[b:]
        if branch and stage:
            raw=raw[:old.start(1)]+old[1].replace(' 선택과 학습 안내','')+' <span style="display:inline-block;font-size:.66em;font-weight:600">· '+escape(name)+'</span>'+raw[old.end(1):]
        if fee and branch and 'data-center-facts' in lead[1]:
            # Some pages have a second introductory paragraph. Keep its named exercise.
            raw=re.sub(r'(<\/span></p>)<p>[^<>]*?<strong>([^<>]{2,66})</strong>부터 살펴볼 질문을 정리했습니다\. 연결 지점은 '+re.escape(name)+r'입니다\. 학생의 현재 자료와 아래 지점 정보를 함께 비교해 보세요\.</p>',
                       r'\1<p>학습 주제 · <strong>\2</strong></p>',raw,count=1)
        if not fee:
            def clean_answer(m):
                sentence=m[0].replace('학습 방법은 아래에서 점검하고 방문할 곳은 실제 주소로 확인하세요.','')
                if branch and 'data-center-facts' in lead[1] and grade_line and subject in ('영어','수학','영어·수학'):
                    original=re.fullmatch(r'<div class="sc-answer">[^<>.]{2,90}\. 연결 지점은 와와학습코칭센터 '+re.escape(name)+r'입니다\. 자료상 '+re.escape(grade_line)+r'(?:을|를) 확인할 수 있습니다\.\s*</div>',sentence)
                    if original:
                        return '<div class="sc-answer">상담 질문 예시 · '+('풀이 중 막힌 줄에 표시하면 수업 중에 그 부분부터 질문할 수 있나요?' if subject=='수학' else '직접 쓴 영어 문장을 가져가면 어순과 표현을 어디까지 확인받을 수 있나요?' if subject=='영어' else '두 과목에서 질문할 시간이 다르게 필요할 때 어떻게 조정할 수 있나요?')+'</div>'
                return re.sub(r'자료상 ([^<>.]{2,96}?)(?:을|를) 확인할 수 있습니다\.',r'학년표 기준 · \1.',sentence)
            raw=re.sub(r'<div class="sc-answer">.*?</div>',clean_answer,raw,count=1,flags=re.S)
        # Reuse the existing counseling block, maintaining the SMS draft, phone and grade notes.
        idx=raw.index('data-study-advice=')
        end=raw.index('</aside>',idx)
        aside=raw[idx:end]
        text=((task+' ')if task else '')+summary
        if not fee and not branch and not stage:
            text='학생이 설명을 듣고 고친 답과 다음 날 혼자 다시 쓴 답을 함께 보여 주세요. 어떤 부분을 더 연습해야 하는지 구체적으로 질문할 수 있습니다.'
        aside,cnt=re.subn(r'(<p itemprop="text"[^>]*>).*?(</p>)',lambda m:m[1]+escape(text)+m[2],aside,count=1,flags=re.S)
        assert cnt==1,path
        question=('수업 횟수와 복습 시간을 어떻게 맞출까요?' if fee and branch else '방문 전에 무엇을 비교할까요?' if fee else
                  '개별 질문과 오답 확인은 어떻게 이루어질까요?' if branch else '어떤 학습 기록을 보여 주면 좋을까요?')
        aside=re.sub(r'(<h2 id="advice-heading"[^>]*>).*?(</h2>)',lambda m:m[1]+question+m[2],aside,count=1,flags=re.S)
        raw=raw[:idx]+aside+raw[end:]
        if kind=='전국센터':
            return raw
        if fee:
            role='수강 학년·통학·교육비' if branch else '과목별 시간 배분' if is_pair else '학년별 수업 비교'
            desc='학년표를 읽고 통학 시간과 교습비를 비교하는 방법' if branch else '수업 횟수와 복습 시간을 비교할 때 필요한 자료'
        else:
            role='수강 학년과 개별 질문' if branch else '내신 자료와 오답 점검' if stage in ('중등','고등') else '과목별 학습 점검'
            desc='안내 학년과 위치, 개별 질문과 피드백에 관한 상담 항목' if branch else '공부 방법과 상담에 필요한 학습 자료'
        title=heading+' | '+name+' '+role
        description=heading+' 선택을 위해 '+name+'의 '+desc+('을' if desc.endswith(('방법','항목')) else '를')+' 확인하세요.'
        if grade_line:
            detail='통학과 월 교습비' if fee else '개별 질문과 오답 확인 방식'
            precise=heading+' 선택 시 '+name+' 학년표에 나온 '+grade_line+' 기준으로 '+detail+('를' if fee else '을')+' 비교하세요.'

            if len(precise)<=80:description=precise
        return metadata(raw,title,description)

def publish(output):
    from local_facts import dates
    xml=output/'sitemap.xml'
    raw=xml.read_bytes().decode('utf8')
    urls=[x.text for x in ET.fromstring(raw).findall('{*}url/{*}loc')]
    paths={unquote(urlsplit(u).path)for u in urls}
    guide=LessonRoutes(paths)
    changed=set()
    for path in sorted(guide.info['routes']):
        assert path.startswith('/') and '..' not in path.split('/')
        file=output/path.lstrip('/')/'index.html'
        base=file.read_bytes().decode('utf8')
        page=guide.revise(base,path)
        assert page.count('data-lesson-choice=')==1 and page!=base
        file.write_bytes(page.encode('utf8'))
        changed.add(path)
    result=dates(raw,changed,'2026-12-27')
    assert [x.text for x in ET.fromstring(result).findall('{*}url/{*}loc')]==urls
    xml.write_bytes(result.encode('utf8'))
    for submap in (output/'sitemaps').glob('*.xml'):
        original=submap.read_bytes().decode('utf8')
        refreshed=dates(original,changed,'2026-12-27')
        if original!=refreshed:
            assert re.findall('<loc>[^<]+</loc>',original)==re.findall('<loc>[^<]+</loc>',refreshed)
            submap.write_bytes(refreshed.encode('utf8'))
    print('Lesson choices checked',len(changed))
