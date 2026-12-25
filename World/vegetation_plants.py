"""Species builders (numpy only). make(species, variant, lod, state, snow) -> Mesh. Skeletons are identical at every LOD."""
import functools
import math
import zlib
import numpy as np
import vegetation_mesh as vm
import vegetation_scans as scans
from vegetation_mesh import Mesh, Z, TAU, shoot, spawn, tubes, stamp, frames, unit, blades, snow_pads

rad = math.radians
KEEP = (1.0, 0.34, 0.085, 0.024)         # share of leaves kept per LOD; the rest grow to hold the leaf area


def rng_for(species, variant, stream=0):
    return np.random.default_rng([zlib.crc32(species.encode()), variant, stream])


def thin(n, keep, seed=5):
    """Evenly random subset, nested between LODs, with the size factor that preserves area."""
    if keep >= 1 or n == 0:
        return np.arange(n), 1.0
    m = max(1, int(round(n * keep)))
    return np.sort(np.random.default_rng(seed).permutation(n)[:m]), min(math.sqrt(n / m), 7.0)


# --- crown profiles: relative branch length for q = 0 (lowest branch) .. 1 (top)
SHAPES = {
    "cone": lambda q: np.minimum(1.0, 0.72 + 2.4 * q) * (1 - q) ** 0.85 + 0.035,
    "narrow_cone": lambda q: np.minimum(1.0, 0.45 + 3 * q) * (1 - q) ** 0.62 + 0.05,
    "dome": lambda q: np.sin(np.pi * (0.24 + 0.68 * q)) ** 0.8,
    "spindle": lambda q: np.sin(np.pi * np.clip(0.10 + 0.86 * q, 0, 1)) ** 0.75,
    "vase": lambda q: 0.65 + 0.35 * np.sin(np.pi * (0.1 + 0.75 * q)),
    "layered": lambda q: (1 - 0.62 * q) * (0.86 + 0.14 * np.sin(q * 23)),
    "umbrella": lambda q: 1.0 - 0.35 * q,
    "column": lambda q: np.minimum(1.0, 0.7 + 1.6 * q) * (1 - 0.86 * q ** 2.4),
}

# trunk: H height, r base radius, K, wig, trop, flare. levels: per_m children per metre (n = fixed count), L metres for the first level
# and fraction of parent after, ang (base, top) degrees. twig: leaves per twig, size, droop.
TREES = {
    "spruce": dict(H=16.6, r=0.17, wig=0.012, bark="spruce", stems=1, levels=[
        dict(per_m=7.6, t=(0.035, 0.985), ang=(98, 52), L=2.75, shape="cone", trop=(-0.16, 0.25), wig=0.05, K=9, whorl=5),
        dict(per_m=13.0, t=(0.14, 0.97), ang=(62, 48), L=0.38, trop=-0.75, wig=0.09, K=5, mode="planar", taper_l=0.6, max_l=0.80)],
        needle=dict(kind="spruce", per_m=(24, 12), size=0.175, droop=0.45)),
    "larch": dict(H=15.6, r=0.17, wig=0.018, bark="larch", stems=1, levels=[
        dict(per_m=4.6, t=(0.12, 0.985), ang=(96, 55), L=2.7, shape="cone", trop=(0.10, 0.25), wig=0.08, K=8, whorl=0),
        dict(per_m=8.0, t=(0.12, 0.98), ang=(66, 50), L=0.30, trop=-0.7, wig=0.12, K=5, mode="planar", taper_l=0.6, max_l=0.75)],
        needle=dict(kind="tuft", per_m=(60, 16), size=0.070, droop=0.1)),
    "cedar_sugi": dict(H=23.4, r=0.36, wig=0.008, bark="sugi", stems=1, flare=0.55, levels=[
        dict(per_m=5.6, t=(0.36, 0.99), ang=(92, 40), L=2.7, shape="narrow_cone", trop=(0.32, 0.40), wig=0.09, K=8),
        dict(per_m=8.5, t=(0.25, 0.98), ang=(58, 38), L=0.36, trop=0.20, wig=0.12, K=5, mode="spiral", taper_l=0.55, max_l=0.85)],
        needle=dict(kind="sugi", per_m=(40, 9), size=0.26, droop=0.30)),
    "cedar_lebanon": dict(H=14.2, r=0.42, wig=0.03, bark="oak", stems=1, flare=0.4, levels=[
        dict(per_m=2.9, t=(0.16, 0.97), ang=(78, 58), L=6.0, shape="layered", trop=(-0.05, 0.15), wig=0.10, K=11, flat=0.6, whorl=4),
        dict(per_m=4.4, t=(0.18, 0.98), ang=(64, 44), L=0.34, trop=0.0, wig=0.11, K=6, mode="planar", taper_l=0.6, flat=0.7),
        dict(per_m=5.0, t=(0.10, 0.98), ang=(60, 45), L=0.38, trop=0.0, wig=0.12, K=4, mode="planar", taper_l=0.5, flat=0.7)],
        needle=dict(kind="tuft", per_m=(45, 15), size=0.120, droop=-0.9)),
    "cypress": dict(H=11.6, r=0.15, wig=0.012, bark="cypress", stems=1, levels=[
        dict(per_m=13.0, t=(0.035, 0.985), ang=(30, 14), L=1.85, shape="column", trop=(0.38, 0.1), wig=0.06, K=7),
        dict(per_m=11.0, t=(0.22, 0.98), ang=(36, 26), L=0.32, trop=0.35, wig=0.10, K=4, taper_l=0.5)],
        needle=dict(kind="scale", per_m=(27, 10), size=0.24, droop=-0.35)),
    "stone_pine": dict(H=11.2, r=0.27, wig=0.035, bark="pine", stems=1, levels=[
        dict(per_m=5.6, t=(0.70, 0.99), ang=(62, 34), L=4.9, shape="umbrella", trop=(0.36, 0.3), wig=0.12, K=9),
        dict(per_m=2.4, t=(0.34, 0.98), ang=(52, 40), L=0.40, trop=0.60, wig=0.14, K=6, taper_l=0.45),
        dict(per_m=5.4, t=(0.22, 0.98), ang=(55, 38), L=0.42, trop=0.75, wig=0.14, K=4, taper_l=0.3)],
        needle=dict(kind="long", per_m=(17, 20), size=0.25, droop=-0.9)),
    "birch": dict(H=11.0, r=0.095, wig=0.035, bark="birch", stems=1, levels=[
        dict(per_m=3.6, t=(0.20, 0.985), ang=(52, 30), L=3.1, shape="spindle", trop=(0.20, 0.2), wig=0.09, K=9, bark="birch_twig"),
        dict(per_m=5.6, t=(0.16, 0.98), ang=(48, 36), L=0.42, trop=-0.25, wig=0.13, K=6, taper_l=0.5, bark="birch_twig"),
        dict(per_m=11.0, t=(0.10, 0.98), ang=(46, 34), L=0.46, trop=-1.15, wig=0.12, K=5, taper_l=0.35, max_l=0.5, bark="birch_twig")],
        leaf=dict(n=11, size=0.062, droop=0.9)),
    "birch_dwarf": dict(H=1.45, r=0.014, wig=0.13, bark="birch_twig", stems=13, stem_ang=(18, 58), stem_r=0.16, levels=[
        dict(per_m=11.0, t=(0.12, 0.98), ang=(48, 32), L=0.62, shape="dome", trop=(0.30, 0.3), wig=0.16, K=6),
        dict(per_m=20.0, t=(0.10, 0.98), ang=(50, 36), L=0.42, trop=0.15, wig=0.16, K=4, taper_l=0.4)],
        leaf=dict(n=13, size=0.031, droop=0.1)),
    "lemon": dict(H=3.35, r=0.075, wig=0.05, bark="smooth", stems=1, levels=[
        dict(per_m=6.0, t=(0.28, 0.97), ang=(64, 34), L=1.65, shape="dome", trop=(0.22, 0.2), wig=0.12, K=8),
        dict(per_m=8.0, t=(0.20, 0.98), ang=(54, 38), L=0.44, trop=-0.15, wig=0.15, K=5, taper_l=0.45),
        dict(per_m=12.0, t=(0.12, 0.98), ang=(50, 36), L=0.50, trop=-0.30, wig=0.15, K=4, taper_l=0.35)],
        leaf=dict(n=10, size=0.098, droop=0.55), fruit=dict(kind="lemon", n=85, size=0.072)),
    "olive": dict(H=5.0, r=0.20, wig=0.16, bark="oak", stems=1, flare=0.5, gnarl=0.16, levels=[
        dict(per_m=3.6, t=(0.30, 0.97), ang=(58, 32), L=2.75, shape="dome", trop=(0.30, 0.2), wig=0.18, K=9),
        dict(per_m=5.0, t=(0.20, 0.98), ang=(52, 36), L=0.44, trop=0.05, wig=0.18, K=6, taper_l=0.45),
        dict(per_m=16.0, t=(0.10, 0.98), ang=(46, 32), L=0.48, trop=-0.25, wig=0.15, K=5, taper_l=0.3)],
        leaf=dict(n=44, size=0.078, droop=0.1, shape="lance")),
    "plane": dict(H=13.4, r=0.24, wig=0.035, bark="plane", stems=1, levels=[
        dict(per_m=2.1, t=(0.27, 0.975), ang=(56, 28), L=5.0, shape="dome", trop=(0.26, 0.2), wig=0.12, K=10, bark="plane"),
        dict(per_m=3.0, t=(0.22, 0.98), ang=(50, 36), L=0.44, trop=0.08, wig=0.15, K=7, taper_l=0.5, bark="twig"),
        dict(per_m=5.4, t=(0.12, 0.98), ang=(50, 36), L=0.44, trop=-0.12, wig=0.14, K=5, taper_l=0.4, bark="twig")],
        leaf=dict(n=11, size=0.165, droop=0.7, shape="star5")),
    "ginkgo": dict(H=11.8, r=0.17, wig=0.02, bark="oak", stems=1, levels=[
        dict(per_m=2.9, t=(0.22, 0.985), ang=(54, 28), L=3.4, shape="spindle", trop=(0.16, 0.15), wig=0.08, K=9),
        dict(per_m=4.4, t=(0.12, 0.98), ang=(56, 40), L=0.36, trop=0.05, wig=0.11, K=6, taper_l=0.5),
        dict(per_m=7.0, t=(0.08, 0.98), ang=(56, 42), L=0.36, trop=-0.05, wig=0.10, K=4, taper_l=0.4)],
        leaf=dict(n=18, size=0.085, droop=0.75, shape="fan")),
    "cherry": dict(H=6.5, r=0.19, wig=0.07, bark="cherry", stems=1, levels=[
        dict(per_m=3.0, t=(0.24, 0.95), ang=(60, 36), L=4.2, shape="vase", trop=(0.16, 0.2), wig=0.13, K=10),
        dict(per_m=3.4, t=(0.18, 0.98), ang=(46, 34), L=0.46, trop=-0.10, wig=0.14, K=7, taper_l=0.45),
        dict(per_m=6.0, t=(0.10, 0.98), ang=(44, 32), L=0.44, trop=-0.28, wig=0.12, K=5, taper_l=0.35)],
        leaf=dict(n=20, size=0.105, droop=0.7), blossom=dict(n=26, size=0.058)),
    "maple": dict(H=6.3, r=0.13, wig=0.08, bark="smooth", stems=1, levels=[
        dict(per_m=3.4, t=(0.20, 0.96), ang=(58, 36), L=3.5, shape="vase", trop=(0.12, 0.25), wig=0.13, K=9, flat=0.3),
        dict(per_m=4.2, t=(0.18, 0.98), ang=(50, 36), L=0.44, trop=-0.02, wig=0.13, K=6, taper_l=0.45, mode="planar", flat=0.5),
        dict(per_m=8.0, t=(0.10, 0.98), ang=(48, 34), L=0.42, trop=-0.10, wig=0.12, K=4, taper_l=0.35, mode="planar", flat=0.5)],
        leaf=dict(n=20, size=0.080, droop=0.35, shape="star7", tier=0.8)),
    "locust": dict(H=11.8, r=0.17, wig=0.05, bark="oak", stems=1, levels=[
        dict(per_m=2.1, t=(0.26, 0.97), ang=(56, 30), L=4.8, shape="vase", trop=(0.18, 0.15), wig=0.13, K=10),
        dict(per_m=3.0, t=(0.20, 0.98), ang=(52, 38), L=0.44, trop=-0.04, wig=0.15, K=7, taper_l=0.45),
        dict(per_m=4.6, t=(0.12, 0.98), ang=(52, 38), L=0.42, trop=-0.12, wig=0.14, K=5, taper_l=0.35)],
        leaf=dict(n=11, size=0.28, droop=0.5, shape="pinnate")),
    "bougainvillea": dict(H=2.1, r=0.018, wig=0.08, bark="twig", stems=15, stem_ang=(8, 62), stem_r=0.14, stem_trop=-0.95, levels=[
        dict(per_m=8.0, t=(0.15, 0.98), ang=(50, 34), L=0.75, shape="dome", trop=(-0.45, -0.7), wig=0.13, K=6),
        dict(per_m=11.0, t=(0.15, 0.98), ang=(48, 34), L=0.42, trop=-0.5, wig=0.13, K=4, taper_l=0.35)],
        leaf=dict(n=8, size=0.05, droop=0.4), bracts=dict(share=0.62, n=8, size=0.040)),
    "scrub_salt": dict(H=0.72, r=0.009, wig=0.14, bark="dry", stems=22, stem_ang=(10, 72), stem_r=0.10, stem_trop=0.25, levels=[
        dict(per_m=20.0, t=(0.15, 0.98), ang=(46, 30), L=0.30, shape="dome", trop=(0.35, 0.3), wig=0.18, K=5),
        dict(per_m=34.0, t=(0.10, 0.98), ang=(48, 34), L=0.36, trop=0.2, wig=0.16, K=3, taper_l=0.35)],
        leaf=dict(n=9, size=0.017, droop=-0.2, shape="lance_wide")),
    "scrub_thorn": dict(H=2.2, r=0.042, wig=0.15, bark="dry", stems=4, stem_ang=(14, 42), stem_r=0.10, levels=[
        dict(per_m=6.0, t=(0.20, 0.97), ang=(62, 40), L=1.45, shape="vase", trop=(0.05, 0.1), wig=0.20, K=8, flat=0.3),
        dict(per_m=8.0, t=(0.15, 0.98), ang=(56, 40), L=0.40, trop=0.0, wig=0.20, K=5, taper_l=0.4, flat=0.3),
        dict(per_m=15.0, t=(0.10, 0.98), ang=(58, 44), L=0.36, trop=0.0, wig=0.18, K=3, taper_l=0.3)],
        leaf=dict(n=14, size=0.028, droop=0.0, shape="lance_wide")),
}


@functools.lru_cache(None)
def leaf_shape(kind, lod):
    r = np.random.default_rng(11)
    if kind == "ovate":
        return vm.leaf_blade(0.66, 2) if lod == 0 else vm.leaf_card(0.66)
    if kind in ("lance", "lance_wide"):
        a = 0.24 if kind == "lance" else 0.45
        return vm.leaf_blade(a, 1, 0.5, 0.12) if lod == 0 else vm.leaf_card(a)
    if kind == "star5":
        return vm.leaf_star(5, 0.62) if lod == 0 else vm.leaf_star(3, 0.72, spread=rad(170)) if lod == 1 else vm.leaf_card(0.95)
    if kind == "star7":
        return vm.leaf_star(7, 0.36, sharp=0.9) if lod == 0 else vm.leaf_star(5, 0.42) if lod == 1 else vm.leaf_card(0.85)
    if kind == "fan":
        return vm.leaf_fan(7) if lod == 0 else vm.leaf_fan(3, cleft=0.25) if lod == 1 else vm.leaf_card(0.9)
    if kind == "pinnate":
        return vm.leaf_pinnate(8) if lod == 0 else vm.leaf_pinnate(4, 0.55, 0.24) if lod == 1 else vm.leaf_card(0.34)
    if kind == "spruce":
        return vm.needles(r, 12, 0.17, 0.068, 1.0) if lod == 0 else vm.needles(r, 8, 0.20, 0.085, 1.0) if lod == 1 else vm.leaf_card(0.30, 0.6)
    if kind == "sugi":
        return vm.needles(r, 16, 0.13, 0.063, 2.0) if lod == 0 else vm.needles(r, 8, 0.17, 0.095, 1.9) if lod == 1 else vm.leaf_card(0.30, 0.6)
    if kind == "scale":
        return vm.needles(r, 14, 0.20, 0.075, 2.4, 0.5) if lod == 0 else vm.needles(r, 7, 0.26, 0.12, 2.2, 0.45) if lod == 1 else vm.leaf_card(0.34, 0.5)
    if kind == "tuft":
        return vm.needles(r, 10, 0.62, 0.17, 0.5, axis=False, tuft=True) if lod == 0 else vm.needles(r, 5, 0.66, 0.36, 0.5, axis=False, tuft=True) if lod == 1 else vm.leaf_card(1.5, 0.9)
    if kind == "long":
        return vm.needles(r, 26, 0.78, 0.045, 0.75, axis=False, tuft=True) if lod == 0 else vm.needles(r, 10, 0.80, 0.11, 0.75, axis=False, tuft=True) if lod == 1 else vm.leaf_card(0.95, 0.9)
    if kind == "flower":
        return vm.flower(5) if lod == 0 else vm.flower(3, 0.5, 1.15) if lod == 1 else vm.leaf_card(0.95, 0.5)
    if kind == "bract":
        return vm.bract() if lod == 0 else vm.leaf_card(1.1, 0.9)
    if kind == "lemon":
        return vm.ellipsoid(0.40, 0.40, 0.5, 10, 7, 0.10) if lod == 0 else vm.ellipsoid(0.4, 0.4, 0.5, 5, 4, 0.08)
    raise KeyError(kind)


def _tone(rng, br, spread=0.26, light=0.25):
    """Per-branch colour drift; outer and higher parts read lighter."""
    z = br.pts[:, -1, 2]
    h = (z - z.min()) / max(np.ptp(z), 1e-6)
    return np.clip(0.5 + spread * (br.phase - 0.5) * 1.2 + light * (h - 0.5) + rng.normal(0, 0.05, len(br)), 0, 1)


def _leaf_poses(rng, tw, n, droop, t0=0.12, tier=0.0):
    """n leaves per twig, alternate, plus a terminal one. Returns position, frame, twig index, sway."""
    N = len(tw)
    i = np.repeat(np.arange(N), n)
    k = np.tile(np.arange(n), N)
    t = np.clip(t0 + (1 - t0) * (k + rng.uniform(0.2, 1.0, len(i))) / n, 0, 1)
    p, tan, r, sway = tw.at(i, t)
    side, up = vm.side_up(tan)
    az = vm.GOLDEN * k + rng.random(N)[i] * TAU
    if tier:
        az = np.where(rng.random(len(i)) < tier, np.pi * (k % 2) + rng.normal(0, 0.4, len(i)), az)
    perp = np.cos(az)[:, None] * side + np.sin(az)[:, None] * up
    d = unit(0.55 * tan + perp * rng.uniform(0.5, 1.0, len(i))[:, None] - droop * rng.uniform(0.4, 1.3, len(i))[:, None] * Z)
    # Blades turn their upper face to the light, loosely.
    hint = Z + rng.normal(0, 0.42, (len(i), 3)) + 0.5 * perp * [1, 1, 0]
    return p + perp * r[:, None], frames(d, hint), i, sway


def _along(rng, br, per_m, t0=0.08):
    """Even stations along branches at a linear density."""
    n = np.maximum(1, np.round(br.length * per_m * (1 - t0)).astype(int))
    i = np.repeat(np.arange(len(br)), n)
    k = np.arange(len(i)) - np.repeat(np.cumsum(n) - n, n)
    return i, k, np.clip(t0 + (1 - t0) * (k + rng.uniform(0.3, 1.0, len(i))) / n[i], 0, 1)


def skeleton(spec, species, variant):
    g = rng_for(species, variant)
    S, H = spec.get("stems", 1), spec["H"]
    if S == 1:
        start, d = np.zeros((1, 3)), Z + np.r_[g.normal(0, 0.02, 2), 0]
        L = np.array([H * g.uniform(0.93, 1.0)])
        start[0, 2] = -0.25
        L += 0.25
        d = d[None]
    else:
        q = (np.arange(S) + g.random(S)) / S
        az = vm.GOLDEN * np.arange(S) + g.random() * TAU
        el = np.radians(spec["stem_ang"][0] + (spec["stem_ang"][1] - spec["stem_ang"][0]) * q)
        h = np.stack([np.cos(az), np.sin(az), 0 * az], 1)
        start = h * (spec["stem_r"] * np.sqrt(q))[:, None] - 0.06 * Z
        d = np.sin(el)[:, None] * h + np.cos(el)[:, None] * Z
        L = H * (1.0 - 0.28 * q) * g.uniform(0.85, 1.05, S)
    r = spec["r"] * (g.uniform(0.9, 1.08) if S == 1 else g.uniform(0.7, 1.1, S))
    trunk = shoot(g, start, d, L, r, np.minimum(0.012, spec["r"] * 0.4), 40 if S == 1 else 10, spec["wig"], spec.get("stem_trop", 0.12),
                  taper=0.92, stiff=0.0 if S == 1 else 0.02, phase=np.zeros(1) if S == 1 else None, smooth_wiggle=0.85)
    out, par = [trunk], trunk
    for li, lv in enumerate(spec["levels"]):
        g = rng_for(species, variant, 10 + li)
        n = par.length * lv["per_m"] * (lv["t"][1] - lv["t"][0])
        n = np.maximum(1, np.floor(n + g.random(len(n)))).astype(int)
        if li == 0:
            shape, Lm = SHAPES[lv["shape"]], lv["L"]
            fn = lambda i, q: Lm * shape(q) * g.uniform(0.85, 1.1, len(i)) * (1 if S == 1 else par.length[i] / H)
        else:
            f, tl, pl, mx = lv["L"], lv.get("taper_l", 0.5), par.length, lv.get("max_l", 99.0)
            fn = lambda i, q: np.minimum(f * pl[i] * (1 - tl * q ** 1.3) * np.minimum(1, 0.55 + 3 * q), mx)
        trop = lv["trop"]
        kids = spawn(g, par, n, *lv["t"], tuple(map(rad, lv["ang"])), fn, 0.62 if li == 0 else 0.7, lv["K"], lv.get("mode", "spiral"),
                     whorl=lv.get("whorl", 0), inherit_phase=li > 0, wiggle=lv["wig"], tropism=0.0, flat=lv.get("flat", 0.0),
                     r_len=0.0135 if li == 0 else 0.0085, r_tip=0.0022 if li == 0 else 0.0012) if not isinstance(trop, tuple) and trop == 0 else None
        if kids is None:
            # Tropism may run from the lowest to the highest branch, so resolve it per child from its attach position.
            a, b = trop if isinstance(trop, tuple) else (trop, trop)
            base = np.repeat(np.cumsum(n) - n, n)
            q = (np.arange(n.sum()) - base + 0.5) / np.repeat(n, n)
            kids = spawn(g, par, n, *lv["t"], tuple(map(rad, lv["ang"])), fn, 0.62 if li == 0 else 0.7, lv["K"], lv.get("mode", "spiral"),
                         whorl=lv.get("whorl", 0), inherit_phase=li > 0, wiggle=lv["wig"], tropism=a + (b - a) * q, flat=lv.get("flat", 0.0),
                         r_len=0.0135 if li == 0 else 0.0085, r_tip=0.0022 if li == 0 else 0.0012)
        # Nothing grows into the soil.
        kids = kids.take(kids.pts[:, :, 2].min(1) > (0.12 if S == 1 else 0.02))
        out.append(kids)
        par = kids
    return out


def _flare(amount, r, seed, gnarl=0.0):
    g = np.random.default_rng(seed)
    n, p = int(g.integers(4, 7)), g.uniform(0, TAU, 3)

    def f(a, z):
        near = np.exp(-np.maximum(z, 0) / (2.6 * r))
        lobes = 1 + 0.45 * np.cos(n * a + p[0]) + 0.25 * np.cos((n - 1) * a + p[1])
        return 1 + amount * near * lobes + gnarl * np.sin(3 * a + 2.1 * z + p[2]) * np.sin(2.3 * z + a)
    return f


def tree(species, variant, lod, state, snow):
    spec, mesh = TREES[species], Mesh()
    levels = skeleton(spec, species, variant)
    g = rng_for(species, variant, 50)
    single = spec.get("stems", 1) == 1
    bark = "bark." + spec["bark"]
    n_lv = len(levels)
    for li, br in enumerate(levels):
        if li == 0:
            sides = (20, 12, 8, 5)[lod] if single else (8, 6, 4, 3)[lod]
            kw = dict(flare=_flare(spec.get("flare", 0.32), spec["r"], variant + 3, spec.get("gnarl", 0.0))) if single else {}
            step = (1, 2, 4, 8)[lod] if single else 1
            b = br
            if step > 1:
                idx = np.r_[np.arange(0, br.pts.shape[1] - 1, step), br.pts.shape[1] - 1]
                b = vm.Branches(br.pts[:, idx], br.rad[:, idx], br.sway[:, idx], br.phase, br.length, br.parent, br.t)
            tubes(mesh, b, sides, bark, 0.5, **kw)
            continue
        last = li == n_lv - 1
        if lod == 3 and li > 1 or (lod == 2 and last and n_lv > 3):
            continue
        b = br
        keep = 1.0
        if last and lod == 1 and state not in ("bare", "sparse"):
            keep = 0.5
        elif li == n_lv - 1 and lod == 2 and state != "bare":
            keep = 0.3
        if keep < 1:
            b = b.take(thin(len(b), keep, 3)[0])
        if lod >= 1 and b.pts.shape[1] > 4:
            K = b.pts.shape[1]
            idx = np.unique(np.linspace(0, K - 1, (0, 5, 4, 3)[lod]).round().astype(int))
            b = vm.Branches(b.pts[:, idx], b.rad[:, idx], b.sway[:, idx], b.phase, b.length, b.parent, b.t)
        if lod >= 2:        # hold distant twigs above a visible width
            b.rad = np.maximum(b.rad, 0.006 if lod == 2 else 0.012)
        sides = {1: (8, 6, 4, 3), 2: (5, 4, 3, 3)}.get(li, (3, 3, 3, 3))[lod]
        tubes(mesh, b, sides, "bark." + spec["levels"][li - 1].get("bark", spec["bark"] if li == 1 or n_lv < 3 and single else "twig"), 0.5, collar=0.5 if lod < 2 else 0)
    tw = levels[-1]
    tone_t = _tone(g, tw)
    leafy = {"bare": 0.0, "sparse": 0.22, "fresh": 0.8, "autumn": 0.88}.get(state, 1.0)
    if spec.get("needle"):
        _needles(mesh, g, spec["needle"], levels, lod, leafy, species)
    else:
        _leaves(mesh, g, spec, levels, lod, state, leafy, species, tone_t)
    if spec.get("fruit") and lod < 3:
        _fruit(mesh, g, spec["fruit"], tw, lod)
    if snow > 0 and lod < 3:
        g = rng_for(species, variant, 90)
        needle = bool(spec.get("needle")) and leafy > 0
        big = levels[1].take(thin(len(levels[1]), min(1, 0.45 + 0.6 * snow), 21)[0])
        w = (0.045 + 0.055 * big.length) if needle else big.rad[:, 0] * 1.0 + 0.006
        snow_pads(mesh, g, big, w * (0.6 + 0.6 * snow), (w * 0.55 + 0.012) * snow, K=(12, 8, 5)[lod])
        if lod < 2 and n_lv > 2:
            sec = levels[2].take(thin(len(levels[2]), (0.85, 0.5)[lod] * snow, 22)[0])
            w = np.full(len(sec), 0.042) + 0.03 * sec.length if needle else sec.rad[:, 0] + 0.004
            snow_pads(mesh, g, sec, w, (w * 0.6 + 0.006) * snow, K=(7, 4)[lod])
    return mesh


# Real cedar needles are about 1 mm wide and vanish at any distance, so each triangle stands for a small spray: width and length factors for lod 0..3.
FULL = {"cedar_lebanon": ((9.0, 4.2, 1.5, 1.7), (3.2, 2.3, 1.5, 1.7)), "cedar_sugi": ((6.0, 3.6, 1.5, 1.7), (2.4, 2.0, 1.5, 1.7))}
ely = True          # tells Locations/elysium/plants.py full_cedars, where this came from, that the needles are full already


def _fuller(leaf, species, lod):
    if species not in FULL or lod > 3:
        return leaf
    w, l = (q[lod] for q in FULL[species])
    v, f = np.array(leaf.v, float), np.asarray(leaf.f)
    if len(np.unique(f)) == f.size:                         # loose needles: widen the short edge, lengthen towards the tip
        for t in f:
            P = v[t].copy()
            k = int(np.argmin([np.linalg.norm(P[(j + 1) % 3] - P[j]) for j in range(3)]))
            mid, base = (P[k] + P[(k + 1) % 3]) / 2, P[(k + 1) % 3] - P[k]
            v[t[k]], v[t[(k + 1) % 3]], v[t[(k + 2) % 3]] = mid - base * w / 2, mid + base * w / 2, mid + (P[(k + 2) % 3] - mid) * l
    else:                                                   # card: larger about its middle
        c = v[f].mean((0, 1))
        v = c + (v - c) * w
    out = vm.Leaf(v, leaf.f)
    out.uv = leaf.uv
    return out


def _needles(mesh, g, nd, levels, lod, leafy, species):
    if leafy <= 0:
        return
    leaf = _fuller(leaf_shape(nd["kind"], lod), species, lod)
    tuft = nd["kind"] in ("tuft", "long")
    for li, br in ((1, levels[-2]), (2, levels[-1])) if len(levels) > 2 else ((2, levels[-1]),):
        # Shoots on the parent only toward its tip, where the side twigs get short.
        full = nd["kind"] == "spruce"       # its short top branches carry needles along their whole length
        dens = nd["per_m"][0] * ((0.9 if full else 0.45) if li == 1 else 1.0)
        i, k, t = _along(g, br, dens, (0.3 if full else 0.55) if li == 1 else 0.06)
        p, tan, r, sway = br.at(i, t)
        side, up = vm.side_up(tan)
        if tuft:
            az = g.random(len(i)) * TAU
            perp = np.cos(az)[:, None] * side + np.abs(np.sin(az))[:, None] * up
            d = 0.25 * tan + perp - nd["droop"] * Z
        else:
            s = np.where(k % 2 == 0, 1.0, -1.0) * g.uniform(0.55, 1.0, len(i))
            v = g.normal(0.12, 0.45, len(i))
            d = tan * g.uniform(0.7, 1.2, len(i))[:, None] + s[:, None] * side + v[:, None] * up - nd["droop"] * g.uniform(0.3, 1.2, len(i))[:, None] * Z
        # Leading shoots continue the twig itself.
        end = t > 0.93
        d[end] = tan[end] - (0 if tuft else 0.2) * Z
        R = frames(d, up + g.normal(0, 0.35, (len(i), 3)))
        keep, grow = thin(len(i), KEEP[lod] * leafy, 7)
        grow = grow if leafy == 1 else thin(len(i), KEEP[lod], 7)[1]
        size = nd["size"] * g.uniform(0.75, 1.2, len(i)) * (1 - 0.35 * (t > 0.8)) * (0.66 if lod >= 2 and not tuft else 1.0)
        tone = np.clip(_tone(g, br)[i] + 0.35 * (t - 0.5) + g.normal(0, 0.09, len(i)), 0, 1)
        stamp(mesh, leaf, p[keep], R[keep], size[keep] * grow, f"leaf.{species}", tone[keep], sway[keep], br.phase[i][keep], 0.05)


def _leaves(mesh, g, spec, levels, lod, state, leafy, species, tone_t):
    lf, tw = spec["leaf"], levels[-1]
    if state == "bloom" and spec.get("blossom"):
        leafy = 0.05
    if leafy > 0:
        p, R, i, sway = _leaf_poses(g, tw, lf["n"], lf["droop"], tier=lf.get("tier", 0.0))
        keep, _ = thin(len(p), KEEP[lod] * leafy, 7)
        grow = thin(len(p), KEEP[lod], 7)[1]
        size = lf["size"] * g.uniform(0.68, 1.15, len(p)) * (0.72 if state == "fresh" else 1.0)
        tone = np.clip(tone_t[i] + g.normal(0, 0.13, len(p)), 0, 1)
        stamp(mesh, leaf_shape(lf.get("shape", "ovate"), lod), p[keep], R[keep], size[keep] * grow, f"leaf.{species}", tone[keep],
              sway[keep], tw.phase[i][keep], 0.22)
    if state == "bloom" and (spec.get("blossom") or spec.get("bracts") or spec.get("fruit")):
        if spec.get("bracts"):
            b = spec["bracts"]
            sel = np.flatnonzero(g.random(len(tw)) < b["share"])
            t, n, t0 = tw.take(sel), b["n"], 0.45
        else:
            b = spec.get("blossom") or dict(n=2, size=0.03)
            t, n, t0 = tw, b["n"], 0.05
        N = len(t)
        i = np.repeat(np.arange(N), n)
        cl = max(1, n // 5)         # blossoms sit in clusters, not evenly spaced
        c = g.random((N, cl))[i, g.integers(0, cl, len(i))]
        q = np.clip(t0 + (1 - t0) * (c + g.normal(0, 0.035, len(i))), 0, 1)
        p, tan, r, sway = t.at(i, q)
        o = unit(g.normal(0, 1, (len(i), 3)) + 0.25 * Z)
        p = p + o * (b["size"] * g.uniform(0.4, 1.5, len(i)))[:, None]
        if spec.get("bracts"):
            R = frames(o, Z + g.normal(0, 0.5, o.shape))
        else:       # flower templates face +Z
            x = unit(np.cross(o, g.normal(0, 1, o.shape)))
            R = np.stack([x, np.cross(o, x), o], -1)
        keep, grow = thin(len(i), KEEP[lod], 9)
        tone = np.clip(0.5 + 0.5 * (t.phase[i] - 0.5) + g.normal(0, 0.16, len(i)), 0, 1)
        stamp(mesh, leaf_shape("bract" if spec.get("bracts") else "flower", lod), p[keep], R[keep], b["size"] * g.uniform(0.8, 1.15, len(keep)) * grow,
              "petal." + ("bougainvillea" if spec.get("bracts") else species), tone[keep], sway[keep], t.phase[i][keep], 0.3)


def _fruit(mesh, g, fr, tw, lod):
    low = np.argsort(tw.pts[:, -1, 2] + g.normal(0, 0.5, len(tw)))
    sel = low[g.permutation(int(len(tw) * 0.8))[:fr["n"]]]
    p, _, _, sway = tw.at(sel, g.uniform(0.5, 1.0, len(sel)))
    d = unit(-Z + g.normal(0, 0.16, (len(sel), 3)))
    x = unit(np.cross(d, g.normal(0, 1, d.shape)))
    R = np.stack([x, np.cross(-d, x), -d], -1)
    keep, _ = thin(len(sel), (1, 1, 0.5)[lod], 4)
    stamp(mesh, leaf_shape("lemon", lod), p[keep], R[keep], fr["size"] * g.uniform(0.75, 1.12, len(keep)), "fruit." + fr["kind"],
          g.random(len(keep)) ** 0.6, sway[keep], tw.phase[sel][keep], 0.0, smooth=True)


# ---------------------------------------------------------------- palms and fern: arching fronds

def frond(mesh, g, base, d, length, droop, n_pairs, leaflet, width, lod, mat, petiole=0.15, vee=0.35, hang=0.5, rach_r=0.02, sway=0.25,
          tone=0.5, stiff_tip=0.35, phase=None, rach_mat="palm.rachis"):
    """Pinnate fronds: B rachises bent by gravity, each with folded leaflets."""
    B, K = len(base), 14
    length, droop, tone = (np.broadcast_to(np.asarray(a, float), (B,)) for a in (length, droop, tone))
    pts = np.empty((B, K, 3))
    pts[:, 0] = base
    d = unit(np.asarray(d, float))
    h = unit(d * [1, 1, 0] + 1e-6)
    side = np.cross(h, Z)
    el = np.arcsin(np.clip(d[:, 2], -1, 1))
    lat = g.normal(0, 0.10, B)
    for k in range(1, K):
        s = k / (K - 1)
        e = np.maximum(el - droop * s ** 1.4, -1.48)
        c = np.cos(e)[:, None] * unit(h + side * (lat * s)[:, None]) + np.sin(e)[:, None] * Z
        pts[:, k] = pts[:, k - 1] + c * (length / (K - 1))[:, None]
    s = np.linspace(0, 1, K)
    br = vm.Branches(pts, rach_r * (1 - 0.88 * s[None] ** 0.8) * np.ones((B, 1)), sway * length[:, None] / 4 * s[None] ** 2,
                     g.random(B) if phase is None else phase, length, np.zeros(B, int), np.zeros(B))
    b = br if lod == 0 else vm.Branches(pts[:, ::(2, 3, 5)[lod - 1]] if lod else pts, br.rad[:, ::(2, 3, 5)[lod - 1]], br.sway[:, ::(2, 3, 5)[lod - 1]], br.phase, length, br.parent, br.t)
    tubes(mesh, b, (6, 4, 3, 3)[lod], rach_mat, tone)
    n = max(5, int(n_pairs * (1, 0.55, 0.26, 0.13)[lod]))
    grow = min(n_pairs / n, 7)
    i = np.repeat(np.arange(B), 2 * n)
    k = np.tile(np.arange(2 * n), B)
    sg = np.where(k % 2 == 0, 1.0, -1.0)
    q = petiole + (1 - petiole) * (k // 2 + g.uniform(0.2, 0.8, len(i))) / n
    p, tan, r, sw = br.at(i, q)
    sd, up = vm.side_up(tan)
    x = (q - petiole) / (1 - petiole)
    L = leaflet * np.clip(np.sin(np.pi * (0.16 + 0.80 * x)) ** 0.55, 0.12, 1) * g.uniform(0.88, 1.08, len(i))
    ang = 1.12 - 0.62 * x ** 1.5 + g.normal(0, 0.05, len(i))      # leaflets sweep forward near the tip
    v = vee + g.normal(0, 0.10, len(i))
    dr = np.cos(ang)[:, None] * tan + np.sin(ang)[:, None] * (sg[:, None] * np.cos(v)[:, None] * sd + np.sin(v)[:, None] * up)
    W = width * (0.5 + 0.5 * np.sin(np.pi * np.clip(0.2 + 0.7 * x, 0, 1))) * grow * (1, 0.95, 0.85, 0.75)[lod]
    _ribbons(mesh, p, dr, L, W, hang * g.uniform(0.6, 1.3, len(i)), (4, 3, 2, 1)[lod], mat, np.clip(tone[i] + g.normal(0, 0.10, len(i)), 0, 1),
             sw, br.phase[i], lod < 2)
    return br


def _ribbons(mesh, p, d, L, W, hang, K, mat, tone, sway, phase, folded=True):
    """Straight-sided leaflets that sag along their length."""
    N, s = len(p), np.linspace(0, 1, K + 1)
    d = unit(d)
    side = unit(np.cross(d, Z) + 1e-9)
    cols = 3 if folded else 2
    V = np.empty((N, K, cols, 3))
    for k in range(K):
        t = d - hang[:, None] * s[k] * Z
        nrm = unit(np.cross(side, unit(t)))
        w = W * min(1.0, 0.45 + 2.4 * s[k]) * (1 - s[k] ** 3) / 2
        if folded:
            V[:, k, 0], V[:, k, 1], V[:, k, 2] = p - side * w[:, None] - nrm * (0.35 * w)[:, None], p, p + side * w[:, None] - nrm * (0.35 * w)[:, None]
        else:
            V[:, k, 0], V[:, k, 1] = p - side * w[:, None], p + side * w[:, None]
        p = p + unit(d - hang[:, None] * (s[k] + s[k + 1]) / 2 * Z) * (L / K)[:, None]
    m = cols * K + 1
    f = []
    for k in range(K - 1):
        for c in range(cols - 1):
            a = cols * k + c
            f += [[a, a + 1, a + cols + 1], [a, a + cols + 1, a + cols]]
    f += [[cols * (K - 1) + c, cols * (K - 1) + c + 1, m - 1] for c in range(cols - 1)]
    f = np.array(f)
    vs = np.r_[np.repeat(s[:-1], cols), 1.0]
    uv = np.stack([np.r_[np.tile(np.linspace(0, 1, cols), K), 0.5], vs], 1)[f]
    w = np.empty((N, m, 3))
    w[..., 0], w[..., 1], w[..., 2] = sway[:, None], phase[:, None], 0.10 * L[:, None] * vs[None]
    v = np.concatenate([V.reshape(N, -1, 3), p[:, None]], 1)
    mesh.add(v.reshape(-1, 3), (f[None] + (np.arange(N) * m)[:, None, None]).reshape(-1, 3),
             np.broadcast_to(uv[None], (N,) + uv.shape).reshape(-1, 3, 2), mat, np.repeat(tone, m), w.reshape(-1, 3))


PALMS = {
    #            height radius  fronds len  pairs leaflet width droop  elev top..bottom
    "palm_royal": dict(H=9.6, r=0.21, n=18, L=3.7, pairs=95, leaflet=0.72, width=0.038, droop=(0.9, 1.35), el=(82, -8), vee=0.42, hang=0.85, bark="palm_royal"),
    "palm_coconut": dict(H=8.6, r=0.13, n=25, L=4.3, pairs=100, leaflet=0.82, width=0.044, droop=(0.9, 1.5), el=(80, -32), vee=0.18, hang=1.15, bark="palm_ring"),
    "palm_date": dict(H=7.6, r=0.21, n=58, L=3.6, pairs=95, leaflet=0.42, width=0.026, droop=(0.45, 1.05), el=(86, -34), vee=0.62, hang=0.22, bark="palm_date"),
}


def palm(species, variant, lod, state, snow):
    s, g, mesh = PALMS[species], rng_for(species, variant), Mesh()
    H = s["H"] * g.uniform(0.92, 1.0)
    K = 200
    z = np.linspace(-0.2, H, K)
    u = np.clip(z / H, 0, 1)
    az = g.uniform(0, TAU)
    if species == "palm_coconut":       # leans out, then turns back up to the light
        off = g.uniform(1.3, 2.1) * (u ** 0.75 * 1.35 - 0.55 * u ** 2.6)
    else:
        off = 0.10 * np.sin(u * 2.4 + g.uniform(0, 1)) * u * g.uniform(0.2, 1.0)
    c = np.stack([np.cos(az) * off, np.sin(az) * off, z], 1)
    c[:, :2] += 0.03 * np.stack([np.sin(3.1 * u + 1), np.sin(4.3 * u)], 1) * u[:, None]
    r = s["r"] * (1 - 0.18 * u) * (1 + 0.45 * np.exp(-np.maximum(z, 0) / 0.28))
    if species == "palm_royal":
        r = s["r"] * (0.86 + 0.20 * np.exp(-((u - 0.42) / 0.30) ** 2) - 0.16 * u ** 4) * (1 + 0.38 * np.exp(-np.maximum(z, 0) / 0.30))
        r *= 1 + 0.010 * np.maximum(0, np.sin(z * TAU / 0.16)) ** 6
    if species == "palm_coconut":
        r *= 1 + 0.030 * (((z / 0.085) + 0.1 * np.sin(z * 7)) % 1.0)
    step = (1, 2, 8, 24)[lod]
    idx = np.r_[np.arange(0, K - 1, step), K - 1]
    trunk = vm.Branches(c[None, idx], r[None, idx], np.zeros((1, len(idx))), np.zeros(1), np.array([H]), np.zeros(1, int), np.zeros(1))
    tubes(mesh, trunk, (24, 14, 8, 5)[lod], "bark." + s["bark"])
    top = c[-1]
    if species == "palm_date" and lod < 3:       # spiral of cut frond bases: the diamond pattern
        n = int(H / 0.0125 * (1, 0.75, 0.4)[lod])
        q = np.arange(n) / n
        i = q * (K - 1)
        p = np.stack([np.interp(i, np.arange(K), c[:, a]) for a in range(3)], 1)
        rr = np.interp(i, np.arange(K), r)
        a = np.arange(n) * vm.GOLDEN
        o = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
        ok = p[:, 2] > 0.05
        R = np.stack([np.stack([-np.sin(a), np.cos(a), 0 * a], 1), unit(Z + 0.42 * o), unit(o - 0.42 * Z)], -1)
        boot = vm.Leaf([[-.5, 0, -.1], [.5, 0, -.1], [.34, .9, .06], [-.34, .9, .06], [-.42, .1, .22], [.42, .1, .22], [.26, .95, .30], [-.26, .95, .30]],
                       [[4, 5, 6], [4, 6, 7], [0, 4, 7], [0, 7, 3], [5, 1, 2], [5, 2, 6], [7, 6, 2], [7, 2, 3], [0, 1, 5], [0, 5, 4]])
        stamp(mesh, boot, (p + o * (rr * 0.96)[:, None])[ok], R[ok], 0.15 * g.uniform(0.85, 1.2, ok.sum()) * (1, 1.15, 1.6)[lod], "bark.palm_boot", g.random(ok.sum()), flutter=0)
    if species == "palm_royal":       # green crownshaft
        L, k = 1.55, 12
        q = np.linspace(0, 1, k)
        shaft = vm.Branches((top + Z * (q * L)[:, None])[None], (r[-1] * (1.28 - 0.62 * q ** 1.3) * (1 - 0.18 * np.exp(-q * 14)))[None], np.zeros((1, k)), np.zeros(1),
                            np.array([L]), np.zeros(1, int), np.zeros(1))
        tubes(mesh, shaft, (18, 12, 8, 5)[lod], "palm.shaft")
        top = top + Z * L * 0.94
    n = s["n"]
    q = (np.arange(n) + g.uniform(0, 1, n)) / n           # 0 newest spear .. 1 oldest hanging
    a = np.arange(n) * vm.GOLDEN + g.normal(0, 0.12, n)
    el = np.radians(s["el"][0] + (s["el"][1] - s["el"][0]) * q ** 1.15 + g.normal(0, 4, n))
    d = np.stack([np.cos(a) * np.cos(el), np.sin(a) * np.cos(el), np.sin(el)], 1)
    base = top + d * [0.10, 0.10, 0.12] - Z * (0.35 * q)[:, None]
    fr = frond(mesh, g, base, d, s["L"] * (0.72 + 0.28 * np.minimum(1, q * 3)) * g.uniform(0.92, 1.06, n), s["droop"][0] + (s["droop"][1] - s["droop"][0]) * q,
               s["pairs"], s["leaflet"], s["width"], lod, f"leaf.{species}", vee=s["vee"], hang=s["hang"], rach_r=0.030, sway=0.30,
               tone=np.clip(0.62 - 0.4 * q + g.normal(0, 0.06, n), 0, 1), petiole=0.13 if species != "palm_date" else 0.07)
    if species == "palm_coconut" and lod < 3:
        m = 16
        a = g.uniform(0, TAU, m)
        p = top + np.stack([np.cos(a) * 0.27, np.sin(a) * 0.27, -0.28 - g.uniform(0, 0.38, m)], 1)
        stamp(mesh, vm.ellipsoid(0.42, 0.42, 0.5, (10, 7, 5)[lod], (7, 5, 4)[lod]), p, np.tile(np.eye(3), (m, 1, 1)), 0.23 * g.uniform(0.7, 1.1, m),
              "fruit.coconut", g.random(m), flutter=0, smooth=True)
    if species == "palm_date" and lod < 3 and state == "leaf":      # hanging date bunches
        m = 7
        a = np.arange(m) * TAU / m + g.normal(0, 0.2, m)
        o = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
        cane = shoot(g, np.repeat(top - 0.25 * Z, m, 0).reshape(m, 3) if False else np.tile(top - 0.25 * Z, (m, 1)), o + 0.5 * Z, 1.05, 0.018, 0.012, 7, 0.02, -2.6)
        tubes(mesh, cane, 5, "palm.stalk")
        ns, i = 26, np.repeat(np.arange(m), 26)
        tip = cane.pts[i, -1]
        st = shoot(g, tip, unit(-Z + g.normal(0, 0.30, (m * ns, 3))), g.uniform(0.35, 0.6, m * ns), 0.004, 0.002, 4, 0.05, -0.8)
        if lod == 0:
            tubes(mesh, st, 3, "palm.stalk")
        j = np.repeat(np.arange(len(st)), (9, 5, 2)[lod])
        p, *_ = st.at(j, g.uniform(0.15, 1, len(j)))
        stamp(mesh, vm.ellipsoid(0.33, 0.33, 0.5, 6, 4), p + g.normal(0, 0.008, p.shape), np.tile(np.eye(3), (len(j), 1, 1)),
              0.040 * (1, 1.3, 2.0)[lod], "fruit.date", g.random(len(j)), flutter=0, smooth=True)
    if snow > 0 and lod < 3:
        snow_pads(mesh, g, fr, 0.07, 0.05 * snow)
    return mesh


def palm_fan(species, variant, lod, state, snow):
    """Tall fan palm: slender trunk, round crown of split fans, thatch of dead ones below."""
    g, mesh = rng_for(species, variant), Mesh()
    H, K = 14.6 * g.uniform(0.92, 1.0), 180
    z = np.linspace(-0.2, H, K)
    u = np.clip(z / H, 0, 1)
    az = g.uniform(0, TAU)
    off = g.uniform(0.1, 0.5) * np.sin(u * 1.9) * u
    c = np.stack([np.cos(az) * off, np.sin(az) * off, z], 1)
    r = 0.155 * (1 - 0.30 * u) * (1 + 0.75 * np.exp(-np.maximum(z, 0) / 0.5)) * (1 + 0.012 * ((z / 0.06) % 1))
    idx = np.r_[np.arange(0, K - 1, (1, 2, 8, 24)[lod]), K - 1]
    tubes(mesh, vm.Branches(c[None, idx], r[None, idx], np.zeros((1, len(idx))), np.zeros(1), np.array([H]), np.zeros(1, int), np.zeros(1)), (20, 12, 8, 5)[lod], "bark.palm_ring")
    top = c[-1]

    def fans(n, q, dead):
        a = np.arange(n) * vm.GOLDEN + g.normal(0, 0.15, n)
        el = np.radians(np.where(dead, g.uniform(-86, -62, n), 80 - 118 * q ** 1.05 + g.normal(0, 5, n)))
        d = np.stack([np.cos(a) * np.cos(el), np.sin(a) * np.cos(el), np.sin(el)], 1)
        L = np.where(dead, 0.55, 1.12) * g.uniform(0.85, 1.1, n)
        pet = shoot(g, top + d * 0.10 - Z * (np.where(dead, 0.25 + 1.5 * q, 0.22 * q))[:, None], d, L, 0.018, 0.010, 6, 0.02, np.where(dead, -0.2, -0.35), stiff=0.05)
        if lod < 3:
            tubes(mesh, pet, (5, 4, 3)[lod], "palm.dead" if dead else "palm.rachis", 0.4)
        S = (44, 26, 14, 9)[lod]
        i, k = np.repeat(np.arange(n), S), np.tile(np.arange(S), n)
        p, tan, _, sway = pet.at(i, np.ones(len(i)))
        sd, up = vm.side_up(tan)
        t = np.radians(-118 + 236 * (k + 0.5) / S)
        cup = 0.30 * np.sin(np.abs(t)) + 0.05 * (-1.0) ** k
        dr = np.cos(t)[:, None] * tan + np.sin(t)[:, None] * sd + cup[:, None] * up
        ln = 0.98 * (0.72 + 0.28 * np.cos(t * 0.7)) * g.uniform(0.92, 1.05, len(i)) * (0.85 if dead else 1)
        tone = np.clip(np.where(dead, g.random(n), 0.68 - 0.42 * q)[i] + g.normal(0, 0.07, len(i)), 0, 1)
        _ribbons(mesh, p, dr, ln, np.full(len(i), 0.062 * 44 / S), np.where(dead, 1.6, 0.75) * g.uniform(0.6, 1.3, len(i)), (5, 3, 2, 1)[lod],
                 "palm.dead" if dead else "leaf.palm_fan", tone, sway, pet.phase[i], lod < 2)
        return pet
    n = 34
    live = fans(n, (np.arange(n) + g.random(n)) / n, False)
    n = int(g.integers(14, 34))
    fans(n, g.random(n), True)
    if snow > 0 and lod < 3:
        snow_pads(mesh, g, live, 0.05, 0.04 * snow, K=5)
    return mesh


def fern(species, variant, lod, state, snow):
    g, mesh = rng_for(species, variant), Mesh()
    n = 13
    a = np.arange(n) * TAU / n + g.normal(0, 0.18, n)
    el = np.radians(g.uniform(48, 74, n))
    d = np.stack([np.cos(a) * np.cos(el), np.sin(a) * np.cos(el), np.sin(el)], 1)
    br = frond(mesh, g, d * [0.05, 0.05, 0] - 0.02 * Z, d, g.uniform(0.6, 0.92, n), g.uniform(1.0, 1.7, n), 28, 0.135, 0.030, lod, "leaf.fern", petiole=0.2, vee=0.05,
               hang=0.25, rach_r=0.0035, sway=0.06, tone=g.uniform(0.25, 0.75, n), rach_mat="leaf.fern")
    if lod == 0:        # second-order pinnules give the lacy edge
        i = np.repeat(np.arange(n), 28 * 2 * 7)
        k = np.tile(np.arange(28 * 2), n).repeat(7)
        m = np.tile(np.arange(7), n * 56)
        q = 0.2 + 0.8 * (k // 2 + 0.5) / 28
        p, tan, _, sw = br.at(i, q)
        sd, up = vm.side_up(tan)
        x = (q - 0.2) / 0.8
        L = 0.135 * np.clip(np.sin(np.pi * (0.16 + 0.8 * x)) ** 0.55, 0.12, 1)
        ang = 1.12 - 0.62 * x ** 1.5
        sg = np.where(k % 2 == 0, 1.0, -1.0)
        dr = np.cos(ang)[:, None] * tan + (np.sin(ang) * sg)[:, None] * sd
        f = (m + 0.6) / 7.5
        pos = p + dr * (L * f)[:, None] - Z * (L * f * f * 0.12)[:, None]
        ax = np.where(m % 2 == 0, 1.0, -1.0)[:, None] * np.cross(up, dr) + 0.35 * dr
        stamp(mesh, vm.leaf_card(0.5, 0.1), pos, frames(ax, up), np.maximum(L * 0.24 * (1.1 - f), 0.006), "leaf.fern", 0.5 + 0.2 * (br.phase[i] - 0.5), sw, br.phase[i], 0.05)
    if snow > 0 and lod < 3:
        snow_pads(mesh, g, br, 0.022, 0.018 * snow)
    return mesh


# ---------------------------------------------------------------- architectural shrubs

def hedge(species, variant, lod, state, snow):
    """Clipped 1.0 x 0.6 x 0.95 m module. Neighbouring modules overlap through leaves that cross the ends."""
    g, mesh = rng_for(species, variant), Mesh()
    # Dark inner volume stops light leaking through.
    x, y, z = 0.50, 0.225, 0.86
    v = np.array([[sx * x, sy * y, h] for h in (0.10, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    f = np.array([[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7], [3, 2, 1, 0]])
    mesh.add(v, f, np.zeros((6, 4, 2)), "hedge.core", 0.2, smooth=False)
    st = shoot(g, np.c_[g.uniform(-0.45, 0.45, 9), g.uniform(-0.12, 0.12, 9), np.full(9, -0.05)], Z + g.normal(0, 0.12, (9, 3)), 0.4, 0.011, 0.008, 5, 0.1)
    if lod < 2:
        tubes(mesh, st, 5, "bark.twig")
    n = 9500
    area = np.array([1.0 * 0.80 * 2, 1.0 * 0.55])
    top = g.random(n) < area[1] / area.sum() * 1.15
    sgn = np.where(g.random(n) < 0.5, -1.0, 1.0)
    px = g.uniform(-0.52, 0.52, n)
    pz = np.where(top, 0.90, 0.08 + 0.84 * g.random(n) ** 0.85)
    py = np.where(top, g.uniform(-0.27, 0.27, n), sgn * 0.262)
    nrm = np.stack([0 * px, np.where(top, 0, sgn), np.where(top, 1.0, 0.0)], 1)
    edge = np.clip((pz - 0.84) / 0.08, 0, 1) * ~top         # softened shoulder
    nrm = unit(nrm + edge[:, None] * Z * 0.8)
    bump = 0.016 * vm.noise2(px * 1.0 + 5 * (~top) * sgn, np.where(top, py, pz), 100 + variant, 3)
    depth = bump - g.random(n) ** 2 * 0.075 + 0.018
    p = np.stack([px, py, pz], 1) + nrm * depth[:, None]
    d = unit(nrm * 0.8 + g.normal(0, 0.62, (n, 3)) + 0.25 * Z)
    R = frames(d, nrm + 0.7 * Z + g.normal(0, 0.5, (n, 3)))
    keep, grow = thin(n, (1, 0.45, 0.13, 0.05)[lod], 7)
    tone = np.clip(0.35 + 9 * depth + g.normal(0, 0.13, n), 0, 1)
    stamp(mesh, leaf_shape("ovate", lod), p[keep], R[keep], 0.036 * g.uniform(0.7, 1.15, len(keep)) * grow, "leaf.hedge", tone[keep], 0.0, g.random(len(keep)), 0.10)
    if snow > 0:
        _snow_sheet(mesh, g, 0.52, 0.30, 0.905, 0.085 * snow, lod)
    return mesh


def _snow_sheet(mesh, g, hx, hy, z, h, lod):
    nx, ny = (24, 14) if lod < 2 else (8, 5)
    X, Y = np.meshgrid(np.linspace(-1, 1, nx), np.linspace(-1, 1, ny), indexing="ij")
    e = np.clip(1 - np.abs(Y) ** 5, 0, 1) ** 0.6      # open along X so modules join
    Zs = z + h * e * (1 + 0.16 * np.sin(X * np.pi) * np.sin(3 * Y) + 0.08 * np.cos(Y * 5)) - 0.05 * (1 - e)
    v = np.stack([X * hx, Y * hy, Zs], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(nx - 1), np.arange(ny - 1), indexing="ij")
    a = (i * ny + j).ravel()
    f = np.stack([a, a + ny, a + ny + 1, a + 1], 1)
    mesh.add(v, f, v[:, :2][f], "snow")


def bougainvillea_wall(species, variant, lod, state, snow):
    """Climber on a wall plane y=0 (plant occupies y<0), 4 m wide, 3 m tall, trunk at the origin."""
    g, mesh = rng_for(species, variant), Mesh()
    trunk = shoot(g, np.array([[0, -0.07, -0.1], [0.06, -0.09, -0.1]]), np.array([[0.05, 0, 1.0], [-0.12, 0, 1.0]]), [1.5, 1.3], 0.034, 0.018, 12, 0.10, 0.1, stiff=0)
    trunk.pts[:, :, 1] = np.minimum(trunk.pts[:, :, 1], -0.03)
    tubes(mesh, trunk, (10, 7, 4, 3)[lod], "bark.oak")

    def hug(b, lo, hi):         # train canes along the wall: soft clamp in y
        depth = np.clip(-b.pts[:, :, 1], lo, hi)
        b.pts[:, :, 1] = -depth
        return b
    n = 17
    a = np.radians(np.linspace(8, 172, n) + g.normal(0, 6, n))
    st, *_ = trunk.at(g.integers(0, 2, n), g.uniform(0.5, 1.0, n))
    reach = np.minimum(1.95 / np.maximum(np.abs(np.cos(a)), 1e-3), 1.75 / np.maximum(np.sin(a), 0.12)) * g.uniform(0.75, 1.0, n)
    main = hug(shoot(g, st, np.stack([np.cos(a), 0 * a - 0.05, np.sin(a)], 1), reach, 0.017, 0.006, 12, 0.10, 0.05), 0.03, 0.14)
    tubes(mesh, main, (6, 5, 3, 3)[lod], "bark.twig", collar=0.4)
    sub = hug(spawn(g, main, np.maximum(2, (main.length * 8).astype(int)), 0.12, 0.98, (rad(55), rad(38)), lambda i, q: g.uniform(0.35, 0.85, len(i)), 0.7, 7, "planar", jitter=0.9,
                    wiggle=0.14, tropism=-0.15), 0.03, 0.30)
    if lod < 3:
        tubes(mesh, sub if lod < 2 else sub.take(thin(len(sub), 0.4)[0]), (4, 3, 3)[lod], "bark.twig")
    tw = spawn(g, sub, np.maximum(2, (sub.length * 13).astype(int)), 0.12, 0.99, (rad(62), rad(42)), lambda i, q: g.uniform(0.12, 0.34, len(i)), 0.7, 5, "spiral",
               wiggle=0.14, tropism=-0.55)
    tw.pts[:, :, 1] = np.minimum(tw.pts[:, :, 1] - np.linspace(0, 0.13, 5)[None], -0.02)
    ok = (np.abs(tw.pts[:, :, 0]).max(1) < 2.0) & (tw.pts[:, :, 2].max(1) < 3.0) & (tw.pts[:, :, 2].min(1) > 0.25)
    tw = tw.take(ok)
    if lod == 0:
        tubes(mesh, tw, 3, "bark.twig")
    spec = dict(leaf=dict(n=8, size=0.052, droop=0.45), bracts=dict(share=0.60, n=9, size=0.040))
    _leaves(mesh, g, spec, [tw], lod, state, 1.0, "bougainvillea", _tone(g, tw))
    if snow > 0 and lod < 2:
        snow_pads(mesh, g, sub, 0.012, 0.012 * snow, K=5)
    return mesh


# ---------------------------------------------------------------- ground layer

def _disc(g, n, r, power=0.5):
    a, q = g.uniform(0, TAU, n), g.random(n) ** power * r
    return np.stack([np.cos(a) * q, np.sin(a) * q, np.full(n, -0.01)], 1), a


def _tufts(g, n, tufts, r, tuft_r):
    c, _ = _disc(g, tufts, r)
    i = g.integers(0, tufts, n)
    o = np.c_[g.normal(0, tuft_r, (n, 2)), np.zeros(n)]
    return c[i] + o, i, unit(o + 1e-6)


def grass(species, variant, lod, state, snow):
    g, mesh = rng_for(species, variant), Mesh()
    keep, wide = (1, 0.5, 0.2, 0.08)[lod], (1, 1.5, 2.6, 4.2)[lod]
    dry = state in ("autumn", "bare")
    flat = 0.35 * snow + (0.2 if state == "bare" else 0)        # winter grass lodges under load
    mat = f"leaf.{species}"

    def put(base, d, L, w, droop, K, tone, m=mat, widest=0.25):
        k, _ = thin(len(base), keep, 6)
        return blades(mesh, g, base[k], d[k], L[k] * (1 - 0.35 * flat), w * wide, droop[k] + flat, max(1, K - lod), m, np.clip(tone[k], 0, 1), widest=widest), k
    if species == "grass_lawn":
        n = 1500
        b, _ = _disc(g, n, 0.40)
        d = Z + g.normal(0, 0.34, (n, 3))
        put(b, d, g.uniform(0.028, 0.055, n), 0.0036, g.uniform(0.2, 1.1, n), 2, g.normal(0.5, 0.18, n))
    elif species == "grass_meadow":
        n = 820
        b, i, o = _tufts(g, n, 26, 0.42, 0.045)
        d = Z + 0.34 * o + g.normal(0, 0.16, (n, 3))
        put(b, d, g.uniform(0.14, 0.46, n), 0.0046, g.uniform(0.4, 1.8, n), 4, g.normal(0.42, 0.16, n) + 0.2 * (i % 3 - 1))
        m = 46
        b, _, o = _tufts(g, m, 20, 0.40, 0.03)
        st = shoot(g, b, Z + 0.10 * o + g.normal(0, 0.06, (m, 3)), g.uniform(0.38, 0.68, m) * (1 - 0.4 * flat), 0.0011, 0.0007, 6, 0.03, -0.25, stiff=0.12)
        if lod < 3:
            st = st.take(thin(m, keep, 4)[0])
            if lod:
                st.rad *= wide
            tubes(mesh, st, 3, mat, 0.8)
            c = (9, 5, 2)[lod]        # seed heads
            i = np.repeat(np.arange(len(st)), c)
            p, tan, _, sw = st.at(i, g.uniform(0.80, 1.0, len(i)))
            stamp(mesh, vm.leaf_card(0.34), p, frames(tan + g.normal(0, 0.3, p.shape), g.normal(0, 1, p.shape)), 0.026 * wide ** 0.7, "leaf.seed", g.random(len(i)), sw, st.phase[i], 0.1)
        if state == "bloom" and lod < 3:
            m = 34
            b, _ = _disc(g, m, 0.42)
            fl = shoot(g, b, Z + g.normal(0, 0.12, (m, 3)), g.uniform(0.16, 0.44, m), 0.0011, 0.0008, 5, 0.05, 0.05, stiff=0.12)
            fl = fl.take(thin(m, max(keep, 0.4), 8)[0])
            tubes(mesh, fl, 3, mat, 0.5)
            i = np.arange(len(fl))
            p, tan, _, sw = fl.at(i, np.ones(len(i)))
            up = unit(tan + g.normal(0, 0.25, p.shape))
            x = unit(np.cross(up, g.normal(0, 1, p.shape)))
            kind = (i * 7 + variant) % 3
            for c, name in enumerate(("white", "yellow", "violet")):
                k = kind == c
                stamp(mesh, vm.flower(8 if c == 0 else 5, 0.25, 0.5 if c == 0 else 0.9), p[k], np.stack([x, np.cross(up, x), up], -1)[k], (0.030, 0.021, 0.024)[c] * wide ** 0.5,
                      "petal." + name, g.random(k.sum()), sw[k], fl.phase[k], 0.1)
    elif species == "grass_tussock":
        n = 620
        b, _ = _disc(g, n, 0.085)
        o = unit(b * [1, 1, 0] + g.normal(0, 0.03, (n, 3)) * [1, 1, 0])
        d = Z + o * g.uniform(0.1, 1.15, n)[:, None]
        put(b, d, g.uniform(0.18, 0.46, n), 0.0036, g.uniform(0.7, 2.2, n), 5, g.normal(0.5, 0.2, n))
    elif species == "camel_grass":
        n = 640
        b, _ = _disc(g, n, 0.10)
        o = unit(b * [1, 1, 0] + g.normal(0, 0.03, (n, 3)) * [1, 1, 0])
        d = Z + o * g.uniform(0.0, 1.0, n)[:, None] + g.normal(0, 0.08, (n, 3))
        put(b, d, g.uniform(0.28, 0.70, n), 0.0030, g.uniform(0.2, 1.0, n), 4, g.normal(0.5, 0.2, n))
    else:       # silver_grass
        n = 330
        b, _ = _disc(g, n, 0.17)
        o = unit(b * [1, 1, 0] + g.normal(0, 0.05, (n, 3)) * [1, 1, 0])
        d = Z + o * g.uniform(0.04, 0.42, n)[:, None] + g.normal(0, 0.05, (n, 3))
        put(b, d, g.uniform(0.75, 1.55, n), 0.013, g.uniform(0.7, 2.1, n), 8, g.normal(0.45, 0.17, n), widest=0.35)
        m = {"fresh": 0, "leaf": 13}.get(state, 25)
        if m:
            b, _ = _disc(g, m, 0.15)
            o = unit(b * [1, 1, 0] + 1e-4)
            st = shoot(g, b, Z + o * g.uniform(0.02, 0.22, m)[:, None], g.uniform(1.45, 1.95, m) * (1 - 0.25 * flat), 0.0034, 0.0014, 12, 0.02, -0.12, stiff=0.16)
            tubes(mesh, st, (5, 3, 3, 3)[lod], mat, 0.75)
            # Plume: long one-sided racemes, each feathered with fine hairs.
            rc = 17
            i = np.repeat(np.arange(m), rc)
            q = 0.855 + 0.145 * np.tile(np.arange(rc) / rc, m)
            p, tan, _, sw = st.at(i, q)
            lee = unit(np.stack([np.cos(st.phase * TAU), np.sin(st.phase * TAU), 0 * st.phase], 1))[i]
            d = unit(1.25 * tan + 0.42 * lee + g.normal(0, 0.24, p.shape))
            ln = g.uniform(0.15, 0.25, len(i)) * (0.75 if state == "leaf" else 1)
            ra = shoot(g, p, d, ln, 0.0010, 0.0005, 6, 0.04, -0.85, sway0=sw, phase=st.phase[i], stiff=0.10)
            if lod < 2:
                tubes(mesh, ra, 3, mat, 0.9)
            if lod < 2:
                h = (20, 9)[lod] if state != "leaf" else (9, 5)[lod]
                j = np.repeat(np.arange(len(ra)), h)
                pp, tt, _, ss = ra.at(j, g.uniform(0.04, 1, len(j)))
                dd = unit(tt + g.normal(0, 0.42, pp.shape))
                stamp(mesh, vm.leaf_card((0.085, 0.17)[lod], 0.2, 0.2), pp, frames(dd, g.normal(0, 1, pp.shape)), g.uniform(0.016, 0.030, len(j)) * (1, 1.3)[lod],
                      "plume." + ("young" if state == "leaf" else "silver"), g.random(len(j)), ss, ra.phase[j], 0.5)
            else:
                stamp(mesh, vm.leaf_card(0.16, 0.3, 0.3), p, frames(d, lee), ln * 1.1, "plume." + ("young" if state == "leaf" else "silver"), g.random(len(i)), sw, st.phase[i], 0.1)
    return mesh


def moss(species, variant, lod, state, snow):
    g, mesh = rng_for(species, variant), Mesh()
    cushion = species == "moss_cushion"
    n = (76, 40, 18, 9)[lod]
    R = 0.34 if cushion else 0.58
    # Polar grid with an irregular lobed rim that dips below ground.
    a = np.linspace(0, TAU, n * 2, endpoint=False)
    q = np.linspace(0, 1, n) ** 0.85
    p = g.uniform(0, TAU, 4)
    rim = R * (1 + 0.15 * np.sin(2 * a + p[0]) + 0.10 * np.sin(3 * a + p[1]) + 0.06 * np.sin(7 * a + p[2]) + 0.03 * np.sin(13 * a + p[3]))
    A, Q = np.meshgrid(a, q)
    X, Y = np.cos(A) * Q * rim, np.sin(A) * Q * rim
    edge = np.clip(1 - Q ** 3.5, 0, 1) ** 0.6

    def height(x, y, e):
        if cushion:
            c = np.random.default_rng([variant, 77])
            k = 9
            cx, cy, cr = c.normal(0, 0.12, k), c.normal(0, 0.12, k), c.uniform(0.09, 0.17, k)
            h = np.zeros_like(x)
            for u, v, r in zip(cx, cy, cr):
                h = np.maximum(h, 0.78 * r * np.sqrt(np.clip(1 - ((x - u) ** 2 + (y - v) ** 2) / r ** 2, 0, 1)))
            return h * e ** 0.5 + 0.012 * e
        lump = np.clip(0.5 + 0.5 * vm.noise2(x * 3.1, y * 3.1, variant + 40, 3), 0, 1)
        return e * (0.016 + 0.042 * lump ** 1.6)
    H = height(X, Y, edge) + 0.0035 * edge * vm.noise2(X * 28, Y * 28, variant + 60, 2) - 0.02 * (1 - edge)
    v = np.stack([X, Y, H], -1).reshape(-1, 3)
    m = len(a)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing="ij")
    j2 = (j + 1) % m
    f = np.stack([i * m + j, (i + 1) * m + j, (i + 1) * m + j2, i * m + j2], -1).reshape(-1, 4)
    tone = np.clip(0.25 + 0.5 * H.ravel() / max(H.max(), 1e-6) + 0.22 * vm.noise2(X * 2.3, Y * 2.3, variant + 80, 3).ravel(), 0, 1)
    mesh.add(v, f, v[:, :2][f], "moss.body", tone)
    if lod < 2:       # upright shoots break the outline and catch rim light
        k = (3400, 2600)[lod]
        qq, aa = np.sqrt(g.random(k)) * 0.985, g.uniform(0, TAU, k)
        rr = np.interp(aa, np.r_[a, TAU], np.r_[rim, rim[0]])
        x, y, e = np.cos(aa) * qq * rr, np.sin(aa) * qq * rr, np.clip(1 - qq ** 3.5, 0, 1) ** 0.6
        h = height(x, y, e) - 0.02 * (1 - e)
        eps = 0.004
        nx = (height(x + eps, y, e) - height(x - eps, y, e)) / (2 * eps)
        ny = (height(x, y + eps, e) - height(x, y - eps, e)) / (2 * eps)
        nrm = unit(np.stack([-nx, -ny, np.ones(k)], 1).clip(-2.5, 2.5))
        d = unit(nrm + g.normal(0, 0.32, (k, 3)))
        t = np.clip(0.42 + 0.5 * h / max(H.max(), 1e-6) + g.normal(0, 0.14, k), 0, 1)
        if lod == 0:      # scanned moss shoots
            P = scans.parts("moss_01")
            kind = g.integers(0, len(P), k)
            for c, q in enumerate(P):
                i = np.flatnonzero(kind == c)
                R = frames(np.cross(d[i], g.normal(0, 1, (len(i), 3))), d[i])
                V = np.einsum("nij,mj->nmi", R, q["v"]) * g.uniform(0.65, 1.15, len(i))[:, None, None] + np.stack([x, y, h - 0.004], 1)[i][:, None]
                F = (q["f"][None] + np.arange(len(i))[:, None, None] * len(q["v"])).reshape(-1, 3)
                mesh.add(V.reshape(-1, 3), F, np.tile(q["u"], (len(i), 1, 1)), "card.moss_01", np.repeat(t[i], len(q["v"])))
        else:
            stamp(mesh, vm.leaf_card(0.42, 0.4), np.stack([x, y, h - 0.002], 1), frames(d, g.normal(0, 1, (k, 3))), g.uniform(0.007, 0.015, k) * (1, 1.8)[lod], "moss.tip", t, flutter=0)
    if snow > 0.5 and lod < 3:
        mesh.add(v + [0, 0, 0.012], f, v[:, :2][f], "snow")
    return mesh


def litter(species, variant, lod, state, snow):
    g, mesh = rng_for(species, variant), Mesh()
    if species == "litter_needle":
        n = 2600
        xy = g.normal(0, 0.24, (n, 2)).clip(-0.75, 0.75)
        d = np.c_[g.normal(0, 1, (n, 2)), g.normal(0, 0.10, n)]
        keep, grow = thin(n, KEEP[lod], 3)
        stamp(mesh, vm.Leaf([[-0.03, 0, 0], [0.03, 0, 0], [0, 1, 0]], [[0, 1, 2]]), np.c_[xy, g.uniform(0.001, 0.012, n)][keep], frames(d, np.tile(Z, (n, 1)))[keep],
              g.uniform(0.018, 0.045, len(keep)) * grow, "leaf.litter_needle", g.random(len(keep)), flutter=0)
        m = 9
        if lod < 2:
            tw = shoot(g, np.c_[g.normal(0, 0.28, (m, 2)), np.full(m, 0.006)], np.c_[g.normal(0, 1, (m, 2)), np.zeros(m)], g.uniform(0.06, 0.22, m), 0.003, 0.0012, 5, 0.12, 0.0, flat=1.0)
            tubes(mesh, tw, 4, "bark.twig")
        return mesh
    n = 175
    kinds = ("ovate", "star5", "lance_wide")
    r = np.abs(g.normal(0, 0.30, n)).clip(0, 0.85)
    a = g.uniform(0, TAU, n)
    layer = np.exp(-(r / 0.3) ** 2)
    p = np.stack([np.cos(a) * r, np.sin(a) * r, 0.004 + g.random(n) * 0.030 * layer], 1)
    d = np.c_[g.normal(0, 1, (n, 2)), g.normal(0, 0.16, n)]
    # Dry leaves land either way up and curl.
    hint = np.tile(Z, (n, 1)) * np.where(g.random(n) < 0.5, 1, -1)[:, None] + g.normal(0, 0.30, (n, 3))
    keep, grow = thin(n, (1, 0.7, 0.35, 0.15)[lod], 3)
    k = g.choice(3, n, p=(0.55, 0.28, 0.17))
    for c in range(3):
        s = keep[k[keep] == c]
        shape = {0: vm.leaf_blade(0.62, 3, 0.45, 0.42), 1: vm.leaf_star(5, 0.6, curl=0.35), 2: vm.leaf_blade(0.36, 3, 0.55, 0.5)}[c] if lod == 0 else leaf_shape(kinds[c], 1)
        q = p[s] + [0, 0, 0.012]
        stamp(mesh, shape, q, frames(d, hint)[s], g.uniform(0.045, 0.095, len(s)) * (1, 1.5, 1.1)[c] * grow ** 0.8, "leaf.litter", g.random(len(s)), flutter=0.0)
    return mesh


def scan_tree(species, variant, lod, state, snow):
    return scans.load(dict(fir="fir_tree_01", fir_young="fir_sapling_medium", pine="pine_tree_01", laurel="island_tree_01")[species], variant % 3 if species != "laurel" else 0, lod, snow)


def scan_shrub(species, variant, lod, state, snow):
    """maquis: a dense bush of scanned sprays; herb: single scanned broadleaf weeds; fern: scanned rosettes."""
    g, mesh = rng_for(species, variant), Mesh()
    if species == "maquis":
        P = len(scans.parts("shrub_02"))
        n = (20, 15, 17, 12)[variant]
        for i in range(n):
            a, q = vm.GOLDEN * i + g.random(), math.sqrt((i + 0.3) / n)
            size = g.uniform(0.62, 0.95) * (1 - 0.25 * q)
            r = 0.42 * q
            scans.stamp_part(mesh, "shrub_02", (i + variant) % P, [math.cos(a) * r, math.sin(a) * r, -0.03], g.uniform(0, TAU), size, lod,
                             g.uniform(0.3, 0.75), (0.35 * q * math.cos(a), 0.35 * q * math.sin(a)), i + 20 * variant, 0.06)
    elif species == "herb":
        P = 6          # pieces 3..8; the first three carry flowers and cost ten times more
        for i in range(3):
            scans.stamp_part(mesh, "shrub_01", 3 + (variant * 2 + i) % P, [*g.normal(0, 0.09, 2), -0.01], g.uniform(0, TAU), g.uniform(0.7, 1.1), lod, g.uniform(0.35, 0.7), seed=i + 9 * variant)
    else:
        for i in range((3, 2, 3)[variant % 3]):
            scans.stamp_part(mesh, "fern_02", (variant + i) % 4, [*g.normal(0, 0.16 * (i > 0), 2), -0.02], g.uniform(0, TAU), g.uniform(1.0, 1.35), 0, g.uniform(0.35, 0.7), seed=i, keep=(1, 0.8, 0.5, 0.3)[lod])
    return mesh


def grass_verge(species, variant, lod, state, snow):
    """1 m roadside patch: scanned clumps in uneven groups, runners, dead thatch, a few taller culms. Overlaps its neighbours."""
    g, mesh = rng_for(species, variant), Mesh()
    P = scans.parts("grass_medium_01")
    by = lambda *w: [i for i, p in enumerate(P) if any(x in p["name"] for x in w)]
    big, mid, tall, tiny = by("large"), by("mid", "small"), by("tall"), by("tiny")
    dry, flat = state in ("autumn", "bare"), 0.5 * snow + (0.25 if state == "bare" else 0)
    lush = (1.0, 0.72, 1.2, 0.85)[variant]
    heart = g.uniform(-0.42, 0.42, (6, 2))
    for group, n, sz in ((big, 17, (0.8, 1.35)), (mid, 24, (0.75, 1.3)), (tall, 15, (0.7, 1.15)), (tiny, 14, (0.8, 1.6))):
        for i in range(int(n * lush)):
            xy = heart[g.integers(6)] + g.normal(0, 0.15, 2) if g.random() < 0.62 else g.uniform(-0.56, 0.56, 2)
            a, le = g.uniform(0, TAU), g.uniform(0, 0.35) + flat
            tone = np.clip(g.normal(0.5, 0.2), 0.05, 1)
            scans.stamp_part(mesh, "grass_medium_01", group[g.integers(len(group))], [*xy, -0.008], g.uniform(0, TAU), g.uniform(*sz) * (1 - 0.35 * flat), lod,
                             tone, (le * math.cos(a), le * math.sin(a)), int(g.integers(1 << 30)), 0.12, (0.6 if group is big else 0.85) if lod == 0 else None)
    n = 420
    b = np.c_[g.uniform(-0.6, 0.6, (n, 2)), g.uniform(0.0, 0.012, n)]
    k, _ = thin(n, (1, 0.5, 0.15, 0.05)[lod], 6)      # flattened dead blades between the clumps
    d = np.c_[g.normal(0, 1, (n, 2)), g.uniform(0.0, 0.35, n)]
    blades(mesh, g, b[k], d[k], g.uniform(0.06, 0.20, n)[k], 0.0032 * (1, 1.5, 2.6, 4)[lod], g.uniform(0.2, 0.8, n)[k], max(1, 3 - lod), "leaf.seed", g.random(n)[k])
    m = 9 if not dry else 16
    st = shoot(g, np.c_[g.uniform(-0.5, 0.5, (m, 2)), np.zeros(m)], Z + g.normal(0, 0.13 + 0.3 * flat, (m, 3)), g.uniform(0.32, 0.62, m), 0.0010, 0.0006, 6, 0.04, -0.3, stiff=0.12)
    if lod < 3:
        st.rad *= (1, 1.6, 2.6)[lod]
        tubes(mesh, st, 3, "leaf.seed", 0.6)
        c = (12, 6, 3)[lod]
        i = np.repeat(np.arange(m), c)
        p, tan, _, sw = st.at(i, g.uniform(0.76, 1.0, len(i)))
        stamp(mesh, vm.leaf_card(0.30), p, frames(tan + g.normal(0, 0.28, p.shape), g.normal(0, 1, p.shape)), 0.020 * (1, 1.3, 2)[lod], "leaf.seed", g.random(len(i)), sw, st.phase[i], 0.1)
    return mesh


BUILDERS = {**{s: tree for s in TREES}, **{s: palm for s in PALMS}, "palm_fan": palm_fan, "fern": scan_shrub, "maquis": scan_shrub, "herb": scan_shrub, "grass_verge": grass_verge,
            **{s: scan_tree for s in ("fir", "fir_young", "pine", "laurel")}, "hedge": hedge,
            "bougainvillea_wall": bougainvillea_wall, **{s: grass for s in ("grass_lawn", "grass_meadow", "grass_tussock", "silver_grass", "camel_grass")},
            "moss_carpet": moss, "moss_cushion": moss, "litter_broadleaf": litter, "litter_needle": litter}


def make(species, variant=0, lod=0, state="leaf", snow=0.0):
    m = BUILDERS[species](species, variant, lod, state, snow)
    # Litter must not dip below the ground plane; plants may (roots).
    return m
