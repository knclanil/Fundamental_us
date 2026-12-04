#!/usr/bin/env bash
set -euo pipefail
# Create a single-root commit, atomically replace the dedicated branch with lease protection.
source_dir=$(realpath "$1")
old=$(git ls-remote origin refs/heads/dashboard-data | cut -f1)
if [[ -n "$old" ]]; then
  git fetch --depth=1 origin refs/heads/dashboard-data
  previous=$(git show FETCH_HEAD:manifest.json | python -c 'import json,sys;print(json.load(sys.stdin)["generation"])')
  current=$(python -c 'import json,sys;print(json.load(open(sys.argv[1]))["generation"])' "$source_dir/manifest.json")
  [[ "$previous" != "$current" ]] || exit 0
  # Do not replace a previously available holdings market with an absent extraction.
  git show FETCH_HEAD:manifest.json | python -c 'import json,sys; old=json.load(sys.stdin)["files"]; new=json.load(open(sys.argv[1]))["files"]; missing=[k for k in old if k.endswith("-membership.parquet") and k not in new]; assert not missing, f"Missing previously published memberships: {missing}"; prefixes={"india":("holdings/india-prices-",),"usa":("holdings/usa-prices-","holdings/us-shared-prices-"),"global":("holdings/global-prices-","holdings/us-shared-prices-")}; lost=[m for m,p in prefixes.items() if any(k.startswith(p) for k in old) and not any(k.startswith(p) for k in new)]; assert not lost, f"Missing previously published price partitions: {lost}"' "$source_dir/manifest.json"
fi
index=$(mktemp); rm "$index"; trap 'rm -f "$index"' EXIT
export GIT_INDEX_FILE="$index"
git --git-dir="$(git rev-parse --absolute-git-dir)" --work-tree="$source_dir" -C "$source_dir" add -f --all -- .  # run from repository root
 tree=$(git write-tree)
commit=$(git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' commit-tree "$tree" -m 'Publish rotation dashboard')
git push --force-with-lease="refs/heads/dashboard-data:$old" origin "$commit:refs/heads/dashboard-data"
