import json
from pathlib import Path, PurePosixPath
import re
import sys
from urllib.parse import quote, unquote, urlsplit

def literal(value):
    value = re.sub(r"\\([()+.])", r"\1", value)
    if any(ch in value for ch in ("\\", ":", "*", "[", "]", "|", "?", "\r", "\n", "\t", " ")):
        raise ValueError(f"Unsupported literal: {value}")
    return value

def redirects(conf):
    entries = {}
    aliases = {}
    for rule in conf.get("redirects") or []:
        old, destination = rule["source"], rule["destination"]
        if rule.get("has") or rule.get("missing"):
            only_old_vercel_alias = (
                not rule.get("missing") and len(rule["has"]) == 1
                and rule["has"][0].get("type") == "host"
                and rule["has"][0].get("value","").replace("\\","").endswith(".vercel.app")
            )
            if only_old_vercel_alias:
                continue  # The old Vercel alias is still served by Vercel.
            raise ValueError(f"Unsupported host or request condition: {old}")
        if old in ("/index.html", "/:path*/index.html"):
            continue
        parsed = urlsplit(destination)
        if parsed.hostname == conf["host"]:
            destination = parsed.path + (("?" + parsed.query) if parsed.query else "") + (("#" + parsed.fragment) if parsed.fragment else "")
        if old.endswith("(/)?"):
            optional_slash = True
            old = old[:-4]
        else:
            optional_slash = False
        group = re.fullmatch(r"([^:]*):[A-Za-z]+\(((?:\\.|[^()])+)\)", old)
        splat = re.fullmatch(r"([^:]*):([A-Za-z]+)\*", old)
        if group:
            old = literal(group.group(1) + group.group(2))
        elif splat:
            old = literal(splat.group(1)) + "*"
            destination = destination.replace(":"+splat.group(2)+"*",":splat")
            if ":"+splat.group(2) in destination:
                raise ValueError("Placeholder conversion failed")
        else:
            old = literal(old)
        paths = [old.rstrip("/"), old.rstrip("/") + "/"] if optional_slash else [old]
        for path in paths:
            for text in (path,destination):
                if not text or any(ch.isspace() for ch in text):
                    raise ValueError("Cloudflare redirect path contains whitespace")
            if path == destination:
                continue
            entry = (destination, rule.get("statusCode", 308 if rule.get("permanent") else 307))
            target = urlsplit(destination)
            if not target.hostname and not target.query and unquote(path) == unquote(target.path):
                aliases[path] = entry  # Pages would redirect the normalized address to itself.
                continue
            if path in entries and entries[path] != entry:
                raise ValueError(f"Conflicting rule for {path}")
            entries[path] = entry
    static = [(a,b) for a,b in entries.items() if "*" not in a]
    dynamic = [(a,b) for a,b in entries.items() if "*" in a]
    if len(static) > 2000 or len(dynamic) > 100:
        raise ValueError("Too many redirect rules for Pages")
    lines = [f"{src} {dest} {code}" for src,(dest,code) in static+dynamic]
    if any(len(line)>1000 for line in lines):
        raise ValueError("Redirect line exceeds Pages limit")
    return lines, aliases

def normalized_header_target(value):
    extension = re.search(r"/\(\.\*\)(\.[A-Za-z0-9]+)$", value)
    if extension:
        return literal(value[:extension.start()]) + "/*" + extension.group(1)
    value = re.sub(r"/(?:\(\.\*\)|:[A-Za-z_][A-Za-z_0-9]*\*)$", "/*", value)
    if value.endswith("/*"):
        return literal(value[:-1])+"*"
    return literal(value)

def header_source_for_public_file(path):
    return "/" + path

def compact_cache_headers(rules, output):
    if len(rules) <= 100:
        return rules
    entries = {}
    for n,(pattern, fields) in enumerate(rules):
        if len(fields) == 1 and fields[0][0].lower()=="cache-control" and "*" not in pattern:
            entries.setdefault(PurePosixPath(pattern).parent.as_posix(),[]).append((n,pattern,fields))
    matched = {}
    removed = set()
    for parent,group in entries.items():
        if parent == "/" or len(group) < 5 or len({item[2][0][1] for item in group}) != 1:
            continue
        folder = output / unquote(parent).lstrip("/")
        if not folder.is_dir():
            continue
        expected = {unquote(item[1]) for item in group}
        real = {header_source_for_public_file(f.relative_to(output).as_posix()) for f in folder.rglob("*") if f.is_file()}
        if real and real.issubset(expected):
            first,*remaining = [item[0] for item in group]
            matched[first]=(parent+"/*",group[0][2])
            removed.update(remaining)
    result = [matched.get(i, row) for i,row in enumerate(rules) if i not in removed]
    if len(result) > 100:
        raise ValueError(f"{len(result)} header blocks after safe identical-cache consolidation")
    return result

def headers(conf, output):
    rules=[]
    for rule in conf.get("headers") or []:
        if (rule.get("source") == "/assets/:path*"
                and rule.get("has") == [{"type": "query", "key": "v", "value": "[0-9a-f]{16}"}]
                and not rule.get("missing")
                and rule.get("headers") == [{"key": "Cache-Control", "value": "public, max-age=31536000, immutable"}]):
            # Pages headers cannot match query parameters. Retain the default
            # cache lifetime for these assets, especially unversioned URLs.
            continue
        if rule.get("has") or rule.get("missing"):
            raise ValueError("Unsupported conditional header rule")
        pattern=normalized_header_target(rule["source"])
        fields=[]
        for header in rule["headers"]:
            key,value=header["key"], header["value"]
            if any(ch in key+value for ch in "\r\n") or len(key+value)>1900:
                raise ValueError("Header contains invalid control characters or length")
            fields.append((key,value))
        rules.append((pattern,fields))
    rules=compact_cache_headers(rules,output)
    already=[]
    lines=[]
    for pattern,fields in rules:
        block=[pattern]
        for key, value in fields:
            if any(key.lower() in keys and (
                previous == pattern or
                (previous.endswith("*") and pattern.startswith(previous[:-1]))
            ) for previous,keys in already):
                block.append("  ! "+key)
            block.append(f"  {key}: {value}")
        lines.append("\n".join(block))
        already.append((pattern, {key.lower() for key,_ in fields}))
    return lines

from hashlib import sha256
from xml.etree import ElementTree


def prepare(config, output, host, project):
    if config.get("routes") or config.get("rewrites"):
        raise ValueError("Review the routing rules before publishing this static release.")

    if host == "xn--3e0bz50bxucwzc.com":
        # This site's legacy redirects run in Cloudflare Bulk Redirects.
        digest = sha256(json.dumps(config.get("redirects"), sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        if digest != "43997b21ffb4a27897a330153f276289ccfc606a4727c35f951c74840b5446ae":
            raise ValueError("Update the Cloudflare Bulk Redirects list before changing these redirect rules.")
        redirect_lines = []
    else:
        redirect_lines, _ = redirects({**config, "host": host})

    header_blocks = headers(config, output)
    header_blocks.append(f"https://{project}.pages.dev/*\n  X-Robots-Tag: noindex")
    if len(header_blocks) > 100:
        raise ValueError("Cloudflare Pages has a maximum of 100 header rules.")

    for file in ("index.html", "404.html", "robots.txt", "sitemap.xml"):
        if not (output / file).is_file():
            raise ValueError(f"Release is missing {file}.")

    locations = ElementTree.parse(output / "sitemap.xml").findall("{*}url/{*}loc")
    if not locations:
        raise ValueError("Release sitemap is empty.")
    for node in locations:
        url = urlsplit(node.text or "")
        if url.scheme != "https" or url.hostname != host:
            raise ValueError(f"Unexpected sitemap address: {node.text}")
        route = PurePosixPath(unquote(url.path).lstrip("/"))
        if ".." in route.parts:
            raise ValueError(f"Unexpected sitemap path: {node.text}")
        page = output.joinpath(*route.parts)
        path_candidates = (page, page / "index.html", page.with_suffix(".html")) if route.parts else (output / "index.html",)
        if not any(candidate.is_file() for candidate in path_candidates):
            raise ValueError(f"Release does not contain the sitemap page: {node.text}")

    controls = {"_headers": "\n\n".join(header_blocks) + "\n"}
    if redirect_lines:
        controls["_redirects"] = "\n".join(redirect_lines) + "\n"
    return controls, len(locations)


def main():
    host, project = sys.argv[1:3]
    config = json.loads(Path("vercel.json").read_text(encoding="utf-8-sig"))
    output = Path(".public-release")
    not_found = output / "404.html"
    if output.is_dir() and not not_found.exists():
        not_found.write_text('<!doctype html>\n<html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n<title>페이지를 찾을 수 없습니다</title>\n<main><h1>페이지를 찾을 수 없습니다</h1><p>주소를 확인하거나 홈페이지에서 필요한 정보를 찾아보세요.</p><a href="/">홈페이지로 돌아가기</a></main>\n</html>\n', encoding="utf-8")
    controls, urls = prepare(config, output, host, project)
    for name, content in controls.items():
        (output / name).write_text(content, encoding="utf-8", newline="\n")
    from practice import publish
    publish(output, host)
    assets = [file for file in output.rglob("*") if file.is_file()]
    if len(assets) > 20_000 or any(file.stat().st_size > 25 * 1024 * 1024 for file in assets):
        raise ValueError("The release exceeds the Cloudflare Pages Free size limits.")
    from local_note import publish_local
    publish_local(output, host)
    from local_facts import publish as publish_facts
    publish_facts(output, host)
    from lesson_route import publish as publish_choices
    publish_choices(output)
    from grade_answer import publish as publish_grades
    publish_grades(output)
    from family_path import publish as publish_family_paths
    publish_family_paths(output)
    from local_questions import publish as publish_reading
    publish_reading(output)
    print(f"Verified {urls:,} sitemap URLs and {len(assets):,} release files.")


if __name__ == "__main__":
    main()
