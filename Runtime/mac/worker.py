#!/usr/bin/env python3
"""Draws the pictures the cloud asks for, on the Mac, without Claude. Orders: Runtime/mac/shots_2.json on origin/main, a list of
{"id": "ocean_day_1", "world": "miami", "at": "3164,-613", "time": "10:00", "weather": "clear", "size": "2560x1440", "preset": "ultra", "frames": 90}.
Only these fields with these forms are accepted; nothing from the list is ever run as a command. Results: Handoff/renders/mac/<id>.jpg on rt/mac.
A picture is drawn again when its entry or the code on main changes and the entry has "again": true. Stop: Ctrl-C or create cache/mac/stop."""
import hashlib, json, os, pathlib, re, subprocess, sys, time
R = pathlib.Path(__file__).resolve().parents[2]; OUT = R / 'Handoff/renders/mac'; C = R / 'cache/mac'
FORM = {'id': r'[a-z0-9_]{1,60}', 'world': r'[a-z-]{2,20}', 'at': r'-?\d{1,6}(\.\d+)?,-?\d{1,6}(\.\d+)?', 'km': r'\d{1,2}(\.\d{1,4})?', 'time': r'(\d{4}-\d\d-\d\dT)?\d\d:\d\d(:\d\d)?',
        'weather': r'clear|overcast|fog|rain|snow', 'size': r'[1-7]\d{3}x[1-4]\d{3}', 'preset': r'battery|balanced|high|ultra', 'frames': r'\d{1,3}', 'upscaler': r'metalfx|fsr2|taa', 'scale': r'0?\.\d+|1(\.0)?'}
def sh(*a, **k): return subprocess.run(a, cwd=R, capture_output=True, text=True, **k)
def checked(e):
    if not isinstance(e, dict) or 'id' not in e: return None
    e = {k: str(v) for k, v in e.items() if k in FORM}
    return e if all(re.fullmatch(FORM[k], v) for k, v in e.items()) else None
def plugged(): return 'AC Power' in sh('pmset', '-g', 'batt').stdout if sys.platform == 'darwin' else True
def draw(e):
    size = e.get('size', '2560x1440'); png = C / (e['id'] + '.png'); png.unlink(missing_ok=True)
    o = [f"--world={e.get('world', 'miami')}", f'--shot={png}', f"--time={e.get('time', '10:00')}", f"--preset={e.get('preset', 'ultra')}", f"--scale={e.get('scale', '1')}", f"--frames={e.get('frames', '90')}", '--no-label']
    o += [f'--{k}={e[k]}' for k in ('at', 'km', 'weather', 'upscaler') if k in e]
    t = time.time()
    try: r = subprocess.run(['nice', '-n', '10', os.environ.get('GODOT_BIN', 'godot'), '--path', 'Runtime/app', '--audio-driver', 'Dummy', '--resolution', size, '--', *o], cwd=R, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired: return {'id': e['id'], 'ok': False, 'note': 'over 15 minutes'}
    bad = len(re.findall(r'SCRIPT ERROR|SHADER ERROR', r.stdout + r.stderr)); done = {'id': e['id'], 'ok': png.exists(), 'seconds': round(time.time() - t, 1), 'errors': bad}
    if png.exists():
        from PIL import Image
        i = Image.open(png).convert('RGB'); done['size'] = list(i.size); OUT.mkdir(parents=True, exist_ok=True); i.save(OUT / (e['id'] + '.jpg'), quality=93, subsampling=0); png.unlink()
    return done
def publish(new, seen):
    OUT.mkdir(parents=True, exist_ok=True); (OUT / 'results.json').write_text(json.dumps([{k: v for k, v in s.items() if k != 'key'} for s in seen.values()], indent=1))
    sh('git', 'add', 'Handoff/renders/mac'); sh('git', 'commit', '-q', '-m', 'Mac pictures: ' + ', '.join(r['id'] for r in new)[:180]); p = sh('git', 'push', '-q', 'origin', 'HEAD:rt/mac'); print('push', p.returncode, flush=True)
def main():
    C.mkdir(parents=True, exist_ok=True); book = C / 'done.json'; seen = json.loads(book.read_text()) if book.exists() else {}
    while not (C / 'stop').exists():
        sh('git', 'fetch', '-q', 'origin', 'main'); head = sh('git', 'rev-parse', 'origin/main:Runtime').stdout.strip()
        try: orders = json.loads(sh('git', 'show', 'origin/main:Runtime/mac/shots_2.json').stdout or '[]')
        except ValueError: orders = []
        new = []; pushed = False
        for raw in orders[:120]:
            e = checked(raw)
            if not e or not plugged(): continue
            key = hashlib.sha256((json.dumps(e, sort_keys=True) + (head if raw.get('again') is True else '')).encode()).hexdigest()
            old = seen.get(e['id'], {})
            if old.get('key') == key and (old.get('ok') or old.get('tries', 1) >= 3): continue      # a picture that did not come (window hidden) is tried three times
            r = draw(e); r['tries'] = old.get('tries', 1) + 1 if old.get('key') == key else 1; r['code'] = sh('git', 'rev-parse', '--short', 'HEAD').stdout.strip(); seen[e['id']] = {**r, 'key': key}; new.append(r); print(r, flush=True); book.write_text(json.dumps(seen, indent=1))
            if len(new) == (12 if pushed else 8): publish(new, seen); new = []; pushed = True      # eight first, then twelve at a time
        if new: publish(new, seen)
        time.sleep(120)
if __name__ == '__main__': main()
