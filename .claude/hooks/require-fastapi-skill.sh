#!/usr/bin/env bash
# PreToolUse hook (Edit|Write|MultiEdit): an edit to a Python file under apps/api is denied until
# the session has loaded the bibuilder-fastapi skill, either through the Skill tool, the
# /bibuilder-fastapi command, or by reading its SKILL.md (subagents without the Skill tool).
# Loading the patterns is then not left to Claude's judgment.
set -uo pipefail

input=$(cat)
file=$(jq -r '.tool_input.file_path // empty' <<<"$input")
[[ -n "$file" ]] || exit 0

root=$(git -C "$(dirname "$file")" rev-parse --show-toplevel 2>/dev/null) ||
  root=${CLAUDE_PROJECT_DIR:-}
[[ -n "$root" ]] || exit 0
case "${file#"$root"/}" in
  apps/api/*.py) ;;
  *) exit 0 ;;
esac

loaded() {
  [[ -f "$1" ]] || return 1
  jq -n -R -e '
    any(inputs | fromjson? // empty
      | (.message.content? // []) as $c
      | (.type == "user" and ($c | type) == "string"
          and ($c | contains("<command-name>/bibuilder-fastapi</command-name>")))
        or ($c | if type == "array" then . else [] end
          | any(.[]; .type? == "tool_use"
              and ((.name == "Skill"
                    and ((.input.skill // "") | test("(^|:)bibuilder-fastapi$")))
                or (.name == "Read"
                    and ((.input.file_path // "") | endswith(".claude/skills/bibuilder-fastapi/SKILL.md"))))));
      .)' "$1" >/dev/null 2>&1
}

transcripts=()
for key in agent_transcript_path transcript_path; do
  t=$(jq -r --arg k "$key" '.[$k] // empty' <<<"$input")
  [[ -n "$t" ]] && transcripts+=("$t")
done
((${#transcripts[@]})) || exit 0 # no transcript to check: nothing to enforce against

for t in "${transcripts[@]}"; do
  loaded "$t" && exit 0
done

jq -n --arg skill "$root/.claude/skills/bibuilder-fastapi/SKILL.md" '{
  hookSpecificOutput: {
    hookEventName: "PreToolUse",
    permissionDecision: "deny",
    permissionDecisionReason: ("Load the FastAPI patterns of this repository before editing apps/api: invoke the Skill tool with skill \"bibuilder-fastapi\" (or Read " + $skill + " if you have no Skill tool), apply them, then retry this edit.")
  }
}'
exit 0
