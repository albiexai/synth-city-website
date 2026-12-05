#!/usr/bin/env python3
"""Negative and positive checks for scripts/check-pages.py.

Builds a small fixture output in a temporary directory and proves:
- a complete fixture passes,
- deleting a font referenced from CSS url() fails,
- replacing that CSS url() with an external URL fails.

Run after `npm run build` is not required; the fixture is self-contained.
Exit code 1 if any expectation does not hold.
"""

import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts" / "check-pages.py"

HTML = """<!doctype html>
<html><head>
<link rel="canonical" href="https://albiex.org/">
<link rel="stylesheet" href="/assets/style.css">
</head><body><video src="/assets/clip.mp4" poster="/assets/clip-poster.webp"></video><a href="/docs/guide/installation">installation guide</a></body></html>
"""

CSS = "@font-face { font-family: 'Fixture'; src: url('/fonts/fixture.woff2') format('woff2'); }\n"

ROADMAP_MD = """# Roadmap

Intro line.

## Now: 4.4.2 (released 2026-12-03)

Shipped.

## Next: 4.5, shared factory

Planned (#1961).
"""

ROADMAP_HTML = """<!doctype html>
<html><head>
<link rel="canonical" href="https://albiex.org/roadmap/">
<link rel="stylesheet" href="/assets/style.css">
</head><body>
<h1>Roadmap</h1>
<h2>Now: 4.4.2 (released 2026-12-03)</h2>
<h2>Next: 4.5, shared factory</h2>
</body></html>
"""


def run_checker(dist):
    result = subprocess.run(
        [sys.executable, str(CHECKER), str(dist)],
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout + result.stderr


def build_fixture(base):
    dist = base / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "fonts").mkdir()
    (dist / "index.html").write_text(HTML, encoding="utf-8")
    (dist / "assets" / "style.css").write_text(CSS, encoding="utf-8")
    (dist / "assets" / "clip.mp4").write_bytes(b"mp4")
    (dist / "assets" / "clip-poster.webp").write_bytes(b"webp")
    (dist / "fonts" / "fixture.woff2").write_bytes(b"fixture")
    (dist / "fonts" / "LICENSE-OFL.txt").write_text(
        "SIL Open Font License fixture\n", encoding="utf-8"
    )
    (dist / "docs" / "guide").mkdir(parents=True)
    (dist / "docs" / "guide" / "installation.html").write_text(
        "<html>guide</html>\n", encoding="utf-8"
    )
    (base / "src" / "data").mkdir(parents=True)
    (base / "src" / "data" / "ROADMAP.md").write_text(ROADMAP_MD, encoding="utf-8")
    (dist / "roadmap").mkdir(parents=True)
    (dist / "roadmap" / "index.html").write_text(ROADMAP_HTML, encoding="utf-8")
    return dist


def main():
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        base = pathlib.Path(tmp)

        dist = build_fixture(base / "ok")
        code, out = run_checker(dist)
        if code != 0:
            failures.append(f"complete fixture must pass, got exit {code}: {out}")

        dist = build_fixture(base / "missing-font")
        (dist / "fonts" / "fixture.woff2").unlink()
        code, out = run_checker(dist)
        if code == 0:
            failures.append("deleted CSS-referenced font must fail, got success")

        dist = build_fixture(base / "missing-licence")
        (dist / "fonts" / "LICENSE-OFL.txt").unlink()
        code, out = run_checker(dist)
        if code == 0:
            failures.append("deleted font licence file must fail, got success")

        dist = build_fixture(base / "missing-docs-target")
        (dist / "docs" / "guide" / "installation.html").unlink()
        code, out = run_checker(dist)
        if code == 0:
            failures.append("deleted docs .html target must fail, got success")

        dist = build_fixture(base / "noindex")
        (dist / "index.html").write_text(
            HTML.replace("<head>", '<head>\n<meta name="robots" content="noindex, nofollow">'),
            encoding="utf-8",
        )
        code, out = run_checker(dist)
        if code == 0:
            failures.append("a production page with noindex must fail, got success")

        dist = build_fixture(base / "external-font")
        (dist / "assets" / "style.css").write_text(
            CSS.replace("/fonts/fixture.woff2", "https://example.com/fixture.woff2"),
            encoding="utf-8",
        )
        code, out = run_checker(dist)
        if code == 0:
            failures.append("external CSS url() must fail, got success")

        dist = build_fixture(base / "missing-poster")
        (dist / "assets" / "clip-poster.webp").unlink()
        code, out = run_checker(dist)
        if code == 0:
            failures.append("missing video poster must fail, got success")

        dist = build_fixture(base / "external-stylesheet")
        (dist / "index.html").write_text(
            HTML.replace("/assets/style.css", "https://example.com/style.css"),
            encoding="utf-8",
        )
        code, out = run_checker(dist)
        if code == 0:
            failures.append("external stylesheet link must fail, got success")

        dist = build_fixture(base / "missing-roadmap-source")
        (base / "missing-roadmap-source" / "src" / "data" / "ROADMAP.md").unlink()
        code, out = run_checker(dist)
        if code == 0:
            failures.append("missing synced ROADMAP.md must fail, got success")

        dist = build_fixture(base / "empty-roadmap-source")
        (base / "empty-roadmap-source" / "src" / "data" / "ROADMAP.md").write_text(
            "   \n\t\n", encoding="utf-8"
        )
        code, out = run_checker(dist)
        if code == 0:
            failures.append("empty synced ROADMAP.md must fail, got success")

        dist = build_fixture(base / "missing-roadmap-page")
        (dist / "roadmap" / "index.html").unlink()
        code, out = run_checker(dist)
        if code == 0:
            failures.append("missing built /roadmap page must fail, got success")

        dist = build_fixture(base / "roadmap-two-h1")
        (dist / "roadmap" / "index.html").write_text(
            ROADMAP_HTML.replace("<h1>Roadmap</h1>", "<h1>Roadmap</h1><h1>Extra</h1>"),
            encoding="utf-8",
        )
        code, out = run_checker(dist)
        if code == 0:
            failures.append("/roadmap with two <h1> headings must fail, got success")

        dist = build_fixture(base / "roadmap-missing-heading")
        (dist / "roadmap" / "index.html").write_text(
            ROADMAP_HTML.replace("<h2>Next: 4.5, shared factory</h2>", ""),
            encoding="utf-8",
        )
        code, out = run_checker(dist)
        if code == 0:
            failures.append("/roadmap missing a ## heading from ROADMAP.md must fail, got success")

    for failure in failures:
        print("FAIL", failure)
    if failures:
        return 1
    print(
        "test-check-pages: OK (pass, missing-font, missing-licence, noindex, external-url, "
        "missing/empty ROADMAP.md, missing/bad /roadmap headings)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
