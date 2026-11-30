---
description: Return from a soft branch detour — rewind focus to the bookmark
argument-hint: "[detour label or index]"
allowed-tools: [Bash]
model: inherit
metadata:
  version: 1.0.0
  installed_from: "0.89.0+9306392b68e6"
---

# Return

Snap back from a detour. `$ARGUMENTS` selects which one (a label substring, or
the index from `rmx focus detours`); empty = the most recent.

Run:

```
rmx focus return "$ARGUMENTS"
```

This re-warms the focus to the pre-detour state. The tangent stays in the full
log (recallable, still its own topic). Report what was restored and the focus
symbols it re-warmed, then re-orient on that before resuming the original work.

To see open detours first: `rmx focus detours`.
