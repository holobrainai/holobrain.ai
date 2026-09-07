#!/usr/bin/env python3
"""Prefer clean URLs in sitemap, links, and canonical tags for GitHub Pages.

GitHub Pages serves page.html at /page (no trailing slash) and
dir/index.html at /dir/. Quarto's default output uses .html paths;
this script rewrites those to the clean form and injects matching
canonical tags so search engines consolidate duplicates.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from posixpath import join as posix_join
from posixpath import normpath

SITE_URL = "https://holobrain.ai"
OUTPUT = Path(os.environ.get("QUARTO_PROJECT_OUTPUT_DIR", "_site"))

LOC_RE = re.compile(r"<loc>(.*?)</loc>")
CANONICAL_RE = re.compile(r'<link\s+rel=["\']canonical["\'][^>]*>\s*', re.I)
OG_URL_RE = re.compile(
    r'(<meta\s+property=["\']og:url["\']\s+content=["\'])(.*?)(["\'])',
    re.I,
)
HREF_RE = re.compile(
    r'''(href=["'])([^"']+\.html(?:[?#][^"']*)?)(["'])''',
    re.I,
)


def to_clean_path(rel: str) -> str:
    rel = rel.replace("\\", "/").lstrip("/")
    if rel in ("", "index.html"):
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    if rel.endswith(".html"):
        return "/" + rel[: -len(".html")]
    if not rel.startswith("/"):
        return "/" + rel
    return rel


def to_clean_url(rel: str) -> str:
    path = to_clean_path(rel)
    if path == "/":
        return f"{SITE_URL}/"
    return f"{SITE_URL}{path}"


def split_suffix(url: str) -> tuple[str, str]:
    cut = len(url)
    hash_at = url.find("#")
    query_at = url.find("?")
    if hash_at != -1:
        cut = hash_at
    if query_at != -1:
        cut = min(cut, query_at)
    return url[:cut], url[cut:]


def clean_internal_href(href: str, page_rel: str) -> str:
    """Rewrite an internal .html href to a root-absolute clean path."""
    path, suffix = split_suffix(href)

    if path.startswith(("mailto:", "javascript:", "data:", "#")):
        return href

    site_prefix = ""
    if path.startswith(SITE_URL):
        site_prefix = SITE_URL
        path = path[len(SITE_URL) :]
    elif path.startswith(("http://", "https://", "//")):
        return href

    if not path.endswith(".html"):
        return href

    page_dir = Path(page_rel).parent.as_posix()
    if page_dir == ".":
        page_dir = ""

    if path.startswith("/"):
        resolved = path.lstrip("/")
    else:
        resolved = normpath(posix_join(page_dir, path)).lstrip("./")

    clean = to_clean_path(resolved)
    if site_prefix:
        return f"{site_prefix}{clean if clean != '/' else '/'}{suffix}"
    return f"{clean}{suffix}"


def rewrite_sitemap() -> None:
    sitemap = OUTPUT / "sitemap.xml"
    if not sitemap.exists():
        return

    def repl(match: re.Match[str]) -> str:
        loc = match.group(1).strip()
        if not loc.startswith(SITE_URL):
            return match.group(0)
        rel = loc[len(SITE_URL) :].lstrip("/")
        return f"<loc>{to_clean_url(rel)}</loc>"

    text = LOC_RE.sub(repl, sitemap.read_text(encoding="utf-8"))
    sitemap.write_text(text, encoding="utf-8")
    print(f"Updated clean URLs in {sitemap}")


def inject_canonicals() -> None:
    count = 0
    for html in OUTPUT.rglob("*.html"):
        if "site_libs" in html.parts:
            continue

        rel = html.relative_to(OUTPUT).as_posix()
        canonical = to_clean_url(rel)
        content = html.read_text(encoding="utf-8")
        tag = f'<link rel="canonical" href="{canonical}">'

        if CANONICAL_RE.search(content):
            content = CANONICAL_RE.sub(tag + "\n", content, count=1)
        elif "</head>" in content:
            content = content.replace("</head>", f"  {tag}\n</head>", 1)
        else:
            continue

        if OG_URL_RE.search(content):
            content = OG_URL_RE.sub(rf"\g<1>{canonical}\g<3>", content, count=1)

        html.write_text(content, encoding="utf-8")
        count += 1

    print(f"Set canonical URLs on {count} HTML page(s)")


def rewrite_hrefs() -> None:
    pages = 0
    links = 0
    for html in OUTPUT.rglob("*.html"):
        if "site_libs" in html.parts:
            continue

        rel = html.relative_to(OUTPUT).as_posix()
        content = html.read_text(encoding="utf-8")
        page_links = 0

        def repl(match: re.Match[str]) -> str:
            nonlocal page_links
            cleaned = clean_internal_href(match.group(2), rel)
            if cleaned != match.group(2):
                page_links += 1
            return f"{match.group(1)}{cleaned}{match.group(3)}"

        updated = HREF_RE.sub(repl, content)
        if page_links:
            html.write_text(updated, encoding="utf-8")
            pages += 1
            links += page_links

    print(f"Rewrote {links} .html href(s) on {pages} HTML page(s)")


def rewrite_search_json() -> None:
    search = OUTPUT / "search.json"
    if not search.exists():
        return

    data = json.loads(search.read_text(encoding="utf-8"))
    count = 0
    for item in data:
        href = item.get("href")
        if not href:
            continue
        cleaned = clean_internal_href(href, "")
        if cleaned != href:
            item["href"] = "/" if cleaned == "/" else cleaned.lstrip("/")
            count += 1

    if count:
        search.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"Rewrote {count} search href(s)")


def main() -> None:
    if not OUTPUT.exists():
        raise SystemExit(f"Output directory not found: {OUTPUT}")
    rewrite_sitemap()
    inject_canonicals()
    rewrite_hrefs()
    rewrite_search_json()


if __name__ == "__main__":
    main()
