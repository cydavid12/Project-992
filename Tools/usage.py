#!/usr/bin/env python3
"""Tokens used by this session's agents and coordinator, per 5-hour window start. usage.py [UTC-ISO-start]"""
import glob, json, os, sys
D = os.environ.get("P992_TRANSCRIPTS", os.path.expanduser("~/.claude/projects/-home-user-foltren"))
since = sys.argv[1] if len(sys.argv) > 1 else ""
# relative price weights: cache read 0.1, cache write 2 (1 h), input 1, output 5
W = dict(input_tokens=1, cache_creation_input_tokens=2, cache_read_input_tokens=.1, output_tokens=5)
tot, rows = 0, []
for f in glob.glob(D + "/**/*.jsonl", recursive=True):
    seen, first, last = {}, "", ""
    for l in open(f, errors="ignore"):
        if '"usage"' not in l: continue
        try: r = json.loads(l)
        except ValueError: continue
        t, m = r.get("timestamp", ""), r.get("message") or {}
        if t < since or not isinstance(m, dict) or not m.get("usage"): continue
        first = first or t; last = t; seen[m.get("id")] = m["usage"]
    if seen:
        s = sum(W[k] * (u.get(k) or 0) for u in seen.values() for k in W)
        rows.append((s, len(seen), max((u.get("cache_read_input_tokens") or 0) for u in seen.values()), first[11:16], last[11:16], os.path.basename(f)[:20])); tot += s
B = 40.0  # per window after the plan upgrade of 2026-12-24; unproven, the old plan stopped near 30M
print("OVER BUDGET: start nothing new" if tot / 1e6 >= B else f"budget left {B - tot/1e6:.1f}M of {B:.0f}M")
print(f"weighted total {tot/1e6:.2f}M (input-token equivalents; an estimate, not the plan's own meter)")
for r in sorted(rows, reverse=True)[:8]: print(f"{r[0]/1e6:6.2f}M calls {r[1]:4d} context {r[2]//1000:4d}k {r[3]}-{r[4]} {r[5]}")
