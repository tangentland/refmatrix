"""Share of the re-read context that is the lead's own reply text, per main session."""
import json, glob, os, statistics as st
res = []
for p in glob.glob(os.path.expanduser('~/.claude/projects/-Users-tholley-claude-tools-refmatrix/*.jsonl')):
    seen = {}; txt = 0; acc = []  # acc: (text tokens so far, context size) per API msg
    for line in open(p, errors='replace'):
        try: d = json.loads(line)
        except Exception: continue
        if d.get('type') == 'system' and d.get('subtype') == 'compact_boundary': txt = 0
        if d.get('type') != 'assistant' or d.get('isSidechain'): continue
        m = d.get('message', {}); u = m.get('usage') or {}; mid = m.get('id')
        for c in m.get('content') or []:
            if isinstance(c, dict) and c.get('type') == 'text': txt += len(c.get('text', ''))/4
        if mid and u and mid not in seen:
            seen[mid] = 1
            ctx = (u.get('input_tokens') or 0) + (u.get('cache_read_input_tokens') or 0) + (u.get('cache_creation_input_tokens') or 0)
            if ctx: acc.append(txt/ctx)
    if len(acc) >= 20: res.append(st.mean(acc))
print('sessions', len(res), '| mean share of context that is reply text (%): median',
      round(100*st.median(res), 1), 'p90', round(100*sorted(res)[int(.9*len(res))], 1))
