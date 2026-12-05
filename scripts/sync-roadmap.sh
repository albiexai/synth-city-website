#!/usr/bin/env bash
# Copy ROADMAP.md from a validated albiexai/synth-city ref ('master' by default,
# an existing release tag, or a full 40-character commit SHA on master),
# read-only with no credentials, into src/data/ROADMAP.md.
#
# Does not run npm, does not build VitePress, and never touches docs/.
#
# Usage:
#   scripts/sync-roadmap.sh [master|tag|full-master-sha]
#   ROADMAP_REF=<master|tag|full-master-sha> scripts/sync-roadmap.sh
set -euo pipefail

if [[ $# -gt 0 ]]; then
  ROADMAP_REF="$1"
elif [[ "${ROADMAP_REF+x}" == "x" ]]; then
  ROADMAP_REF="$ROADMAP_REF"
else
  ROADMAP_REF="master"
fi

SYNTH_CITY_REPO="${SYNTH_CITY_REPO:-https://github.com/albiexai/synth-city.git}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WEBSITE_ROOT="${WEBSITE_ROOT:-$(dirname "$SCRIPT_DIR")}"

refuse() {
  echo "sync-roadmap: refused: $*" >&2
  exit 2
}

if [[ -z "$ROADMAP_REF" ]]; then
  refuse "input ref is empty; pass 'master', a synth-city release tag (e.g. v4.5.0), or a full 40-char commit SHA on master"
fi

if [[ "$ROADMAP_REF" =~ [[:space:][:cntrl:]] ]]; then
  refuse "input ref contains whitespace or control characters"
fi

if [[ "$ROADMAP_REF" == -* ]]; then
  refuse "input ref must not start with '-'"
fi

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/synth-city-roadmap-sync.XXXXXX")"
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

if [[ "$ROADMAP_REF" == "master" ]]; then
  REF_KIND="master"
  SOURCE_SHA="$(git -C "$SRC" rev-parse refs/remotes/origin/master)"
elif git -C "$SRC" show-ref --verify --quiet "refs/tags/$ROADMAP_REF"; then
  REF_KIND="tag"
  SOURCE_SHA="$(git -C "$SRC" rev-list -n 1 "refs/tags/$ROADMAP_REF")"
elif [[ "$ROADMAP_REF" =~ ^[0-9a-fA-F]{40}$ ]]; then
  sha_lower="$(printf '%s' "$ROADMAP_REF" | tr '[:upper:]' '[:lower:]')"
  if ! git -C "$SRC" cat-file -t "$sha_lower" >/dev/null 2>&1; then
    refuse "commit '$ROADMAP_REF' is not on synth-city's master (object not found in master history)"
  fi
  if [[ "$(git -C "$SRC" cat-file -t "$sha_lower")" != "commit" ]]; then
    refuse "'$ROADMAP_REF' is not a commit object"
  fi
  if ! git -C "$SRC" merge-base --is-ancestor "$sha_lower" refs/remotes/origin/master; then
    refuse "commit '$ROADMAP_REF' is not an ancestor of synth-city's master"
  fi
  REF_KIND="master-commit"
  SOURCE_SHA="$sha_lower"
else
  refuse "'$ROADMAP_REF' is not 'master', an existing synth-city tag, or a full 40-character commit SHA on synth-city's master"
fi

SHORT_SHA="${SOURCE_SHA:0:10}"
echo "Validated $REF_KIND '$ROADMAP_REF' -> $SOURCE_SHA"

ROADMAP_OUT="$TMP_DIR/ROADMAP.md"
if ! git -C "$SRC" show "${SOURCE_SHA}:ROADMAP.md" > "$ROADMAP_OUT" 2>/dev/null; then
  refuse "ROADMAP.md does not exist at $SOURCE_SHA"
fi

if [[ ! -s "$ROADMAP_OUT" ]] || ! grep -q '[^[:space:]]' "$ROADMAP_OUT"; then
  refuse "ROADMAP.md is empty at $SOURCE_SHA"
fi

echo "Copying ROADMAP.md to $WEBSITE_ROOT/src/data/ROADMAP.md..."
mkdir -p "$WEBSITE_ROOT/src/data"
cp "$ROADMAP_OUT" "$WEBSITE_ROOT/src/data/ROADMAP.md"

if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
  {
    printf 'ref=%s\n' "$ROADMAP_REF"
    printf 'ref_kind=%s\n' "$REF_KIND"
    printf 'source_sha=%s\n' "$SOURCE_SHA"
    printf 'short_sha=%s\n' "$SHORT_SHA"
  } >> "$GITHUB_OUTPUT"
fi

echo "sync-roadmap: replaced src/data/ROADMAP.md from $REF_KIND $ROADMAP_REF ($SOURCE_SHA)"
