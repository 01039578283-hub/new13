"""Present the checked grade range with local context and a home exercise."""
import json
import re
from html import escape
from pathlib import Path

class Focus:
    def __init__(self):
        data = json.loads(Path(__file__).with_name('family-focus.json').read_bytes())
        self.notes = data['notes']
        self.lines, self.routes = data['lines'], data['routes']

    def apply(self, path, page):
        title, answer, note, exercise = (escape(self.lines[k]) for k in self.routes[path])
        start = page.index('<h2 ', page.index('data-study-advice='))
        end = page.index('</section>', page.index('<section data-grade-source=', start)) + 10
        if page.startswith('<p style="margin:8px 0;font-size:15px"><b>가정에서 해 볼 일', end):
            end = page.index('</p>', end) + 4
        block = page[start:end]
        assert 'data-family-focus=' not in block and '<a ' not in block and '<img' not in block, path
        block, n = re.subn(r'(<h2 [^>]*>).*?</h2>', lambda m: m[1]+title+'</h2>', block)
        assert n == 1, path
        block, n = re.subn(r'(<p itemprop="text"[^>]*>).*?</p>', lambda m: m[1]+answer+'</p>', block)
        assert n == 1, path
        keep = block.index('</p>', block.index('<section data-grade-source=')) + 4
        block = block[:keep] + '<p style="margin:0;font-size:14px;color:#405369">'+note+'</p></section>'
        block += '<p data-family-focus="practice" style="margin:8px 0;font-size:15px"><b>집에서 해 볼 연습</b> '+exercise+'</p>'
        result = page[:start]+block+page[end:]
        for before, after in self.notes.get(path, []):
            result = result.replace(before, after)
        return result
