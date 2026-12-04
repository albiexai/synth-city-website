#!/usr/bin/env python3
"""Audit the built /docs/ bundle inside dist/docs/.

Enforces three invariants across every HTML and CSS file under dist/docs/:
  1. Zero external requests: no http(s):// or protocol-relative URLs in resource
     tags (<link>, <script>, <img>, <video>, <source>), inline <style>, or CSS
     @import / url() rules. (Plain <a href> and <link rel="canonical"> may point
     off-site.)
  2. Every internal link (<a href>) and local asset/resource resolves to an
     existing file inside dist/ (handling /docs/ clean routes, .html fallbacks,
     and root site routes such as / and /how-it-works/).
  3. Fonts load from /docs/fonts/: at least one @font-face rule declares a
     /docs/fonts/*.woff2 file, every @font-face url() points inside /docs/fonts/
     and resolves to a non-empty file, and dist/docs/fonts/LICENSE-OFL.txt
     carries the SIL Open Font License.

Usage: python3 scripts/audit-docs.py [dist]
"""

import html.parser
import pathlib
import re
import sys
import urllib.parse

CSS_URL = re.compile(r"url\(\s*['\"]?([^'\"\)\s]+)['\"]?\s*\)", re.IGNORECASE)
CSS_IMPORT = re.compile(
    r"@import\s*(?:url\(\s*['\"]?([^'\"\)\s]+)['\"]?\s*\)|['\"]([^'\"]+)['\"])",
    re.IGNORECASE,
)
FONT_FACE = re.compile(r"@font-face\s*\{([^}]*)\}", re.IGNORECASE | re.DOTALL)
FONT_FAMILY = re.compile(r"font-family\s*:\s*['\"]?([^;'\"\}]+)['\"]?", re.IGNORECASE)


class DocsPage(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
        self.style_text = []
        self._in_style = False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "style":
            self._in_style = True
            return
        attributes = dict(attrs)
        rel = (attributes.get("rel") or "").lower().split()
        for name in ("href", "src", "poster"):
            value = attributes.get(name)
            if value:
                self.refs.append((tag, rel, value.strip()))

    def handle_endtag(self, tag):
        if tag.lower() == "style":
            self._in_style = False

    def handle_data(self, data):
        if self._in_style:
            self.style_text.append(data)


def resolve_local_target(ref, base_dir, dist):
    parts = urllib.parse.urlsplit(ref)
    path = urllib.parse.unquote(parts.path)
    if not path:
        return None
    if path.startswith("/"):
        target = dist / path.lstrip("/")
    else:
        target = (base_dir / path).resolve()

    if path.endswith("/"):
        candidate = target / "index.html"
        return candidate if candidate.is_file() else None

    if target.is_file():
        return target
    if target.is_dir() and (target / "index.html").is_file():
        return target / "index.html"
    if not target.suffix:
        html_candidate = target.parent / (target.name + ".html")
        if html_candidate.is_file():
            return html_candidate
        index_candidate = target / "index.html"
        if index_candidate.is_file():
            return index_candidate
    return None


def is_external(parts, raw_ref):
    return bool(parts.scheme or parts.netloc or raw_ref.startswith("//"))


def check_css(text, base_dir, dist, label, errors, font_face_urls):
    for match in CSS_IMPORT.finditer(text):
        ref = (match.group(1) or match.group(2) or "").strip()
        if not ref or ref.startswith("#"):
            continue
        parts = urllib.parse.urlsplit(ref)
        if parts.scheme == "data":
            continue
        if is_external(parts, ref):
            errors.append(f"{label}: external CSS @import URL: {ref}")
            continue
        if resolve_local_target(ref, base_dir, dist) is None:
            errors.append(f"{label}: missing CSS @import target: {ref}")

    for match in CSS_URL.finditer(text):
        ref = match.group(1).strip()
        if not ref or ref.startswith("#"):
            continue
        parts = urllib.parse.urlsplit(ref)
        if parts.scheme == "data":
            continue
        if is_external(parts, ref):
            errors.append(f"{label}: external CSS resource URL: {ref}")
            continue
        if resolve_local_target(ref, base_dir, dist) is None:
            errors.append(f"{label}: missing CSS url() target: {ref}")

    for block in FONT_FACE.findall(text):
        family_match = FONT_FAMILY.search(block)
        family = family_match.group(1).strip() if family_match else ""
        for match in CSS_URL.finditer(block):
            ref = match.group(1).strip()
            if not ref or ref.startswith("data:"):
                continue
            font_face_urls.append((label, family, ref, base_dir))


def main():
    dist = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "dist").resolve()
    docs_dir = dist / "docs"
    if not docs_dir.is_dir():
        print(f"ERROR built docs directory not found: {docs_dir}")
        return 1

    pages = sorted(docs_dir.rglob("*.html"))
    if not pages:
        print(f"ERROR no built HTML pages under {docs_dir}")
        return 1

    errors = []
    font_face_urls = []
    docs_fonts_dir = (docs_dir / "fonts").resolve()

    for page in pages:
        relative = page.relative_to(dist)
        parser = DocsPage()
        parser.feed(page.read_text(encoding="utf-8"))

        for tag, rel, ref in parser.refs:
            if ref.startswith("#"):
                continue
            parts = urllib.parse.urlsplit(ref)
            if parts.scheme in ("mailto", "tel", "data", "javascript"):
                continue
            if is_external(parts, ref):
                if tag == "link" and "canonical" in rel:
                    continue
                if tag in ("link", "script", "img", "video", "source"):
                    errors.append(f"{relative}: external request URL: {ref}")
                continue
            if resolve_local_target(ref, page.parent, dist) is None:
                errors.append(f"{relative}: missing local target ({tag}): {ref}")

        for style_text in parser.style_text:
            check_css(style_text, page.parent, dist, str(relative), errors, font_face_urls)

    stylesheets = sorted(docs_dir.rglob("*.css"))
    if not stylesheets:
        errors.append("docs: no built CSS stylesheets found under dist/docs/")
    for sheet in stylesheets:
        relative = sheet.relative_to(dist)
        check_css(
            sheet.read_text(encoding="utf-8"),
            sheet.parent,
            dist,
            str(relative),
            errors,
            font_face_urls,
        )

    # Verify fonts are declared via @font-face:
    # - every @font-face url() must resolve locally inside dist/docs/ (non-empty)
    # - every custom theme font (non-VitePress-default Inter) must load from /docs/fonts/
    # - at least one @font-face loads from /docs/fonts/, and every .woff2 in dist/docs/fonts/ is wired
    docs_root = docs_dir.resolve()
    docs_font_targets = set()
    if not font_face_urls:
        errors.append("docs/fonts: no @font-face declarations found in built docs CSS")
    else:
        for label, family, ref, base_dir in font_face_urls:
            parts = urllib.parse.urlsplit(ref)
            if is_external(parts, ref):
                errors.append(f"{label}: external @font-face URL: {ref}")
                continue
            resolved = resolve_local_target(ref, base_dir, dist)
            if resolved is None:
                errors.append(f"{label}: missing @font-face target: {ref}")
                continue
            if resolved.stat().st_size == 0:
                errors.append(f"{label}: empty font file: {ref}")
                continue
            try:
                resolved.relative_to(docs_root)
            except ValueError:
                errors.append(f"{label}: @font-face URL resolves outside /docs/: {ref}")
                continue
            in_docs_fonts = False
            try:
                resolved.relative_to(docs_fonts_dir)
                in_docs_fonts = True
                docs_font_targets.add(resolved)
            except ValueError:
                pass
            if not in_docs_fonts and family.lower() != "inter":
                errors.append(f"{label}: custom @font-face ({family or 'unnamed'}) does not load from /docs/fonts/: {ref}")

    if not docs_font_targets:
        errors.append("docs/fonts: no @font-face rules load from /docs/fonts/")

    if not docs_fonts_dir.is_dir() or not any(docs_fonts_dir.glob("*.woff2")):
        errors.append("docs/fonts: missing self-hosted .woff2 font files under dist/docs/fonts/")
    else:
        for font_file in sorted(docs_fonts_dir.glob("*.woff2")):
            if font_file.resolve() not in docs_font_targets:
                errors.append(f"docs/fonts/{font_file.name}: font file present but not referenced by @font-face")
        licence = docs_fonts_dir / "LICENSE-OFL.txt"
        if not licence.is_file() or "Open Font License" not in licence.read_text(
            encoding="utf-8", errors="ignore"
        ):
            errors.append("docs/fonts/LICENSE-OFL.txt: missing font licence file in built docs")

    for message in sorted(set(errors)):
        print("ERROR", message)
    if errors:
        return 1
    print(
        f"audit-docs: OK ({len(pages)} docs pages, {len(stylesheets)} stylesheets, "
        f"{len(docs_font_targets)} self-hosted fonts in /docs/fonts/)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
