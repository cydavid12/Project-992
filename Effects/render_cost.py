"""Quality tiers for any location scene: how much work each final frame costs. See RENDER_COST_API.md.

    import render_cost as RC
    plan = RC.apply(bpy.context.scene, "standard")      # after build() and pack_render.configure()
    RC.jitter(bpy.context.scene, plan, frame)           # after scene.frame(f), before the render
Then, outside Blender and only if plan["spread"]: render_cost_temporal.steady(...) on the written frames.
"""
W, H = 2560, 1664

TIERS = {                                                # samples per pixel at `scale` times the output size; spread: neighbours for steady(), 0 = do not
    "preview": dict(scale=.5, samples=4, spread=1),
    "standard": dict(scale=1., samples=4, spread=1),
    "high": dict(scale=1., samples=8, spread=1),
    "best": dict(scale=1., samples=160, spread=0),       # picture first: native size, no temporal step
}


def apply(sc, tier, out=(W, H), **override):
    """Sets size, samples, sampling pattern and denoiser; returns the plan. Light bounces stay as the scene set them: fewer saved no time and darkened both test scenes."""
    p = dict(TIERS[tier], **override); r, c = sc.render, sc.cycles
    size = tuple(int(round(v * p["scale"] / 2)) * 2 for v in out)
    r.resolution_x, r.resolution_y, r.resolution_percentage = *size, 100
    c.samples, c.use_adaptive_sampling = p["samples"], False
    if p.get("light_tree") is not None: c.use_light_tree = p["light_tree"]
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = min(c.sample_clamp_indirect or 6, 6)
    if p["samples"] <= 16: c.sampling_pattern = "BLUE_NOISE"
    c.seed, c.use_animated_seed = 0, True
    c.use_denoising, c.denoiser, c.denoising_input_passes, c.denoising_prefilter = True, "OPENIMAGEDENOISE", "RGB_ALBEDO_NORMAL", "ACCURATE"
    return dict(p, tier=tier, size=size, out=tuple(out))


def _halton(i, b):
    f, r = 1., 0.
    while i: f /= b; r += f * (i % b); i //= b
    return r


def offset(frame, step=2, n=8):
    """Sub-pixel camera shift of a rendered frame, in internal pixels. Repeats every n rendered frames, so a loop of 1800 closes."""
    i = (frame // step) % n + 1
    return _halton(i, 2) - .5, _halton(i, 3) - .5


def jitter(sc, plan, frame, step=2):
    """Shifts the active camera by offset(frame). Stateless: the unshifted value is kept on the camera."""
    cam = sc.camera.data; x, y = offset(frame, step) if plan["scale"] < 1 else (0., 0.)
    if "rc_shift" not in cam: cam["rc_shift"] = (cam.shift_x, cam.shift_y)
    big = max(plan["size"]); cam.shift_x, cam.shift_y = cam["rc_shift"][0] + x / big, cam["rc_shift"][1] + y / big
    return x, y
