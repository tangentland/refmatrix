"""Score the 30 readers (5 subgraphs x 3 forms x 2 models) against questions.json.

A question is right only on an exact answer (a set must match exactly; a file set compares
file names). Each wrong answer gets one error kind:
  missed-row    a set answer missing a true member, or a count below the truth
  wrong-column  a named entity that IS a row of the subgraph, but not in the asked relation
                (for a direction question: the other call column, i.e. the label read as written)
  invented      a named entity that is not a row of the subgraph, or a count above the truth
  no-answer     null
Tokens: bytes of the rendering; est = the product's estimate_tokens (chars/4); fit = Claude
tokens per rendering, from a least-squares line of each reader's whole-run subagent_tokens
on its prompt file's bytes (30 points), slope x rendering bytes.
"""
from __future__ import annotations

import collections
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import relform  # noqa: E402

FORMS = "PSG"
# Facts P does not carry: the text renderer prints no location for a non-code CONTENT hit
# (`context._single_location`), so these two questions ask a row's file that P omits; P
# answers them only by inferring the file from the row's name.
P_ABSENT = {("s3-bug", "q4"), ("s3-bug", "q7")}
MODELS = ["opus", "sonnet"]


def norm(x):
    return str(x).strip().strip("`'\"").strip()


def judge(q, ans, rows):
    t, truth = q["type"], q["answer"]
    if ans is None:
        return False, "no-answer"
    if t in ("set", "fileset"):
        if not isinstance(ans, list):
            ans = [ans]
        f = (lambda v: os.path.basename(norm(v))) if t == "fileset" else norm
        got, want = {f(a) for a in ans}, {f(a) for a in truth}
        if got == want:
            return True, None
        extra = got - want
        if extra:
            if q["tag"] == "direction" or any(e in rows for e in extra):
                return False, "wrong-column"
            return False, "invented"
        return False, "missed-row"
    if t == "int":
        try:
            v = int(ans)
        except (TypeError, ValueError):
            return False, "invented"
        if v == truth:
            return True, None
        if q["tag"] == "direction":
            return False, "wrong-column"
        return False, "missed-row" if v < truth else "invented"
    if t == "bool":
        ok = norm(ans).lower() == truth
        return ok, None if ok else "wrong-column"
    # str. A one-element list holding the answer is the answer (a format slip, not a
    # relational error: the preamble's "a list question takes a JSON list" was read as
    # covering a single-name question). Rule added after the first scoring pass; it moved
    # 7 answers to right (P 1, S 3, G 3), all in s4's single-name questions q1 and q7.
    if isinstance(ans, list) and len(ans) == 1:
        ans = ans[0]
    a = norm(ans)
    if t == "str" and os.path.basename(a) == os.path.basename(norm(truth)):
        return True, None
    if str(truth).isdigit():
        return (a == str(truth)), (None if a == str(truth) else "wrong-column")
    return False, ("wrong-column" if a in rows else "invented")


def fit(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    b = sxy / sxx
    a = my - b * mx
    ss_res = sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys))
    ss_tot = sum((y - my) ** 2 for y in ys)
    return a, b, 1 - ss_res / ss_tot


def main() -> int:
    qs = json.loads((HERE / "questions.json").read_text())
    key = json.loads((HERE / "reader_key.json").read_text())
    usage = json.loads((HERE / "usage.json").read_text())
    inv = {tuple(v): k for k, v in key.items()}
    rows_by = {sid: {r.name for r in relform.model(sid).rows} for sid in qs}
    rend_bytes = {(sid, f): len((HERE / "renderings" / f"{sid}.{f}.txt").read_bytes())
                  for sid in qs for f in FORMS}
    prompt_bytes = {(sid, f): len((HERE / "prompts" / f"{sid}.{f}.txt").read_bytes())
                    for sid in qs for f in FORMS}
    xs, ys = [], []
    for m in MODELS:
        for (sid, f), k in inv.items():
            xs.append(prompt_bytes[(sid, f)])
            ys.append(usage[m][k])
    a, slope, r2 = fit(xs, ys)
    per = []   # one row per (sid, form, model, q)
    for m in MODELS:
        for sid, ql in qs.items():
            for f in FORMS:
                k = inv[(sid, f)]
                ans = json.loads((HERE / "answers" / f"{k}-{m}.json").read_text())
                for q in ql:
                    ok, kind = judge(q, ans.get(q["id"]), rows_by[sid])
                    per.append({"sid": sid, "form": f, "model": m, "q": q["id"],
                                "tag": q["tag"], "ok": ok, "kind": kind,
                                "got": ans.get(q["id"]), "want": q["answer"]})
    out = {"fit": {"intercept": round(a), "tokens_per_byte": slope, "r2": r2}}

    def acc(sel):
        s = [p for p in per if sel(p)]
        return sum(p["ok"] for p in s), len(s)

    lines = []
    lines.append(f"fit: subagent_tokens = {a:.0f} + {slope:.4f} x prompt_bytes  (r2 {r2:.3f}, "
                 f"n={len(xs)})")
    lines.append("")
    lines.append("| form | model | right / asked | accuracy | parity set | rendering bytes "
                 "| est tokens (chars/4) | fit tokens | accuracy per 1,000 fit tokens |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    table = {}
    for f in FORMS:
        b = sum(rend_bytes[(sid, f)] for sid in qs)
        est = sum(max(1, rend_bytes[(sid, f)] // 4) for sid in qs)
        ft = b * slope
        for m in MODELS + ["both"]:
            msel = (lambda p, m=m: True) if m == "both" else (lambda p, m=m: p["model"] == m)
            r, n = acc(lambda p: p["form"] == f and msel(p))
            r2_, n2 = acc(lambda p: p["form"] == f and msel(p) and p["tag"] != "direction"
                          and (p["sid"], p["q"]) not in P_ABSENT)
            per_k = (r / n) / (ft / 5 / 1000)
            table[(f, m)] = (r, n, r2_, n2)
            lines.append(f"| {f} | {m} | {r} / {n} | {r / n:.1%} | {r2_ / n2:.1%} | "
                         f"{b:,} (5 subgraphs) | {est:,} | {ft:,.0f} | {per_k:.3f} |")
    lines.append("")
    lines.append("accuracy per 1,000 fit tokens = accuracy / (mean fit tokens per subgraph / 1,000); "
                 "parity set = without the 4 direction questions and the 2 P-absent ones "
                 "(s3 q4, q7): 34 per form and model")
    # Per-form tokens-per-byte, one shared intercept: y = a + b_f x rendering_bytes.
    import numpy as np
    X, Y = [], []
    for m in MODELS:
        for (sid, f), k in inv.items():
            X.append([1.0] + [rend_bytes[(sid, f)] if f == g else 0.0 for g in FORMS])
            Y.append(usage[m][k])
    coef, *_ = np.linalg.lstsq(np.array(X), np.array(Y, dtype=float), rcond=None)
    pred = np.array(X) @ coef
    r2f = 1 - ((np.array(Y) - pred) ** 2).sum() / ((np.array(Y) - np.mean(Y)) ** 2).sum()
    lines.append(f"per-form fit (shared intercept {coef[0]:.0f}, r2 {r2f:.3f}): tokens per byte "
                 + ", ".join(f"{g} {c:.3f}" for g, c in zip(FORMS, coef[1:]))
                 + "; rendering tokens over the 5 subgraphs: "
                 + ", ".join(f"{g} {sum(rend_bytes[(s, g)] for s in qs) * c:,.0f}"
                             for g, c in zip(FORMS, coef[1:])))
    lines.append("")
    lines.append("Measured token differences: the same subgraph and model, one reader per form, so "
                 "the system context and questions cancel; what is left is the rendering "
                 "difference plus the answer's own variance.")
    lines.append("")
    lines.append("| subgraph | model | P - S tokens | G - S tokens | P - S bytes | G - S bytes |")
    lines.append("|---|---|---|---|---|---|")
    tot = collections.Counter()
    for sid in qs:
        for m in MODELS:
            u = {f: usage[m][inv[(sid, f)]] for f in FORMS}
            b = {f: rend_bytes[(sid, f)] for f in FORMS}
            tot["ps", m] += u["P"] - u["S"]
            tot["gs", m] += u["G"] - u["S"]
            lines.append(f"| {sid} | {m} | {u['P'] - u['S']:,} | {u['G'] - u['S']:,} | "
                         f"{b['P'] - b['S']:,} | {b['G'] - b['S']:,} |")
    for m in MODELS:
        lines.append(f"| all 5 | {m} | {tot['ps', m]:,} | {tot['gs', m]:,} | "
                     f"{sum(rend_bytes[(s, 'P')] - rend_bytes[(s, 'S')] for s in qs):,} | "
                     f"{sum(rend_bytes[(s, 'G')] - rend_bytes[(s, 'S')] for s in qs):,} |")
    lines.append("")
    lines.append("| subgraph | form | bytes | est tokens | fit tokens | opus | sonnet |")
    lines.append("|---|---|---|---|---|---|---|")
    for sid in qs:
        for f in FORMS:
            o = acc(lambda p: p["sid"] == sid and p["form"] == f and p["model"] == "opus")
            s = acc(lambda p: p["sid"] == sid and p["form"] == f and p["model"] == "sonnet")
            lines.append(f"| {sid} | {f} | {rend_bytes[(sid, f)]:,} | "
                         f"{max(1, rend_bytes[(sid, f)] // 4):,} | "
                         f"{rend_bytes[(sid, f)] * slope:,.0f} | {o[0]}/8 | {s[0]}/8 |")
    lines.append("")
    lines.append("| form | model | missed-row | wrong-column | invented | no-answer |")
    lines.append("|---|---|---|---|---|---|")
    for f in FORMS:
        for m in MODELS:
            c = collections.Counter(p["kind"] for p in per
                                    if p["form"] == f and p["model"] == m and not p["ok"])
            lines.append(f"| {f} | {m} | {c['missed-row']} | {c['wrong-column']} | "
                         f"{c['invented']} | {c['no-answer']} |")
    lines.append("")
    lines.append("| tag | P | S | G |")
    lines.append("|---|---|---|---|")
    for tag in sorted({p["tag"] for p in per}):
        cells = []
        for f in FORMS:
            r, n = acc(lambda p: p["form"] == f and p["tag"] == tag)
            cells.append(f"{r}/{n}")
        lines.append(f"| {tag} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("wrong answers:")
    for p in per:
        if not p["ok"]:
            lines.append(f"- {p['sid']} {p['form']} {p['model']} {p['q']} ({p['tag']}, "
                         f"{p['kind']}): got {json.dumps(p['got'])[:160]} want "
                         f"{json.dumps(p['want'])[:160]}")
    (HERE / "scores.txt").write_text("\n".join(lines) + "\n")
    (HERE / "scores.json").write_text(json.dumps(per, indent=0) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
