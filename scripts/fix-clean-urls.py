#!/usr/bin/env python3
"""Prefer clean URLs in sitemap + canonical tags for GitHub Pages.

GitHub Pages serves page.html at /page (no trailing slash) and
dir/index.html at /dir/. Quarto's default sitemap uses .html paths;
this script rewrites those to the clean form and injects matching
canonical tags so search engines consolidate duplicates.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

SITE_URL = "https://holobrain.ai"
OUTPUT = Path(os.environ.get("QUARTO_PROJECT_OUTPUT_DIR", "_site"))

LOC_RE = re.compile(r"<loc>(.*?)</loc>")
CANONICAL_RE = re.compile(r'<link\s+rel=["\']canonical["\'][^>]*>\s*', re.I)
OG_URL_RE = re.compile(
    r'(<meta\s+property=["\']og:url["\']\s+content=["\'])(.*?)(["\'])',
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


def main() -> None:
    if not OUTPUT.exists():
        raise SystemExit(f"Output directory not found: {OUTPUT}")
    rewrite_sitemap()
    inject_canonicals()


if __name__ == "__main__":
    main()
