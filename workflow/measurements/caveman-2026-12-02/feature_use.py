"""Distinct uses of caveman features across ~/.claude/projects transcripts (tool_use ids deduped)."""
import json, glob, os, re, collections
uses = collections.defaultdict(set); first = {}; last = {}
cmd_re = re.compile(r'<command-name>/?(caveman[^<]*|commit)</command-name>')
for p in glob.glob(os.path.expanduser('~/.claude/projects/*/**/*.jsonl'), recursive=True):
    proj = p.split('/projects/')[1].split('/')[0]
    for line in open(p, errors='replace'):
        if 'caveman' not in line and 'cavecrew' not in line and '/commit' not in line: continue
        try: d = json.loads(line)
        except Exception: continue
        ts = d.get('timestamp', '')
        m = d.get('message') or {}
        c = m.get('content')
        items = c if isinstance(c, list) else [{'type': 'text', 'text': c}] if isinstance(c, str) else []
        for x in items:
            if not isinstance(x, dict): continue
            key = None
            if x.get('type') == 'tool_use':
                inp = x.get('input') or {}
                if x.get('name') == 'Skill' and 'caveman' in str(inp.get('skill', '')): key = 'skill:' + inp['skill']
                elif x.get('name') in ('Agent', 'Task') and 'cavecrew' in str(inp.get('subagent_type', '')): key = 'agent:' + inp['subagent_type']
                uid = x.get('id')
            elif d.get('type') == 'user' and x.get('type') == 'text':
                mm = cmd_re.search(x.get('text') or '')
                if mm: key = 'slash:/' + mm.group(1).strip(); uid = d.get('uuid')
            if key:
                uses[key].add((proj, uid)); first[key] = min(first.get(key, ts), ts) if ts else first.get(key, ''); last[key] = max(last.get(key, ''), ts)
for k in sorted(uses, key=lambda k: -len(uses[k])):
    projs = collections.Counter(p for p, _ in uses[k])
    print(f"{len(uses[k]):4}  {k:38} {first[k][:10]}..{last[k][:10]}  {dict(projs.most_common(3))}")
if not uses: print('no uses found')
