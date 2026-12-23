"""Attach a reviewed, reciprocal branch and neighborhood guide to selected pages."""
from pathlib import Path
from html import escape, unescape
from urllib.parse import urlsplit, quote, unquote
import re
import json
from xml.etree import ElementTree as ET

CSS = """<style id="local-study-design">
#local-study-note{box-sizing:border-box;display:block;position:relative;width:calc(100% - 32px);max-width:840px;margin:28px auto;padding:clamp(18px,3vw,28px);border:1px solid #cddfdd;background:#f7faf9;border-radius:14px;color:#18363b;text-align:left;word-break:keep-all;overflow-wrap:anywhere;font-size:16px;line-height:1.75}
#local-study-note>span{font-size:14px;font-weight:700;color:#17675c}
#local-study-note h2{font-size:clamp(20px,2.3vw,24px);font-weight:700;line-height:1.4;margin:6px 0 14px;color:#18363b}
#local-study-note p{display:block;margin:0 0 10px;color:#18363b;font:inherit}
#local-study-note .local-destinations{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
#local-study-note a{box-sizing:border-box;display:inline-flex;position:static;align-items:center;white-space:normal;max-width:100%;min-height:44px;border:1px solid #b8d2ce;padding:8px 14px;border-radius:9px;color:#075b50;background:#fff;font-size:15px;font-weight:650;line-height:1.55;text-decoration:underline;text-underline-offset:3px}
#local-study-note a:focus-visible{outline:3px solid #075b50;outline-offset:2px}
#local-study-note a:hover{background:#e5f4f1}
</style>"""

def panel(row):
    anchors = ''.join(f'<a href="{quote(href)}">{escape(label)}</a>' for href, label in row['links'])
    return (f'<section id="local-study-note" aria-labelledby="local-study-heading" itemscope itemtype="https://schema.org/WebPageElement">'
            f'<span>{escape(row["place"])}</span><h2 id="local-study-heading" itemprop="name">{escape(row["title"])}</h2>'
            f'<div itemprop="text"><p>{escape(row["text"])}</p><p>{escape(row["note"])}</p></div>'
            f'<div class="local-destinations">{anchors}</div></section>')

def pathof(u):
    return unquote(urlsplit(unescape(u)).path) or '/'

def edit(src, p, row):
    card = panel(row)
    if src.count('</main>') != 1 or src.count('</head>') != 1 or 'id="local-study-note"' in src:
        raise ValueError(p)
    canon = re.findall(r'<link\b(?=[^>]*\brel=["\x27]canonical["\x27])[^>]*?\bhref=["\x27]([^"\x27]+)', src, re.I)
    if len(canon) != 1 or pathof(canon[0]) != p:
        raise ValueError((p, canon))
    changed = src.replace('</main>', card + '</main>', 1).replace('</head>', CSS + '</head>', 1)
    if changed.replace(card, '', 1).replace(CSS, '', 1) != src:
        raise ValueError('Unexpected modification in ' + p)
    return changed

def dates(raw, host, rows, day):
    urls = [u.text for u in ET.fromstring(raw).findall('{*}url/{*}loc')]
    paths = {pathof(u) for u in urls}
    if len(paths) != len(urls) or not all(urlsplit(u).hostname == host for u in urls) or not rows.keys() <= paths:
        raise ValueError('Host or route mismatch')
    for p, row in rows.items():
        if not row['links'] or not all(h in rows and h != p and label and any(key == p for key, _ in rows[h]['links']) for h, label in row['links']):
            raise ValueError('Missing return link on ' + p)
    seen = set()
    def update(m):
        p = pathof(re.search(r'<loc>([^<]+)', m[0])[1])
        if p not in rows:
            return m[0]
        seen.add(p)
        if '<lastmod>' in m[0]:
            return re.sub(r'<lastmod>[^<]*</lastmod>', f'<lastmod>{day}</lastmod>', m[0])
        return m[0].replace('</loc>', f'<lastmod>{day}</lastmod></loc>')
    changed = re.sub(r'<url\b[^>]*>[\s\S]*?</url>', update, raw)
    if seen != rows.keys() or [u.text for u in ET.fromstring(changed).findall('{*}url/{*}loc')] != urls:
        raise ValueError('Sitemap mismatch')
    return changed

def publish_local(output, host):
    plan = json.loads(Path(__file__).with_suffix('.json').read_text('utf8'))
    if plan['host'] != host:
        raise ValueError(host)
    xml = output / 'sitemap.xml'
    revised = dates(xml.read_bytes().decode('utf8'), host, plan['rows'], plan['day'])
    for p, row in plan['rows'].items():
        f = output / p.lstrip('/') / 'index.html'
        f.write_bytes(edit(f.read_bytes().decode('utf8'), p, row).encode('utf8'))
    xml.write_bytes(revised.encode('utf8'))
