#!/usr/bin/env python3
"""Feature register check. `features.py` prints counts; `features.py open [owner]` lists open rows;
`features.py gate` exits 1 unless every row is proven with evidence that exists (or superseded with a reason)."""
import collections, csv, pathlib, sys
R = pathlib.Path(__file__).resolve().parents[2]
rows = list(csv.DictReader(open(R / 'Runtime/FEATURES.csv', newline='')))
OK = {'open', 'built', 'proven', 'superseded'}
def fault(r):
    if r['status'] not in OK: return 'unknown status'
    ev = [e.strip() for e in r['evidence'].split(';') if e.strip()]
    if r['status'] == 'superseded': return '' if ev else 'no reason given'
    if r['status'] != 'proven': return r['status']
    if not ev: return 'no evidence'
    return next((f'missing {e}' for e in ev if not (R / e).exists()), '')
cmd = sys.argv[1] if len(sys.argv) > 1 else 'count'
bad = [(r, fault(r)) for r in rows if fault(r)]
if cmd == 'open':
    for r, f in bad:
        if len(sys.argv) < 3 or r['owner'] == sys.argv[2]: print(r['id'], r['owner'], f, '|', r['feature'])
ids = [r['id'] for r in rows]
dup = sorted({i for i in ids if ids.count(i) > 1})
print(len(rows), 'features', dict(collections.Counter(r['status'] for r in rows)), '| not finished:', len(bad), '| duplicate ids:', dup)
if cmd == 'gate': sys.exit(1 if bad or dup else 0)
