"""The low-cost render path as calls for the pipeline, inside Blender:

    run = Run(sc, plan, tracker, out_dir)
    for f in frames:                       # ascending
        scene.frame(f); tracker.tag(); bpy.context.view_layer.update()
        for path in run.render(f): ...     # renders f, then finishes every frame whose neighbours are now known
    for path in run.close(): ...
Every finished frame is fNNNN.png (16 bit, display-referred, by Blender's own view transform) and fNNNN.npz as in Tools/pack_render.py.
Each frame is gathered from itself and `spread` rendered neighbours on each side; raw frames stay in memory only while needed.
"""
import os, sys, time

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.join(os.path.dirname(HERE), "Tools")):
    if p not in sys.path: sys.path.append(p)
import pack_render, render_cost as RC, render_cost_temporal as T  # noqa: E402,E401
from pack_interp import encode_depth  # noqa: E402


def read_passes(path):
    """Every pass of a multilayer file by plain name; a compositor picture comes before the layer's own Combined."""
    import OpenImageIO as oiio
    f, d, i = oiio.ImageInput.open(path), {}, 0
    if f is None: raise RuntimeError("cannot read the render passes: " + oiio.geterror())
    while f.seek_subimage(i, 0):
        s = f.spec(); a = np.asarray(f.read_image(i, 0, 0, s.nchannels, "float")).reshape(s.height, s.width, -1)
        for q, n in enumerate(s.channelnames): d.setdefault(n.rsplit(".", 1)[0].split(".")[-1].replace(" ", "_"), []).append(a[..., q])
        i += 1
    f.close(); return {k: np.stack(v, -1) for k, v in d.items() if k in ("Combined", "Noisy_Image", "Denoising_Albedo", "Denoising_Normal", "Position", "Object_Index", "IndexOB")}


class Run:
    def __init__(self, sc, plan, tracker, out, gap=2):
        self.sc, self.plan, self.tracker, self.out, self.gap = sc, plan, tracker, out, gap; self.raw, self.done, self.times = {}, set(), {}
        vl = bpy.context.view_layer; vl.use_pass_position = vl.use_pass_object_index = vl.cycles.denoising_store_passes = True

    def render(self, f):
        sc, im = self.sc, self.sc.render.image_settings; t = time.time(); tmp = f"{self.out}/.{os.getpid()}_{f:04d}.exr"
        jit = RC.jitter(sc, self.plan, f, self.gap)
        im.media_type = "MULTI_LAYER_IMAGE"; im.file_format, im.color_depth, im.exr_codec = "OPEN_EXR_MULTILAYER", "32", "NONE"
        sc.render.filepath = tmp; bpy.ops.render.render(write_still=True); d = read_passes(tmp); os.remove(tmp)
        rec = self.tracker.record(); z = pack_render.true_depth(d.pop("Position"), rec["cam"], rec["proj"], self.tracker.travel(f))
        k = d.pop("Object_Index", d.pop("IndexOB", None))[..., 0]; geo = dict(z=encode_depth(z), k=k.astype(np.uint8), **rec); d.update(geo)
        r = T.Raw(d, jit); r.geo, r.exposure = geo, sc.view_settings.exposure; self.raw[f] = r; self.times[f] = [round(time.time() - t, 2)]
        reach = self.plan["spread"] * self.gap; yield from self._finish([q for q in sorted(self.raw) if q not in self.done and q + reach <= f])
        for q in [q for q in self.raw if q in self.done and q + reach < min([p for p in self.raw if p not in self.done] or [f])]: del self.raw[q]

    def close(self):
        yield from self._finish([q for q in sorted(self.raw) if q not in self.done]); self.raw.clear()

    def _finish(self, todo):
        for f in todo:
            t = time.time(); near = [q for q in sorted(self.raw) if abs(q - f) <= self.plan["spread"] * self.gap]; c = near.index(f)
            im, _ = T.finish([self.raw[q] for q in near], c); path = self.save(im, f); self.done.add(f); self.times[f].append(round(time.time() - t, 2)); yield path

    def save(self, rgb, f):
        """Blender's own view transform with the exposure the scene had at that frame."""
        h, w, _ = rgb.shape; sc, r = self.sc, self.raw[f]; img = bpy.data.images.new("rc_out", w, h, float_buffer=True); img.colorspace_settings.name = "Linear Rec.709"
        px = np.ones((h, w, 4), "f4"); px[..., :3] = np.maximum(rgb, 0)[::-1]; img.pixels.foreach_set(px.ravel()); img.update()
        s = sc.render.image_settings; s.media_type = "IMAGE"; s.file_format, s.color_mode, s.color_depth, s.compression = "PNG", "RGB", "16", 15
        now, sc.view_settings.exposure = sc.view_settings.exposure, r.exposure; base = f"{self.out}/f{f:04d}"; tmp = f"{self.out}/.{f:04d}"
        try: img.save_render(tmp + ".png", scene=sc)
        finally: sc.view_settings.exposure = now; bpy.data.images.remove(img)
        np.savez_compressed(tmp + ".npz", **r.geo); os.replace(tmp + ".npz", base + ".npz"); os.replace(tmp + ".png", base + ".png"); return base + ".png"
