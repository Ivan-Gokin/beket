#!/usr/bin/env bash
# Sends a brief through GitHub itself.  Usage: deliver.sh draft | release | close | withdraw, with the brief's run in RUN
set -euo pipefail
api="repos/$GITHUB_REPOSITORY"
file=$(mktemp)
trap 'rm -f "$file"' EXIT
[[ "${RUN:-}" =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || { echo "::error::No brief is named"; exit 1; }
tag=brief-${RUN:0:4}-${RUN:4:2}-${RUN:6:2}

release_id() { gh api "$api/releases/tags/$tag" --jq .id 2> /dev/null || true; }

draft() {
  for label in "brief:c3cfdb:A weekly brief" "approved:1e6b4a:Publishes the brief"; do
    IFS=: read -r name color about <<< "$label"
    gh api "$api/labels" -f name="$name" -f color="$color" -f description="$about" > /dev/null 2>&1 || true      # it is there already
  done
  python -m cti letter draft "$RUN" > "$file"
  number=$(gh api "$api/issues" --input "$file" --jq .number)
  # In a public repo anyone could comment otherwise. Those who may add labels still can.
  gh api -X PUT "$api/issues/$number/lock" > /dev/null || echo "::notice::The issue is open to comments"
  echo "Draft: https://github.com/$GITHUB_REPOSITORY/issues/$number" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
}

release() {
  python -m cti letter release "$RUN" --address "${ADDRESS:-}" > "$file"
  id=$(release_id)
  if [ -n "$id" ]; then gh api -X PATCH "$api/releases/$id" --input "$file" > /dev/null; else gh api "$api/releases" --input "$file" > /dev/null; fi
  echo "Release: https://github.com/$GITHUB_REPOSITORY/releases/tag/$tag" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
}

close() {
  python -m cti letter done "$RUN" --address "${ADDRESS:-}" ${RELEASED:+--released} > "$file"
  gh api "$api/issues?labels=brief&state=open&per_page=100" --jq ".[] | select(.user.login == \"github-actions[bot]\" and (.body // \"\" | startswith(\"<!-- brief $RUN -->\"))) | .number" |
    while read -r number; do
      gh api "$api/issues/$number/comments" --input "$file" > /dev/null
      gh api -X PATCH "$api/issues/$number" -f state=closed -f state_reason=completed > /dev/null
    done
}

withdraw() {
  id=$(release_id)
  if [ -z "$id" ]; then echo "It has no release"; return; fi
  gh api -X DELETE "$api/releases/$id"
  gh api -X DELETE "$api/git/refs/tags/$tag"
  echo "The release $tag is gone. Emails already sent can't be called back"
}

"$1"
