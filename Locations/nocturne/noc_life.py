"""Small living things and the shared camera look: the Nocturne set for World/ambient_places."""
import math
import numpy as np
import plan

P = plan.LAP
LANES = (6., 2.6, -2.6)                             # kerb lane, second lane, tram lane as seen from the middle of the carriageway


def nocturne(A, s, quality):
    """Rainy harbour night: vents and gratings steam, windows go on and off, screens cut, puddles take the wheels, spray behind the traffic."""
    import ambient_city, noc_place as N
    keep, A.copies = A.copies, (np.array((0, -P, 0.)), np.array((0, P, 0.)))
    surf = s.road
    vents = [(4.6, 397., N.PH), (-15.6, 356., N.PH), (5.2, 455., N.PH), (-9.9, 642., N.PH), (-9.8, 760., N.PH), (-2.9, 331., .02), (4.9, 262., N.PH)]
    A.add("steam", at=vents, radius=.26, top=5.5, rise=1.3, amount=.55)
    rows = [ambient_city.panes_of(s.kit, (x, y, 9.), reach=34., share=.22, seed=i) for i, (x, y) in enumerate(((6., 352.), (6., 405.), (6., 455.), (-18., 330.), (-18., 420.), (-18., 500.)))]
    rows = [r for r in rows if len(r)]
    if rows:
        r = np.concatenate(rows); r = np.unique(r.round(3), axis=0); g = np.random.default_rng(3); tv = g.random(len(r)) < .12
        A.add("windows", rows=r[~tv], lit=.30, busy=.35, strength=22.)
        if tv.any(): A.add("television", rows=r[tv])
    g = np.random.default_rng(11); L = surf.length; pud = []
    for st in (22., 318., 372., 447., 566., 640., 731.):      # low spots beside the kerb and in the worn wheel track
        p = surf.point(float(st % L), float(g.choice((8.35, 7.0, 3.4)))); pud.append((p[0], p[1], p[2] + .004, g.uniform(1.2, 2.4), g.uniform(.35, .6), math.pi / 2 + g.normal(0, .05)))
    A.add("puddles", rows=pud)
    A.add("covers", surf=surf, s0=2., s1=L - 2., lanes=LANES, per_km=26)
    A.add("oil", surf=surf, s0=2., s1=L - 2., lanes=LANES[:2], per_100m=22, strength=.4)
    A.add("vehicle_spray", roots=[v.root for v, k, *_ in s.traffic if k != "parked"], speed=13., kind="water", amount=.7)
    A.copies = keep
    return dict(bloom=.04, vignette=.15)


def dress(s, clip, track_dir, quality):
    import ambient_places
    ambient_places.PLACES["nocturne"] = (nocturne, dict(speed=2.2, heading=-.36))
    ambient_places.dress(s, "nocturne", clip, track_dir, quality)
