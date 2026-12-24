"""What is on the car, place by place. Pure Python: no Blender. See CAR_WEATHER_API.md.

A place's exit is computed from its loop, and the next place's entry IS that exit, so the hand-over can never drift apart."""
from dataclasses import dataclass, fields, replace

ORDER = ("nocturne", "norway", "iceland", "swiss-alps", "amalfi", "elysium", "miami", "dubai", "new-york", "tokyo")
CLIP = 360                    # frames of a departure or arrival clip
JOIN = {"loop": 0, "departure": 0, "arrival": 720 - CLIP}      # loop frame that clip frame 0 corresponds to


@dataclass(frozen=True)
class CarState:
    """All 0..1. Carried on the car from place to place."""
    wet: float = 0.0          # water film
    beads: float = 0.0        # standing drops
    flow: float = 0.0         # running water
    snow: float = 0.0         # packed snow: arches, lower bumper, behind the wheels
    melt: float = 0.0         # drops and trickles leaving the snow
    salt: float = 0.0
    dust: float = 0.0
    grime: float = 0.0        # dark road film
    dry: float = 0.0          # pale trails and rings left by dried water

    def with_(self, **k):
        return replace(self, **k)

    def mix(self, o, u):
        u = u if isinstance(u, dict) else {f.name: u for f in fields(self)}
        return CarState(**{k: getattr(self, k) * (1 - w) + getattr(o, k) * w for k, w in u.items()})


@dataclass(frozen=True)
class Air:
    """What the place does to the car. Not carried."""
    precip: float = 0.0       # rain, mm/h
    snowfall: float = 0.0     # 0..1
    temp: float = 15.0        # deg C
    humidity: float = 0.7
    road_wet: float = 0.0     # 0..1, feeds the tyre spray
    road_snow: float = 0.0
    road_dust: float = 0.0
    night: float = 0.0

    def with_(self, **k):
        return replace(self, **k)


# place: (default weather, temperature, night, road salted in winter, loose dust on a dry road)
PLACES = {
    "nocturne": ("rain", 9, 1, 0, 0), "norway": ("overcast", -3, 1, 1, 0), "iceland": ("mist", 1, 0, 1, .10),
    "swiss-alps": ("snow", -5, 0, 1, 0), "amalfi": ("clear", 21, 0, 0, .12), "elysium": ("clear", 22, 0, 0, .10),
    "miami": ("broken-cloud", 29, 0, 0, .06), "dubai": ("clear", 36, 0, 0, .55), "new-york": ("rain", 8, 1, 0, 0),
    "tokyo": ("rain", 14, 1, 0, 0)}

# weather: (rain mm/h, snowfall, road wet, road snow, humidity)
WEATHER = {
    "clear": (0, 0, 0, 0, .45), "broken-cloud": (0, 0, 0, 0, .6), "overcast": (0, 0, .10, 0, .75), "mist": (.3, 0, .45, 0, .97),
    "wet": (0, 0, .7, 0, .85), "rain": (6, 0, .9, 0, .93), "heavy-rain": (18, 0, 1, 0, .97), "storm": (22, 0, 1, 0, .97),
    "snow": (0, .7, .15, .85, .9), "dust": (0, 0, 0, 0, .3)}


def air(place, weather=None):
    d, temp, night, salted, loose = PLACES[place]
    w = weather or d
    p, sf, rw, rs, hum = WEATHER[w]
    if sf:
        temp = min(temp, -2)
    dust = loose * (1 - rw) * (1 - rs)
    if w == "dust":
        dust = max(dust, .3) * 1.8
    return Air(p, sf, temp, hum, rw, rs, min(dust, 1.0), night)


def settle(e, place, weather=None):
    """State of the loop, for a car that came in as `e`."""
    a = air(place, weather)
    salted = PLACES[place][3]
    cold = a.temp < 1.5
    if a.precip >= 1:                                             # rain washes
        k = min(a.precip / 18, 1)
        return CarState(wet=.85 + .15 * k, beads=.8 + .2 * k, flow=.45 + .55 * k, snow=e.snow * .25 if cold else 0, salt=e.salt * (.18 - .12 * k),
                        dust=e.dust * (.20 - .14 * k), grime=max(.30, e.grime * .5))
    if a.snowfall:                                                # snow packs on, salt and brine under it
        return CarState(wet=.20, beads=.10, snow=.55 + .35 * a.snowfall, melt=.10, salt=max(e.salt, .35 * salted), dust=e.dust * .3, grime=max(e.grime * .7, .25))
    dried = max(e.wet, e.melt, e.beads, .8 * e.snow if not cold else 0)
    damp = a.road_wet
    return CarState(wet=.5 * damp, beads=.75 * damp if a.humidity > .9 else .15 * damp, flow=.08 * damp, snow=e.snow * .8 if cold else 0, melt=0,
                    salt=max(e.salt * .8 * (1 if cold else 1 - .45 * e.snow), .55 * salted if cold else 0), dust=min(1, e.dust * .8 + a.road_dust * .9),
                    grime=max(e.grime * .8, .35 * damp), dry=min(1, max(e.dry * .75, .8 * dried * (1 - damp))))


def leave(s):
    """State at the dark join, after half a tunnel: still, dry, fairly warm air. No rain falls and nothing is running any more."""
    return CarState(wet=s.wet * .55, beads=s.beads * .75, flow=s.flow * .10, snow=s.snow * .92, melt=max(s.melt * .8, .20 * s.snow), salt=s.salt, dust=s.dust,
                    grime=s.grime, dry=max(s.dry, .25 * s.wet))


def _chain():
    s, out = CarState(), {}
    for _ in range(12):                                           # rounds of the ten places: what is carried right round has settled
        for p in ORDER:
            e = s; l = settle(e, p); s = leave(l); out[p] = (e, l, s)
    return out


TABLE = _chain()              # {place: (entry, loop, exit)} with every place in its default weather


def visit(place, weather=None, previous=None):
    """(entry, loop, exit). `previous`: weather that was shown in the place before, when it was not that place's default."""
    e = TABLE[place][0]
    if previous is not None:
        q = ORDER[ORDER.index(place) - 1]
        e = leave(settle(TABLE[q][0], q, previous))
    l = settle(e, place, weather)
    return e, l, leave(l)


def _s(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def at(place, clip, frame, weather=None, previous=None, age=1.0, mouth=180):
    """(CarState, Air) of a clip frame. `age` 1 is the settled loop; lower values are for an extra loop filmed soon after arrival.
    `mouth`: clip frame at which the car passes the tunnel mouth."""
    e, l, x = visit(place, weather, previous)
    a = air(place, weather)
    if age < 1:
        l = e.mix(l, age)
    if clip == "loop":
        return l, a
    if clip == "departure":
        s, sky = l.mix(x, _s(mouth, CLIP - 6, frame)), 1 - _s(mouth - 8, mouth + 8, frame)
    else:
        end = CLIP - 12
        u = {f.name: _s(mouth, end, frame) for f in fields(CarState)}
        u["snow"] = _s(mouth * .35, end, frame)
        u["dry"] = _s(mouth + 40, end, frame)
        for k in ("wet", "beads", "flow"):
            u[k] = _s(mouth - 5, mouth + 110, frame)
        for k in ("dust", "salt"):
            u[k] = _s(mouth + 25, end, frame)
        s = e.mix(l, u)
        m = u["snow"]                                             # melting shows while it happens
        lost = max(e.snow - l.snow, 0)
        if a.temp > 1.5 and lost:
            s = s.with_(melt=max(s.melt, min(1, 4.5 * m * (1 - m) * (.35 + lost))), flow=max(s.flow, .5 * 4 * m * (1 - m) * lost))
        sky = _s(mouth - 8, mouth + 8, frame)
    return s, a.with_(precip=a.precip * sky, snowfall=a.snowfall * sky, road_wet=a.road_wet * (.25 + .75 * sky), road_snow=a.road_snow * sky,
                      road_dust=a.road_dust * (.15 + .85 * sky))


def table_text():
    n = [f.name for f in fields(CarState)]
    r = ["| Place | Weather | | " + " | ".join(n) + " |", "|---|---|---|" + "---|" * len(n)]
    for p in ORDER:
        for tag, s in zip(("entry", "loop", "exit"), TABLE[p]):
            r.append(f"| {p if tag == 'entry' else ''} | {PLACES[p][0] if tag == 'entry' else ''} | {tag} | " + " | ".join(f"{getattr(s, k):.2f}".replace("0.00", "0") for k in n) + " |")
    return "\n".join(r)


if __name__ == "__main__":
    print(table_text())
