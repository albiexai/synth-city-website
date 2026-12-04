#!/usr/bin/env python3
"""Determine whether a newly built VitePress docs/ directory has real changes
compared with the existing docs/ directory.

VitePress's local search plugin assigns numeric document IDs in async
completion order, so rebuilding the exact same commit can change the 8-char
content hashes of four search/shell chunks (app, @localSearchIndexroot,
VPLocalSearchBox, theme) and the <script>/<link> tags referencing them in HTML,
even when no page content, CSS, font, image, or hashmap entry changed.

Exit codes:
  0  real changes detected (sync should replace docs/ and publish a branch)
  1  byte-for-byte identical (no changes at all)
  2  usage / missing directory error
  3  only the four VitePress shell/search chunks (and HTML refs to them) differ
"""

import pathlib
import re
import sys

# The four VitePress shell/search chunks whose hashes cascade from MiniSearch
# async document-ID ordering even on identical inputs.
VOLATILE_CHUNK_PATTERNS = [
    re.compile(r"assets/app\.[A-Za-z0-9_-]{8}\.js$"),
    re.compile(r"assets/chunks/@localSearchIndexroot\.[A-Za-z0-9_-]{8}\.js$"),
    re.compile(r"assets/chunks/VPLocalSearchBox\.[A-Za-z0-9_-]{8}\.js$"),
    re.compile(r"assets/chunks/theme\.[A-Za-z0-9_-]{8}\.js$"),
]

HTML_HASH_SCRUB = [
    (re.compile(r"(/docs/assets/app\.)[A-Za-z0-9_-]{8}(\.js)"), r"\1__HASH__\2"),
    (
        re.compile(r"(/docs/assets/chunks/@localSearchIndexroot\.)[A-Za-z0-9_-]{8}(\.js)"),
        r"\1__HASH__\2",
    ),
    (
        re.compile(r"(/docs/assets/chunks/VPLocalSearchBox\.)[A-Za-z0-9_-]{8}(\.js)"),
        r"\1__HASH__\2",
    ),
    (re.compile(r"(/docs/assets/chunks/theme\.)[A-Za-z0-9_-]{8}(\.js)"), r"\1__HASH__\2"),
]


def is_volatile_chunk(rel_posix):
    return any(p.match(rel_posix) for p in VOLATILE_CHUNK_PATTERNS)


def scrub_html(text):
    for pattern, repl in HTML_HASH_SCRUB:
        text = pattern.sub(repl, text)
    return text


def collect_files(root):
    result = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            result[rel] = p
    return result


def main():
    if len(sys.argv) != 3:
        print("Usage: docs-changed.py <existing-docs-dir> <built-docs-dir>", file=sys.stderr)
        return 2

    old_dir = pathlib.Path(sys.argv[1]).resolve()
    new_dir = pathlib.Path(sys.argv[2]).resolve()
    if not old_dir.is_dir() or not new_dir.is_dir():
        print("docs-changed: both directories must exist", file=sys.stderr)
        return 2

    old_files = collect_files(old_dir)
    new_files = collect_files(new_dir)

    old_stable = {k: v for k, v in old_files.items() if not is_volatile_chunk(k)}
    new_stable = {k: v for k, v in new_files.items() if not is_volatile_chunk(k)}

    added = sorted(set(new_stable) - set(old_stable))
    removed = sorted(set(old_stable) - set(new_stable))
    if added or removed:
        print(f"docs-changed: changed (added={len(added)}, removed={len(removed)})")
        return 0

    for rel, old_path in old_stable.items():
        new_path = new_stable[rel]
        if rel.endswith(".html"):
            old_text = scrub_html(old_path.read_text(encoding="utf-8"))
            new_text = scrub_html(new_path.read_text(encoding="utf-8"))
            if old_text != new_text:
                print(f"docs-changed: changed ({rel})")
                return 0
        else:
            if old_path.read_bytes() != new_path.read_bytes():
                print(f"docs-changed: changed ({rel})")
                return 0

    raw_identical = set(old_files) == set(new_files) and all(
        old_files[rel].read_bytes() == new_files[rel].read_bytes() for rel in old_files
    )
    if raw_identical:
        print("docs-changed: unchanged (identical)")
        return 1

    print("docs-changed: only VitePress shell/search chunks differ; not published")
    return 3


if __name__ == "__main__":
    sys.exit(main())
