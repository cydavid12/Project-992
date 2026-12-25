#!/usr/bin/env python3
"""Independent picture inspector: an NVIDIA-hosted vision model (owner's free key, added by the proxy) names what gives a picture away.
Tools/nv/inspect.py picture.jpg [reference.jpg] [--place miami]  -> JSON: score per rubric line, faults with position and cause.
Its score is a lead for sorting work, never a pass: a pass needs the lab's measurements and a second reviewer."""
import base64, io, json, re, sys, time, urllib.error, urllib.request
from PIL import Image
M = __import__('os').environ.get('P992_EYE', 'nvidia/nemotron-3.5-super-vl-120b-a12b')
def pic(p, w=1280):
    i = Image.open(p).convert('RGB'); i.thumbnail((w, w)); b = io.BytesIO(); i.save(b, 'JPEG', quality=88)
    return {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()}}
def ask(path, ref=None, place=''):
    q = f'''You are a strict visual effects supervisor. Picture 1 comes from a real-time engine and shows {place or "a street"} with a silver Porsche seen from behind. {"Picture 2 is a real photograph of the same kind of place for comparison." if ref else ""}
Judge how far picture 1 is from a real photograph. Be harsh: 95 means nobody could tell. Reply with JSON only:
{{"scores":{{"architecture_20":n,"lighting_20":n,"materials_15":n,"geography_15":n,"vehicle_10":n,"detail_5":n}},"faults":[{{"where":"left/middle/right, near/far, object","what":"visible fault","cause":"likely technical cause","fix":"one concrete fix","weight":1-10}}]}}
At most 8 faults, heaviest first. Only faults you can really see. Rows, not opinions.'''
    c = [{'type': 'text', 'text': q}, pic(path)] + ([pic(ref)] if ref else [])
    r = urllib.request.Request('https://integrate.api.nvidia.com/v1/chat/completions', json.dumps({'model': M, 'messages': [{'role': 'user', 'content': c}], 'max_tokens': 3000, 'temperature': 0.2}).encode(), {'content-type': 'application/json', 'user-agent': 'project-992'})
    for k in range(6):                                  # the free service answers 503 or 429 when it is full: wait, never hammer
        try: t = json.load(urllib.request.urlopen(r, timeout=100))['choices'][0]['message']['content'] or ''; break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or k == 5: raise
            time.sleep(4 * 2 ** k)
    return json.loads(re.search(r'\{.*\}', t, re.S)[0])
if __name__ == '__main__':
    a = sys.argv[1:]; place = a[a.index('--place') + 1] if '--place' in a else ''
    f = [x for x in a if x.lower().endswith(('.jpg', '.png'))]
    print(json.dumps(ask(f[0], f[1] if len(f) > 1 else None, place), indent=1))
