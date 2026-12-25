#!/usr/bin/env python3
"""How far is a picture from real drives through Miami, seen as a whole? DINOv2 small (Apache 2.0, Meta) through timm, on the processor.
  likeness.py build               features of all frames in cache/reference/frames.csv -> cache/reference/dino.npz
  likeness.py score pic.jpg ...   0 = as close to the nearest real drives as real drives are to each other, 1 = as far as the worst real one, above = outside
It names no fault: it sorts pictures and shows whether a change moved us towards the real street. The lower half (our car) is left out for all pictures."""
import csv, pathlib, sys
import numpy as np, torch, timm
from PIL import Image
R = pathlib.Path(__file__).resolve().parents[2]; C = R / 'cache/reference'; torch.set_num_threads(4)
def model():
    m = timm.create_model('vit_small_patch14_dinov2.lvd142m', pretrained=True, num_classes=0, img_size=(280, 560)).eval(); return m
def crop(p):
    i = Image.open(p).convert('RGB'); w, h = i.size; h2 = min(h, w // 2); i = i.crop((0, max(0, int(h * .5) - int(h2 * .62)), w, max(0, int(h * .5) - int(h2 * .62)) + h2)).resize((560, 280), Image.LANCZOS)
    a = np.asarray(i, np.float32) / 255; a[150:, 160:400] = a.mean((0, 1)); return torch.from_numpy(((a - [.485, .456, .406]) / [.229, .224, .225]).astype(np.float32)).permute(2, 0, 1)
@torch.inference_mode()
def feats(m, ps):
    o = []
    for k in range(0, len(ps), 16):
        t = m.forward_features(torch.stack([crop(p) for p in ps[k:k + 16]])); f = torch.cat([t[:, 0], t[:, 1:].mean(1)], 1); o.append((f / f.norm(dim=1, keepdim=True)).numpy())
    return np.concatenate(o)
def build():
    r = list(csv.DictReader(open(C / 'frames.csv', newline=''))); f = feats(model(), [R / x['file'] for x in r]); np.savez(C / 'dino.npz', f=f, seq=np.array([x['sequence'] for x in r]), light=np.array([x['light'] for x in r])); print(f.shape)
def score(ps):
    d = np.load(C / 'dino.npz'); F, q = d['f'], d['seq']; near = lambda s: np.sort(1 - s)[:5].mean()
    own = np.array([near(F[q != q[i]] @ F[i]) for i in range(len(F))]); lo, hi = np.percentile(own, [50, 99]); print(f'real drives among themselves: middle {lo:.3f}, worst 1 percent {hi:.3f}')
    for p, x in zip(ps, feats(model(), ps)): v = near(F @ x); print(f'{(v - lo) / (hi - lo):+.2f}  {v:.3f}  {pathlib.Path(p).name}')
if __name__ == '__main__': build() if sys.argv[1] == 'build' else score(sys.argv[2:])
