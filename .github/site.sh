#!/usr/bin/env bash
# Puts the approved pages into the public repository SITE_REPO, with a key that opens only that one.  Usage: site.sh
set -euo pipefail
if [ -z "${SITE_REPO:-}" ] || [ -z "${SITE_KEY:-}" ]; then
  echo "::notice::The site isn't connected yet. See \"Publish a site\" in the README."
  exit 0
fi
if [ "${SITE_REPO,,}" = "${GITHUB_REPOSITORY,,}" ]; then
  echo "::error::SITE_REPO must be another repository. This one holds your private data."
  exit 1
fi
owner=${SITE_REPO%%/*} name=${SITE_REPO#*/}
address=${SITE_ADDRESS:-https://${owner,,}.github.io/$name}
if [ "${name,,}" = "${owner,,}.github.io" ]; then address=${SITE_ADDRESS:-https://${owner,,}.github.io}; fi

# The key is written to a file only this job can read, and removed at the end.
key=$(mktemp) hosts=$(mktemp)
trap 'rm -f "$key" "$hosts"' EXIT
printf '%s\n' "$SITE_KEY" | tr -d '\r' > "$key"
if [ -z "${SITE_REMOTE:-}" ]; then gh api meta --jq '.ssh_keys[] | "github.com " + .' > "$hosts"; fi      # GitHub's own keys, over https
export GIT_SSH_COMMAND="ssh -i $key -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=$hosts"
remote=${SITE_REMOTE:-git@github.com:$SITE_REPO.git}

rm -rf public
# Exit code 2 means that main doesn't exist yet: the repository is new.
code=0
git ls-remote --exit-code --heads "$remote" refs/heads/main > /dev/null || code=$?
if [ "$code" = 0 ]; then
  git clone --quiet --depth 1 --branch main "$remote" public
elif [ "$code" = 2 ]; then
  git init --quiet --initial-branch main public
  git -C public remote add origin "$remote"
else
  echo "::error::Could not open $SITE_REPO. Check SITE_REPO, SITE_KEY, and that its deploy key may write."
  exit 1
fi
python -m cti site public --address "$address"
cd public
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add --all
if git diff --cached --quiet; then echo "The site is up to date"; exit 0; fi
git commit --quiet --message "Site of $(date -u +%Y-%m-%dT%H:%MZ)"
git push --quiet origin HEAD:refs/heads/main
echo "Updated $address" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
