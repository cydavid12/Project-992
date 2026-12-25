"""Hypothesis invents road junctions (3 to 5 arms, any angle, 1 to 4 lanes a side) and looks for the smallest one Runtime/streets/streetmesh.py builds wrongly.
python3 Runtime/tech/fuzz_junctions.py [examples, default 300]"""
import os, sys, numpy as np
from hypothesis import given, settings, strategies as st, HealthCheck
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "streets")); import streetmesh as SM

N = int(sys.argv[1]) if len(sys.argv) > 1 else 300; MIN = 40; found = {}
arm = st.tuples(st.integers(1, 4), st.sampled_from([2.8, 3.2, 3.6]))


@st.composite
def layout(d):
    n = d(st.integers(3, 5)); gaps = d(st.lists(st.integers(MIN, 180), min_size=n, max_size=n)); k = 360 / sum(gaps); g = [x * k for x in gaps]
    return [(a, *d(arm)) for a in np.cumsum(g).round(1).tolist()], d(st.sampled_from([3., 6., 9.]))


def build(arms, radius):
    ang = [a for a, *_ in arms]; n = len(arms); half = [l * w + .45 for _, l, w in arms]; legs = []
    for i, (a, l, w) in enumerate(arms):
        gap = lambda j: min(abs(ang[i] - ang[j]) % 360, 360 - abs(ang[i] - ang[j]) % 360)
        cut = max(SM.trim(half[i], half[j], radius, np.radians(gap(j))) for j in range(n) if j != i and gap(j) < 150) if any(gap(j) < 150 for j in range(n) if j != i) else radius; d = np.array([np.cos(np.radians(a)), np.sin(np.radians(a))])
        legs.append((SM.Leg(np.array([[*(d * cut), 0.], [*(d * (cut + 40)), 0.]]), [{"w": w}] * (2 * l), ["none"] * (2 * l + 1), {"left": {}, "right": {}}), "start"))
    R, P = SM.Mesh(), SM.Mesh(); SM.junction(R, P, legs, radius); return R.arrays(), P.arrays(), legs


def test(kind):
    @settings(max_examples=N, deadline=None, database=None, suppress_health_check=list(HealthCheck))
    @given(layout())
    def run(x):
        gaps = np.diff([a for a, *_ in x[0]] + [x[0][0][0] + 360])
        if gaps.min() < MIN or gaps.max() > 185: return
        (V, T), (PV, PT), legs = build(*x); found[kind] = x; up = lambda V, T: np.cross(V[T[:, 1], :3] - V[T[:, 0], :3], V[T[:, 2], :3] - V[T[:, 0], :3])[:, 2] / 2
        if kind == "finite numbers": assert np.isfinite(V).all() and np.isfinite(PV).all()
        if kind == "asphalt faces up, no fold": assert up(V, T).min() > -1e-3
        if kind == "pavement faces up, no fold": assert up(PV, PT).min() > -1e-3
        if kind == "roads do not run into each other": assert min(np.linalg.norm(a[0].pos(np.zeros(1), np.array([ua]))[0, :2] - b[0].pos(np.zeros(1), np.array([ub]))[0, :2]) for i, a in enumerate(legs) for b in legs[:i] for ua in (a[0].b[0], a[0].b[-1]) for ub in (b[0].b[0], b[0].b[-1])) > .5
    try: run(); print("ok    ", kind); return 0
    except Exception as e: print("FOUND ", kind, "|", type(e).__name__, str(e)[:80].replace("\n", " "), "| smallest case (angle, lanes a side, lane width), radius:", found.get(kind)); return 1


sys.exit(bool(sum([test(k) for k in ("finite numbers", "asphalt faces up, no fold", "pavement faces up, no fold", "roads do not run into each other")])))
