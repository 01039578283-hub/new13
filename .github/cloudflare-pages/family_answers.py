"""Publish source-checked parent guidance after the route and visit guides."""
from html import escape
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD_SATURDAY = '토요일 / 2시30-7시 / 초4-고3 / 영어수학 가능'
NEW_SATURDAY = '토요일 고3 수강은 별도 문의가 필요합니다. 영어·수학 학년표에 기재된 범위는 초4~고2입니다.'
DEFAULTS = ('상담 전에 어떤 자료를 챙길까요?', '집에서 먼저 확인할 수 있을까요?')


def branch_card(row, fee):
    name, title, answer, grades, tip, source = (escape(row[k]) for k in ('name','q','a','grades','tip','source'))
    links = ''.join(
        '<a style="display:inline-block;padding:9px 14px 9px 0;color:#075e72;text-decoration:underline" href="'
        + escape(path) + '">' + escape(label) + ' 위치와 학년 비교</a>'
        for label, path in row['links'].items()
    )
    text = [answer,tip]
    if fee:
        text.append('교육비 표의 금액은 자료 작성 당시의 참고 금액입니다. 등록할 과목의 월 수업 횟수와 회당 시간, 교재비를 포함한 총액을 따로 확인하세요.')
    paragraphs = ''.join('<p style="margin:8px 0;color:inherit;font-size:16px;line-height:1.7">'+p+'</p>' for p in text if p)
    if grades:
        paragraphs += '<p style="margin:12px 0 6px;font-weight:600;color:inherit;line-height:1.65">'+grades+'</p>'
    return (
        f'<section data-family-guide="{name}" aria-labelledby="family-question" '
        'style="box-sizing:border-box;display:block;grid-column:1/-1;width:min(100%,780px);margin:22px auto;padding:clamp(15px,3vw,24px);'
        'background:#f4f8fa;border:1px solid #d5e2e8;border-radius:16px;color:#203b4d;text-align:left;word-break:keep-all;overflow-wrap:anywhere;line-height:1.7;font-size:16px">'
        f'<strong style="font-size:14px;color:#196161">{name} · 학부모 상담 준비</strong>'
        f'<h2 id="family-question" style="font-size:20px;line-height:1.48;margin:6px 0 12px;color:#183345">{title}</h2>'
        f'{paragraphs}{links}<small style="display:block;color:#466071;font-size:14px">{source}</small></section>'
    )


class Review:
    def __init__(self, paths):
        self.plan = json.loads((HERE / 'family-guide.json').read_text('utf8'))
        self.hubs = self.plan['hubs']
        self.study = json.loads((HERE / 'inquiry-topics.json').read_text('utf8'))
        routes = set(self.study['routes'])
        assert not routes.intersection(self.hubs)
        assert (set(self.hubs) | routes) <= paths
        for path,row in self.hubs.items():
            assert all(dst != path and self.hubs[dst]['name']==b for b,dst in row['links'].items())

    def lesson(self, page, path):
        key, n = self.study['routes'][path]
        _, name, hub = self.study['areas'][key]
        q, _, note, _, intent = self.study['topics'][n]
        assert page.count('<aside data-study-advice=') == 1, path
        start = page.index('<aside data-study-advice=')
        stop = page.index('</aside>',start)
        aside = page[start:stop]
        if q in DEFAULTS:
            assert '>'+escape(q)+'</h2>' in aside
            aside = aside.replace('>'+escape(q)+'</h2>','>'+escape(self.plan['question'])+'</h2>')
        if name and hub and note.startswith('학년표 기준'):
            ending = '희망 요일의 개설 여부와 남은 자리는 상담할 때 확인하세요.'
            if name == '상현점' and intent.startswith('고'):
                ending = '토요일 고3 수업은 개설 여부를 별도로 문의하세요.'
            if name in ('광장점','내발산점'):
                ending = '주말에는 정규 수업과 보강 일정을 구분해 문의하세요.'
            line = name+' 학년표에 기재된 범위 · '+note[6:].strip().split('. ')[0]+'. '+ending
            if escape(note) in aside:
                aside = aside.replace(escape(note),escape(line))
            else:
                # Older route guides already supply a tailored next step.
                existing = escape(name+' 안내 학년 · ')
                assert existing in aside, (path,n)
                if name in ('광장점','내발산점') or (name=='상현점' and intent.startswith('고')):
                    aside = aside.replace(existing,escape(ending)+' '+existing,1)
        if aside == page[start:stop]:
            return page
        return page[:start]+aside.replace('<aside ', '<aside data-family-lesson="1" ',1)+page[stop:]

    def revise(self, page, path):
        assert 'data-family-guide=' not in page and 'data-family-lesson=' not in page
        # The source concatenates two possible school names here. Drop the ambiguous item only.
        bad = '오현초호매실중'
        if bad in page:
            if path == '/과목별학원/중1영어학원/호매실/':
                page = re.sub(r'<p>센터 안내에 표시된 수업 가능 학교에는, 오현초호매실중[^<]*</p>',
                    '<p>중1 영어 상담에는 학교에서 받은 지문 한 장과 수행평가 안내문을 준비하세요. 본문을 가리고도 요지를 설명할 수 있는지, 문법 문제에서 근거를 찾을 수 있는지 구분해 보세요. 평가 범위와 과제 제출일을 기준으로 이번 주에 다시 읽을 부분을 정하면 좋습니다.</p>', page)
            page = page.replace('고색중, 입니다.', '고색중입니다.').replace('센터 안내에 표시된 수업 가능 학교는 ', '센터 자료에 적힌 학교는 ')
            page = page.replace(bad+', 능실중, 영신중, 고색중 등 4개 중학교', '능실중, 영신중, 고색중 등 3개 중학교')
            page = page.replace(bad+'을 포함한 실제 교과서', '재학 중인 학교의 교과서')
            page = page.replace(bad+' 등 학교 자료', '학교 자료').replace(bad+' 자료', '학교 자료')
            page = page.replace('공개 자료에 기재된 '+bad+'의 실제 교과서', '학생이 쓰는 교과서')
            page = page.replace(bad+'에서 확인되는', '학교 과제에서 확인되는')
            page = page.replace(bad+'의 맞힌 문제도', '학교 시험에서 맞힌 문제도')
            page = page.replace(bad+'의 ', '재학 중인 학교의 ')
            page = page.replace('D열에 제시된 능실초', '센터 자료에 기재된 능실초')
            page = page.replace('수업학교 정보에는 능실초·금호초·'+bad+' 등이 제공되어 있으며, 학원주소는', '상담 전에 학교 시험 범위표를 준비하세요. 학원 주소는')
            page = page.replace('영신중학교 '+bad+' 칠보중학교', '영신중학교 칠보중학교')
            page = page.replace(bad+' 시험을 준비한다면 학교명을 반복해 강조하기보다 ', '중학교 시험을 준비한다면 ')
            page = page.replace(bad+' 학생의 내신 준비도', '내신을 준비할 때는')
            page = page.replace('고색중, '+bad+' 재학생이라면', '고색중 재학생이라면')
            def school_list(match):
                if bad not in match.group():return match.group()
                rows = json.loads(match.group())
                kept = [v for v in rows if v.get("name") != bad]
                if len(rows)==len(kept):return match.group()
                for position, item in enumerate(kept, 1):
                    item["position"] = position
                return json.dumps(kept,ensure_ascii=False,separators=(",",":"))
            page = re.sub(r'\[\{"@type":"ListItem","position":[^\[\]]+\}\]', school_list, page)
            for fragment in (
                '{"@type":"MiddleSchool","name":"'+bad+'"},',
                ',{"@type":"MiddleSchool","name":"'+bad+'"}',
                '{"@type":"Organization","name":"'+bad+'"},',
                ',{"@type":"Organization","name":"'+bad+'"}',
                ' · '+bad+' · ',
                '{"@type":"EducationalOrganization","name":"'+bad+'"},',
                ',{"@type":"EducationalOrganization","name":"'+bad+'"}',
                '{"@type":"School","name":"'+bad+'"},',
                ',{"@type":"School","name":"'+bad+'"}',
                '<li>'+bad+'</li>', '<span>'+bad+'</span>',
                '"'+bad+'",', ',"'+bad+'"',
                ' · '+bad+'</p>', bad+'·', bad+', ',
                '칠보중학교 '+bad+' 고색고등학교',
            ):
                replacement = ' · ' if fragment == ' · '+bad+' · ' else '</p>' if fragment.endswith('</p>') else '칠보중학교 고색고등학교' if fragment.startswith('칠보중학교') else ''
                page = page.replace(fragment, replacement)
            assert bad not in page, path
        if OLD_SATURDAY in page:
            assert '상현점' in page
            page = page.replace('토요일 가능. '+OLD_SATURDAY, NEW_SATURDAY).replace(OLD_SATURDAY,NEW_SATURDAY)
        if path in self.hubs:
            assert page.count('</main>') == 1, path
            fee = self.plan['referenceFees'] and ',000원' in page
            page = page.replace('</main>',branch_card(self.hubs[path],fee)+'</main>')
        elif path in self.study['routes']:
            page = self.lesson(page,path)
        return page


def publish(output,paths):
    review = Review(paths)
    changed = set()
    for path in sorted(paths):
        assert path.startswith('/') and '..' not in path.split('/')
        dest = output / path.lstrip('/') / 'index.html'
        src = dest.read_bytes().decode('utf8')
        updated = review.revise(src,path)
        if src != updated:
            raw = updated.encode('utf8')
            assert len(raw)<25*1024**2
            dest.write_bytes(raw)
            changed.add(path)
    assert set(review.hubs) <= changed
    print('Checked family guides',len(review.hubs),'updated documents',len(changed))
    return changed
