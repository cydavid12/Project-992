#!/usr/bin/env python3
"""Persistent job queue for the NVIDIA workers. Tools/nv/queue.py <dir> [workers]
<dir>/jobs.json: [{"id","repo_dir","sandbox","minutes","after":[ids]}], prompts in <dir>/<id>.txt, answers <id>.out.
State survives a restart in <dir>/state.json. A worker that ends in 503/429 is tried again later with one worker fewer (measured limit)."""
import json, os, pathlib, subprocess, sys, time
D = pathlib.Path(sys.argv[1]).resolve(); most = int(sys.argv[2]) if len(sys.argv) > 2 else 6
run = pathlib.Path(__file__).with_name('run.sh'); sf = D / 'state.json'
st = json.loads(sf.read_text()) if sf.exists() else {}
def save(): (D / 'state.new').write_text(json.dumps(st, indent=1)); os.replace(D / 'state.new', sf)
live = {}
for k, v in st.items():
    if v['s'] == 'running': v['s'] = 'waiting'
while True:
    jobs = json.loads((D / 'jobs.json').read_text())                     # new jobs may be added while it runs
    for j in jobs: st.setdefault(j['id'], {'s': 'waiting', 'tries': 0, 'not_before': 0})
    for i, (p, t) in list(live.items()):
        if p.poll() is None: continue
        del live[i]; out = D / f'{i}.out'; log = (D / f'{i}.log').read_text(errors='replace')[-3000:]
        busy = '503' in log or '429' in log; good = p.returncode == 0 and out.exists() and out.stat().st_size > 0
        s = st[i]; s['busy'] = s.get('busy', 0) + (busy and not good); s['tries'] += not busy or good; s['minutes'] = round((time.time() - t) / 60, 1)
        if good: s['s'] = 'done'
        elif s['tries'] < 3 and s['busy'] < 40: s['s'] = 'waiting'; s['not_before'] = time.time() + (900 if busy else 5); most = max(1, most - 1) if busy else most      # a full service is not a failed job: wait ten minutes
        else: s['s'] = 'failed'
        print(i, s['s'], s['minutes'], 'min', flush=True); save()
    for j in jobs:
        s = st[j['id']]
        if len(live) >= most: break
        if s['s'] != 'waiting' or time.time() < s['not_before'] or any(st.get(a, {}).get('s') != 'done' for a in j.get('after', [])): continue
        (D / f"{j['id']}.out").unlink(missing_ok=True)
        live[j['id']] = (subprocess.Popen(['bash', '-c', '"$0" "$@"; test -s "$NV/$1.out"', str(run), j['id'], j['repo_dir'], j['sandbox'], str(j['minutes'])], env={**os.environ, 'NV': str(D)}), time.time()); s['s'] = 'running'; save()
    if not live and not any(st[j['id']]['s'] == 'waiting' and all(st.get(a, {}).get('s') != 'failed' for a in j.get('after', [])) for j in jobs): break
    time.sleep(3)
print({k: v['s'] for k, v in st.items()})
