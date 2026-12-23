"""Branch-specific, user-initiated SMS drafts. Never collect selections or message content."""
from pathlib import Path
from html import escape
from urllib.parse import quote
import re,json

config=json.loads(Path(__file__).with_name('course-grades.json').read_text('utf8'))
enhance="""<script>(function(){
  var panel=document.currentScript.parentElement, message=panel.querySelector('[data-inquiry-draft]'), link=panel.querySelector('a[href^="sms:"]');
  var grade=panel.querySelector('[data-grade]'), subject=panel.querySelector('[data-subject]');
  var base=link.getAttribute('href').split('?')[0], apple=/iPhone|iPad|iPod/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
  function sync(){
    var choice=[panel.dataset.parentInquiry,grade&&grade.value,subject&&subject.value].filter(Boolean).join(' ');
    var draft='안녕하세요. '+choice+' 상담을 원합니다. '+panel.dataset.question;
    message.textContent=draft;
    link.setAttribute('href',base+(apple?'&':'?')+'body='+encodeURIComponent(draft));
  }
  if(grade){
    var options=Array.from(subject.options);
    function filter(){
      var previous=subject.value;
      subject.replaceChildren.apply(subject,options.filter(function(o){return !o.value||!grade.value||o.dataset.grades.split(' ').includes(grade.value)}));
      subject.value=Array.from(subject.options).some(function(o){return o.value===previous})?previous:'';
      sync();
    }
    grade.addEventListener('change',filter);
    subject.addEventListener('change',sync);
    window.addEventListener('pageshow',filter);
    panel.querySelector('[data-choices]').style.display='flex';
    filter();
  }else sync();
})();</script>"""
def add(source,path):
    if 'data-parent-inquiry=' in source:raise ValueError(path)
    name=path.rstrip('/').split('/')[-1].split('(')[0]
    courses=config['courses'][name]
    n=escape(name)
    message=config['prompt']
    tel=config['phone']
    color=config['color']
    assert re.fullmatch('010[0-9]{8}',tel) and re.fullmatch('#[a-f0-9]{6}',color)
    phones={re.sub('[^0-9]','',v).replace('8210','010',1) if v.startswith('+82') else re.sub('[^0-9]','',v) for v in re.findall(r'''href=["'](?:tel|sms):([+0-9 -]+)''',source,re.I)}
    if phones and tel not in phones:raise ValueError((path,'Review telephone'))
    title=config['title'] if courses else '수강 가능 학년 문의'
    data=''.join(f'<div style="display:flex;gap:12px;margin:4px 0"><dt style="font-weight:700;flex-shrink:0">{escape(s)}</dt><dd style="margin:0">{escape(r)}</dd></div>' for s,r,g in courses)
    options=''.join('<option>'+x+'</option>'for x in '초1 초2 초3 초4 초5 초6 중1 중2 중3 고1 고2 고3'.split() if any(x in g for _,_,g in courses))
    subjects=''.join(f'<option data-grades="{escape(" ".join(g))}">{escape(s)}</option>'for s,_,g in courses)
    control="font-size:16px;min-height:44px;flex:1 1 108px;min-width:0;padding:6px 9px;border-radius:8px;border:1px solid #9eacbc;color:#162c40;background:#fff"
    choices=f'<div data-choices style="display:none;gap:8px;flex-wrap:wrap;margin:12px 0"><select data-grade aria-label="문의 학년" style="{control}"><option value="">학년 선택</option>{options}</select><select data-subject aria-label="문의 과목" style="{control}"><option value="">과목 선택</option>{subjects}</select></div>' if courses else ''
    action=f'display:inline-flex;flex:1 1 115px;align-items:center;justify-content:center;font-weight:700;font-size:16px;min-height:46px;border-radius:10px;text-decoration:none;border:1px solid {color};padding:4px 8px'
    draft=f'안녕하세요. {name} 상담을 원합니다. {message}'
    bit=f"""<aside data-parent-inquiry="{n}" data-question="{escape(message)}" aria-label="{n} 수강 문의" style="margin:18px 0;padding:clamp(14px,3vw,22px);border:1px solid #d7e1eb;border-radius:16px;background:#f7fafc;color:#17324a;line-height:1.6;font-size:16px;word-break:keep-all;overflow-wrap:anywhere;text-align:left;max-width:74ch;box-sizing:border-box">
<strong style="display:block;font-size:19px;color:{color}">{n} · {escape(title)}</strong>
<dl style="margin:12px 0">{data}</dl>
<p style="font-size:14px;color:#445c70;margin:8px 0">현재 모집 학년과 시간표는 상담할 때 확인하세요.</p>
{choices}
<p aria-live="polite" data-inquiry-draft style="background:white;border-left:3px solid {color};color:#1b374f;font-size:16px;padding:10px 12px;margin:12px 0;user-select:text">{escape(draft)}</p>
<div style="display:flex;flex-wrap:wrap;gap:8px"><a href="tel:{tel}" style="{action};background:white;color:{color}">전화 상담</a><a href="sms:{tel}?body={quote(draft,safe='')}" style="{action};background:{color};color:white">문자 작성</a></div>
<small style="display:block;font-size:14px;color:#445c70;margin-top:10px">문자는 내용을 확인한 뒤 직접 보내세요. 초안이 뜨지 않으면 위 문장을 복사해 주세요.</small>
{enhance}</aside>"""
    start=source.index('<div data-visit-question="branch"')
    pos=source.index('</div>',start)+6
    assert source.count('data-visit-question=')==1 and '<div' not in source[start+5:pos]
    return source[:pos]+bit+source[pos:]
