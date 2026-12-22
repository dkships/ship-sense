#!/usr/bin/env bash
# Publish preflight: everything that must be true before this repo goes public.
# Run via `make publish-check`. Exits non-zero on any failure.
#
# The one risk this cannot fix: this repo's git HISTORY predates the privacy
# split and contains client-derived names. Copy safe files into the existing
# public checkout; never push this private history to a public remote.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-.venv/bin/python}

fail=0
say() { printf '%s\n' "$*"; }
bad() { say "FAIL  $*"; fail=1; }
ok()  { say "ok    $*"; }

# 1. Private paths must be gitignored and untracked.
for p in cases/private_x keys/x previews/claimcheck/x previews/forecast/x reviews/x notes/x outputs/x retired/x .env CLAUDE.md; do
  git check-ignore -q "$p" 2>/dev/null && ok "ignored: ${p%x}*" || bad "NOT ignored: $p"
done
tracked_private=$(git ls-files | grep -E '^(reviews|notes|outputs)/|^\.env$|^CLAUDE\.md$' || true)
tracked_private="$tracked_private$(git ls-files previews | grep -Ev '^previews/[^/]+/example_[^/]*\.yaml$' || true)"
[ -z "$tracked_private" ] && ok "no private paths tracked" || bad "tracked private paths: $tracked_private"

# 2. No private item id — or id prefix (the client-name token before the first
#    underscore) — may appear in any tracked file. Both lists are derived at
#    runtime from the local private bank (never embedded here). Keys and retired
#    items are scanned too, so an orphan or retired id still contributes its tokens.
ids=$(
  for p in cases/*/*.yaml keys/*.yaml retired/*/*.yaml previews/*/*.yaml; do
    [ -e "$p" ] || continue
    basename "$p" .yaml
  done | { grep -v '^example_' || true; } | sort -u
)
# A prefix is scanned because it is normally a client-name token. A generic
# English prefix is not one, and matches public field names ("support_flags"),
# so it is dropped here; the full ids that carry it are still scanned above.
# Preview ids start with a track tag (cc_, fc_), not a client token.
generic_prefixes='^(support|cc|fc)_$'
prefixes=$(printf '%s\n' $ids | sed 's/_.*/_/' | sort -u | { grep -Ev "$generic_prefixes" || true; })
leak=""
for tok in $ids $prefixes; do
  hits=$(git grep -l -- "$tok" 2>/dev/null || true)
  [ -n "$hits" ] && leak="$leak $tok($hits)"
done
[ -z "$leak" ] && ok "no private item ids or prefixes in tracked files" || bad "private ids leaked:$leak"

# 2b. No real preview claim or question text, and no brief opening, in any tracked
#     file (previews.json and the page are built from the aggregate only). The scan
#     reads both rounds' sets and fails if any of them is not checked out here.
"$PY" -m src.preview_publish --scan-tracked >/dev/null 2>&1 \
  && ok "no preview case text in tracked files (both rounds read)" \
  || bad "preview case text in tracked files, or a preview set is not checked out here (run: $PY -m src.preview_publish --scan-tracked)"

# 3. Tests green (includes the docs/README/card drift guards + privacy guard).
"$PY" scripts/test_parallel.py >/dev/null 2>&1 && ok "test suite passes" || bad "test suite fails"

# 3b. The suite as public CI runs it: a fresh copy of the committed files only (no notes/,
#     outputs/, private cases or keys, real preview cases), in its own git repository,
#     run with this interpreter. A test that leans on a private file passes above and
#     fails here (the v4.8 export failed public CI this way).
py_abs="$(cd "$(dirname "$PY")" && pwd)/$(basename "$PY")"
public_copy="$(mktemp -d)"
if git archive HEAD | tar -x -C "$public_copy" \
   && (cd "$public_copy" && git init -q . && git add -A \
       && git -c user.name=publish-check -c user.email=publish-check@localhost commit -qm copy) \
   && (cd "$public_copy" && "$py_abs" scripts/test_parallel.py >/dev/null 2>&1); then
  ok "test suite passes on a public copy (committed files only)"
else
  bad "test suite fails on a public copy (committed files only): rerun in $public_copy"
  public_copy=""
fi
if [ -n "$public_copy" ]; then rm -rf "$public_copy"; fi

# 4. Private-bank mechanical audit (strict only on source/provenance, not David sign-off).
"$PY" -m src.bank_audit --strict >/dev/null 2>&1 && ok "bank audit passes" || bad "bank audit fails"

# 5. LICENSE exists.
[ -f LICENSE ] && ok "LICENSE present" || bad "LICENSE missing"

# 6. Working tree clean: export-public copies only a clean committed source tree, so
#    a dirty tree would silently publish stale content while looking current.
[ -z "$(git status --porcelain)" ] && ok "working tree clean (export copies committed files)" \
  || bad "working tree dirty — review and commit before export"

if [ "$fail" -ne 0 ]; then
  say ""; say "Preflight FAILED — fix before any publish."; exit 1
fi
say ""
say "Preflight passed. Copy safe files with make export-public, then review the public diff."
say "Never push this private repository's history to a public remote."
