"""Edit existing consultation copy and link only matching published routes."""
from html import escape, unescape
from pathlib import Path
from urllib.parse import urlsplit, unquote
import json
import re

from local_facts import dates

CARD = re.compile(
    r'(<h2\b[^>]*\bid="advice-heading"[^>]*>).*?'
    r'(</h2>\s*<p itemprop="text"[^>]*>).*?(</p>)', re.S
)
BRANCH = re.compile(r'(<aside data-parent-inquiry="[^"]+"[^>]*>)')


def link(rows):
    return ''.join(
        '<a data-local-reading="true" style="display:inline-block;padding:10px 14px 10px 0;'
        'color:#155071;text-decoration:underline;font-weight:600;line-height:1.6;font-size:16px;'
        'max-width:100%;overflow-wrap:anywhere" href="'+escape(url)+'">'+escape(label)+'</a>'
        for url, label in rows
    )


def render(original, path, plan):
    if 'data-local-reading="true"' in original:
        return original
    if path in plan['answers']:
        title, answer = plan['answers'][path]
        def rewrite(match):
            return (match[1] + escape(title) + match[2] + escape(answer) + match[3]
                    + link(plan['related'].get(path, [])))
        rendered, count = CARD.subn(rewrite, original)
    else:
        links = link(plan['branches'][path])
        rendered, count = BRANCH.subn(lambda m: m[1] + links, original)
    if count != 1:
        raise ValueError(f'Expected one consultation section in {path}, got {count}')
    return rendered


def publish(output):
    plan = json.loads(Path(__file__).with_name('local-questions.json').read_text('utf-8'))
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
    print('Checked location and subject guidance', len(changed))
    from study_routes import publish as publish_study_routes
    publish_study_routes(output)
