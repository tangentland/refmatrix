#!/bin/bash
# Claude Code status line, three lines: (1) the one user-level script, ~/.claude/statusline.sh
# (project, model + Claude Code version, context, tokens, weekly tokens); (2) refmatrix's
# isolated-user lines (scripts/lane-status.sh: group A's slots, then group B's + the full-suite slot + agents;
# the user, 2026-11-25: "we can add another line").
input=$(cat)
printf '%s' "$input" | "$HOME/.claude/statusline.sh"
"${CLAUDE_PROJECT_DIR:-$(dirname "$0")/..}/scripts/lane-status.sh"
