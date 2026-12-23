"""Keep public paths stable while grouping the Seongnam center by its physical location."""
from pathlib import Path
from urllib.parse import quote,unquote,urlsplit
from html import escape,unescape
from collections import Counter
import re,json
from xml.etree import ElementTree as ET

SEOUL='/지점안내/서울/'
GYEONGGI='/지점안내/경기/'
DIRECTORY='/지점안내/'
W=SEOUL+'위례점/'
BRANCHES=(0,2,3,8)
CARD={0:('article','branch-card'),2:('article','hc-branch-card'),3:('li','bc-center-card'),8:('article','bd-center-card')}
LD=re.compile(r'(<script\b[^>]*type="application/ld\+json"[^>]*>)(.*?)(</script>)',re.S)
def structured(s,fn):
 def adjust(m):
  j=json.loads(m[2])
  def walk(v):
   if type(v)==list:
    for u in v:walk(u)
   if type(v)==dict:
    fn(v)
    for x in v.values():walk(x)
  walk(j)
  if j==json.loads(m[2]):return m[0]
  return m[1]+json.dumps(j,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+m[3]
 return LD.sub(adjust,s)
def iswirye(v):
 return W in unquote(str(v)) or (type(v)==dict and v.get('name','').split(' ')[-1]=='위례점')
def court(i,docs):
 se,gg,hub=docs[SEOUL],docs[GYEONGGI],docs[DIRECTORY]
 tag,cl=CARD[i]
 card=re.compile(r'<'+tag+r'\b[^>]*class="'+cl+r'"[^>]*>.*?</'+tag+'>',re.S)
 def card_for(s):
  return [m[0] for m in card.finditer(s) if iswirye(m[0])]
 def correct(v):
  return v.replace('data-region="서울"','data-region="경기"').replace('서울 · 송파구','경기 · 성남시 수정구').replace('서울 송파구','경기 성남시 수정구').replace('>송파구<','>성남시 수정구<')
 def append_card(s,c):
  if card_for(s):return s.replace(card_for(s)[0],correct(card_for(s)[0]))
  ref=next(m for m in card.finditer(s) if GYEONGGI in unquote(m[0]))
  return s[:ref.end()]+c+s[ref.end():]
 if not card_for(se):
  assert len(card_for(gg))==1;return docs
 old,=card_for(se)
 assert not re.search(r'<(?:img|source|iframe|button)\b',old)
 se=se.replace(old,'')
 gg=append_card(gg,correct(old))
 existing,=card_for(hub)
 if i in (2,8):hub=append_card(hub.replace(existing,''),correct(existing))
 else:hub=hub.replace(existing,correct(existing))
 # The route is permanent, so move the selector option itself, not its map data.
 if i==2:
  pat=re.compile(r'<li\b[^>]*>\s*<a [^>]*>위례점 찾아오시는 길.*?</li>',re.S)
  row,=pat.findall(se)
  se=se.replace(row,'')
  ref=re.search(r'<li\b[^>]*>\s*<a [^>]*>[^<]*점 찾아오시는 길.*?</li>',gg,re.S)
  assert ref
  if row not in gg:gg=gg[:ref.end()]+row+gg[ref.end():]
 if i in (3,8):
  option,=re.findall(r'<option\b[^>]*>(?:경기 · )?위례점</option>',se)
  se=se.replace(option,'')
  if option not in gg:
   ref=next(m for m in re.finditer(r'<option\b[^>]*>[^<>]+점</option>',gg))
   gg=gg[:ref.end()]+option+gg[ref.end():]
 move=[]
 def adjust(is_seoul):
  def fn(v):
   if v.get('@type')!='ItemList' or len(v.get('itemListElement',[]))not in (22,23,92,93):return
   a=v['itemListElement'];w=[e for e in a if iswirye(e)]
   if is_seoul:
    if not w:return
    assert len(w)==1
    move.append(w[0]);a.remove(w[0])
   elif not w:
    assert move
    a.insert(1,move[0].copy())
   for n,x in enumerate(a):x['position']=n+1
   v['numberOfItems']=len(a)
  return fn
 se=structured(se,adjust(True));gg=structured(gg,adjust(False))
 assert move
 for old,new in [('23개 센터','22개 센터'),('23개 지점','22개 지점'),('23개 학습코칭','22개 학습코칭'),('송파구 2곳','송파구 1곳'),('국어 19곳 · 영어 23곳 · 수학 22곳 · 과학 15곳','국어 18곳 · 영어 22곳 · 수학 21곳 · 과학 14곳')]:
  se=se.replace(old,new)
 for old,new in [('92개 센터','93개 센터'),('92개 지점','93개 지점'),('92개 학습코칭','93개 학습코칭'),('성남시 6곳','성남시 7곳'),('국어 79곳 · 영어 90곳 · 수학 89곳 · 과학 58곳','국어 80곳 · 영어 91곳 · 수학 90곳 · 과학 59곳')]:
  gg=gg.replace(old,new)
 hub=hub.replace('서울 23개 지점','서울 22개 지점').replace('경기 92개 지점','경기 93개 지점').replace('>서울 23<','>서울 22<').replace('>경기 92<','>경기 93<').replace('>23개 센터<','>22개 센터<').replace('>92개 센터<','>93개 센터<')
 assert not card_for(se) and len(card_for(gg))==len(card_for(hub))==1
 assert len(card.findall(se))==22 and len(card.findall(gg))==93
 return {DIRECTORY:hub,SEOUL:se,GYEONGGI:gg}


def wirye(i,p,s):
 def crumb(x):
  if x.get('@type')=='BreadcrumbList':
   for e in x.get('itemListElement',[]):
    if e.get('name')=='서울' and unquote(e['item']).endswith(SEOUL):
     e['name']='경기';e['item']=e['item'].rsplit('/',2)[0]+'/'+quote('경기')+'/'
 if i in BRANCHES:
  s=structured(s,crumb)
  def dest(m):
   src=m[1];path=unquote(urlsplit(src).path)
   if path not in (SEOUL,'/전국학원/서울/','/동네안내/서울/'):return m[0]
   return 'href="'+src.replace(quote('서울'),quote('경기')).replace('서울','경기')+'"'
  s=re.sub(r'href="([^"]+)"',dest,s)
  s=s.replace('>서울</a>','>경기</a>').replace('서울 · 송파구 BRANCH','경기 · 성남시 수정구 BRANCH').replace('서울 위례점','성남 위례점').replace('서울 지역 학습코칭','경기 지역 학습코칭').replace('서울 학습 방향','경기 학습 방향')
  for k in ['서울 동네·지점 비교','서울의 다른 센터','다른 서울 지점','서울 지역 학원 글','서울의 다른 지점','서울 지점 전체 보기','서울 지점 목록','서울 지점 찾기']:
   s=s.replace(k,k.replace('서울','경기'))
  if i==3 and p==W:
   for old,new in [('가좌점','수진점'),('광장점','미금점')]:
    a=SEOUL+old+'/';b=GYEONGGI+new+'/'
    s=s.replace(quote(a),quote(b)).replace(a,b).replace('>'+old+'</a>','>'+new+'</a>')
  assert '서울 위례점' not in s
 s=s.replace('<span data-source-school="고운초등학교 [후보 지역: 세종 세종시]">고운초등학교 [후보 지역: 세종 세종시]</span> · ','').replace('고운초등학교 [후보 지역: 세종 세종시] · ','')
 s=re.sub(r'고운초등학교 \[후보 지역: 세종 세종시\]\s*·?\s*','',s)
 if re.search(r'공통 (?:참고|안내): 서울 \(1회|공통 교육비 참고: 서울 \(1회',s) and '219,000' not in s:
  # The fee reference file gives two distinct historical tables. Neither is a current quote.
  old=['249,000','266,000','299,000','319,000','341,000','384,000','389,000','416,000','469,000']
  new=['219,000','236,000','269,000','279,000','301,000','344,000','339,000','366,000','419,000']
  columns=[old[j::3] for j in range(3) if old[j] in s]
  assert columns and set(x for col in columns for x in col)=={x for x in old if x in s}
  if all('>'+x+'<' in s for col in columns for x in col):
   for x,y in zip(old,new):
    s=s.replace('>'+x+'<','>'+y+'<').replace('</b> '+x+'</p>','</b> '+y+'</p>')
   assert not any(x in s for x in old)
   s=re.sub(r'(?:지역 공통 참고|공통 교육비 참고|기존 공통 안내): 서울 \(1회 90~100분, 단위: 원\)','서울 외 지역의 기존 참고 금액 (1회 90~100분, 원) · 현재 지점 교습비와 다를 수 있습니다',s)
   s=s.replace('서울 지역 공통 참고 금액','서울 외 지역의 기존 공통 참고 금액')
   assert '공통 참고: 서울 (' not in s
 return s
def safe_school(s):
 if '후보 지역:' not in s:return s
 s=s.replace('[후보</li><li>지역 확인 필요; 후보 지역:', '[후보 지역:').replace('[후보 · 지역 확인 필요; 후보 지역:', '[후보 지역:')

 # Remove only unresolved text entries, keeping all confirmed schools and links.
 s=re.sub(r'<li>[가-힣]+학교 \[후보 지역:[^<\]]*(?:</li><li>[^<\]]*)*\]</li>','',s)
 s=re.sub(r'[가-힣]+학교 \[후보 지역:[^\]<]*\] · ','',s)
 s=re.sub(r'(?: · )?[가-힣]+학교 \[후보 지역:[^\]<]*\]','',s)
 s=s.replace('> 등 인근 학교 학생이라면,','>학교 자료를 준비할 때는').replace(' ·  등 인근 학교',' 등 인근 학교')
 return s
def insert(i,s,item):
 if not item or 'data-visit-question=' in s:return s
 q,a,way=item
 tip='<p style="margin:.5em 0"><strong>찾아오는 길</strong> · '+escape(way)+'</p>' if way else ''
 bit='<div data-visit-question="branch" style="margin:1em 0;max-width:74ch;word-break:keep-all;overflow-wrap:anywhere;line-height:1.75"><h3 style="font-size:1.1em;line-height:1.55;margin:0 0 .4em">'+escape(q)+'</h3><p style="margin:0">'+escape(a)+'</p>'+tip+'</div>'
 target=re.search(r'<section\b[^>]*\bid="(?:faq|questions|teacher-consultation)"[^>]*>',s)
 if target:
  start=target.end()
  t=re.search(r'</h2>',s[start:start+1200])
  if t:
   pos=start+t.end()
   h=s[start:pos]
   # Keep the original heading block, intro and layout together.
   for x in ('header','div'):
    if h.count('<'+x)>h.count('</'+x+'>'):
     e=s.find('</'+x+'>',pos,pos+700)
     if e!=-1 and not re.search(r'<(?:details|article|section|img|button)\b',s[pos:e]):pos=e+len(x)+3
   return s[:pos]+bit+s[pos:]
 k=s.rfind('</main>')
 assert k>=0
 return s[:k]+'<section style="max-width:74ch;margin:1rem auto;padding:0 1rem"><h2>상담 전 질문</h2>'+bit+'</section>'+s[k:]
def apply(i,p,src,plan):
 s=src
 if '/위례점/'in p and p.startswith(DIRECTORY):s=wirye(i,p,s)
 if i==0 and p in plan['clean']:s=safe_school(s)
 if p in plan['answers']:
  # The address remains in the main branch details and map.
  s=s.replace('하계점 · 서울 노원구 노원로 257 4층 401호. 하계중학교 바로 옆에 있습니다.', '하계점은 하계중학교 옆, 혜성여고 건너편 건물의 4층 안쪽에 있습니다.')
  s=s.replace('실제 수강 가능 여부와 시간표, 교습비는 지점 상담에서 확인해 주세요.','수강 일정과 최종 교습비는 지점에 문의하세요.')
  s=insert(i,s,plan['answers'][p])
  from parent_inquiry import add
  s=add(s,p)
 return s
def run(output,host):
 plan=json.loads(Path(__file__).with_name('visit.json').read_text('utf8'))
 assert plan['host']==host
 i=plan['i']
 paths={unquote(urlsplit(v.text).path)for v in ET.parse(output/'sitemap.xml').findall('{*}url/{*}loc')}
 selected={p for p in paths if '/위례점/'in p and p.startswith(DIRECTORY)} | set(plan['answers']) | set(plan['clean'])
 if i in BRANCHES:selected.update((DIRECTORY,SEOUL,GYEONGGI))
 assert selected<=paths
 def doc(p):return output/p.lstrip('/')/'index.html'
 area=court(i,{p:doc(p).read_bytes().decode('utf8') for p in (DIRECTORY,SEOUL,GYEONGGI)}) if i in BRANCHES else {}
 changed={}
 def media(t):return re.findall(r'<(?:img|picture|iframe|form|video|source|input|button|textarea)\b[^>]*>',t)
 for p in sorted(selected):
  f=doc(p);before=f.read_bytes().decode('utf8')
  after=area[p] if p in area else apply(i,p,before,plan)
  if before==after:continue
  assert media(before)==media(after),p
  if p in plan['answers']:assert after.count('data-visit-question=')==1
  assert re.findall('<link[^>]+canonical[^>]*>',before)==re.findall('<link[^>]+canonical[^>]*>',after)
  for m in LD.finditer(after):json.loads(m[2])
  f.write_bytes(after.encode('utf8'));changed[p]=1
 assert set(plan['answers'])<=changed.keys()
 print('Verified additional branch guidance',len(changed),len(plan['answers']))
 from inquiry_advice import install
 return set(changed) | install(output,paths)
