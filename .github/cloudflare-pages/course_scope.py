"""Read the published branch grade register. No assumptions about places or availability."""
from collections import defaultdict
import re

STAGES={'초등':'초등학생','중등':'중학생','고등':'고등학생'}
CORE=('국어','영어','수학')
def grade_list(grades):
    spans=[]
    for s,limit in [('초',6),('중',3),('고',3)]:
        nums=[n for n in range(1,limit+1) if s+str(n) in grades]
        while nums:
            a=b=nums.pop(0)
            while nums and nums[0]==b+1:b=nums.pop(0)
            spans.append(s+str(a)+('~'+s+str(b) if a!=b else ''))
    return ', '.join(spans)
def split(intent):
    match=re.match(r'^[초중고][등1-6]',intent)
    return (match[0] if match else ''),tuple(x for x in CORE if x in intent)
def describe(branch,intent,rows):
    stage,subjects=split(intent)
    wanted=subjects or CORE
    allowed={sub:set(grades) for sub,_,grades in rows if sub in wanted}
    ok={sub:{g for g in gs if not stage or g.startswith(stage.replace('등',''))} for sub,gs in allowed.items()}
    matched=[sub for sub in wanted if ok.get(sub)]
    title=' · '.join(filter(None,[branch,stage,'·'.join(wanted)]))
    if not matched:
        return title+' 안내','지점 학년표에서 이 조건에 맞는 학년과 과목을 확인하기 어렵습니다. 학생의 학년과 희망 과목을 알려 주고 개설 여부를 확인하세요.'
    groups=defaultdict(list)
    for sub in matched:groups[grade_list(ok[sub])].append(sub)
    parts=' / '.join('·'.join(subs)+' '+gs for gs,subs in groups.items())
    missing='·'.join(s for s in wanted if s not in matched)
    if not subjects:
        extra=' 학년표에서 '+missing+' 해당 학년은 확인되지 않습니다.' if missing else ''
        return branch+' 과목별 학년',parts+'.'+extra
    if len(subjects)==1:
        gs=grade_list(ok[subjects[0]])
        return branch+' '+(stage+' 'if stage.endswith('등') else '')+subjects[0]+' 안내 학년',gs+'.'
    if missing:
        return branch+' 과목별 학년',parts+'. '+missing+' 해당 학년은 지점에 따로 문의하세요.'
    overlap=set.intersection(*(ok[sub]for sub in wanted))
    if not overlap:return branch+' 과목별 학년',parts+'. 모든 과목에 공통으로 기재된 학년은 없습니다.'
    if len(groups)==1:return branch+' '+'·'.join(wanted)+' 공통 학년',grade_list(overlap)+'.'
    return branch+' '+'·'.join(wanted)+' 공통 학년',grade_list(overlap)+'. 과목별 범위는 '+parts+'입니다.'
def catalogue(info):
    pool=defaultdict(list)
    for path,(key,index) in info['routes'].items():
        intent=info['topics'][index][-1]
        pool[key].append((path,intent,*split(intent)))
    return pool
def sibling(pool,path,key,intent):
    grade,sub=split(intent)
    level=grade[:1]
    options=[]
    for url,other,g,s in pool[key]:
        if not other or other==intent or url==path:continue
        if level and g and g[0]!=level:continue
        if grade[-1:].isdigit() and g[-1:].isdigit() and grade!=g:continue
        if sub and not set(sub).intersection(s):continue
        if not g and not s:continue
        score=(int(g==grade and bool(g)),int(bool(g)),int(len(s)==1),int(s==sub),int(url.startswith('/지점안내/')),-len(url))
        options.append((score,url,other))
    if not options:return ('','')
    _,url,other=max(options)
    return (url,other)

