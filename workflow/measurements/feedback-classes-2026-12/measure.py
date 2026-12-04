"""Numbers of one MEMORY.md (26.10 D6 step 2): chars, the feedback section's chars, lessons
shown per class, note lines."""
import json, re, sys
from pathlib import Path
idx = Path(sys.argv[1]).read_text(encoding="utf-8")
lines = idx.splitlines()
cls = [l for l in lines if l.startswith("- [feedback: ")]
own = [l for l in lines if not l.startswith("- [feedback: ") and re.search(r"\]\((?:feedback/)?feedback_[^)]*\.md", l)]
fold = [l for l in lines if "--type feedback" in l]
notes = [l for l in lines if l.startswith("- index note:")]
imp = [l for l in lines if l.startswith("- [ch-bsd: ")]
per = []
for l in cls:
    title = l[len("- [feedback: "):].split("](", 1)[0]
    body = l.split(") — ", 1)[1] if ") — " in l else ""
    m = re.search(r" \(\+(\d+) more\)$", l)
    more = int(m.group(1)) if m else 0
    body = re.sub(r" \(\+\d+ more\)$", "", body)
    shown = len([x for x in body.split("; ") if x])
    per.append({"class": title, "shown": shown, "more": more, "chars": len(l)})
out = {"chars": len(idx), "bytes": len(idx.encode()), "lines": len(lines),
       "feedback_section_chars": sum(len(l) + 1 for l in cls + own + fold),
       "class_lines": len(cls), "own_feedback_lines": len(own), "feedback_fold_lines": len(fold),
       "impression_lines": len(imp), "impression_lessons_shown":
           sum(len([x for x in re.sub(r" \(\+\d+ more\)$", "", l).split(") — ", 1)[-1].split("; ")
                    if x and ") — " in l]) for l in imp),
       "note_lines": notes, "per_class": per,
       "lessons_shown": sum(p["shown"] for p in per)}
print(json.dumps(out, indent=1))
