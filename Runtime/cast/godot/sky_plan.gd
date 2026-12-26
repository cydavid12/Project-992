extends RefCounted
## What the sky over Miami does and when: pure functions without a scene, so that the tests can read them (Runtime/app/tests/run.gd, _heavens). Drawn by heavens.gd.
const LAT := 25.776693; const LON := -80.161792            # the world's origin (Runtime/director/places.json)

## World x (east) and z (south) of a place on the map, metres.
static func world(lat: float, lon: float) -> Vector2: return Vector2((lon - LON) * 111320.0 * cos(deg_to_rad(LAT)), (LAT - lat) * 110770.0)

static func dice(a: int, b: int, c := 0) -> float:             # 0..1, the same on every machine and in every run
	var h := (a * 73856093) ^ (b * 19349663) ^ (c * 83492791); h = (h ^ (h >> 13)) * 1274126177 & 0x7FFFFFFF; h = (h ^ (h >> 15)) * 668265263 & 0x7FFFFFFF; return float((h ^ (h >> 16)) & 0xFFFFF) / 1048576.0

# ---------------------------------------------------------------- fireworks
## The big public displays (about where their barges and beaches lie, from the map; places, not organisers). r: radius of the largest shells in metres.
const SHOWS := [
	{"at": [25.7752, -80.1802], "r": 125.0, "days": ["07-04", "01-01"]},              # the bay off downtown
	{"at": [25.8570, -80.1150], "r": 110.0, "days": ["07-04"]},                       # North Beach
	{"at": [25.7815, -80.1255], "r": 100.0, "days": ["01-01"]},                       # South Beach
	{"at": [25.8900, -80.1200], "r": 95.0, "days": ["07-04", "01-01"]},               # Bal Harbour
	{"at": [25.6920, -80.1560], "r": 95.0, "days": ["07-04"]}]                        # Key Biscayne
const STARTS := {"07-04": 21.0 * 3600.0, "01-01": 0.0}; const LENGTH := {"07-04": 1200.0, "01-01": 900.0}
const SLOT := 1.1                                            # seconds of one beat of the display
enum {PEONY, CHRYSANTHEMUM, WILLOW, RING, PALM, GLITTER, SALUTE}
const MIX := [PEONY, CHRYSANTHEMUM, WILLOW, PALM, GLITTER, CHRYSANTHEMUM, PEONY, WILLOW, PEONY, CHRYSANTHEMUM, PALM, RING]     # rings are the rare ones

static func day_key(local: float) -> String: var d := Time.get_datetime_dict_from_unix_time(int(floorf(local))); return "%02d-%02d" % [d.month, d.day]

## Seconds into the public display of this night, or -1.
static func show_time(local: float) -> float:
	var k := day_key(local); if not STARTS.has(k): return -1.0
	var t := fposmod(local, 86400.0) - float(STARTS[k]); return t if t >= 0.0 and t < float(LENGTH[k]) else -1.0

## How busy the whole town is with its own rockets, 0 to 1: it starts with the dusk and is thickest at midnight of the new year and after the display of the fourth.
static func backyard(local: float) -> float:
	var h := fposmod(local, 86400.0) / 3600.0
	match day_key(local):
		"07-04": return smoothstep(20.3, 21.2, h) * (1.0 - 0.45 * smoothstep(22.5, 24.0, h))
		"07-05": return 0.4 * smoothstep(1.2, 0.0, h)
		"12-31": return 0.10 * smoothstep(18.5, 20.0, h) + 0.25 * smoothstep(22.0, 23.7, h) + 0.65 * smoothstep(23.95, 24.0, h)
		"01-01": return smoothstep(1.9, 0.35, h)
		"07-03": return 0.12 * smoothstep(20.8, 21.5, h) * smoothstep(23.8, 23.0, h)
	return 0.0

## The shells that open in beat `i` of a display of `length` seconds: [{t (seconds into the display), side, up (0..1), type, hue (0..5), size (0..1)}]
static func beat(i: int, length: float, which: int) -> Array:
	var t := i * SLOT; var out := []; if t < 0.0 or t > length - 3.0: return out
	var left := length - t; var last := minf(48.0, length * 0.15); var swell := 0.5 + 0.5 * sin(t * TAU / 97.0 - 1.2); var n := 1 + int(dice(i, which, 1) < 0.35 + 0.5 * swell)
	if t < minf(12.0, length * 0.06): n = 3                                          # opening
	elif left < last: n = 5                                     # finale
	elif fposmod(t, 61.0) < 3.0: n = 0                          # a breath of dark between two pictures
	var scene := int(t / 23.0); var hue := int(dice(scene, which, 2) * 6.0); var type: int = MIX[int(dice(scene, which, 3) * 12.0)]
	for k in n:
		var own := dice(i, which, 10 + k) < 0.55                  # most shells of one picture are alike
		var y: int = type if own else MIX[int(dice(i, which, 20 + k) * 12.0)]
		if left < last: y = [CHRYSANTHEMUM, WILLOW, PEONY, SALUTE, GLITTER][int(dice(i, which, 30 + k) * 5.0)]
		if left < 9.0: y = WILLOW
		out.append({"t": t + dice(i, which, 40 + k) * SLOT, "side": dice(i, which, 50 + k) * 2.0 - 1.0, "up": dice(i, which, 60 + k), "type": y, "hue": (hue + int(dice(i, which, 70 + k) * 2.3)) % 6, "size": 0.55 + 0.45 * dice(i, which, 80 + k)})
	return out

# ---------------------------------------------------------------- thunderstorms
## One flash: up to three strokes down the same channel. Never more than three bright moments within a second (safe for people who react to flicker), and the glow between them does not fall to nothing.
static func strokes(r: RandomNumberGenerator, near: bool) -> Array:
	var out := [[0.0, 1.0]]; var t := 0.0
	for k in r.randi_range(0, 2): t += r.randf_range(0.13, 0.30) if near else r.randf_range(0.2, 0.42); out.append([t, r.randf_range(0.35, 0.8)])
	return out

static func glow(s: Array, a: float) -> float:
	var e := 0.0
	if a < 0.0: return e
	for q: Array in s: var u: float = a - q[0]; if u >= 0.0: e = maxf(e, float(q[1]) * (0.72 * exp(-u * 16.0) + 0.28 * exp(-u * 4.5)))
	return e

## Seconds a flash is heard after it is seen, and which of the two recordings. 343 m/s; beyond about 16 km thunder is not heard.
static func thunder(km: float) -> Array: return [] if km > 16.0 else [km / 0.343, "thunder_near" if km < 1.2 else "thunder_mid" if km < 1.9 else "thunder_mid_b" if km < 3.3 else "thunder_far" if km < 6.0 else "thunder_roll", clampf(1.15 - km / 15.0, 0.12, 1.0)]      # the recordings are of 0.2, 1.5, 2.4, 4.5 and 8 km: farther is softer, duller and longer

## Heat lightning: on about half the evenings from May to October a storm stands far out over the Atlantic or, less often, over the Everglades, from dusk until past midnight. {} or {to: direction}. It drifts a few degrees in an hour.
static func heat(local: float) -> Dictionary:
	var noon := local - 43200.0; var day := int(floorf(noon / 86400.0)); var h := fposmod(noon, 86400.0) / 3600.0; var m: int = Time.get_datetime_dict_from_unix_time(int(floorf(noon))).month
	if m < 5 or m > 10 or dice(day % 1000003, 53) > 0.5: return {}
	var begin := 7.5 + 2.5 * dice(day % 1000003, 53, 1); if h < begin or h > begin + 2.0 + 3.0 * dice(day % 1000003, 53, 2): return {}
	var az := deg_to_rad((lerpf(62.0, 140.0, dice(day % 1000003, 53, 4)) if dice(day % 1000003, 53, 3) < 0.7 else lerpf(245.0, 300.0, dice(day % 1000003, 53, 4))) + (h - begin) * 4.0); return {"to": Vector3(sin(az), 0.0, -cos(az))}

# ---------------------------------------------------------------- rainbow
## Light of the primary and secondary bow by angle from the point opposite the sun, from rays through a drop of water (refraction by wavelength, Fresnel, the sun's width): 240 steps of 0.25 degrees, linear Rec.709, peak 1.
static func bow_table() -> PackedVector3Array:
	var n := 240; var out := PackedVector3Array(); out.resize(n); var raw := PackedVector3Array(); raw.resize(n)
	for w in 40:
		var l := 0.4 + 0.3 * (w + 0.5) / 40.0; var m := 1.3242 + 0.00303 / (l * l); var nm := l * 1000.0
		var g: Callable = func(c: float, a: float, b: float) -> float: var u := (nm - c) / (a if nm < c else b); return exp(-0.5 * u * u)
		var X: float = 1.056 * g.call(599.8, 37.9, 31.0) + 0.362 * g.call(442.0, 16.0, 26.7) - 0.065 * g.call(501.1, 20.4, 26.2); var Y: float = 0.821 * g.call(568.8, 46.9, 40.5) + 0.286 * g.call(530.9, 16.3, 31.1); var Z: float = 1.217 * g.call(437.0, 11.8, 36.0) + 0.681 * g.call(459.0, 26.0, 13.8)
		var rgb := Vector3(3.2406 * X - 1.5372 * Y - 0.4986 * Z, -0.9689 * X + 1.8758 * Y + 0.0415 * Z, 0.0557 * X - 0.2040 * Y + 1.0570 * Z)
		for k in 700:
			var b := (k + 0.5) / 700.0; var i := asin(b); var r := asin(b / m); var rs := pow(sin(i - r) / sin(i + r), 2.0); var rp := pow(tan(i - r) / tan(i + r), 2.0)
			for q in 2:
				var a := rad_to_deg(4.0 * r - 2.0 * i) if q == 0 else 180.0 + rad_to_deg(2.0 * i - 6.0 * r); var j := int(absf(a) * 4.0); if j >= n: continue
				raw[j] += rgb * b * 0.5 * (pow(1.0 - rs, 2.0) * pow(rs, q + 1) + pow(1.0 - rp, 2.0) * pow(rp, q + 1)) / maxf(sin(deg_to_rad((j + 0.5) * 0.25)), 0.05)
	var top := 0.0
	for j in n:
		var s := Vector3.ZERO; var all := 0.0
		for d in range(-6, 7): var w := exp(-0.5 * pow(d * 0.25 / 0.33, 2.0)); s += raw[clampi(j + d, 0, n - 1)] * w; all += w
		out[j] = (s / all).max(Vector3.ZERO); top = maxf(top, maxf(out[j].x, maxf(out[j].y, out[j].z)))
	for j in n: out[j] /= top
	return out

# ---------------------------------------------------------------- planets
const PLANETS := {      # orbit at the start of 2000 and change per day: node, inclination, perihelion, half axis, eccentricity, mean place (degrees); brightness at 1 AU; colour B-V
	"venus": [76.6799, 2.46590e-5, 3.3946, 54.8910, 1.38374e-5, 0.723330, 0.006773, 48.0052, 1.6021302244, -4.40, 0.82], "mars": [49.5574, 2.11081e-5, 1.8497, 286.5016, 2.92961e-5, 1.523688, 0.093405, 18.6021, 0.5240207766, -1.51, 1.36],
	"jupiter": [100.4542, 2.76854e-5, 1.3030, 273.8777, 1.64505e-5, 5.20256, 0.048498, 19.8950, 0.0830853001, -9.40, 0.83], "saturn": [113.6634, 2.38980e-5, 2.4886, 339.3939, 2.97661e-5, 9.55475, 0.055546, 316.9670, 0.0334442282, -9.0, 1.04]}

static func _orbit(o: Array, d: float) -> Vector3:
	var node := deg_to_rad(o[0] + o[1] * d); var inc := deg_to_rad(o[2]); var w := deg_to_rad(o[3] + o[4] * d); var e: float = o[6]; var m := deg_to_rad(fposmod(o[7] + o[8] * d, 360.0)); var E := m
	for k in 6: E -= (E - e * sin(E) - m) / (1.0 - e * cos(E))
	var x: float = o[5] * (cos(E) - e); var y: float = o[5] * sqrt(1.0 - e * e) * sin(E); var v := atan2(y, x) + w; var r := sqrt(x * x + y * y)
	return Vector3(cos(node) * cos(v) - sin(node) * sin(v) * cos(inc), sin(node) * cos(v) + cos(node) * sin(v) * cos(inc), sin(v) * sin(inc)) * r

## Venus, Mars, Jupiter, Saturn: {name: {dir (star coordinates: x to the spring point, z to the pole), mag, bv}}. n: days since J2000. Good to a few tenths of a degree.
static func planets(n: float) -> Dictionary:
	var d := n + 1.5; var out := {}; var sun := _orbit([0.0, 0.0, 0.0, 282.9404, 4.70935e-5, 1.0, 0.016709, 356.0470, 0.9856002585], d); var ob := deg_to_rad(23.4366)
	for k: String in PLANETS:
		var o: Array = PLANETS[k]; var h := _orbit(o, d); var g := h + sun; var r := h.length(); var D := g.length(); var phase := rad_to_deg(acos(clampf(h.dot(g) / (r * D), -1.0, 1.0)))
		var mag: float = o[9] + 5.0 * log(r * D) / log(10.0) + (0.013 * phase + 4.2e-7 * pow(phase, 3.0) if k == "venus" else 0.016 * phase if k == "mars" else 0.014 * phase if k == "jupiter" else 0.044 * phase)
		out[k] = {"dir": Vector3(g.x, g.y * cos(ob) - g.z * sin(ob), g.y * sin(ob) + g.z * cos(ob)).normalized(), "mag": mag, "bv": o[10]}
	return out

# ---------------------------------------------------------------- aircraft
## Eastern ends of the airport's three east-west runways (from the map, to about 200 m) and how much of the traffic each takes.
const RUNWAYS := [[25.8064, -80.2745], [25.8020, -80.2700], [25.7888, -80.2735]]
const HEADWAY := 96.0                                        # seconds between two movements of one runway in the busy hours
const SPAN := 330.0                                          # seconds an aircraft is followed

## Aircraft in the air now: [{p: Vector3 (world, height above the sea), d: direction, id, arriving}]. With the usual east wind they take off over the city and the beaches, with a west wind they land from there.
static func aircraft(local: float, east_wind: bool) -> Array:
	var out := []; var h := fposmod(local, 86400.0) / 3600.0; var busy := 0.86 * smoothstep(5.2, 7.0, h) * smoothstep(24.6, 22.6, h) + 0.10
	for r in RUNWAYS.size():
		var base := world(RUNWAYS[r][0], RUNWAYS[r][1]); var first := int(floorf((local - SPAN) / HEADWAY))
		for i in range(first, first + int(SPAN / HEADWAY) + 2):
			var key := i % 1000003
			if dice(key, r, 5) > busy * [0.8, 0.95, 0.7][r]: continue
			var t := local - (i + 0.7 * dice(key, r, 6)) * HEADWAY; if t < 0.0 or t > SPAN: continue
			if east_wind:                                        # runway 08: 87 degrees, climbing 11 m/s, then a turn north or south for the airway
				var v := 88.0; var u := t * v + 0.18 * minf(t, 200.0) * minf(t, 200.0); var turn := 7500.0 + 5000.0 * dice(key, r, 7); var side := -1.0 if dice(key, r, 8) < 0.5 else 1.0; var most := deg_to_rad(35.0 + 55.0 * dice(key, r, 9)); var R := 4200.0
				var a := clampf((u - turn) / R, 0.0, most); var on := maxf(u - turn - most * R, 0.0); var s := minf(u, turn) + sin(a) * R + on * cos(most); var q := side * ((1.0 - cos(a)) * R + on * sin(most)); var climb := 11.0 * t
				out.append({"p": Vector3(base.x + s, climb, base.y + q - s * 0.052), "d": Vector3(cos(side * a), 11.0 / v, sin(side * a) - 0.052).normalized(), "id": key * 3 + r, "arriving": false})
			else:                                                # runway 26: down a slope of three degrees from 24 km out over the ocean
				var s := 24000.0 - 74.0 * t; if s < 0.0: continue
				out.append({"p": Vector3(base.x + s, s * tan(deg_to_rad(3.0)) + 15.0, base.y - s * 0.052), "d": Vector3(-1.0, -0.052, 0.052).normalized(), "id": key * 3 + r, "arriving": true})
	return out

## High traffic with trails, up and down the coast: [{head, tail (world, metres), id}]. 10 to 11 km up, 240 m/s, one airway over the sea and one over the Everglades. Some days have long trails, many none.
static func trails(local: float) -> Array:
	var out := []; var day := int(floorf(local / 86400.0)) % 1000003; var damp := smoothstep(0.35, 0.95, dice(day, 88)); if damp <= 0.0: return out
	for r in 2:
		for i in range(int(floorf((local - 1000.0) / 260.0)), int(floorf(local / 260.0)) + 1):
			var key := i % 1000003; if dice(key, r, 91) > 0.55: continue
			var t := local - (i + 0.6 * dice(key, r, 92)) * 260.0; if t < 0.0 or t > 1000.0: continue
			var way := -1.0 if (key + r) % 2 == 0 else 1.0; var x: float = [46000.0, -38000.0][r] + 16000.0 * (dice(key, r, 93) - 0.5); var y := 10000.0 + 1200.0 * dice(key, r, 94); var lean := 0.22 * (dice(key, r, 95) - 0.35)
			var d := Vector3(lean, 0.0, way).normalized(); var head := Vector3(x, y, 0.0) + d * (t - 500.0) * 240.0; out.append({"head": head, "tail": head - d * minf(lerpf(3000.0, 34000.0, damp * (0.6 + 0.4 * dice(key, r, 96))), t * 240.0), "id": key * 2 + r})
	return out

# ---------------------------------------------------------------- dawn and dusk
## How strong the fans of light are at this rising or setting, 0 (most days) to 1. The same all through one evening.
static func fan_day(local: float) -> float: var half := int(floorf(local / 43200.0)); return smoothstep(0.52, 0.95, dice(half % 1000003, 77, 1))
