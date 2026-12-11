# Reads {body, files, changedFiles}: a pull request's body, the files its
# diff touches as GitHub's pulls/<n>/files lists them, and how many files
# GitHub says it changes. Answers {door, reason}: "two-way" only when the
# body's one Door line reads two-way and the diff touches none of the paths
# below (ADR-0019).

def one_way_paths: [
  ".github/",
  ".husky/",
  ".sandcastle/agent-workflows/shared/github-write.sh",
  "scripts/pre-commit.sh",
  "scripts/check-steps.sh",
  "scripts/check-workflow-triggers.js",
  "scripts/door.jq"
];

def one_way_path: . as $path
  | any(one_way_paths[]; . as $prefix | if endswith("/") then $path | startswith($prefix) else $path == $prefix end);

def door_lines: [(.body // "") | splits("\r?\n") | capture("^\\*\\*Door:\\*\\*(?<door>.*)$") | .door | gsub("^\\s+|\\s+$"; "")];

door_lines as $lines
| [.files[] | (.filename, .previous_filename // empty) | select(one_way_path)] as $touched
| if ($lines | length) == 0 then
    {door: "one-way", reason: "the body has no `**Door:**` line"}
  elif ($lines | length) > 1 then
    {door: "one-way", reason: "the body has \($lines | length) `**Door:**` lines, not one"}
  elif $lines[0] != "two-way" then
    {door: "one-way", reason: "the body's Door line reads `\($lines[0])`, not `two-way`"}
  elif (.files | length) != .changedFiles then
    {door: "one-way", reason: "GitHub listed \(.files | length) of the \(.changedFiles) files it changes, so the paths could not all be checked"}
  elif ($touched | length) > 0 then
    {door: "one-way", reason: "it claims two-way but touches \($touched | map("`\(.)`") | join(", ")), which only a person merges"}
  else
    {door: "two-way", reason: "the body's Door line reads `two-way`, and the diff touches no path only a person merges"}
  end
