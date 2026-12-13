#!/bin/bash
set -uo pipefail

readonly DELAYS=(10 20 40 60 60 60 60 60 60 60 60 60 60)
readonly TRY_SECONDS=120
readonly EVIDENCE_BRANCH=agent-evidence

usage() {
  cat >&2 <<'EOF'
Usage:
  github-write label <number> (--add <label> | --remove <label>)...
  github-write comment <number> (--body <text> | --body-file <file>) [--attach <file>]...
  github-write review <pull request number> <review JSON file>
  github-write issue <title> <Markdown file>
  github-write tell <pull request number> <Markdown file>...
  github-write read-labels <number>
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
  local what=$1 already_done=$2
  shift 2
  local errors=$scratch/errors status code try=0 waited=0
  while true; do
    try=$((try + 1))
    one_try "$@" 2>"$errors" >"$scratch/answer"
    status=$?
    [ "$status" -eq 0 ] && return 0
    code=$(http_status_in "$errors")
    cat "$errors" >&2
    if [ -n "$code" ] && [ "$code" = "$already_done" ]; then
      echo "$what: already done (HTTP $code)."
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
        write "Add $2 to #$number" "" \
          gh api --method POST "repos/$GH_REPO/issues/$number/labels" -f "labels[]=$2" --silent || return 1
        ;;
      --remove)
        write "Remove $2 from #$number" 404 \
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
      --attach) attach+=("$2") ;;
      *) usage ;;
    esac
    shift 2
  done
  [ -n "$body_file" ] || usage
  if [ ${#attach[@]} -gt 0 ]; then
    with_screenshots "$body_file" "${attach[@]}" || return 1
    body_file=$scratch/linked-body
  fi
  write "Comment on #$number" "" \
    gh api --method POST "repos/$GH_REPO/issues/$number/comments" -F "body=@$body_file" --silent
}

with_screenshots() {
  local body_file=$1 body file url
  shift
  body=$(cat "$body_file")
  evidence_branch || return 1
  for file in "$@"; do
    store_screenshot "$file" || return 1
    if [[ $body == *"$file"* ]]; then
      body=${body//"$file"/"$url"}
    else
      body+=$'\n\n'"![$(basename "$file")]($url)"
    fi
  done
  printf '%s' "$body" >"$scratch/linked-body"
}

evidence_branch() {
  gh api "repos/$GH_REPO/git/ref/heads/$EVIDENCE_BRANCH" --silent 2>/dev/null && return 0
  jq -n '{tree: [{path: "README.md", mode: "100644", type: "blob",
    content: "Screenshots the factory linked from its comments. Nothing here is merged.\n"}]}' \
    >"$scratch/tree.json"
  write "Make the $EVIDENCE_BRANCH tree" "" \
    gh api --method POST "repos/$GH_REPO/git/trees" --input "$scratch/tree.json" || return 1
  local tree
  tree=$(jq -r .sha "$scratch/answer")
  write "Make the $EVIDENCE_BRANCH commit" "" \
    gh api --method POST "repos/$GH_REPO/git/commits" \
    -f "message=Start $EVIDENCE_BRANCH" -f "tree=$tree" || return 1
  write "Make the $EVIDENCE_BRANCH branch" 422 \
    gh api --method POST "repos/$GH_REPO/git/refs" \
    -f "ref=refs/heads/$EVIDENCE_BRANCH" -f "sha=$(jq -r .sha "$scratch/answer")" --silent
}

store_screenshot() {
  local file=$1 path
  path=evidence/$(git hash-object "$file").${file##*.}
  base64 <"$file" | tr -d '\n' >"$scratch/content"
  jq -n --arg branch "$EVIDENCE_BRANCH" --arg message "Store $(basename "$file")" \
    --rawfile content "$scratch/content" '{branch: $branch, message: $message, content: $content}' \
    >"$scratch/screenshot.json"
  write "Store $file" 422 \
    gh api --method PUT "repos/$GH_REPO/contents/$path" --input "$scratch/screenshot.json" --silent || return 1
  url=${GITHUB_SERVER_URL:-https://github.com}/$GH_REPO/raw/$EVIDENCE_BRANCH/$path
}

tell() {
  [ $# -ge 2 ] || usage
  local number=$1 state type author body zwj=$'\xe2\x80\x8d'
  shift
  write "Read who opened #$number" "" \
    gh api "repos/$GH_REPO/pulls/$number" --jq '"\(.state) \(.user.type) \(.user.login)"' || return 1
  read -r state type author <"$scratch/answer"
  if [ "$state" != open ]; then
    echo "#$number is $state: it waits for nobody."
    return 0
  fi
  body=""
  for file in "$@"; do
    body+=$'\n\n'"$(cat "$file")"
  done
  body=${body//@/@$zwj}
  if [ "$type" = Bot ] || [ -z "$author" ]; then
    body="This pull request waits for a person.$body"
  else
    body="@$author, this pull request waits for you.$body"
  fi
  printf '%s\n' "$body" >"$scratch/told"
  comment "$number" --body-file "$scratch/told"
}

read_labels() {
  [ $# -eq 1 ] || usage
  write "Read the labels of #$1" "" \
    gh api --paginate "repos/$GH_REPO/issues/$1/labels" --jq '.[].name' >&2 || return 1
  cat "$scratch/answer"
}

issue() {
  [ $# -eq 2 ] || usage
  write "Open the issue \"$1\"" "" \
    gh api --method POST "repos/$GH_REPO/issues" -f "title=$1" -F "body=@$2" --jq .html_url >&2 || return 1
  cat "$scratch/answer"
}

review() {
  [ $# -eq 2 ] || usage
  write "Review #$1" "" \
    gh api --method POST "repos/$GH_REPO/pulls/$1/reviews" --input "$2" --silent
}

: "${GH_REPO:?github-write needs GH_REPO, as owner/name}"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
[ $# -ge 2 ] || usage
command=$1
shift
case $command in
  label | comment | issue | review | tell) "$command" "$@" ;;
  read-labels) read_labels "$@" ;;
  *) usage ;;
esac
