---
description: View or set Claude model background colors (haiku/sonnet/opus/fable)
argument-hint: "[list | set <model> <hex|default> | reset <model>]"
allowed-tools: Bash(bash ~/.claude/model-bg-set.sh:*)
---

Ran the model background-color helper:

!`bash ~/.claude/model-bg-set.sh $ARGUMENTS`

If the user asked to change a color, briefly confirm what changed. Otherwise just
show the current colors above. Do not take further action.
