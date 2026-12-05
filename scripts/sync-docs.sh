#!/usr/bin/env bash
# Build VitePress documentation and copy ROADMAP.md from a validated
# albiexai/synth-city ref ('master', an existing release tag, or a full
# 40-character commit SHA on master), read-only with no credentials, then
# replace this repository's docs/ directory and src/data/ROADMAP.md.
#
# Usage:
#   scripts/sync-docs.sh [master|tag|full-master-sha]
#   SYNC_REF=<master|tag|full-master-sha> scripts/sync-docs.sh
set -euo pipefail

if [[ $# -gt 0 ]]; then
  SYNC_REF="$1"
elif [[ "${SYNC_REF+x}" == "x" ]]; then
  SYNC_REF="$SYNC_REF"
else
  SYNC_REF="master"
fi

SYNTH_CITY_REPO="${SYNTH_CITY_REPO:-https://github.com/albiexai/synth-city.git}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WEBSITE_ROOT="${WEBSITE_ROOT:-$(dirname "$SCRIPT_DIR")}"

refuse() {
  echo "sync-docs: refused: $*" >&2
  exit 2
}

if [[ -z "$SYNC_REF" ]]; then
  refuse "input ref is empty; pass 'master', a synth-city release tag (e.g. v4.5.0), or a full 40-char commit SHA on master"
fi

if [[ "$SYNC_REF" =~ [[:space:][:cntrl:]] ]]; then
  refuse "input ref contains whitespace or control characters"
fi

if [[ "$SYNC_REF" == -* ]]; then
  refuse "input ref must not start with '-'"
fi

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/synth-city-docs-sync.XXXXXX")"
cleanup() {
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

SRC="$TMP_DIR/synth-city"
mkdir -p "$SRC"

echo "Fetching albiexai/synth-city master and tags (read-only)..."
git -C "$SRC" init -q
git -C "$SRC" remote add origin "$SYNTH_CITY_REPO"
# Fetch only master and tags (never feature/PR branches) with no credentials.
GIT_TERMINAL_PROMPT=0 git -C "$SRC" -c credential.helper= fetch --quiet --no-tags origin \
  refs/heads/master:refs/remotes/origin/master
GIT_TERMINAL_PROMPT=0 git -C "$SRC" -c credential.helper= fetch --quiet origin \
  'refs/tags/*:refs/tags/*'

REF_KIND=""
SOURCE_SHA=""

if [[ "$SYNC_REF" == "master" ]]; then
  REF_KIND="master"
  SOURCE_SHA="$(git -C "$SRC" rev-parse refs/remotes/origin/master)"
elif git -C "$SRC" show-ref --verify --quiet "refs/tags/$SYNC_REF"; then
  REF_KIND="tag"
  SOURCE_SHA="$(git -C "$SRC" rev-list -n 1 "refs/tags/$SYNC_REF")"
elif [[ "$SYNC_REF" =~ ^[0-9a-fA-F]{40}$ ]]; then
  sha_lower="$(printf '%s' "$SYNC_REF" | tr '[:upper:]' '[:lower:]')"
  if ! git -C "$SRC" cat-file -t "$sha_lower" >/dev/null 2>&1; then
    refuse "commit '$SYNC_REF' is not on synth-city's master (object not found in master history)"
  fi
  if [[ "$(git -C "$SRC" cat-file -t "$sha_lower")" != "commit" ]]; then
    refuse "'$SYNC_REF' is not a commit object"
  fi
  if ! git -C "$SRC" merge-base --is-ancestor "$sha_lower" refs/remotes/origin/master; then
    refuse "commit '$SYNC_REF' is not an ancestor of synth-city's master"
  fi
  REF_KIND="master-commit"
  SOURCE_SHA="$sha_lower"
else
  refuse "'$SYNC_REF' is not 'master', an existing synth-city tag, or a full 40-character commit SHA on synth-city's master"
fi

SHORT_SHA="${SOURCE_SHA:0:10}"
echo "Validated $REF_KIND '$SYNC_REF' -> $SOURCE_SHA"

git -C "$SRC" checkout --quiet --detach "$SOURCE_SHA"

if [[ ! -s "$SRC/ROADMAP.md" ]]; then
  refuse "ROADMAP.md is missing or empty at $SOURCE_SHA"
fi

if [[ ! -f "$SRC/docs/package-lock.json" ]]; then
  refuse "docs/package-lock.json is missing at $SOURCE_SHA; locked dependency install is required"
fi

echo "Installing locked docs dependencies and building VitePress..."
(
  cd "$SRC/docs"
  npm ci
  if node -e "const p = require('./package.json'); process.exit(p.scripts && p.scripts['check:changelog'] ? 0 : 1)"; then
    npm run check:changelog
  fi
  npm run build
)

BUILT_DIST="$SRC/docs/.vitepress/dist"
if [[ ! -f "$BUILT_DIST/index.html" ]]; then
  refuse "VitePress build did not produce $BUILT_DIST/index.html"
fi

echo "Copying ROADMAP.md to $WEBSITE_ROOT/src/data/ROADMAP.md..."
mkdir -p "$WEBSITE_ROOT/src/data"
cp "$SRC/ROADMAP.md" "$WEBSITE_ROOT/src/data/ROADMAP.md"

echo "Replacing $WEBSITE_ROOT/docs with built output..."
rm -rf "$WEBSITE_ROOT/docs"
cp -r "$BUILT_DIST" "$WEBSITE_ROOT/docs"

if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
  {
    printf 'ref=%s\n' "$SYNC_REF"
    printf 'ref_kind=%s\n' "$REF_KIND"
    printf 'source_sha=%s\n' "$SOURCE_SHA"
    printf 'short_sha=%s\n' "$SHORT_SHA"
  } >> "$GITHUB_OUTPUT"
fi

echo "sync-docs: replaced docs/ and src/data/ROADMAP.md from $REF_KIND $SYNC_REF ($SOURCE_SHA)"
