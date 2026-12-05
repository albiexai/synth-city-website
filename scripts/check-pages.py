#!/usr/bin/env python3
"""Check the built website output in dist/.

For every built HTML page this verifies:
- every local href/src target exists in the built output,
- every CSS url() target (in stylesheet files and inline styles) is local
  and exists in the built output,
- no external request URLs are present (fonts and assets are self-hosted),
- the page does not carry a noindex robots directive (production, since the v4.0.0 go-live).

Usage: python3 scripts/check-pages.py [dist-dir]
Exit code 1 lists every problem found.
"""

import html.parser
import pathlib
import re
import sys
import urllib.parse

CSS_URL = re.compile(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)")


class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
        self.style_text = []
        self.robots_noindex = False
        self.h1s = []
        self.h2s = []
        self._in_style = False
        self._heading_tag = None
        self._heading_buf = []

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "style":
            self._in_style = False
        if tag == self._heading_tag:
            text = " ".join("".join(self._heading_buf).split())
            if tag == "h1":
                self.h1s.append(text)
            elif tag == "h2":
                self.h2s.append(text)
            self._heading_tag = None
            self._heading_buf = []

    def handle_data(self, data):
        if self._in_style:
            self.style_text.append(data)
        if self._heading_tag is not None:
            self._heading_buf.append(data)

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "style":
            self._in_style = True
        if tag in ("h1", "h2"):
            self._heading_tag = tag
            self._heading_buf = []
        attributes = dict(attrs)
        rel = (attributes.get("rel") or "").lower().split()
        for name in ("href", "src", "poster"):
            value = attributes.get(name)
            if value:
                # Resource loads (link, script, img, video) must be self-hosted.
                # Plain <a> navigation links and <link rel="canonical"> metadata
                # may point off-site.
                self.refs.append((tag, rel, value))
        if tag == "meta" and attributes.get("name") == "robots":
            content = attributes.get("content", "")
            if "noindex" in content:
                self.robots_noindex = True


def check_roadmap(dist, errors):
    """Verify synced ROADMAP.md and built /roadmap/ page headings."""
    roadmap_src = dist.parent / "src" / "data" / "ROADMAP.md"
    if not roadmap_src.is_file():
        errors.append("src/data/ROADMAP.md: missing synced roadmap source file")
        return

    raw = roadmap_src.read_text(encoding="utf-8")
    if not raw.strip():
        errors.append("src/data/ROADMAP.md: synced roadmap source file is empty")
        return

    expected_h2s = [
        " ".join(line[3:].strip().split())
        for line in raw.splitlines()
        if line.startswith("## ") and line[3:].strip()
    ]
    if not expected_h2s:
        errors.append("src/data/ROADMAP.md: no ## headings found in synced roadmap source")
        return

    roadmap_page = dist / "roadmap" / "index.html"
    if not roadmap_page.is_file():
        errors.append("roadmap/index.html: missing built /roadmap page")
        return

    parser = Page()
    parser.feed(roadmap_page.read_text(encoding="utf-8"))

    non_empty_h1s = [h for h in parser.h1s if h]
    if len(non_empty_h1s) != 1:
        errors.append(
            f"roadmap/index.html: expected exactly 1 non-empty <h1>, found {len(non_empty_h1s)}"
        )

    rendered_h2s = set(parser.h2s)
    for heading in expected_h2s:
        if heading not in rendered_h2s:
            errors.append(f"roadmap/index.html: missing ## heading from ROADMAP.md: {heading}")


def check_css_urls(text, base_dir, dist, label, errors):
    """Every url() in CSS must be local and exist in the built output."""
    for ref in CSS_URL.findall(text):
        ref = ref.strip()
        if not ref or ref.startswith("#"):
            continue
        parts = urllib.parse.urlsplit(ref)
        if parts.scheme in ("data",):
            continue
        if parts.scheme or parts.netloc:
            errors.append(f"{label}: external CSS resource URL: {ref}")
            continue
        path = urllib.parse.unquote(parts.path)
        if not path:
            continue
        if path.startswith("/"):
            target = dist / path.lstrip("/")
        else:
            target = (base_dir / path).resolve()
        if not target.exists():
            errors.append(f"{label}: missing CSS-referenced target: {ref}")


def main():
    dist = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "dist").resolve()
    if not dist.is_dir():
        print(f"ERROR built output directory not found: {dist}")
        return 1

    # The three website pages only. dist/docs/ is the generated VitePress
    # tree, carried through unchanged; it is not part of this check.
    pages = sorted(
        page for page in dist.rglob("*.html") if "docs" not in page.relative_to(dist).parts
    )
    if not pages:
        print(f"ERROR no built HTML pages under {dist}")
        return 1

    errors = []
    for page in pages:
        relative = page.relative_to(dist)
        parser = Page()
        parser.feed(page.read_text(encoding="utf-8"))

        if parser.robots_noindex:
            errors.append(f"{relative}: production page carries a noindex robots meta")

        for tag, rel, ref in parser.refs:
            if ref.startswith("#"):
                continue
            parts = urllib.parse.urlsplit(ref)
            if parts.scheme or parts.netloc:
                if tag == "link" and "canonical" in rel:
                    continue
                if tag in ("link", "script", "img", "video", "source"):
                    errors.append(f"{relative}: external request URL: {ref}")
                continue
            if parts.scheme in ("mailto", "tel", "data"):
                continue
            path = urllib.parse.unquote(parts.path)
            if not path:
                continue
            target = dist / path.lstrip("/")
            if path.endswith("/"):
                target = target / "index.html"
            elif not target.suffix:
                # Clean routes are served as <route>/index.html, or as
                # <route>.html for the VitePress files under docs/.
                if not target.exists():
                    target = target / "index.html"
                if not target.exists():
                    target = dist / (path.lstrip("/") + ".html")
            if not target.exists():
                errors.append(f"{relative}: missing local target: {ref}")

        # Inline <style> CSS dependencies follow the same rule.
        for style_text in parser.style_text:
            check_css_urls(style_text, page.parent, dist, str(relative), errors)

    # Stylesheet files: follow every url() (fonts, images) to its target.
    stylesheets = sorted(
        sheet for sheet in dist.rglob("*.css") if "docs" not in sheet.relative_to(dist).parts
    )
    for sheet in stylesheets:
        relative = sheet.relative_to(dist)
        check_css_urls(
            sheet.read_text(encoding="utf-8"), sheet.parent, dist, str(relative), errors
        )

    # Self-hosted fonts must ship with their licence (SIL OFL 1.1).
    fonts_dir = dist / "fonts"
    if fonts_dir.is_dir() and any(fonts_dir.glob("*.woff2")):
        licence = fonts_dir / "LICENSE-OFL.txt"
        if not licence.is_file() or "Open Font License" not in licence.read_text(
            encoding="utf-8", errors="ignore"
        ):
            errors.append("fonts/LICENSE-OFL.txt: missing font licence file in built output")

    # /roadmap must exist, have exactly one <h1>, and contain every ## heading from ROADMAP.md.
    check_roadmap(dist, errors)

    for message in sorted(set(errors)):
        print("ERROR", message)
    if errors:
        return 1
    print(f"check-pages: OK ({len(pages)} built pages checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
