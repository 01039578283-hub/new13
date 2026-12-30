"""Server-rendered practice examples and direct links to verified public pages."""
from html import escape, unescape
from pathlib import Path
from urllib.parse import urlsplit, unquote
import json
import re

from local_facts import dates

INTRO = re.compile(r'<h2\b[^>]*\bid="advice-heading"[^>]*>.*?</h2>\s*<p itemprop="text"[^>]*>.*?</p>', re.S)
LINK = ('display:block;padding:10px 0;color:#105574;font-size:16px;font-weight:600;'
        'text-decoration:underline;text-underline-offset:3px')
BOX = ('max-width:760px;box-sizing:border-box;margin:18px auto;padding:15px 16px;'
       'background:#fff;border:1px solid #cedee6;border-radius:12px;color:#183446;'
       'font-size:16px;line-height:1.65;text-align:left;word-break:keep-all;overflow-wrap:anywhere')


def render(original, path, plan):
    if 'data-study-check="1"' in original:
        return original
    parts = [f'<section data-study-check="1" style="{BOX}">']
    if path in plan['answers']:
        grade, title, task, answer = map(escape, plan['answers'][path])
        parts.extend([
            f'<strong style="font-size:14px;color:#146358">{grade}</strong>',
            f'<h3 style="margin:4px 0 8px;font-size:18px;line-height:1.5;color:inherit">{title}</h3>',
            f'<p style="margin:0;font-size:16px;color:inherit">{task}</p>',
            '<details><summary style="padding:10px 0;cursor:pointer;color:#135572;font-weight:600">'
            '풀이와 점검 방법 보기</summary>',
            f'<p style="margin:2px 0 10px;font-size:16px;color:inherit">{answer}</p></details>'
        ])
        marker = INTRO
        rows = plan['related'].get(path, [])
    else:
        parts.append('<h2 style="font-size:19px;margin:0;color:inherit">동네별 학습 예시</h2>')
        marker = re.compile(r'(?=</main>)')
        rows = plan['branches'][path]
    for url, label in rows:
        parts.append(f'<a href="{escape(url)}" style="{LINK}">{escape(label)}</a>')
    parts.append('</section>')
    result, count = marker.subn(lambda m: m[0]+''.join(parts), original)
    if count != 1:
        raise ValueError(f'Unexpected insertion point on {path}')
    return result


def publish(output):
    plan = json.loads(Path(__file__).with_name('study-routes.json').read_text('utf-8'))
    file = output / 'sitemap.xml'
    xml = file.read_bytes().decode()
    paths = {unquote(urlsplit(unescape(u)).path)
             for u in re.findall(r'<loc>([^<]+)</loc>', xml)}
    changed = set(plan['answers']) | set(plan['branches'])
    refs = {url for group in ('branches', 'related')
            for rows in plan[group].values() for url, _ in rows}
    for path in sorted(changed | refs):
        if path not in paths or not path.startswith('/') or '..' in path.split('/'):
            raise ValueError('Unknown public path ' + path)
        item = output / path.lstrip('/') / 'index.html'
        if not item.is_file():
            raise ValueError('Missing file for ' + path)
        if path in changed:
            source = item.read_bytes().decode()
            result = render(source, path, plan)
            if result != source:
                item.write_bytes(result.encode())
    updated = dates(xml, changed, plan['date'])
    if re.findall(r'<loc>[^<]+', xml) != re.findall(r'<loc>[^<]+', updated):
        raise ValueError('Unexpected change to sitemap URLs')
    if updated != xml:
        file.write_bytes(updated.encode())
    print('Checked grade practice and study routes', len(changed))
