#!/usr/bin/env bash
# Used by make-video.yml. What the workflow writes lives on the branch "films", because main only takes changes through a pull request.
#   films.sh get         brings the earlier work here; a file that is also on main stays as it is on main. Makes the branch the first time.
#   films.sh save <id>   commits episodes/<id> to that branch
# shortcut: main wins, so a film that was merged into main continues from main's files; merge again before you continue such a film.
set -euo pipefail
login() { git -c credential.helper='!f() { echo username=x-access-token; echo "password=${GH_TOKEN:-}"; }; f' "$@"; }   # the token is used here and stored nowhere
git config user.name "video-maker"; git config user.email "video-maker@users.noreply.github.com"
case "$1" in
get)
  there=0; login ls-remote --exit-code --heads origin refs/heads/films >/dev/null || there=$?
  [ $there = 2 ] && login push -q origin HEAD:refs/heads/films   # 2 = no such branch; anything else is a real error
  login fetch -q --depth=2 origin refs/heads/films
  git archive FETCH_HEAD episodes | tar x --skip-old-files ;;
save)
  [[ "$2" =~ ^[a-z0-9-]+$ ]] || { echo "not a film name: $2"; exit 1; }
  w=$(mktemp -d); trap 'git worktree remove --force "$w/films" 2>/dev/null || true; rm -rf "$w"' EXIT
  for n in 1 2 3; do
    if login fetch -q --depth=1 origin refs/heads/films && git worktree add -q --force --detach "$w/films" FETCH_HEAD; then
      rm -rf "$w/films/episodes/$2"; mkdir -p "$w/films/episodes"; cp -r "episodes/$2" "$w/films/episodes/"
      git -C "$w/films" add -A "episodes/$2"; git -C "$w/films" diff --cached --quiet && exit 0
      git -C "$w/films" commit -qm "Video maker: $2"
      login push -q origin "$(git -C "$w/films" rev-parse HEAD):refs/heads/films" && exit 0
    fi
    git worktree remove --force "$w/films" 2>/dev/null || true; sleep $((n * 5))
  done; exit 1 ;;
*) echo "get or save <id>"; exit 1 ;;
esac
