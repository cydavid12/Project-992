class_name CastProps extends RefCounted
## What stands at an event (street.gd): one CastKit each, built once in a thread. Metres, y up. No brand, no artist, no words except POLICE on the patrol car (street.gd).
const WOOD := Color(0.16, 0.075, 0.03); const STEEL := Color(0.42, 0.43, 0.44); const BLACK := Color(0.012, 0.012, 0.013); const RUBBER := Color(0.018, 0.018, 0.018); const CHROME := Color(0.60, 0.60, 0.60); const LINEN := Color(0.70, 0.67, 0.60)
const ALL := ["guitar", "case", "amp", "sax", "drums", "stool", "speaker", "court", "ball", "truck0", "truck1", "truck2", "bulbs", "table", "camera", "boom", "softbox", "lamp", "chair_dir", "cart", "cases", "arch", "chairs", "dress", "mats", "market", "decks", "podium", "reflector", "stills", "cones", "cap", "lightbar", "pole"]
static func seeded(s: int) -> RandomNumberGenerator: var r := RandomNumberGenerator.new(); r.seed = s * 7919 + 13; return r

static func build(n: String) -> CastKit:
	var k := CastKit.new()
	match n:
		"guitar": _guitar(k)
		"case": _case(k)
		"amp":
			k.pen(BLACK, 0.75).box(Vector3(0.52, 0.46, 0.26), Vector3(0, 0.25, 0), 0.02); k.pen(Color(0.06, 0.05, 0.035), 0.95).box(Vector3(0.45, 0.32, 0.02), Vector3(0, 0.20, 0.128), 0.006); k.pen(Color(0.35, 0.33, 0.28), 0.4, 0.6).box(Vector3(0.45, 0.05, 0.02), Vector3(0, 0.41, 0.128), 0.004)
			for i in 6: k.pen(BLACK, 0.4).rod(Vector3(-0.18 + i * 0.07, 0.41, 0.135), Vector3(-0.18 + i * 0.07, 0.41, 0.156), 0.011, 0.009, 8)
			k.pen(BLACK, 0.5).tube([Vector3(-0.09, 0.48, 0), Vector3(-0.07, 0.515, 0), Vector3(0.07, 0.515, 0), Vector3(0.09, 0.48, 0)], [0.012, 0.012, 0.012, 0.012], 6)
		"sax": _sax(k)
		"drums":                                                   # three pails and a cymbal
			for q: Array in [[-0.30, 0.42, 0.62, Color(0.60, 0.60, 0.57)], [0.06, 0.34, 0.70, Color(0.03, 0.10, 0.22)], [0.38, 0.42, 0.56, Color(0.62, 0.62, 0.60)]]:
				var x: float = q[0]; var z: float = -q[2]; k.pen(q[3], 0.45).turned([[0.165, 0.0], [0.162, 0.01], [0.15, 0.03], [0.137, 0.36], [0.133, 0.385], [0.0, 0.387]], Vector3(x, 0, z), 18); k.pen(STEEL, 0.35, 0.9).tube([Vector3(x - 0.158, 0.09, z), Vector3(x - 0.10, 0.03, z + 0.13), Vector3(x + 0.10, 0.03, z + 0.13), Vector3(x + 0.158, 0.09, z)], [0.003, 0.003, 0.003, 0.003], 5)
			k.pen(STEEL, 0.3, 0.9).rod(Vector3(0.62, 0, -0.50), Vector3(0.62, 0.86, -0.50), 0.011, 0.009)
			for a in 3: k.rod(Vector3(0.62, 0.30, -0.50), Vector3(0.62 + 0.26 * cos(a * 2.094), 0.01, -0.50 + 0.26 * sin(a * 2.094)), 0.007)
			k.pen(Color(0.48, 0.32, 0.09), 0.28, 1.0).turned([[0.19, 0.0], [0.05, 0.016], [0.03, 0.03], [0.0, 0.034]], Vector3(0.62, 0.85, -0.50), 20, Vector3(0.18, 0, 0.1))
		"stool": k.pen(Color(0.28, 0.02, 0.02), 0.6).box(Vector3(0.34, 0.42, 0.34), Vector3(0, 0.22, 0), 0.02); k.pen(BLACK, 0.8); for i in 3: k.box(Vector3(0.345, 0.012, 0.345), Vector3(0, 0.10 + i * 0.12, 0), 0.002)
		"speaker":
			k.pen(BLACK, 0.6).box(Vector3(0.38, 0.62, 0.34), Vector3(0, 1.62, 0), 0.03); k.pen(Color(0.03, 0.03, 0.032), 0.5, 0.5).box(Vector3(0.33, 0.56, 0.02), Vector3(0, 1.62, 0.165), 0.008); k.pen(BLACK, 0.4, 0.4).rod(Vector3(0, 0.55, 0), Vector3(0, 1.32, 0), 0.018)
			for a in 3: k.rod(Vector3(0, 0.62, 0), Vector3(0.48 * cos(a * 2.094), 0.02, 0.48 * sin(a * 2.094)), 0.013)
		"court": _court(k)
		"ball":
			k.pen(Color(0.68, 0.66, 0.58), 0.5).ball(Vector3.ZERO, 0.106, 16)
			for i in 3:
				var l := []; var r := []
				for j in 13: var a := TAU * j / 12.0; l.append(Vector3(cos(a), sin(a) * 0.35 * (i - 1), sin(a)).normalized() * 0.1055); r.append(0.007)
				k.pen(Color(0.03, 0.10, 0.34) if i != 1 else Color(0.66, 0.42, 0.03), 0.5).tube(l, r, 4, false)
		"truck0", "truck1", "truck2": _truck(k, int(n.right(1)))
		"bulbs":                                                   # a sagging line of warm lamps, 6 m, hung by whoever needs it
			k.pen(BLACK, 0.8); var l := []; var r := []; for i in 13: var u := i / 12.0; l.append(Vector3(lerpf(-3, 3, u), -0.32 * 4.0 * u * (1.0 - u), 0)); r.append(0.004)
			k.tube(l, r, 4, false)
			for i in 12: var p: Vector3 = l[i] * 0.5 + l[i + 1] * 0.5; k.pen(BLACK, 0.6).rod(p, p - Vector3(0, 0.035, 0), 0.010); k.pen(Color(1.0, 0.60, 0.26), 0.2, 0.0, 1300.0).ball(p - Vector3(0, 0.062, 0), 0.028, 8, 1.2)
		"table":                                                   # high table, cups, napkins
			k.pen(Color(0.55, 0.54, 0.50), 0.4).turned([[0.0, 1.03], [0.33, 1.03], [0.34, 1.045], [0.33, 1.06], [0.0, 1.06]], Vector3.ZERO, 22); k.pen(STEEL, 0.35, 0.8).rod(Vector3(0, 0.03, 0), Vector3(0, 1.03, 0), 0.028); k.turned([[0.24, 0.0], [0.24, 0.012], [0.04, 0.035], [0.0, 0.035]], Vector3.ZERO, 20)
			for q: Vector3 in [Vector3(0.12, 1.06, 0.08), Vector3(-0.14, 1.06, -0.05)]: k.pen(Color(0.62, 0.12, 0.06), 0.4).turned([[0.030, 0.0], [0.042, 0.115], [0.0, 0.115]], q, 12)
			k.pen(Color(0.64, 0.62, 0.55), 0.9).box(Vector3(0.20, 0.03, 0.13), Vector3(0.0, 1.075, -0.18), 0.006, Vector3(0, 0.4, 0)); k.pen(Color(0.35, 0.16, 0.04), 0.8).ball(Vector3(0.0, 1.10, -0.18), 0.05, 8, 0.6)
		"camera": _camera(k)
		"boom": k.pen(BLACK, 0.35, 0.3).rod(Vector3(0, 0, 0.55), Vector3(0, 0.12, -2.6), 0.014, 0.008); k.pen(Color(0.045, 0.045, 0.05), 1.0).tube([Vector3(0, 0.08, -2.46), Vector3(0, 0.07, -2.52), Vector3(0, 0.03, -2.78), Vector3(0, 0.02, -2.86)], [0.02, 0.045, 0.045, 0.012], 10)
		"softbox": _stand(k, 2.55); _softbox(k)
		"lamp": _stand(k, 2.9); _fresnel(k)
		"chair_dir":
			k.pen(BLACK, 0.6)
			for s: float in [-1.0, 1.0]: k.rod(Vector3(0.27 * s, 0.02, -0.2), Vector3(0.27 * s, 0.02, 0.22), 0.013); k.rod(Vector3(0.27 * s, 0.02, -0.18), Vector3(-0.24 * s, 0.46, -0.18), 0.012); k.rod(Vector3(0.27 * s, 0.02, 0.2), Vector3(-0.24 * s, 0.46, 0.2), 0.012); k.rod(Vector3(0.27 * s, 0.44, 0.2), Vector3(0.27 * s, 0.98, 0.24), 0.013); k.rod(Vector3(0.27 * s, 0.44, -0.18), Vector3(0.27 * s, 0.66, -0.18), 0.012); k.box(Vector3(0.05, 0.02, 0.44), Vector3(0.27 * s, 0.67, 0.02), 0.005)
			k.pen(Color(0.03, 0.06, 0.05), 0.95, 0, 0, true, 0.1).cloth(func(u: float, v: float) -> Vector3: return Vector3(lerpf(-0.27, 0.27, u), 0.455 - 0.05 * sin(PI * u), lerpf(0.22, -0.19, v)), 6, 3); k.cloth(func(u: float, v: float) -> Vector3: return Vector3(lerpf(-0.27, 0.27, u), lerpf(0.76, 0.96, v), 0.235 + 0.035 * sin(PI * u)), 6, 2)
		"cart":                                                    # monitor under a hood, drawers, cables
			for y: float in [0.18, 0.62, 0.92]: k.pen(Color(0.05, 0.05, 0.055), 0.5, 0.5).box(Vector3(0.75, 0.03, 0.5), Vector3(0, y, 0), 0.006)
			for x: float in [-0.35, 0.35]: for z: float in [-0.22, 0.22]: k.pen(STEEL, 0.4, 0.8).rod(Vector3(x, 0.1, z), Vector3(x, 0.95, z), 0.014); k.pen(RUBBER, 0.9).rod(Vector3(x - 0.02, 0.06, z), Vector3(x + 0.02, 0.06, z), 0.06, -1, 12)
			k.pen(BLACK, 0.5).box(Vector3(0.62, 0.38, 0.05), Vector3(0, 1.17, -0.02), 0.01, Vector3(-0.1, 0, 0)); k.pen(Color(0.25, 0.42, 0.55), 0.15, 0, 90.0, false).box(Vector3(0.57, 0.33, 0.01), Vector3(0, 1.17, 0.012), 0.002, Vector3(-0.1, 0, 0)); k.pen(BLACK, 1.0).box(Vector3(0.64, 0.012, 0.30), Vector3(0, 1.38, 0.10), 0.003); for x: float in [-0.32, 0.32]: k.box(Vector3(0.012, 0.38, 0.28), Vector3(x, 1.18, 0.11), 0.003)
			k.pen(BLACK, 0.6).box(Vector3(0.3, 0.16, 0.34), Vector3(-0.18, 0.72, 0), 0.012); k.box(Vector3(0.24, 0.10, 0.3), Vector3(0.18, 0.69, 0), 0.012); k.pen(Color(0.1, 0.6, 0.15), 0.4, 0, 60.0, false); for i in 5: k.box(Vector3(0.012, 0.012, 0.005), Vector3(-0.28 + i * 0.04, 0.76, 0.172), 0.001)
		"cases":
			var r := seeded(3); for q: Array in [[0.0, 0.0, 0.8, 0.42, 0.55], [0.05, 0.43, 0.7, 0.34, 0.5], [0.95, 0.0, 0.62, 0.5, 0.5], [0.95, 0.51, 0.5, 0.2, 0.4], [-0.75, 0.0, 0.5, 0.3, 0.4]]:
				var c := Vector3(q[0], q[1] + q[3] * 0.5 + 0.02, r.randf_range(-0.06, 0.06)); var z := Vector3(q[2], q[3], q[4]); k.pen(BLACK, 0.6).box(z, c, 0.012, Vector3(0, r.randf_range(-0.1, 0.1), 0)); k.pen(CHROME, 0.3, 0.9); for y: float in [-0.5, 0.18, 0.5]: k.box(Vector3(z.x + 0.012, 0.022, z.z + 0.012), c + Vector3(0, y * z.y * 0.98, 0), 0.004, Vector3.ZERO)
			k.pen(BLACK, 0.7)
			for i in 3:
				var l := []; var w := []
				for j in 25: var a := j * TAU / 24.0; l.append(Vector3(-1.45 + cos(a) * (0.17 + i * 0.012), 0.012 + i * 0.016, 0.1 + sin(a) * 0.17)); w.append(0.009)
				k.tube(l, w, 5, false)
		"arch": _arch(k)
		"chairs": _chairs(k)
		"dress":                                                   # skirt and veil round a standing body
			k.pen(Color(0.76, 0.74, 0.70), 0.75, 0, 0, true, 0.35)
			k.cloth(func(u: float, v: float) -> Vector3: var a := u * TAU; var f := 1.0 + 0.10 * sin(a * 11.0) * v; var r := lerpf(0.145, 0.46, pow(v, 0.85)) * f; return Vector3(cos(a) * r, lerpf(1.04, 0.015, v), sin(a) * r * (0.82 + 0.18 * v) + 0.22 * v * v * maxf(sin(a), 0.0) + 0.01), 66, 9, func(_u: float, v: float) -> float: return v * v)
			k.pen(Color(0.78, 0.77, 0.74), 0.85, 0, 0, true, 0.8).cloth(func(u: float, v: float) -> Vector3: var a := lerpf(0.35, PI - 0.35, u); var r := lerpf(0.105, 0.30, v) * (1.0 + 0.05 * sin(a * 16.0) * v); return Vector3(cos(a) * r, lerpf(1.62, 0.75, v), sin(a) * r * 0.9 + 0.06 + 0.06 * v), 24, 7, func(_u: float, v: float) -> float: return v)
		"mats":
			var r := seeded(5); var c := [Color(0.16, 0.05, 0.22), Color(0.03, 0.18, 0.22), Color(0.02, 0.05, 0.16), Color(0.30, 0.06, 0.10), Color(0.08, 0.16, 0.07), Color(0.10, 0.10, 0.11)]
			for q: Vector2 in yoga_places(): var o := Vector3(q.x, 0.012, q.y); var y := r.randf_range(-0.06, 0.06); k.pen(c[r.randi() % 6], 0.9).box(Vector3(1.80, 0.008, 0.62), o, 0.003, Vector3(0, y, 0)); if r.randf() < 0.6: k.pen(c[r.randi() % 6], 0.35).rod(o + Vector3(0.75, 0, 0.45), o + Vector3(0.75, 0.24, 0.45), 0.034, 0.03, 10); k.pen(BLACK, 0.5).rod(o + Vector3(0.75, 0.24, 0.45), o + Vector3(0.75, 0.28, 0.45), 0.02, 0.018, 8)
		"market": _market(k)
		"decks": _decks(k)
		"podium":
			k.pen(Color(0.05, 0.02, 0.01), 0.35).box(Vector3(0.62, 1.06, 0.44), Vector3(0, 0.55, 0), 0.012); k.pen(Color(0.42, 0.30, 0.12), 0.3, 1.0).box(Vector3(0.66, 0.03, 0.48), Vector3(0, 1.09, 0), 0.006); k.box(Vector3(0.64, 0.05, 0.46), Vector3(0, 0.03, 0), 0.006); k.pen(Color(0.09, 0.04, 0.02), 0.4).box(Vector3(0.50, 0.8, 0.01), Vector3(0, 0.55, 0.222), 0.004)
			for p: Vector3 in [Vector3(1.0, 0, 0.1), Vector3(2.3, 0, 0.1)]: k.pen(Color(0.45, 0.33, 0.13), 0.22, 1.0).turned([[0.16, 0.0], [0.16, 0.02], [0.03, 0.05], [0.025, 0.92], [0.045, 0.94], [0.045, 0.98], [0.0, 1.0]], p, 16)
			k.pen(Color(0.16, 0.008, 0.012), 0.9).tube([Vector3(1.03, 0.90, 0.1), Vector3(1.3, 0.70, 0.1), Vector3(1.65, 0.62, 0.1), Vector3(2.0, 0.70, 0.1), Vector3(2.27, 0.90, 0.1)], [0.022, 0.022, 0.022, 0.022, 0.022], 8)
			k.pen(BLACK, 0.4, 0.5).rod(Vector3(-0.1, 1.1, 0), Vector3(-0.1, 2.35, 0), 0.02); k.pen(LINEN, 0.85, 0, 0, true, 0.15).turned([[1.25, 2.12], [1.2, 2.17], [0.6, 2.40], [0.0, 2.55]], Vector3(-0.1, 0, 0), 8)
		"reflector":
			k.pen(Color(0.72, 0.60, 0.36), 0.32, 0.7).turned([[0.0, -0.006], [0.52, -0.006], [0.53, 0.0], [0.52, 0.006], [0.0, 0.006]], Vector3.ZERO, 26, Vector3(PI / 2, 0, 0)); k.pen(BLACK, 0.6); var l := []; var w := []
			for j in 27: l.append(Vector3(cos(j * TAU / 26), sin(j * TAU / 26), 0) * 0.53); w.append(0.008)
			k.tube(l, w, 5, false)
		"stills": k.pen(BLACK, 0.55).box(Vector3(0.145, 0.105, 0.07), Vector3.ZERO, 0.012); k.box(Vector3(0.06, 0.03, 0.05), Vector3(0, 0.062, 0), 0.008); k.rod(Vector3(0, 0, -0.03), Vector3(0, 0, -0.21), 0.041, 0.046, 16); k.pen(Color(0.02, 0.025, 0.05), 0.05).rod(Vector3(0, 0, -0.205), Vector3(0, 0, -0.212), 0.040, 0.040, 16)
		"cones": for x: float in [-0.9, 0.0, 0.9]: k.pen(Color(0.75, 0.13, 0.01), 0.55).turned([[0.125, 0.03], [0.022, 0.70], [0.0, 0.70]], Vector3(x, 0, 0), 16); k.box(Vector3(0.36, 0.03, 0.36), Vector3(x, 0.016, 0), 0.006); k.pen(Color(0.66, 0.66, 0.64), 0.35).turned([[0.092, 0.27], [0.072, 0.40]], Vector3(x, 0, 0), 16); k.turned([[0.058, 0.48], [0.046, 0.56]], Vector3(x, 0, 0), 16)
		"cap":
			k.pen(Color(0.010, 0.014, 0.032), 0.85).turned([[0.098, 0.0], [0.100, 0.03], [0.125, 0.065], [0.118, 0.085], [0.0, 0.10]], Vector3.ZERO, 18, Vector3.ZERO, 1.14); k.pen(Color(0.55, 0.42, 0.15), 0.25, 1.0).box(Vector3(0.03, 0.035, 0.006), Vector3(0, 0.05, -0.128), 0.002)
			k.pen(Color(0.01, 0.01, 0.01), 0.15).cloth(func(u: float, v: float) -> Vector3: var a := lerpf(0.5, PI - 0.5, u); var r := lerpf(0.098, 0.155, v); return Vector3(cos(a) * r, 0.012 - 0.03 * v, -sin(a) * r * 1.12), 10, 2)
		"lightbar":
			k.pen(BLACK, 0.4).box(Vector3(1.10, 0.035, 0.24), Vector3(0, 0.02, 0), 0.01); k.box(Vector3(0.20, 0.075, 0.25), Vector3(0, 0.055, 0), 0.02); for x: float in [-0.5, 0.5]: k.rod(Vector3(x, -0.06, 0), Vector3(x, 0.02, 0), 0.02)
			k.pen(Color(0.30, 0.012, 0.01), 0.08).box(Vector3(0.45, 0.075, 0.26), Vector3(-0.325, 0.06, 0), 0.03); k.pen(Color(0.01, 0.04, 0.32), 0.08).box(Vector3(0.45, 0.075, 0.26), Vector3(0.325, 0.06, 0), 0.03)
		"pole": k.pen(WOOD, 0.8).rod(Vector3(0, 0, 0), Vector3(0, 3.05, 0), 0.035, 0.028, 10); k.pen(Color(0.03, 0.03, 0.035), 0.5).turned([[0.24, 0.0], [0.24, 0.05], [0.06, 0.09], [0.0, 0.09]], Vector3.ZERO, 18)
	return k

# ---------------------------------------------------------------- music
## Neck along +X, strings towards -Z, middle of the body at the origin.
static func _guitar(k: CastKit) -> void:
	var out := []; for j in 28: var a := TAU * j / 28.0; var x := cos(a) * 0.245; var w := 0.195 if x < 0.0 else 0.145; w *= 1.0 - 0.27 * exp(-pow((x - 0.02) / 0.075, 2.0)); out.append(Vector2(x, sin(a) * w))
	for z: float in [-0.048, 0.048]:
		k.pen(Color(0.42, 0.20, 0.06) if z < 0.0 else Color(0.14, 0.05, 0.02), 0.22); var c := k._v(Vector3(0, 0, z), Vector3(0, 0, signf(z))); var f := k._p.size(); for q: Vector2 in out: k._v(Vector3(q.x, q.y, z), Vector3(0, 0, signf(z)))
		for j in 28: k._i.append_array([c, f + (j + 1) % 28, f + j] if z > 0.0 else [c, f + j, f + (j + 1) % 28])
	k.pen(Color(0.10, 0.035, 0.015), 0.25); var f := k._p.size()
	for z: float in [-0.048, 0.048]: for q: Vector2 in out: k._v(Vector3(q.x, q.y, z), Vector3(q.x, q.y * 1.4, 0).normalized())
	for j in 28: k._quad(f + j, f + (j + 1) % 28, f + 28 + (j + 1) % 28, f + 28 + j)
	k.pen(BLACK, 0.8).rod(Vector3(0.075, 0, -0.0485), Vector3(0.075, 0, -0.0495), 0.048, -1, 20); k.pen(Color(0.05, 0.02, 0.01), 0.5).box(Vector3(0.03, 0.17, 0.012), Vector3(-0.12, 0, -0.054), 0.003)
	k.box(Vector3(0.50, 0.052, 0.022), Vector3(0.42, 0, -0.052), 0.008); k.pen(Color(0.16, 0.06, 0.02), 0.35).box(Vector3(0.18, 0.07, 0.016), Vector3(0.74, 0, -0.043), 0.006, Vector3(0, 0.2, 0))
	k.pen(CHROME, 0.25, 1.0)
	for i in 6: k.rod(Vector3(-0.12, -0.02 + i * 0.008, -0.064), Vector3(0.68, -0.016 + i * 0.0064, -0.066), 0.0011, -1, 3, false); k.rod(Vector3(0.69 + (i % 3) * 0.04, 0.05 if i < 3 else -0.05, -0.04), Vector3(0.69 + (i % 3) * 0.04, 0.03 if i < 3 else -0.03, -0.04), 0.006)

static func _case(k: CastKit) -> void:                          # open on the ground, red lining, coins and a few notes
	k.pen(BLACK, 0.55).box(Vector3(1.02, 0.11, 0.40), Vector3(0, 0.06, 0), 0.03); k.pen(Color(0.22, 0.012, 0.02), 0.95).box(Vector3(0.96, 0.02, 0.34), Vector3(0, 0.112, 0), 0.008); k.pen(BLACK, 0.55).box(Vector3(1.02, 0.40, 0.09), Vector3(0, 0.27, -0.25), 0.03, Vector3(-0.25, 0, 0)); k.pen(Color(0.22, 0.012, 0.02), 0.95).box(Vector3(0.95, 0.33, 0.02), Vector3(0, 0.275, -0.205), 0.008, Vector3(-0.25, 0, 0))
	var r := seeded(9); for i in 26: k.pen(Color(0.42, 0.36, 0.25) if i % 3 else Color(0.35, 0.13, 0.05), 0.35, 1.0).box(Vector3(0.022, 0.003, 0.022), Vector3(r.randf_range(-0.4, 0.4), 0.124, r.randf_range(-0.13, 0.13)), 0.001, Vector3(0, r.randf() * 3.0, 0))
	for i in 7: k.pen(Color(0.24, 0.32, 0.20), 0.9).box(Vector3(0.15, 0.004, 0.065), Vector3(r.randf_range(-0.35, 0.35), 0.127 + i * 0.001, r.randf_range(-0.1, 0.1)), 0.001, Vector3(r.randf_range(-0.1, 0.1), r.randf() * 3.0, 0.08))

static func _sax(k: CastKit) -> void:                           # mouthpiece at the top, bell forward; origin at the middle of the body
	var gold := Color(0.62, 0.38, 0.09); k.pen(gold, 0.2, 1.0).tube([Vector3(0, 0.36, 0.06), Vector3(0, 0.40, -0.02), Vector3(0, 0.34, -0.06), Vector3(0, 0.0, -0.06), Vector3(0, -0.26, -0.06), Vector3(0, -0.35, -0.10), Vector3(0, -0.36, -0.17), Vector3(0, -0.28, -0.22), Vector3(0, -0.10, -0.23), Vector3(0, 0.02, -0.25), Vector3(0, 0.06, -0.27)], [0.010, 0.012, 0.015, 0.024, 0.033, 0.036, 0.038, 0.042, 0.052, 0.078, 0.105], 14, false)
	k.pen(BLACK, 0.3).rod(Vector3(0, 0.34, 0.12), Vector3(0, 0.36, 0.05), 0.012, 0.014)
	k.pen(gold, 0.25, 1.0); for i in 9: var y := 0.24 - i * 0.055; var a := 0.7 if i % 2 else -0.6; k.rod(Vector3(0, y, -0.06), Vector3(sin(a) * 0.045, y, -0.06 - cos(a) * 0.045), 0.012, 0.016, 8)
	for x: float in [-0.03, 0.03]: k.rod(Vector3(x, 0.26, -0.085), Vector3(x, -0.24, -0.09), 0.0035, -1, 5)

# ---------------------------------------------------------------- sand
## 14 x 7 m, net along local Z (across), so players stand at -X and +X. The net's threads are a second mesh (street.gd).
static func _court(k: CastKit) -> void:
	k.pen(Color(0.02, 0.10, 0.34), 0.8); for s: float in [-1.0, 1.0]: k.box(Vector3(14.05, 0.01, 0.055), Vector3(0, 0.02, 3.5 * s), 0.003); k.box(Vector3(0.055, 0.01, 7.05), Vector3(7.0 * s, 0.02, 0), 0.003)
	for s: float in [-1.0, 1.0]:
		k.pen(STEEL, 0.4, 0.6).rod(Vector3(0, 0, 4.25 * s), Vector3(0, 2.52, 4.25 * s), 0.045, -1, 12); k.pen(Color(0.62, 0.36, 0.02), 0.7).rod(Vector3(0, 0.05, 4.25 * s), Vector3(0, 1.85, 4.25 * s), 0.115, -1, 14); k.pen(BLACK, 0.8).rod(Vector3(0, 2.38, 4.25 * s), Vector3(0, 2.36, 3.9 * s), 0.006); k.rod(Vector3(0, 1.45, 4.25 * s), Vector3(0, 1.46, 3.9 * s), 0.006)
		k.pen(Color(0.66, 0.10, 0.04), 0.4).rod(Vector3(0, 1.42, 3.55 * s), Vector3(0, 3.2, 3.55 * s), 0.006)
		k.pen(Color(0.66, 0.44, 0.03), 0.8).box(Vector3(0.012, 1.0, 0.055), Vector3(0, 1.90, 3.55 * s), 0.003)
	k.pen(Color(0.66, 0.44, 0.03), 0.8, 0, 0, true, 0.1); for y: float in [2.37, 1.45]: k.cloth(func(u: float, v: float) -> Vector3: return Vector3(0.0, y + 0.035 - 0.07 * v - 0.05 * sin(PI * u), lerpf(-3.9, 3.9, u)), 16, 1)
	k.pen(WOOD, 0.8); for z: float in [0.0]: k.box(Vector3(2.4, 0.05, 0.30), Vector3(0, 0.44, 6.0), 0.008); for x: float in [-1.0, 1.0]: k.box(Vector3(0.06, 0.42, 0.28), Vector3(x, 0.21, 6.0), 0.006)
	k.pen(Color(0.03, 0.12, 0.30), 0.5).box(Vector3(0.6, 0.34, 0.36), Vector3(1.9, 0.19, 6.0), 0.03); k.pen(Color(0.66, 0.66, 0.64), 0.5).box(Vector3(0.62, 0.07, 0.38), Vector3(1.9, 0.39, 6.0), 0.02)
	k.pen(Color(0.55, 0.12, 0.10), 0.95).box(Vector3(0.9, 0.02, 0.5), Vector3(-0.6, 0.475, 6.0), 0.006); k.pen(Color(0.08, 0.09, 0.10), 0.9).ball(Vector3(-2.0, 0.17, 6.1), 0.2, 10, 0.8)

static func yoga_places() -> Array:                              # rows with the eye of a crowd: never quite in line
	var l := []; var r := seeded(11); for j in 3: for i in 4: l.append(Vector2((i - 1.5) * 2.3 + r.randf_range(-0.2, 0.2) + (0.8 if j % 2 else 0.0), (j - 1.6) * 1.7 + r.randf_range(-0.15, 0.15)))
	return l

static func _decks(k: CastKit) -> void:                         # table with players, lights on two poles, mat
	k.pen(BLACK, 0.95, 0, 0, true, 0.1).box(Vector3(2.2, 0.92, 0.75), Vector3(0, 0.46, 0), 0.02); k.pen(Color(0.04, 0.04, 0.045), 0.35, 0.4); for x: float in [-0.55, 0.55]: k.box(Vector3(0.40, 0.07, 0.42), Vector3(x, 0.96, 0), 0.012); k.pen(Color(0.12, 0.12, 0.13), 0.25, 0.9).turned([[0.15, 0.0], [0.145, 0.018], [0.0, 0.02]], Vector3(x, 0.995, 0.04), 20); k.pen(Color(0.04, 0.04, 0.045), 0.35, 0.4)
	k.box(Vector3(0.34, 0.09, 0.40), Vector3(0, 0.97, 0), 0.01); k.pen(Color(0.15, 0.7, 1.0), 0.3, 0, 220.0, false); for i in 8: k.box(Vector3(0.012, 0.01, 0.012), Vector3(-0.12 + (i % 4) * 0.08, 1.02, -0.08 + (i / 4) * 0.1), 0.002)
	for s: float in [-1.0, 1.0]:
		k.pen(BLACK, 0.5, 0.4).rod(Vector3(1.9 * s, 0, -0.6), Vector3(1.9 * s, 2.9, -0.6), 0.025); for a in 3: k.rod(Vector3(1.9 * s, 0.7, -0.6), Vector3(1.9 * s + 0.6 * cos(a * 2.094), 0.02, -0.6 + 0.6 * sin(a * 2.094)), 0.016)
		for i in 3: var x := 1.9 * s + (i - 1) * 0.30; k.pen(BLACK, 0.5, 0.4).rod(Vector3(x, 2.86, -0.72), Vector3(x, 2.74, -0.50), 0.075, 0.085, 14); k.pen([Color(1.0, 0.12, 0.45), Color(0.15, 0.45, 1.0), Color(1.0, 0.50, 0.12)][i], 0.3, 0, 2600.0).rod(Vector3(x, 2.742, -0.504), Vector3(x, 2.738, -0.496), 0.074, 0.074, 14)
		k.pen(BLACK, 0.5, 0.4).rod(Vector3(1.5 * s, 2.9, -0.6), Vector3(2.3 * s, 2.9, -0.6), 0.02)

static func _arch(k: CastKit) -> void:                          # four posts, draped linen, flowers at the corners, runner, petals
	var r := seeded(21); k.pen(Color(0.38, 0.28, 0.17), 0.75)
	for x: float in [-1.15, 1.15]: for z: float in [-0.7, 0.7]: k.rod(Vector3(x, 0, z), Vector3(x, 2.45, z), 0.038, 0.034, 9)
	for z: float in [-0.7, 0.7]: k.rod(Vector3(-1.3, 2.42, z), Vector3(1.3, 2.42, z), 0.034, -1, 9)
	for x: float in [-1.15, 1.15]: k.rod(Vector3(x, 2.40, -0.85), Vector3(x, 2.40, 0.85), 0.032, -1, 9)
	k.pen(Color(0.74, 0.72, 0.67), 0.85, 0, 0, true, 0.9).cloth(func(u: float, v: float) -> Vector3: return Vector3(lerpf(-1.18, 1.18, u), 2.47 - 0.30 * sin(PI * u) * (0.8 + 0.2 * sin(v * 9.0)), lerpf(0.78, -0.78, v)), 18, 7, func(u: float, _v: float) -> float: return sin(PI * u))
	for x: float in [-1.0, 1.0]: k.cloth(func(u: float, v: float) -> Vector3: var g := lerpf(1.0, 0.45, smoothstep(0.0, 0.62, v)) if v < 0.62 else lerpf(0.45, 0.8, (v - 0.62) / 0.38); return Vector3(x * (1.17 + 0.05 * sin(u * 26.0)), lerpf(2.45, 0.02, v), 0.70 + (u - 0.5) * 0.62 * g), 22, 10, func(_u: float, v: float) -> float: return 0.15 + v * 0.85)
	for q: Array in [[Vector3(-1.08, 2.40, 0.76), 60, 0.27], [Vector3(1.12, 2.38, 0.76), 34, 0.19], [Vector3(-1.15, 1.42, 0.80), 16, 0.10], [Vector3(-0.45, 2.45, 0.78), 26, 0.24]]:
		for i in int(q[1]):
			var o := Vector3(r.randfn(0, 0.5), r.randfn(0, 0.36), r.randfn(0, 0.3)) * float(q[2]); var p: Vector3 = q[0] + o
			if i % 3 == 2: k.pen(Color(0.05, 0.11, 0.035), 0.7, 0, 0, true, 0.1).ball(p, r.randf_range(0.08, 0.13), 6, 0.35)
			else: k.pen([Color(0.72, 0.68, 0.60), Color(0.62, 0.28, 0.27), Color(0.70, 0.48, 0.38), Color(0.74, 0.72, 0.68)][r.randi() % 4], 0.8).ball(p, r.randf_range(0.055, 0.10), 6, 0.8)
	k.pen(Color(0.70, 0.68, 0.62), 0.95).box(Vector3(1.2, 0.012, 7.4), Vector3(0, 0.012, 4.6), 0.004)
	for i in 150: var s := -1.0 if r.randf() < 0.5 else 1.0; k.pen(Color(0.70, 0.50, 0.46) if i % 2 else Color(0.74, 0.70, 0.66), 0.9).box(Vector3(0.05, 0.004, 0.04), Vector3(s * r.randf_range(0.35, 0.75), 0.024, r.randf_range(1.2, 8.2)), 0.001, Vector3(0, r.randf() * 3.0, 0))

static func wedding_seats() -> Array:                           # [x, z] of the chairs, front row first
	var l := []; for j in 4: for i in 6: l.append(Vector2((1.05 + (i % 3) * 0.58) * (-1.0 if i < 3 else 1.0), 3.1 + j * 1.05))
	return l
static func _chairs(k: CastKit) -> void:                        # white folding chairs, backs away from the arch
	for q: Vector2 in wedding_seats():
		k.at = Transform3D(Basis.IDENTITY, Vector3(q.x, 0, q.y)); k.pen(Color(0.70, 0.69, 0.66), 0.45); k.box(Vector3(0.42, 0.025, 0.40), Vector3(0, 0.45, 0), 0.008)
		for x: float in [-0.21, 0.21]: k.rod(Vector3(x, 0, -0.22), Vector3(x, 0.92, 0.24), 0.012, -1, 6); k.rod(Vector3(x * 0.92, 0, 0.24), Vector3(x * 0.92, 0.46, -0.16), 0.012, -1, 6)
		for y: float in [0.88, 0.72]: k.box(Vector3(0.42, 0.075, 0.014), Vector3(0, y, 0.215 if y > 0.8 else 0.14), 0.004)
	k.at = Transform3D.IDENTITY

# ---------------------------------------------------------------- film
static func _stand(k: CastKit, h: float) -> void:
	k.pen(Color(0.10, 0.10, 0.11), 0.35, 0.7).rod(Vector3(0, 0.5, 0), Vector3(0, h * 0.62, 0), 0.020); k.pen(CHROME, 0.25, 0.9).rod(Vector3(0, h * 0.62, 0), Vector3(0, h, 0), 0.014); k.pen(Color(0.10, 0.10, 0.11), 0.35, 0.7)
	for a in 3: var d := Vector3(cos(a * 2.094 + 0.5), 0, sin(a * 2.094 + 0.5)); k.rod(Vector3(0, 0.95, 0), d * 0.62 + Vector3(0, 0.02, 0), 0.012); k.rod(Vector3(0, 0.42, 0), d * 0.33 + Vector3(0, 0.46, 0), 0.008)
	k.pen(Color(0.10, 0.075, 0.04), 0.95).box(Vector3(0.30, 0.11, 0.22), Vector3(cos(0.5) * 0.42, 0.10, sin(0.5) * 0.42), 0.04)       # sandbag
static func _softbox(k: CastKit) -> void:                       # looks along -Z, a little down
	k.at = Transform3D(Basis(Vector3.RIGHT, -0.28), Vector3(0, 2.55, 0)); k.pen(BLACK, 0.9); k.box(Vector3(0.2, 0.2, 0.26), Vector3(0, 0, 0.12), 0.02)
	for i in 4:
		var a := Basis(Vector3.BACK, i * PI / 2.0); var w := 0.62 if i % 2 == 0 else 0.46; var hh := 0.46 if i % 2 == 0 else 0.62
		k.cloth(func(u: float, v: float) -> Vector3: return a * Vector3(lerpf(-0.1, 0.1, u) * lerpf(1.0, w / 0.1, v), lerpf(0.1, hh, v), lerpf(0.0, -0.52, v)), 4, 3)
	k.pen(Color(1.0, 0.94, 0.86), 0.9, 0, 5200.0, false).box(Vector3(1.20, 0.88, 0.012), Vector3(0, 0, -0.53), 0.004); k.at = Transform3D.IDENTITY
static func _fresnel(k: CastKit) -> void:
	k.at = Transform3D(Basis(Vector3.RIGHT, -0.35), Vector3(0, 2.95, 0)); k.pen(Color(0.05, 0.05, 0.055), 0.5, 0.4).rod(Vector3(0, 0, 0.24), Vector3(0, 0, -0.16), 0.19, 0.21, 18); for i in 5: k.box(Vector3(0.30, 0.012, 0.05), Vector3(0, 0.205, -0.08 + i * 0.07), 0.003)
	k.pen(Color(0.85, 0.93, 1.0), 0.15, 0, 9000.0, false).turned([[0.0, -0.02], [0.19, 0.0], [0.0, 0.04]], Vector3(0, 0, -0.165), 18, Vector3(-PI / 2, 0, 0)); k.pen(BLACK, 0.7)
	for q: Array in [[Vector3(0, 0.33, -0.30), Vector3(0.7, 0, 0)], [Vector3(0, -0.33, -0.30), Vector3(-0.7, 0, 0)], ]: k.box(Vector3(0.42, 0.012, 0.30), q[0], 0.002, q[1])
	for s: float in [-1.0, 1.0]: k.box(Vector3(0.012, 0.42, 0.30), Vector3(0.33 * s, 0, -0.30), 0.002, Vector3(0, -0.7 * s, 0))
	k.at = Transform3D.IDENTITY
static func _camera(k: CastKit) -> void:                        # on its tripod, looks along -Z, lens at 1.45 m
	k.pen(BLACK, 0.45, 0.2).box(Vector3(0.15, 0.18, 0.30), Vector3(0, 1.45, 0), 0.015); k.box(Vector3(0.11, 0.14, 0.14), Vector3(0, 1.44, 0.22), 0.012); k.rod(Vector3(0, 1.45, -0.14), Vector3(0, 1.45, -0.42), 0.055, 0.060, 18); k.pen(STEEL, 0.4, 0.7); for z: float in [-0.22, -0.32]: k.rod(Vector3(0, 1.45, z), Vector3(0, 1.45, z - 0.02), 0.066, -1, 18)
	k.pen(BLACK, 0.7); k.box(Vector3(0.24, 0.19, 0.10), Vector3(0, 1.45, -0.48), 0.008); k.box(Vector3(0.30, 0.01, 0.16), Vector3(0, 1.58, -0.55), 0.002, Vector3(0.35, 0, 0)); k.pen(Color(0.02, 0.03, 0.05), 0.04).box(Vector3(0.19, 0.14, 0.01), Vector3(0, 1.45, -0.532), 0.002)
	k.pen(BLACK, 0.5).box(Vector3(0.16, 0.10, 0.02), Vector3(-0.17, 1.60, -0.02), 0.006, Vector3(-0.2, 0.3, 0)); k.pen(Color(0.25, 0.4, 0.5), 0.2, 0, 90.0, false).box(Vector3(0.145, 0.085, 0.004), Vector3(-0.167, 1.602, -0.008), 0.001, Vector3(-0.2, 0.3, 0)); k.pen(BLACK, 0.5, 0.3).tube([Vector3(0, 1.545, 0.12), Vector3(0, 1.62, 0.10), Vector3(0, 1.62, -0.10), Vector3(0, 1.545, -0.12)], [0.012, 0.014, 0.014, 0.012], 7)
	k.box(Vector3(0.12, 0.09, 0.16), Vector3(0, 1.30, 0), 0.015); k.rod(Vector3(0.06, 1.29, 0.05), Vector3(0.20, 1.12, 0.48), 0.012); k.turned([[0.09, 1.17], [0.10, 1.20], [0.06, 1.25]], Vector3.ZERO, 14); k.pen(Color(0.16, 0.16, 0.17), 0.35, 0.8)
	for a in 3: var d := Vector3(cos(a * 2.094 + 0.52), 0, sin(a * 2.094 + 0.52)); for s: float in [-0.03, 0.03]: var o := Vector3(-d.z, 0, d.x) * s; k.rod(d * 0.06 + o + Vector3(0, 1.18, 0), d * 0.60 + o * 0.6 + Vector3(0, 0.03, 0), 0.013, 0.011, 7)

# ---------------------------------------------------------------- trade
## Step van with a kitchen: front -Z, serves to +X. 6.9 m long, 2.2 m wide, 3.0 m high.
static func _truck(k: CastKit, look: int) -> void:
	var body: Color = [Color(0.03, 0.27, 0.28), Color(0.60, 0.17, 0.08), Color(0.58, 0.50, 0.34)][look]; var band: Color = [Color(0.66, 0.62, 0.52), Color(0.66, 0.44, 0.10), Color(0.02, 0.10, 0.18)][look]; var y0 := 0.62; var y1 := 2.92; var W := 1.09
	# walls with the window left open on the right (z -1.35 to 1.45, y 1.62 to 2.45)
	k.pen(body, 0.3); k.box(Vector3(0.05, y1 - y0, 5.3), Vector3(-W, (y0 + y1) * 0.5, 0.75), 0.02); k.box(Vector3(2.2, y1 - y0, 0.05), Vector3(0, (y0 + y1) * 0.5, 3.38), 0.02)
	k.box(Vector3(0.05, 1.62 - y0, 5.3), Vector3(W, (y0 + 1.62) * 0.5, 0.75), 0.015); k.box(Vector3(0.05, y1 - 2.45, 5.3), Vector3(W, (2.45 + y1) * 0.5, 0.75), 0.015); k.box(Vector3(0.05, 0.86, 0.55), Vector3(W, 2.035, -1.62), 0.01); k.box(Vector3(0.05, 0.86, 1.95), Vector3(W, 2.035, 2.42), 0.01)
	k.pen(Color(0.62, 0.62, 0.60), 0.4); k.box(Vector3(2.24, 0.07, 5.6), Vector3(0, y1 + 0.02, 0.62), 0.03); k.pen(band, 0.32); k.box(Vector3(0.012, 0.16, 5.28), Vector3(W + 0.027, 1.02, 0.75), 0.003); k.box(Vector3(0.012, 0.16, 5.28), Vector3(-W - 0.027, 1.02, 0.75), 0.003); k.box(Vector3(2.1, 0.16, 0.012), Vector3(0, 1.02, 3.408), 0.003)
	for s: float in [-1.0, 1.0]: k.cloth(func(u: float, v: float) -> Vector3: var a := u if s > 0.0 else 1.0 - u; return Vector3(s * (W + 0.029), lerpf(1.13, 1.24 + 0.16 * sin(a * 15.0 + 0.6), v), lerpf(3.36, -1.88, a)), 56, 1)      # painted wave above the band
	# cab: slanted screen, short nose
	k.pen(body, 0.3); k.box(Vector3(2.14, 0.95, 1.35), Vector3(0, 1.06, -2.45), 0.10); k.box(Vector3(2.12, 0.30, 1.15), Vector3(0, 2.78, -2.36), 0.09); for s: float in [-1.0, 1.0]: k.rod(Vector3(s * 1.0, 1.50, -3.04), Vector3(s * 1.0, 2.70, -2.80), 0.055, 0.05); k.box(Vector3(0.05, 1.25, 0.10), Vector3(s * 1.045, 2.10, -1.90), 0.02)
	k.pen(Color(0.012, 0.016, 0.018), 0.06); k.box(Vector3(1.90, 1.20, 0.02), Vector3(0, 2.10, -2.92), 0.004, Vector3(-0.196, 0, 0)); for s: float in [-1.0, 1.0]: k.box(Vector3(0.02, 0.86, 0.86), Vector3(s * 1.045, 2.12, -2.38), 0.004)
	k.pen(BLACK, 0.6); k.box(Vector3(1.3, 0.34, 0.04), Vector3(0, 1.10, -3.125), 0.01); k.pen(CHROME, 0.25, 0.9); for i in 5: k.box(Vector3(1.26, 0.022, 0.03), Vector3(0, 0.98 + i * 0.06, -3.145), 0.004); k.box(Vector3(2.2, 0.17, 0.16), Vector3(0, 0.56, -3.16), 0.04); k.box(Vector3(2.2, 0.15, 0.12), Vector3(0, 0.56, 3.50), 0.03)
	for s: float in [-1.0, 1.0]: k.pen(CHROME, 0.2, 0.9).rod(Vector3(s * 0.84, 1.10, -3.11), Vector3(s * 0.84, 1.10, -3.16), 0.125, -1, 18); k.pen(Color(0.55, 0.57, 0.58), 0.08).rod(Vector3(s * 0.84, 1.10, -3.15), Vector3(s * 0.84, 1.10, -3.17), 0.10, -1, 18); k.pen(Color(0.5, 0.14, 0.01), 0.2).box(Vector3(0.16, 0.07, 0.03), Vector3(s * 0.90, 0.88, -3.13), 0.008); k.pen(Color(0.35, 0.01, 0.01), 0.2).box(Vector3(0.12, 0.26, 0.03), Vector3(s * 0.98, 1.20, 3.41), 0.01); k.pen(BLACK, 0.4).box(Vector3(0.10, 0.36, 0.22), Vector3(s * 1.30, 2.05, -2.78), 0.03); k.rod(Vector3(s * 1.05, 2.25, -2.72), Vector3(s * 1.28, 2.2, -2.78), 0.012)
	# running gear
	k.pen(BLACK, 0.9).box(Vector3(1.9, 0.34, 6.1), Vector3(0, 0.50, 0.1), 0.02)
	for z: float in [-2.42, 1.95]:
		for s: float in [-1.0, 1.0]: k.pen(RUBBER, 0.85).turned([[0.23, -0.12], [0.36, -0.12], [0.385, -0.08], [0.385, 0.08], [0.36, 0.12], [0.23, 0.12]], Vector3(s * 0.95, 0.385, z), 26, Vector3(0, 0, PI / 2)); k.pen(Color(0.45, 0.45, 0.46), 0.35, 0.8).turned([[0.24, 0.05], [0.17, 0.07], [0.15, 0.02], [0.07, 0.03], [0.065, 0.10], [0.0, 0.11]], Vector3(s * 0.95, 0.385, z), 20, Vector3(0, 0, -s * PI / 2)); k.pen(Color(0.006, 0.006, 0.006), 0.95).cloth(func(u: float, v: float) -> Vector3: var a := lerpf(0.47, PI - 0.47, u); return Vector3(s * (W + 0.0275), 0.40 + maxf(sin(a) * 0.48 * v, 0.215), z + cos(a) * 0.48 * v), 16, 1)
	# kitchen behind the window: lit from inside, hood, shelves, jars, till
	k.pen(Color(0.55, 0.52, 0.46), 0.6, 0, 26.0, false).box(Vector3(0.02, 1.5, 4.6), Vector3(-1.05, 2.05, 0.7), 0.004); k.pen(Color(1.0, 0.86, 0.66), 0.5, 0, 900.0, false).box(Vector3(0.14, 0.03, 2.2), Vector3(0.1, 2.86, 0.05), 0.006); k.pen(Color(0.40, 0.36, 0.30), 0.5, 0, 12.0, false).box(Vector3(2.0, 0.02, 4.8), Vector3(0, 0.74, 0.7), 0.004)
	k.pen(STEEL, 0.3, 0.9).box(Vector3(0.6, 0.35, 1.5), Vector3(-0.72, 2.55, 0.5), 0.02); k.box(Vector3(0.6, 0.85, 3.2), Vector3(-0.74, 1.18, 0.6), 0.01); var r := seeded(40 + look)
	for i in 14: k.pen([Color(0.45, 0.06, 0.03), Color(0.55, 0.38, 0.06), Color(0.08, 0.20, 0.05), Color(0.55, 0.52, 0.46)][r.randi() % 4], 0.35, 0, 6.0, false).rod(Vector3(-0.92, 2.02, -1.2 + i * 0.2), Vector3(-0.92, 2.02 + r.randf_range(0.10, 0.2), -1.2 + i * 0.2), 0.042, 0.038, 9)
	k.pen(WOOD, 0.6).box(Vector3(0.16, 0.02, 3.0), Vector3(-0.93, 2.01, 0.1), 0.004); k.pen(BLACK, 0.4).box(Vector3(0.18, 0.2, 0.26), Vector3(0.86, 1.74, 1.1), 0.02)
	# counter, hatch on its struts, awning edge, menu, lines instead of words
	k.pen(STEEL, 0.28, 0.9).box(Vector3(0.42, 0.03, 2.85), Vector3(W + 0.18, 1.61, 0.05), 0.008); k.pen(Color(0.62, 0.62, 0.60), 0.35).box(Vector3(0.95, 0.04, 2.85), Vector3(W + 0.45, 2.64, 0.05), 0.01, Vector3(0, 0, 0.22)); k.pen(STEEL, 0.3, 0.9); for z: float in [-1.25, 1.35]: k.rod(Vector3(W + 0.02, 1.98, z), Vector3(W + 0.72, 2.66, z), 0.012)
	for i in 10: k.pen(band if i % 2 else body, 0.8, 0, 0, true, 0.25).cloth(func(u: float, v: float) -> Vector3: var z := lerpf(1.475, -1.375, (i + u) / 10.0); return Vector3(W + 0.91 + 0.02 * v, 2.76 - v * (0.24 + 0.05 * sin(PI * u)), z), 4, 2, func(_u: float, v: float) -> float: return v)
	k.pen(Color(0.018, 0.022, 0.02), 0.8).box(Vector3(0.02, 0.78, 1.15), Vector3(W + 0.036, 2.04, 2.42), 0.006)
	for i in 9: k.pen([Color(0.62, 0.60, 0.54), Color(0.62, 0.42, 0.08)][int(i % 4 == 0)], 0.8, 0, 14.0).box(Vector3(0.004, 0.022 if i % 4 else 0.045, (0.42 if i % 4 else 0.62) * r.randf_range(0.7, 1.0)), Vector3(W + 0.049, 2.36 - i * 0.076, 2.72 - r.randf_range(0.0, 0.05)), 0.001); if i % 4: k.box(Vector3(0.004, 0.022, 0.10), Vector3(W + 0.049, 2.36 - i * 0.076, 2.02), 0.001)
	# on the roof and the tow bar
	k.pen(STEEL, 0.4, 0.7).box(Vector3(0.7, 0.24, 0.8), Vector3(-0.2, y1 + 0.17, 2.2), 0.03); k.turned([[0.16, 0.0], [0.16, 0.18], [0.22, 0.20], [0.20, 0.30], [0.0, 0.32]], Vector3(-0.6, y1 + 0.04, 0.4), 16); k.pen(Color(0.55, 0.55, 0.53), 0.4).turned([[0.13, 0.0], [0.15, 0.04], [0.15, 0.36], [0.06, 0.44], [0.0, 0.45]], Vector3(0.5, 0.62, 3.66), 14); k.pen(Color(0.40, 0.03, 0.02), 0.45).box(Vector3(0.62, 0.42, 0.42), Vector3(-0.4, 0.85, 3.70), 0.03)
	for q: Array in [[2.0, Color(0.55, 0.12, 0.05)], [2.12, Color(0.62, 0.45, 0.06)]]: k.pen(q[1], 0.35).turned([[0.028, 0.0], [0.028, 0.12], [0.008, 0.16], [0.0, 0.18]], Vector3(W + 0.28, 1.625, float(q[0]) - 1.2), 9)

## Five tents along the way: 3 x 3 m each, tables with fruit, bread, plants, cloth.
static func _market(k: CastKit) -> void:
	var r := seeded(61); var top := [Color(0.68, 0.67, 0.63), Color(0.66, 0.65, 0.62), Color(0.03, 0.16, 0.24), Color(0.67, 0.66, 0.62), Color(0.42, 0.05, 0.03)]
	for t in 5:
		var o := Vector3((t - 2) * 3.35 + r.randf_range(-0.1, 0.1), 0, r.randf_range(-0.15, 0.15)); k.at = Transform3D(Basis(Vector3.UP, r.randf_range(-0.03, 0.03)), o)
		k.pen(Color(0.52, 0.52, 0.52), 0.4, 0.5); for x: float in [-1.45, 1.45]: for z: float in [-1.45, 1.45]: k.box(Vector3(0.045, 2.2, 0.045), Vector3(x, 1.1, z), 0.006)
		var c: Color = top[t]; k.pen(c, 0.85, 0, 0, true, 0.35)
		for i in 4: var b := Basis(Vector3.UP, i * PI / 2.0); k.cloth(func(u: float, v: float) -> Vector3: var h := lerpf(1.5, 0.0, v); return b * Vector3(lerpf(-h, h, u), 2.18 + 0.95 * pow(v, 1.15) - 0.05 * sin(PI * u) * (1.0 - v), h), 8, 5); k.cloth(func(u: float, v: float) -> Vector3: return b * Vector3(lerpf(-1.5, 1.5, u), lerpf(1.94, 2.18, v) - 0.03 * absf(sin(u * 5.0 * PI)) * (1.0 - v), 1.505), 20, 1, func(_u: float, v: float) -> float: return 1.0 - v)
		k.pen([Color(0.62, 0.60, 0.54), Color(0.05, 0.12, 0.06), Color(0.60, 0.58, 0.52), Color(0.30, 0.16, 0.06), Color(0.62, 0.60, 0.55)][t], 0.95, 0, 0, true, 0.2); k.box(Vector3(2.5, 0.03, 0.8), Vector3(0, 0.78, 1.05), 0.006); k.cloth(func(u: float, v: float) -> Vector3: return Vector3(lerpf(-1.25, 1.25, u), lerpf(0.10, 0.79, v), 1.455 + 0.02 * sin(u * 40.0) * (1.0 - v)), 30, 2, func(_u: float, v: float) -> float: return 1.0 - v)
		for i in 5:
			var x := -1.0 + i * 0.5; var goods: Color = [Color(0.62, 0.20, 0.01), Color(0.45, 0.02, 0.015), Color(0.62, 0.47, 0.03), Color(0.10, 0.22, 0.03), Color(0.35, 0.17, 0.06), Color(0.50, 0.12, 0.20)][(t * 2 + i) % 6]; k.pen(WOOD * 1.8, 0.85).box(Vector3(0.44, 0.10, 0.5), Vector3(x, 0.86, 1.1), 0.006, Vector3(0.22, 0, 0)); k.pen(goods, 0.4 if t < 3 else 0.8)
			for q in 15: k.ball(Vector3(x - 0.15 + (q % 4) * 0.10 + r.randf_range(-0.015, 0.015), 0.945 + r.randf_range(0.0, 0.035) - 0.045 * (q / 4 - 1.5), 0.96 + (q / 4) * 0.105), r.randf_range(0.042, 0.055), 7)
		k.pen(Color(0.03, 0.05, 0.12) if t % 2 else Color(0.05, 0.05, 0.05), 0.8); for i in 3: k.box(Vector3(0.5, 0.32, 0.38), Vector3(-0.9 + i * 0.75, 0.17 if i < 2 else 0.5, -0.9), 0.02, Vector3(0, r.randf_range(-0.2, 0.2), 0))
	k.at = Transform3D.IDENTITY
