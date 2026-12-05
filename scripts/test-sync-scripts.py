#!/usr/bin/env python3
"""Tests for scripts/sync-docs.sh and scripts/sync-roadmap.sh.

Uses an isolated local git fixture repository (zero network access) to prove:
- scripts/sync-docs.sh refuses 'master', empty, unknown tags, branch names,
  short SHAs, off-master SHAs, and leading hyphens before running npm.
- scripts/sync-docs.sh succeeds for a release tag and a full 40-char master
  SHA, replacing docs/ while leaving src/data/ROADMAP.md byte-identical.
- scripts/sync-roadmap.sh defaults to 'master', accepts tags and full 40-char
  master SHAs, refuses invalid refs, never invokes npm, and leaves docs/
  byte-identical.
"""
import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SYNC_DOCS = ROOT / "scripts" / "sync-docs.sh"
SYNC_ROADMAP = ROOT / "scripts" / "sync-roadmap.sh"


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def tree_digest(directory: Path) -> list[tuple[str, str]]:
    entries = []
    for path in sorted(directory.rglob("*")):
        rel = path.relative_to(directory).as_posix()
        if path.is_file():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            entries.append((rel, digest))
        elif path.is_dir():
            entries.append((rel + "/", "DIR"))
    return entries


def make_fixture_repo(base: Path) -> dict[str, str]:
    bare = base / "synth-city.git"
    work = base / "synth-city-work"
    subprocess.run(["git", "init", "--bare", "-q", str(bare)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "master", str(work)], check=True)
    git(work, "config", "user.name", "Fixture")
    git(work, "config", "user.email", "fixture@example.com")

    def write_docs_fixture(heading: str) -> None:
        docs = work / "docs"
        docs.mkdir(exist_ok=True)
        pkg = {
            "name": "fixture-docs",
            "version": "1.0.0",
            "scripts": {
                "build": (
                    "node -e \"const fs=require('fs');"
                    "fs.mkdirSync('.vitepress/dist',{recursive:true});"
                    f"fs.writeFileSync('.vitepress/dist/index.html','<h1>{heading}</h1>\\n');\""
                )
            },
        }
        lock = {
            "name": "fixture-docs",
            "version": "1.0.0",
            "lockfileVersion": 3,
            "requires": True,
            "packages": {"": {"name": "fixture-docs", "version": "1.0.0"}},
        }
        (docs / "package.json").write_text(json.dumps(pkg, indent=2) + "\n", encoding="utf-8")
        (docs / "package-lock.json").write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")

    # Commit 1: tagged release v4.4.2
    write_docs_fixture("v4.4.2 docs")
    (work / "ROADMAP.md").write_text("# Roadmap\n\n## Now: 4.4.2\n\nReleased.\n", encoding="utf-8")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "release v4.4.2")
    tag_sha = git(work, "rev-parse", "HEAD")
    git(work, "tag", "v4.4.2")

    # Commit 2: newer unreleased master commit
    write_docs_fixture("unreleased master docs")
    (work / "ROADMAP.md").write_text(
        "# Roadmap\n\n## Now: 4.4.2\n\nReleased.\n\n## Next: 4.4.3\n\nCleanup.\n",
        encoding="utf-8",
    )
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "master roadmap update")
    master_sha = git(work, "rev-parse", "HEAD")

    # Off-master feature branch commit
    git(work, "checkout", "-q", "-b", "feat/unreleased")
    (work / "ROADMAP.md").write_text("# Roadmap\n\n## Feature\n", encoding="utf-8")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "feature commit")
    feat_sha = git(work, "rev-parse", "HEAD")

    git(work, "remote", "add", "origin", str(bare))
    git(work, "push", "-q", "origin", "master", "feat/unreleased", "--tags")
    return {
        "repo_url": bare.as_uri(),
        "tag_sha": tag_sha,
        "master_sha": master_sha,
        "feat_sha": feat_sha,
    }


def make_poisoned_bin(base: Path) -> Path:
    bin_dir = base / "no-npm-bin"
    bin_dir.mkdir(exist_ok=True)
    npm_shim = bin_dir / "npm"
    npm_shim.write_text("#!/usr/bin/env bash\necho 'UNEXPECTED npm invocation' >&2\nexit 99\n", encoding="utf-8")
    npm_shim.chmod(npm_shim.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return bin_dir


def seed_website(ws: Path) -> None:
    (ws / "docs" / "assets").mkdir(parents=True, exist_ok=True)
    (ws / "docs" / "index.html").write_text("<h1>existing docs</h1>\n", encoding="utf-8")
    (ws / "docs" / "assets" / "app.css").write_text("body{color:#111}\n", encoding="utf-8")
    (ws / "src" / "data").mkdir(parents=True, exist_ok=True)
    (ws / "src" / "data" / "ROADMAP.md").write_text("# Roadmap\n\n## Old\n", encoding="utf-8")


def parse_kv(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                out[k] = v
    return out


def run_script(
    script: Path,
    args: list[str],
    website_root: Path,
    repo_url: str,
    *,
    extra_env: dict[str, str] | None = None,
    forbid_npm: bool = False,
    poison_bin: Path | None = None,
    gh_output: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("SYNC_REF", None)
    env.pop("ROADMAP_REF", None)
    env["SYNTH_CITY_REPO"] = repo_url
    env["WEBSITE_ROOT"] = str(website_root)
    if gh_output is not None:
        env["GITHUB_OUTPUT"] = str(gh_output)
    if extra_env:
        env.update(extra_env)
    if forbid_npm:
        assert poison_bin is not None
        env["PATH"] = f"{poison_bin}:{env.get('PATH', '')}"
    return subprocess.run(
        ["bash", str(script), *args],
        env=env,
        capture_output=True,
        text=True,
    )


def main() -> int:
    failures: list[str] = []

    with tempfile.TemporaryDirectory(prefix="test-sync-scripts-") as td:
        base = Path(td)
        fx = make_fixture_repo(base)
        poison_bin = make_poisoned_bin(base)

        # 1) sync-docs.sh refusals (npm forbidden via PATH shim)
        docs_refusals = [
            ("master", ["master"]),
            ("empty", [""]),
            ("unknown-tag", ["v0.0.0-nonexistent"]),
            ("branch", ["feat/unreleased"]),
            ("short-sha", [fx["master_sha"][:10]]),
            ("off-master-sha", [fx["feat_sha"]]),
            ("leading-hyphen", ["-v4.4.2"]),
        ]
        for label, args in docs_refusals:
            ws = base / f"docs-refuse-{label}"
            seed_website(ws)
            before_docs = tree_digest(ws / "docs")
            r = run_script(
                SYNC_DOCS,
                args,
                ws,
                fx["repo_url"],
                forbid_npm=True,
                poison_bin=poison_bin,
            )
            if r.returncode != 2:
                failures.append(
                    f"sync-docs refusal '{label}': expected exit 2, got {r.returncode} (stderr={r.stderr.strip()!r})"
                )
            if tree_digest(ws / "docs") != before_docs:
                failures.append(f"sync-docs refusal '{label}': modified docs/")

        # 2) sync-roadmap.sh default (master), tag, and master SHA — npm forbidden & docs/ byte-identical
        for label, args, expect_kind, expect_ref, expect_sha, expect_text in [
            ("default-master", [], "master", "master", fx["master_sha"], "## Next: 4.4.3"),
            ("tag", ["v4.4.2"], "tag", "v4.4.2", fx["tag_sha"], "## Now: 4.4.2"),
            ("master-sha", [fx["tag_sha"]], "master-commit", fx["tag_sha"], fx["tag_sha"], "## Now: 4.4.2"),
        ]:
            ws = base / f"roadmap-ok-{label}"
            seed_website(ws)
            before_docs = tree_digest(ws / "docs")
            gh_out = base / f"roadmap-ok-{label}.out"
            r = run_script(
                SYNC_ROADMAP,
                args,
                ws,
                fx["repo_url"],
                forbid_npm=True,
                poison_bin=poison_bin,
                gh_output=gh_out,
            )
            if r.returncode != 0:
                failures.append(f"sync-roadmap '{label}' failed (rc={r.returncode}): {r.stderr.strip()}")
                continue
            if tree_digest(ws / "docs") != before_docs:
                failures.append(f"sync-roadmap '{label}' altered docs/ (must stay byte-identical)")
            content = (ws / "src" / "data" / "ROADMAP.md").read_text(encoding="utf-8")
            if expect_text not in content:
                failures.append(f"sync-roadmap '{label}' missing {expect_text!r} in copied ROADMAP.md")
            kv = parse_kv(gh_out)
            if kv.get("ref") != expect_ref or kv.get("ref_kind") != expect_kind or kv.get("source_sha") != expect_sha:
                failures.append(f"sync-roadmap '{label}' unexpected GITHUB_OUTPUT: {kv}")

        # 3) sync-roadmap.sh refusals
        roadmap_refusals = [
            ("empty", [""]),
            ("unknown-tag", ["v0.0.0-nonexistent"]),
            ("branch", ["feat/unreleased"]),
            ("short-sha", [fx["master_sha"][:10]]),
            ("off-master-sha", [fx["feat_sha"]]),
            ("leading-hyphen", ["-master"]),
        ]
        for label, args in roadmap_refusals:
            ws = base / f"roadmap-refuse-{label}"
            seed_website(ws)
            r = run_script(
                SYNC_ROADMAP,
                args,
                ws,
                fx["repo_url"],
                forbid_npm=True,
                poison_bin=poison_bin,
            )
            if r.returncode != 2:
                failures.append(
                    f"sync-roadmap refusal '{label}': expected exit 2, got {r.returncode} (stderr={r.stderr.strip()!r})"
                )

        # 4) sync-docs.sh succeeds for release tag and full 40-char master SHA, leaving ROADMAP.md untouched
        for label, ref, expect_kind, expect_sha, expect_html in [
            ("tag-v4.4.2", "v4.4.2", "tag", fx["tag_sha"], "<h1>v4.4.2 docs</h1>"),
            ("master-sha", fx["tag_sha"], "master-commit", fx["tag_sha"], "<h1>v4.4.2 docs</h1>"),
        ]:
            ws = base / f"docs-ok-{label}"
            seed_website(ws)
            before_roadmap = (ws / "src" / "data" / "ROADMAP.md").read_bytes()
            gh_out = base / f"docs-ok-{label}.out"
            r = run_script(
                SYNC_DOCS,
                [ref],
                ws,
                fx["repo_url"],
                gh_output=gh_out,
            )
            if r.returncode != 0:
                failures.append(f"sync-docs '{label}' failed (rc={r.returncode}): {r.stderr.strip()}")
                continue
            built_index = (ws / "docs" / "index.html").read_text(encoding="utf-8")
            if expect_html not in built_index:
                failures.append(f"sync-docs '{label}' unexpected docs/index.html: {built_index!r}")
            if (ws / "src" / "data" / "ROADMAP.md").read_bytes() != before_roadmap:
                failures.append(f"sync-docs '{label}' modified src/data/ROADMAP.md")
            kv = parse_kv(gh_out)
            if kv.get("ref") != ref or kv.get("ref_kind") != expect_kind or kv.get("source_sha") != expect_sha:
                failures.append(f"sync-docs '{label}' unexpected GITHUB_OUTPUT: {kv}")

    for failure in failures:
        print("FAIL", failure)
    if failures:
        return 1

    print(
        "test-sync-scripts: OK (docs refuses master/bad refs before npm, "
        "roadmap-only skips npm and keeps docs/ byte-identical, tag & SHA docs sync pass)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
