"""Render reviewed study prompts and additional links in the existing local guides."""
from pathlib import Path
from html import escape
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
import json
import re

PRACTICE = re.compile(r'(<p data-family-focus="practice"[^>]*>)(.*?)(</p>)', re.S)
FRAME = re.compile(r'(<iframe\b[^>]*?\bsrc=")(/assets/kakao-maps/[^"]+\.html)(")')
CARD = re.compile(r'(<a\b[^>]*?\bhref="([^"]+)"[^>]*>\s*<strong>[^<]+</strong>\s*<small>)([^<]*)(</small>)')

def link(route, label):
    return ('<a href="' + escape(route) + '" style="display:inline-block;padding:10px 12px;'
            'max-width:100%;box-sizing:border-box;line-height:1.55;overflow-wrap:anywhere;'
            'color:#16435d;background:#f6fafc;border:1px solid #c3d6df;border-radius:10px;'
            'font-size:15px;text-decoration:underline;text-underline-offset:3px">' + escape(label) + '</a>')

class StudyPaths:
    def __init__(self):
        doc = json.loads(Path(__file__).with_name('study-paths.json').read_text('utf8'))
        self.title = doc['title']
        self.routes = doc['routes']
        self.choices = doc['choices']
        self.maps = doc.get('maps', {})
        self.cards = doc.get('cards', {})

    def apply(self, path, raw):
        if path not in self.routes:
            return raw
        options, question, placement = self.routes[path]
        if self.maps:
            raw = FRAME.sub(lambda m: m[1] + self.maps[m[2]] + m[3], raw)
        if path in self.cards:
            items = self.cards[path]
            def card(match):
                key = unquote(urlsplit(match[2]).path)
                name = items.get(key)
                return (match[1] + escape(name) + match[4]) if name else match[0]
            raw = CARD.sub(card, raw)
        if 'data-local-paths="study"' in raw or 'data-study-question="prepare"' in raw:
            return raw
        items = ''.join(link(*pair) for pair in options)
        title = self.title if placement == 'hub' else '함께 읽을 안내'
        section = ''
        if items:
            prompt = '<strong style="font-size:17px;line-height:1.6">' + escape(title) + '</strong>'
            row = '<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:10px">' + items + '</div>'
            if len(options) > 18:
                groups = {}
                for dest, label in options:
                    name = label.rsplit(' · ', 1)[-1] if ' · ' in label else label.split(' ', 1)[0]
                    groups.setdefault(name, []).append((dest, label))
                panel = []
                for name, links in sorted(groups.items()):
                    buttons = ''.join(link(*pair) for pair in links)
                    panel.append('<details><summary style="padding:9px 0;cursor:pointer">' + escape(name) +
                                 ' 안내 ' + str(len(links)) + '개</summary><div style="display:flex;flex-wrap:wrap;gap:8px">' +
                                 buttons + '</div></details>')
                body = '<details><summary style="cursor:pointer">' + prompt + '</summary>' + ''.join(panel) + '</details>'
            elif len(options) > 12:
                body = '<details><summary style="cursor:pointer">' + prompt + '</summary>' + row + '</details>'
            else:
                body = prompt + row
            section = ('<nav aria-label="' + escape(title) + '" data-local-paths="study" '
                       'style="margin:16px auto;max-width:1024px;padding:12px;box-sizing:border-box;'
                       'border-radius:12px;color:#173850;background:white;text-align:left">' + body + '</nav>')
        if placement == 'hub':
            assert raw.count('</main>') == 1 and question is None, path
            return raw.replace('</main>', section + '</main>')
        hit = PRACTICE.search(raw)
        assert hit and len(PRACTICE.findall(raw)) == 1, path
        text = hit[0]
        if question is not None:
            label, task, prep = self.choices[question]
            text = (hit[1] + '<b>' + escape(label) + '</b> ' + escape(task) + hit[3] +
                    '<p data-study-question="prepare" style="font-size:15px;line-height:1.65;margin:8px 0">' +
                    '<b>상담 준비</b> ' + escape(prep) + '</p>')
        return raw[:hit.start()] + text + section + raw[hit.end():]

def publish(output):
    from local_facts import dates
    spec = StudyPaths()
    maps = [output/'sitemap.xml', *sorted((output/'sitemaps').glob('*.xml'))]
    paths = {unquote(urlsplit(el.text).path) for el in ET.fromstring(maps[0].read_bytes()).findall('{*}url/{*}loc')}
    changed = set()
    for p, (refs, _, _) in spec.routes.items():
        assert p in paths and p.startswith('/') and '..' not in p.split('/'), p
        assert all(q in paths and q != p for q, _ in refs), p
        f = output/p.lstrip('/')/'index.html'
        raw = f.read_bytes().decode('utf8')
        new = spec.apply(p, raw)
        if new != raw:
            changed.add(p)
            f.write_bytes(new.encode())
    for sm in maps:
        raw = sm.read_bytes().decode('utf8')
        text = dates(raw, changed, '2026-12-28')
        assert re.findall(r'<loc>([^<]*)</loc>', text) == re.findall(r'<loc>([^<]*)</loc>', raw)
        if text != raw:
            sm.write_bytes(text.encode())
    print('Checked local study links and questions', len(changed))
