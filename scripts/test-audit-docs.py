#!/usr/bin/env python3
"""Positive and negative tests for scripts/audit-docs.py."""

import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
AUDITOR = ROOT / "scripts" / "audit-docs.py"

INDEX_HTML = """<!doctype html>
<html><head>
<link rel="stylesheet" href="/docs/assets/style.css">
</head><body>
<a href="/">Home</a>
<a href="/docs/guide/how-it-works">How it works</a>
<a href="https://github.com/albiexai/synth-city">GitHub</a>
<img src="/docs/albiex-logo-compact-dark.svg" alt="Albiex Synth City">
</body></html>
"""

GUIDE_HTML = """<!doctype html>
<html><head><link rel="stylesheet" href="/docs/assets/style.css"></head>
<body><p>Guide</p></body></html>
"""

GOOD_CSS = """@font-face {
  font-family: 'Newsreader';
  src: url('/docs/fonts/newsreader.woff2') format('woff2');
}
body { background: #0C1521; }
"""


def run_auditor(dist):
    result = subprocess.run(
        [sys.executable, str(AUDITOR), str(dist)],
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout + result.stderr


def build_fixture(base):
    dist = base / "dist"
    (dist / "docs" / "assets").mkdir(parents=True)
    (dist / "docs" / "fonts").mkdir(parents=True)
    (dist / "docs" / "guide").mkdir(parents=True)
    (dist / "index.html").write_text("<html>home</html>\n", encoding="utf-8")
    (dist / "docs" / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    (dist / "docs" / "guide" / "how-it-works.html").write_text(GUIDE_HTML, encoding="utf-8")
    (dist / "docs" / "albiex-logo-compact-dark.svg").write_text("<svg/>", encoding="utf-8")
    (dist / "docs" / "assets" / "style.css").write_text(GOOD_CSS, encoding="utf-8")
    (dist / "docs" / "fonts" / "newsreader.woff2").write_bytes(b"woff2-data")
    (dist / "docs" / "fonts" / "LICENSE-OFL.txt").write_text(
        "SIL Open Font License 1.1\n", encoding="utf-8"
    )
    return dist


def main():
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        base = pathlib.Path(tmp)

        dist = build_fixture(base / "ok")
        code, out = run_auditor(dist)
        if code != 0:
            failures.append(f"complete fixture must pass, got exit {code}: {out}")

        dist = build_fixture(base / "external-import")
        (dist / "docs" / "assets" / "style.css").write_text(
            "@import url('https://fonts.googleapis.com/css2?family=Inter');\n" + GOOD_CSS,
            encoding="utf-8",
        )
        code, out = run_auditor(dist)
        if code == 0:
            failures.append("external CSS @import must fail, got success")

        dist = build_fixture(base / "minified-external-import")
        (dist / "docs" / "assets" / "style.css").write_text(
            '@import"https://fonts.googleapis.com/css2?family=Inter";' + GOOD_CSS,
            encoding="utf-8",
        )
        code, out = run_auditor(dist)
        if code == 0:
            failures.append("minified external CSS @import must fail, got success")

        dist = build_fixture(base / "external-script")
        (dist / "docs" / "index.html").write_text(
            INDEX_HTML.replace("</body>", '<script src="https://example.com/app.js"></script></body>'),
            encoding="utf-8",
        )
        code, out = run_auditor(dist)
        if code == 0:
            failures.append("external script URL must fail, got success")

        dist = build_fixture(base / "broken-link")
        (dist / "docs" / "guide" / "how-it-works.html").unlink()
        code, out = run_auditor(dist)
        if code == 0:
            failures.append("broken internal link must fail, got success")

        dist = build_fixture(base / "missing-asset")
        (dist / "docs" / "albiex-logo-compact-dark.svg").unlink()
        code, out = run_auditor(dist)
        if code == 0:
            failures.append("missing local image asset must fail, got success")

        dist = build_fixture(base / "font-outside-docs-fonts")
        (dist / "fonts").mkdir(parents=True)
        (dist / "fonts" / "other.woff2").write_bytes(b"woff2")
        (dist / "docs" / "assets" / "style.css").write_text(
            "@font-face { font-family: 'X'; src: url('/fonts/other.woff2') format('woff2'); }\n",
            encoding="utf-8",
        )
        code, out = run_auditor(dist)
        if code == 0:
            failures.append("@font-face outside /docs/fonts/ must fail, got success")

        dist = build_fixture(base / "missing-licence")
        (dist / "docs" / "fonts" / "LICENSE-OFL.txt").unlink()
        code, out = run_auditor(dist)
        if code == 0:
            failures.append("missing docs/fonts/LICENSE-OFL.txt must fail, got success")

    for msg in failures:
        print("FAIL", msg)
    if failures:
        return 1
    print(
        "test-audit-docs: OK (pass, external-import, external-script, broken-link, "
        "missing-asset, font-outside-docs-fonts, missing-licence)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
