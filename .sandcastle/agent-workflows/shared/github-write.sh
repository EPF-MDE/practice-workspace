#!/bin/bash
set -uo pipefail

readonly DELAYS=(10 20 40 60 60 60 60 60 60 60 60 60 60)
readonly TRY_SECONDS=120

usage() {
  cat >&2 <<'EOF'
Usage:
  github-write label <number> (--add <label> | --remove <label>)...
  github-write comment <number> (--body <text> | --body-file <file>) [--attach <file>]...
  github-write review <pull request number> <review JSON file>
EOF
  exit 2
}

one_try() {
  if command -v timeout >/dev/null; then
    timeout "$TRY_SECONDS" "$@"
  else
    "$@"
  fi
}

http_status_in() {
  grep -oE 'HTTP [0-9]{3}' "$1" | tail -n1 | cut -c6-
}

write() {
  local what=$1 gone_is_done=$2
  shift 2
  local errors=$scratch/errors status code try=0 waited=0
  while true; do
    try=$((try + 1))
    one_try "$@" 2>"$errors" >/dev/null
    status=$?
    [ "$status" -eq 0 ] && return 0
    code=$(http_status_in "$errors")
    cat "$errors" >&2
    if [ "$code" = 404 ] && [ "$gone_is_done" = yes ]; then
      echo "$what: already done (HTTP 404)."
      return 0
    fi
    case "$code" in
      4??)
        if [ "$code" != 429 ]; then
          echo "::error::$what: GitHub refused it (HTTP $code). Not retried."
          return 1
        fi
        ;;
    esac
    if [ "$try" -gt "${#DELAYS[@]}" ]; then
      echo "::error::$what: failed $try times over $((waited / 60)) minutes (last: ${code:+HTTP }${code:-exit $status}). Giving up."
      return 1
    fi
    local delay=${DELAYS[$((try - 1))]}
    waited=$((waited + delay))
    echo "::warning::$what: try $try failed (${code:+HTTP }${code:-exit $status}). Next try in ${delay}s."
    sleep "$delay"
  done
}

uri() {
  jq -rn --arg value "$1" '$value | @uri'
}

label() {
  local number=$1
  shift
  [ $# -gt 0 ] || usage
  while [ $# -gt 0 ]; do
    [ $# -ge 2 ] || usage
    case $1 in
      --add)
        write "Add $2 to #$number" no \
          gh api --method POST "repos/$GH_REPO/issues/$number/labels" -f "labels[]=$2" --silent || return 1
        ;;
      --remove)
        write "Remove $2 from #$number" yes \
          gh api --method DELETE "repos/$GH_REPO/issues/$number/labels/$(uri "$2")" --silent || return 1
        ;;
      *) usage ;;
    esac
    shift 2
  done
}

comment() {
  local number=$1 body_file="" attach=()
  shift
  while [ $# -gt 0 ]; do
    [ $# -ge 2 ] || usage
    case $1 in
      --body)
        body_file=$scratch/body
        printf '%s' "$2" >"$body_file"
        ;;
      --body-file) body_file=$2 ;;
      --attach) attach+=(--attach "$2") ;;
      *) usage ;;
    esac
    shift 2
  done
  [ -n "$body_file" ] || usage
  if [ ${#attach[@]} -gt 0 ]; then
    write "Comment on #$number" no \
      gh issue comment "$number" --body-file "$body_file" "${attach[@]}"
  else
    write "Comment on #$number" no \
      gh api --method POST "repos/$GH_REPO/issues/$number/comments" -F "body=@$body_file" --silent
  fi
}

review() {
  [ $# -eq 2 ] || usage
  write "Review #$1" no \
    gh api --method POST "repos/$GH_REPO/pulls/$1/reviews" --input "$2" --silent
}

: "${GH_REPO:?github-write needs GH_REPO, as owner/name}"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
[ $# -ge 2 ] || usage
command=$1
shift
case $command in
  label | comment | review) "$command" "$@" ;;
  *) usage ;;
esac
