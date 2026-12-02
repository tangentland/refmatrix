"""Per main-session transcript: caveman on or off, token usage (deduped by message id), text size."""
import json, sys, glob, os, statistics as st
rows = []
for p in glob.glob(os.path.expanduser('~/.claude/projects/-Users-tholley-claude-tools-refmatrix/*.jsonl')):
    cave = False; seen = {}; text_chars = 0; texts = 0; first = None
    try:
        for line in open(p, errors='replace'):
            if 'CAVEMAN MODE ACTIVE' in line: cave = True
            try: d = json.loads(line)
            except Exception: continue
            if d.get('type') != 'assistant' or d.get('isSidechain'): continue
            first = first or d.get('timestamp')
            m = d.get('message', {}); mid = m.get('id'); u = m.get('usage') or {}
            if mid and u: seen[mid] = u
            for c in m.get('content') or []:
                if isinstance(c, dict) and c.get('type') == 'text':
                    text_chars += len(c.get('text', '')); texts += 1
    except OSError: continue
    if not seen: continue
    tot = lambda k: sum(u.get(k, 0) or 0 for u in seen.values())
    rows.append(dict(cave=cave, first=first or '', msgs=len(seen), out=tot('output_tokens'),
        inp=tot('input_tokens'), cw=tot('cache_creation_input_tokens'), cr=tot('cache_read_input_tokens'),
        texts=texts, text_chars=text_chars))
rows.sort(key=lambda r: r['first'])
for flag in (False, True):
    g = [r for r in rows if r['cave'] == flag and r['msgs'] >= 20]
    if not g: print('caveman', flag, 'none'); continue
    print(f"caveman={flag}: sessions={len(g)} span={g[0]['first'][:10]}..{g[-1]['first'][:10]}")
    print('  median out tokens/API msg:', round(st.median(r['out']/r['msgs'] for r in g), 1))
    print('  median text chars/text block:', round(st.median(r['text_chars']/max(r['texts'],1) for r in g), 1))
    print('  median output share of all tokens (%):', round(st.median(100*r['out']/(r['out']+r['inp']+r['cw']+r['cr']) for r in g), 2))
    print('  median cache_read share (%):', round(st.median(100*r['cr']/(r['out']+r['inp']+r['cw']+r['cr']) for r in g), 1))

print('--- cost-weighted (Opus list ratios: in 1, cache write 1.25, cache read 0.1, out 5)')
g = [r for r in rows if r['msgs'] >= 20]
def cost(r): return r['inp'] + 1.25*r['cw'] + 0.1*r['cr'] + 5*r['out']
print('  median output share of cost (%):', round(st.median(100*5*r['out']/cost(r) for r in g), 1))
print('  median cache-read share of cost (%):', round(st.median(100*0.1*r['cr']/cost(r) for r in g), 1))
print('  median cache-write share of cost (%):', round(st.median(100*1.25*r['cw']/cost(r) for r in g), 1))
print('  median visible-text share of output tokens (%, chars/4):', round(st.median(100*(r['text_chars']/4)/max(r['out'],1) for r in g), 1))
tot_out = sum(r['out'] for r in g); tot_txt = sum(r['text_chars']/4 for r in g); tot_cost = sum(cost(r) for r in g)
print(f'  pooled: text {100*tot_txt/tot_out:.1f}% of output; output {100*5*tot_out/tot_cost:.1f}% of cost; text {100*5*tot_txt/tot_cost:.2f}% of cost')

print('--- k: the rule window (no caveman marker) over the caveman sessions')
on = [r for r in rows if r['cave'] and r['msgs'] >= 20]
off = [r for r in rows if not r['cave'] and r['msgs'] >= 20]
if len(off) < 3:
    print(f'  {len(off)} rule-window session(s) with 20+ API messages; the test needs 3 (Q186, L435)')
else:
    per_block = lambda g: st.median(r['text_chars'] / max(r['texts'], 1) for r in g)
    per_msg = lambda g: st.median(r['text_chars'] / r['msgs'] for r in g)
    k1, k2 = per_block(off) / per_block(on), per_msg(off) / per_msg(on)
    print(f'  sessions: rule {len(off)}, caveman {len(on)}')
    print(f'  k (reply chars per text block) = {k1:.2f}; k (reply chars per API message) = {k2:.2f}')
    print(f'  cost change, rule vs caveman, about 2% x (k - 1) = {2 * (k1 - 1):+.1f}% (bands: README #bands)')
