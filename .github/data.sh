#!/usr/bin/env bash
# Keeps the collected data in this repo's "data" branch.  Usage: data.sh load | save
# In a public repo it tells the program so, and the program then keeps facts and links but nobody else's texts.
# The branch never touches the code. Its history restarts about once a week, so deleted files don't pile up in it.
set -euo pipefail
BRANCH=data
KEEP_COMMITS=14
REMOTE=${DATA_REMOTE:-https://github.com/$GITHUB_REPOSITORY.git}

# The token is passed to git for this step only and is never written to disk.
if [ -n "${GH_TOKEN:-}" ]; then
  auth=$(printf 'x-access-token:%s' "$GH_TOKEN" | base64 -w0)
  echo "::add-mask::$auth"
  export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.https://github.com/.extraheader GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $auth"
fi

load() {
  if [ "$(gh api "repos/$GITHUB_REPOSITORY" --jq .private || true)" != true ]; then      # anything but a clear "true" counts as public
    echo "This repo is public, so report texts are not kept"
    echo "CTI_PUBLIC=1" >> "${GITHUB_ENV:-/dev/null}"
  fi
  # Exit code 2 means that the branch doesn't exist yet. Any other failure must stop the run, or it would start from nothing.
  code=0
  git ls-remote --exit-code --heads "$REMOTE" "refs/heads/$BRANCH" > /dev/null || code=$?
  if [ "$code" = 0 ]; then
    git clone --quiet --depth $((KEEP_COMMITS + 6)) --single-branch --branch "$BRANCH" "$REMOTE" data
  elif [ "$code" = 2 ]; then
    echo "First run: starting the data branch"
    git init --quiet --initial-branch "$BRANCH" data
    git -C data remote add origin "$REMOTE"
  else
    echo "::error::Could not read the data branch"
    exit 1
  fi
  git -C data config user.name "github-actions[bot]"
  git -C data config user.email "41898282+github-actions[bot]@users.noreply.github.com"
}

save() {
  cd data
  git add --all
  if git diff --cached --quiet; then echo "Nothing new to save"; return; fi
  before=$(git rev-parse --quiet --verify HEAD || git hash-object -t tree /dev/null)
  message="Data of $(date -u +%Y-%m-%dT%H:%MZ)"
  git commit --quiet --message "$message"
  mine=$(git rev-parse HEAD)
  for try in 1 2 3 4 5; do
    if git push --quiet origin "HEAD:refs/heads/$BRANCH"; then break; fi
    if [ "$try" = 5 ]; then echo "::error::Could not save the data"; exit 1; fi
    sleep $((try * ${DATA_WAIT:-5}))
    # Another workflow saved in the meantime, for example a report you added: put the files this run changed on top.
    if git fetch --quiet --depth "$KEEP_COMMITS" origin "$BRANCH"; then
      git reset --quiet --hard FETCH_HEAD
      git diff --no-renames --name-only -z --diff-filter=D "$before" "$mine" | xargs -0r rm -f --
      git diff --no-renames --name-only -z --diff-filter=d "$before" "$mine" | xargs -0r git checkout --quiet "$mine" --
      git add --all
      git commit --quiet --allow-empty --message "$message"
    fi
  done
  if [ -n "${RESTART:-}" ] || [ "$(git rev-list --count HEAD)" -ge "$KEEP_COMMITS" ]; then
    old=$(git rev-parse HEAD)
    new=$(git commit-tree "HEAD^{tree}" -m "$message, history restarted")
    # If someone saved a moment ago, this is refused and the next run tries again.
    git push --quiet --force-with-lease="refs/heads/$BRANCH:$old" origin "$new:refs/heads/$BRANCH" || echo "History will restart next time"
  fi
}

"$1"
