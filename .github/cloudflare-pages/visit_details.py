"""Publish only manually matched branch locations. Unknown listings stay unlinked."""
import json
from html import escape
from pathlib import Path
import re

DATA = Path(__file__).with_name('branch-locations.json')
LD = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)
LABEL = re.compile(r'(<section data-family-guide="[^"]+"[^>]*>.*?)(</section>)', re.S)


def extend(node, key, additions):
    values = node.get(key, [])
    if not isinstance(values, list):
        values = [values]
    merged = list(dict.fromkeys(values + additions))
    node[key] = merged[0] if len(merged) == 1 else merged


def identity(match, row):
    data = json.loads(match[2])
    nodes = data if isinstance(data, list) else data.get('@graph', [data])
    centers = [obj for obj in nodes if isinstance(obj.get('address'), dict)
               and re.search(r'#(?:center|entity-academy)(?:-[\da-f]+)?$', obj.get('@id', ''))]
    if not centers and row.get('collection'):
        pages = [obj for obj in nodes if obj.get('@type') == 'CollectionPage']
        if len(pages) != 1 or pages[0].get('about') or any(node.get('address') for node in nodes):
            raise ValueError('Check the teacher collection before adding a location.')
        pages[0]['about'] = {
            '@type': ['EducationalOrganization', 'LocalBusiness'],
            'name': row['collection']['name'],
            'address': {'@type': 'PostalAddress', 'addressCountry': 'KR',
                        'streetAddress': row['collection']['address']},
        }
        centers.append(pages[0]['about'])
    if len(centers) != 1:
        raise ValueError('Ambiguous center identity: '+row['name'])
    entity = centers[0]
    address = entity['address']
    if row.get('address'):
        if address.get('streetAddress') and row['address'] not in address['streetAddress']:
            raise ValueError('New address must be checked: '+row['name'])
        address.setdefault('streetAddress', row['address'])
    if row.get('source'):
        # Refuse a future update if neither the verified street nor the lot is still present.
        source = address['streetAddress'].replace(' ', '')
        if not any(key and key.replace(' ', '') in source for key in [row['road'], row['lot']]):
            raise ValueError('Address requires review: '+row['name'])
        extend(entity, 'sameAs', [row['source']])
        if row.get('alias'):
            extend(entity, 'alternateName', [row['alias']])
        if 'LocalBusiness' in entity['@type']:
            extend(entity, 'hasMap', row['places'])
        else:
            place = entity.setdefault('location', {'@type': 'Place', 'address': dict(address)})
            extend(place, 'hasMap', row['places'])
    serialized = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    return match[1]+serialized+match[3]


def visit(row):
    name = escape(row['name'])
    destination = ' · '.join(escape(x) for x in (row.get('road'), row.get('lot')) if x)
    title = '지도 검색' if destination else '방문 전 확인'
    style = ('box-sizing:border-box;grid-column:1/-1;border-top:1px solid #c5d9df;margin:14px 0 0;'
             'padding:12px 0 0;color:#203b4d;font-size:15px;line-height:1.65;text-align:left;'
             'word-break:keep-all;overflow-wrap:anywhere')
    if row.get('teacher'):
        style += ';width:min(100%,780px);margin:18px auto;background:#f4f8fa;padding:16px;border-radius:12px'
    parts = [f'<aside data-visit-details="{name}" aria-label="{name} 방문 안내" style="{style}">',
             f'<strong style="color:#155e61">{name} {title}</strong>']
    if destination:
        parts.append(f'<div style="font-size:16px;font-weight:600;margin-top:3px">{destination}</div>')
    if row['note']:
        parts.append('<p style="margin:5px 0 0;color:inherit;font-size:inherit;line-height:inherit">'+escape(row['note'])+'</p>')
    if not row.get('teacher'):
        parts.append(f'<div style="margin-top:5px;color:#435e70;font-size:14px">홈페이지 공통 상담번호로 문의하실 때는 {name} 이름과 학생의 학년을 알려 주세요.</div>')
    return ''.join(parts)+'</aside>'


def revise(page, row):
    fragment = visit(row)
    if 'data-visit-details=' in page:
        if page.count(fragment) != 1:
            raise ValueError('Rebuild from the original HTML before changing a visit record.')
        return page
    if row.get('teacher'):
        if page.count('</main>') != 1:
            raise ValueError('Teacher page structure changed.')
        return page.replace('</main>', fragment+'</main>')
    if row.get('source') or row.get('address'):
        if len(LD.findall(page)) != 1:
            raise ValueError('Review JSON-LD placement before continuing.')
        page = LD.sub(lambda m: identity(m, row), page)
    if page.count('data-family-guide="'+escape(row['name'])+'"') != 1:
        raise ValueError('Guide does not match the expected branch.')
    updated, count = LABEL.subn(lambda m: m[1]+fragment+m[2], page)
    if count != 1:
        raise ValueError('Guide placement changed.')
    return updated


def publish(output, paths):
    rows = json.loads(DATA.read_text('utf8'))
    if not set(rows) <= paths:
        raise ValueError('A location route is missing from the sitemap.')
    for path, row in rows.items():
        if not path.startswith('/') or '..' in path.split('/'):
            raise ValueError('Invalid branch route.')
        file = output / path.lstrip('/') / 'index.html'
        source = file.read_bytes().decode('utf8')
        updated = revise(source, row)
        if source != updated:
            file.write_bytes(updated.encode('utf8'))
    return set(rows)
