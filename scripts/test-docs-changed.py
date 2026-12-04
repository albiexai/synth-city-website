#!/usr/bin/env python3
"""Tests for scripts/docs-changed.py."""

import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts" / "docs-changed.py"


def run_checker(old_dir, new_dir):
    res = subprocess.run(
        [sys.executable, str(CHECKER), str(old_dir), str(new_dir)],
        capture_output=True,
        text=True,
    )
    return res.returncode, res.stdout + res.stderr


def make_docs(root, app_hash="AAAAAAAA", search_hash="BBBBBBBB", body="Hello"):
    (root / "assets" / "chunks").mkdir(parents=True, exist_ok=True)
    (root / "fonts").mkdir(parents=True, exist_ok=True)
    (root / "hashmap.json").write_text('{"index.md":"11111111"}\n', encoding="utf-8")
    (root / "assets" / "style.12345678.css").write_text("body{color:#fff}\n", encoding="utf-8")
    (root / "assets" / f"app.{app_hash}.js").write_text("console.log(1)\n", encoding="utf-8")
    (root / "assets" / "chunks" / f"@localSearchIndexroot.{search_hash}.js").write_text(
        f"export default '{search_hash}'\n", encoding="utf-8"
    )
    (root / "fonts" / "newsreader.woff2").write_bytes(b"woff2")
    (root / "index.html").write_text(
        f'<script src="/docs/assets/app.{app_hash}.js"></script>'
        f'<link rel="modulepreload" href="/docs/assets/chunks/@localSearchIndexroot.{search_hash}.js">'
        f"<main>{body}</main>\n",
        encoding="utf-8",
    )


def main():
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        base = pathlib.Path(tmp)

        # 1. Identical -> exit 1 (unchanged)
        a, b = base / "eq-a", base / "eq-b"
        make_docs(a)
        make_docs(b)
        code, out = run_checker(a, b)
        if code != 1:
            failures.append(f"identical trees must return 1, got {code}: {out}")

        # 2. Only VitePress volatile search/shell hashes differ -> exit 3
        a, b = base / "hash-a", base / "hash-b"
        make_docs(a, app_hash="11111111", search_hash="22222222")
        make_docs(b, app_hash="99999999", search_hash="88888888")
        code, out = run_checker(a, b)
        if code != 3 or "only VitePress shell/search chunks differ; not published" not in out:
            failures.append(f"search-chunk hash-only diff must return 3 with summary text, got {code}: {out}")

        # 3. HTML content change -> exit 0 (changed)
        a, b = base / "html-a", base / "html-b"
        make_docs(a, body="Old")
        make_docs(b, body="New")
        code, out = run_checker(a, b)
        if code != 0:
            failures.append(f"HTML content diff must return 0, got {code}: {out}")

        # 4. CSS change -> exit 0 (changed)
        a, b = base / "css-a", base / "css-b"
        make_docs(a)
        make_docs(b)
        (b / "assets" / "style.12345678.css").write_text("body{color:#000}\n", encoding="utf-8")
        code, out = run_checker(a, b)
        if code != 0:
            failures.append(f"CSS diff must return 0, got {code}: {out}")

        # 5. Added file -> exit 0 (changed)
        a, b = base / "add-a", base / "add-b"
        make_docs(a)
        make_docs(b)
        (b / "new.html").write_text("<html>new</html>\n", encoding="utf-8")
        code, out = run_checker(a, b)
        if code != 0:
            failures.append(f"added file must return 0, got {code}: {out}")

    for msg in failures:
        print("FAIL", msg)
    if failures:
        return 1
    print("test-docs-changed: OK (identical, search-hash-only, html-diff, css-diff, added-file)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
