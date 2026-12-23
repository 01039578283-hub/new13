"""Add the verified study question after the existing content, leaving all media untouched."""
from pathlib import Path
from html import escape, unescape
from urllib.parse import quote, unquote
from collections import Counter
import re, json

def advice(info, path):
    key, idx = info['routes'][path]
    area, branch, hub = info['areas'][key]
    question, answer, note, tip, subject = info['topics'][idx]
    context = list(filter(None, [area, branch if hub else '', subject]))
    draft = '안녕하세요. '+' '.join(context)+' 상담을 원합니다. '+tip
    label = branch+(' 선생님과 수강 안내' if info['teacher'] else ' 위치와 수강 안내')
    color, number = info['accent'], info['phone']
    link = (f'<a href="{escape(hub)}" style="display:inline-block;padding:9px 0;color:{color};text-decoration:underline">{escape(label)}</a>' if hub else '')
    return f'''<aside data-study-advice="{escape(key)}" itemscope itemtype="https://schema.org/WebPageElement" aria-labelledby="advice-heading" style="width:min(100%,760px);margin:24px auto;padding:clamp(16px,3vw,24px);border:1px solid #d4e1e8;border-radius:16px;box-sizing:border-box;color:#193149;background:#f7fafc;font-size:16px;line-height:1.65;word-break:keep-all;overflow-wrap:anywhere;text-align:left">
<strong style="color:{color};font-size:15px">{escape(' · '.join(context))}</strong>
<h2 id="advice-heading" itemprop="name" style="margin:6px 0 8px;font-size:20px;line-height:1.4;color:#162d44">{escape(question)}</h2>
<p itemprop="text" style="margin:0;color:inherit;font-size:16px;line-height:1.65">{escape(answer)}</p>
<p style="margin:10px 0;font-size:15px;color:#354e63">{escape(note)}</p>{link}
<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:6px">
<a href="sms:{number}?body={quote(draft,safe='')}" style="color:#fff;background:{color};flex:1 1 140px;min-width:0;padding:12px 5px;text-decoration:none;text-align:center;font-size:16px;font-weight:700;border-radius:10px">문자 작성하기</a>
<a href="tel:{number}" style="background:#fff;color:{color};border:1px solid {color};flex:1 1 110px;min-width:0;padding:11px 5px;text-decoration:none;text-align:center;font-size:16px;font-weight:700;border-radius:10px">전화 문의</a>
</div><details style="margin-top:8px"><summary style="cursor:pointer;padding:10px 0;color:{color};font-size:15px">문자 예시 보기</summary><p style="user-select:text;margin:4px 0;font-size:16px;color:inherit">{escape(draft)}</p></details>
<script>(function(){{if(/iPhone|iPad|iPod/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1)){{var a=document.currentScript.parentElement.querySelector('a[href^="sms:"]');a.href=a.getAttribute('href').replace('?body=','&body=');}}}})();</script></aside>'''

def install(output, paths):
    info = json.loads(Path(__file__).with_name('inquiry-topics.json').read_text('utf8'))
    selected = set(info['routes'])
    assert selected <= paths
    for path in sorted(selected):
        file = output/path.lstrip('/')/'index.html'
        src = file.read_bytes().decode('utf8')
        card = advice(info,path)
        if card in src:
            continue
        assert 'data-study-advice=' not in src and 'id="advice-heading"' not in src, path
        assert not re.search(r'<(?:img|iframe|form|picture|video|source|input|button)\b',card,re.I)
        # Select a real closing tag outside HTML comments, scripts and templates.
        points = {}
        for m in re.finditer(r'<!--.*?-->|<(script|template|style)\b[^>]*>.*?</\1\s*>|</(main|body)\s*>|<footer\b',src,re.S|re.I):
            if m[2]: points[m[2].lower()] = m.start()
            elif m[0].lower().startswith('<footer'): points.setdefault('footer',m.start())
        pos = next(points[x] for x in ('main','footer','body') if x in points)
        updated = src[:pos]+card+src[pos:]
        assert updated.replace(card,'',1)==src and len(updated.encode())<25*1024**2
        file.write_bytes(updated.encode())
    print('Verified local study inquiries',len(selected))
    return selected
