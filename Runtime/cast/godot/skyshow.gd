class_name CastSkyShow extends Node3D
## Lights in the sky: fireworks, a drone show, beams, meteors, a rocket far away, lightning. Everything is a function of time.
var kind := ""; var out := Vector3.FORWARD; var pts: CastFx.Points; var rng := RandomNumberGenerator.new(); var at := Vector3.ZERO; var beams: Array = []; var flash: DirectionalLight3D; var big := false; var far := 1000.0; var many := false; var party := false; var heavens: CastHeavens
const COLOURS := [Color(1.0, 0.55, 0.16), Color(1.0, 0.12, 0.06), Color(0.20, 0.85, 0.30), Color(0.25, 0.45, 1.0), Color(0.95, 0.85, 0.70), Color(0.85, 0.20, 0.75)]

func start(s: Dictionary, dir: Vector3, c: Dictionary) -> void:
	kind = s.f; var ahead: Vector2 = c.get("look", c.fwd); out = Vector3(ahead.x, 0, ahead.y).rotated(Vector3.UP, -clampf(float(s.e.bearing), -0.6, 0.6) * 0.22);      # in the slot of sky above the street
	if dir == Vector3.ZERO: return
	heavens = get_tree().get_first_node_in_group("heavens")
	rng.seed = int(s.e.seed); big = s.get("big", false); many = s.get("many", false); party = s.get("wish", false); var r = float(s.e.distance)
	match kind:
		"fireworks":
			at = Vector3(c.x, c.y, c.z) + out * clampf(r, 900.0, 2000.0); far = clampf(r, 900.0, 2000.0); if heavens: heavens.works.fire(at, out.cross(Vector3.UP), 62.0, 58.0)
		"drones": at = Vector3(c.x, 0, c.z) + out * clampf(r, 700.0, 1400.0); far = (at - Vector3(c.x, 0, c.z)).length(); pts = CastFx.Points.new(FLEET); add_child(pts)
		"beam":
			at = Vector3(c.x, 20, c.z) + out * clampf(r, 400.0, 1600.0)
			for k in 2: var b := CastFx.beam(1500.0, 3.0, 75.0, Color(0.75, 0.85, 1.0, 0.07)); add_child(b); beams.append(b)
		"meteor": pts = CastFx.Points.new(24 * (6 if many else 1)); add_child(pts)
		"moon":
			var m := MeshInstance3D.new(); var b := SphereMesh.new(); b.radius = 330.0; b.height = 660.0; m.mesh = b; var t := StandardMaterial3D.new(); var n := NoiseTexture2D.new(); var f := FastNoiseLite.new(); f.noise_type = FastNoiseLite.TYPE_CELLULAR; f.frequency = 0.02; f.fractal_octaves = 4; n.noise = f; n.seamless = true; t.albedo_texture = n; t.albedo_color = Color(0.85, 0.72, 0.62); t.roughness = 1.0; t.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; t.disable_fog = true; m.material_override = t; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(m); beams.append(m)
		"rainbow": pass
		"glow", "trail": pts = CastFx.Points.new(60); add_child(pts)
		"shaft": for i in 3: var b := CastFx.beam(1600.0, 26.0, 120.0, Color(1.0, 0.86, 0.62, 0.10)); add_child(b); beams.append(b)
		"aurora":
			for i in 4: var m := MeshInstance3D.new(); var q := PlaneMesh.new(); q.orientation = PlaneMesh.FACE_Z; q.size = Vector2(9000, 1700); q.subdivide_width = 96; m.mesh = q; var t := ShaderMaterial.new(); t.shader = load("res://cast/shaders/aurora.gdshader"); t.set_shader_parameter("seed", float(i) * 3.7); t.set_shader_parameter("crown", s.get("crown", false)); m.material_override = t; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.custom_aabb = AABB(Vector3.ONE * -9000.0, Vector3.ONE * 18000.0); add_child(m); beams.append(m)
		"alpen": flash = DirectionalLight3D.new(); flash.light_color = Color(1.0, 0.36, 0.26); flash.light_energy = 0.0; flash.shadow_enabled = false; add_child(flash)
		"rocket": pts = CastFx.Points.new(60); add_child(pts)
		"lightning": pass

func run(t: float, _delta: float, c: Dictionary, _ev: Node3D) -> bool:
	var o := Vector3(c.origin[0], c.origin[1], c.origin[2]); return call("_" + kind, t, c, o)

## A show keeps its distance while we drive towards it: at 90 km/h it would stand over our heads, out of the picture, within half a minute.
func _keep(c: Dictionary) -> void:
	var v := at - Vector3(c.x, at.y, c.z); if v.length() < far * 0.85: at = Vector3(c.x, at.y, c.z) + v.normalized() * far * 0.85

## Fireworks of other places (Miami's public ones run by the calendar in heavens.gd) and private ones: the display itself is drawn there.
func _fireworks(t: float, c: Dictionary, _o: Vector3) -> bool:
	_keep(c); if heavens and not heavens.works.own.is_empty(): heavens.works.own[0].at = at
	return heavens != null and t < 62.0

## Own figures for the drones as strokes: [[colour, points ...], ...], metres, middle of the picture at 0, 0.
static func _figure(n: int) -> Array:
	var out := []; var curve := func(a: Vector2, b: Vector2, c: Vector2, col: int) -> void: var l := [col]; out.append(l); for k in 13: var u := k / 12.0; l.append(a * (1 - u) * (1 - u) + b * 2.0 * u * (1 - u) + c * u * u)
	var ring := func(m: Vector2, r: float, col: int, from := 0.0, to := TAU) -> void: var l := [col]; out.append(l); for k in 33: var a := lerpf(from, to, k / 32.0); l.append(m + Vector2(cos(a), sin(a)) * r)
	match n % 5:
		0:                                                        # palm
			curve.call(Vector2(-8, -52), Vector2(-4, -14), Vector2(8, 16), 1); curve.call(Vector2(-3, -52), Vector2(1, -14), Vector2(11, 15), 1)
			for f: Array in [[-46, 6, -20, 44], [-38, 34, -14, 48], [-12, 52, -4, 40], [30, 54, 18, 42], [54, 32, 34, 48], [56, 2, 44, 42], [32, -10, 34, 26], [-24, -8, -18, 26]]: curve.call(Vector2(9, 17), Vector2(f[2], f[3]), Vector2(f[0], f[1]), 2)
			curve.call(Vector2(-50, -50), Vector2(0, -56), Vector2(50, -50), 0)
		1:                                                        # sun over the sea
			ring.call(Vector2(0, 0), 26.0, 0, 0.0, PI); ring.call(Vector2(0, 0), 19.0, 0, 0.0, PI)
			for k in 7: var a := PI * (k + 0.5) / 7.0; out.append([4, Vector2(cos(a), sin(a)) * 34.0, Vector2(cos(a), sin(a)) * 50.0])
			for k in 3: var l := [3]; out.append(l); for u in 25: var x := -60.0 + u * 5.0; l.append(Vector2(x, -9.0 - k * 13.0 + 4.0 * sin(x * 0.16 + k * 1.4)))
		2:                                                        # flamingo
			curve.call(Vector2(-34, 4), Vector2(-10, 30), Vector2(18, 8), 5); curve.call(Vector2(-34, 4), Vector2(-6, -16), Vector2(18, 8), 5); curve.call(Vector2(16, 8), Vector2(44, 26), Vector2(20, 40), 5); curve.call(Vector2(20, 40), Vector2(4, 54), Vector2(18, 60), 5)
			curve.call(Vector2(18, 60), Vector2(34, 62), Vector2(34, 50), 5); curve.call(Vector2(34, 50), Vector2(35, 44), Vector2(29, 41), 4); out.append([1, Vector2(-4, -6), Vector2(-2, -34), Vector2(-4, -58), Vector2(6, -58)]); out.append([1, Vector2(4, -4), Vector2(22, -26), Vector2(-1, -32)]); curve.call(Vector2(-24, 6), Vector2(-4, 16), Vector2(8, 6), 5)
		3:                                                        # leaping dolphin
			curve.call(Vector2(-50, -20), Vector2(-14, 46), Vector2(44, 6), 3); curve.call(Vector2(-50, -20), Vector2(-14, 18), Vector2(28, 0), 3); curve.call(Vector2(28, 0), Vector2(36, -4), Vector2(56, -4), 4); curve.call(Vector2(56, -4), Vector2(48, 4), Vector2(42, 8), 4)
			out.append([3, Vector2(-14, 22), Vector2(-22, 40), Vector2(-2, 24)]); out.append([3, Vector2(-50, -20), Vector2(-66, -18), Vector2(-54, -26), Vector2(-52, -42), Vector2(-48, -22)]); out.append([3, Vector2(10, 8), Vector2(2, -10), Vector2(18, 4)]); var l := [2]; out.append(l); for u in 25: var x := -62.0 + u * 5.2; l.append(Vector2(x, -44.0 + 5.0 * sin(x * 0.17)))
		4:                                                        # sailing boat
			out.append([4, Vector2(-40, -22), Vector2(44, -22), Vector2(30, -38), Vector2(-28, -38), Vector2(-40, -22)]); out.append([1, Vector2(0, -22), Vector2(0, 58)]); out.append([0, Vector2(4, 54), Vector2(40, -14), Vector2(4, -14), Vector2(4, 54)]); out.append([5, Vector2(-4, 48), Vector2(-32, -14), Vector2(-4, -14), Vector2(-4, 48)]); var l := [3]; out.append(l); for u in 25: var x := -62.0 + u * 5.2; l.append(Vector2(x, -48.0 + 4.0 * sin(x * 0.17)))
	return out

## A birthday (app/core/party.gd): a cake with a candle, HAPPY BIRTHDAY, the name if there is one, the cake again. Letters of single strokes on a grid of 4 by 6.
static var wish := ""
const STROKES := {"A": "00 26 40|12 32", "B": "00 06 36 45 44 33 03|33 42 41 30 00", "C": "45 36 16 05 01 10 30 41", "D": "00 06 26 44 42 20 00", "E": "46 06 00 40|03 33", "F": "46 06 00|03 33", "G": "45 36 16 05 01 10 30 41 43 23", "H": "00 06|40 46|03 43", "I": "20 26", "J": "46 41 30 10 01", "K": "00 06|46 03 40", "L": "06 00 40", "M": "00 06 23 46 40", "N": "00 06 40 46", "O": "10 01 05 16 36 45 41 30 10",
	"P": "00 06 36 45 44 33 03", "Q": "10 01 05 16 36 45 41 30 10|22 40", "R": "00 06 36 45 44 33 03|23 40", "S": "45 36 16 05 04 13 33 42 41 30 10 01", "T": "06 46|26 20", "U": "06 01 10 30 41 46", "V": "06 20 46", "W": "06 10 24 30 46", "X": "00 46|06 40", "Y": "06 23 46|23 20", "Z": "06 46 00 40"}
static func write(lines: PackedStringArray, col: int, wide := 150.0) -> Array:
	var out := []; var most := 1; for l in lines: most = maxi(most, l.length())
	var k := minf(wide / (most * 5.6 - 1.6), 9.0)
	for r in lines.size():
		for i in lines[r].length():
			var o := Vector2((i - (lines[r].length() - 1) * 0.5) * 5.6 - 2.0, ((lines.size() - 1) * 0.5 - r) * 9.0 - 3.0)
			for part: String in String(STROKES.get(lines[r][i], "")).split("|", false): var l := [col]; out.append(l); for q: String in part.split(" "): l.append((o + Vector2(int(q[0]), int(q[1]))) * k)
	return out
static func _party(n: int, named: String) -> Array:
	match n % (4 if named != "" else 3):
		1: return write(["HAPPY", "BIRTHDAY"], 0)
		2: if named != "": return write([named], 5, 150.0 if named.length() < 8 else 200.0)
	var out := [[4, Vector2(-44, -40), Vector2(44, -40), Vector2(44, -8), Vector2(-44, -8), Vector2(-44, -40)], [5, Vector2(-26, -8), Vector2(-26, 16), Vector2(26, 16), Vector2(26, -8)], [3, Vector2(0, 16), Vector2(0, 36)], [0, Vector2(0, 40), Vector2(5, 48), Vector2(0, 60), Vector2(-5, 48), Vector2(0, 40)]]
	var icing := [5]; out.append(icing); for u in 23: icing.append(Vector2(-44.0 + u * 4.0, -18.0 + 4.0 * cos(u * PI * 0.5)))
	return out

const FLEET := 300
var _seats: Array = []                                       # per figure: [positions, colours], every drone keeps its number
func _seat(n: int) -> Array:
	while _seats.size() < (5 if not party else 4 if wish != "" else 3):
		var lines := _party(_seats.size(), wish) if party else _figure(_seats.size()); var all := 0.0; var at := []
		for l: Array in lines: for i in range(2, l.size()): all += (l[i] as Vector2).distance_to(l[i - 1])
		var gap := all / FLEET; var due := 0.0
		for l: Array in lines:
			for i in range(2, l.size()):
				var d := (l[i] as Vector2).distance_to(l[i - 1])
				while due < d and at.size() < FLEET: at.append([(l[i - 1] as Vector2).lerp(l[i], due / d), l[0]]); due += gap
				due -= d
		while at.size() < FLEET: at.append(at[at.size() % 7])
		at.sort_custom(func(a: Array, b: Array) -> bool: return a[0].x + a[0].y * 0.3 < b[0].x + b[0].y * 0.3)            # neighbours stay neighbours, so nobody crosses the whole picture
		_seats.append([at.map(func(q: Array) -> Vector2: return q[0]), at.map(func(q: Array) -> Color: return COLOURS[q[1]])])
	return _seats[n % _seats.size()]

func _drones(t: float, c: Dictionary, o: Vector3) -> bool:
	_keep(c)
	const TURN := 21.0; var n := int(t / TURN) + (0 if party else rng.seed % 5); var u := fmod(t, TURN); var w := smoothstep(TURN - 5.5, TURN, u); var side := out.cross(Vector3.UP); var up := smoothstep(0.0, 11.0, t); var a := _seat(n); var b := _seat(n + 1); var size := far / 1150.0; var yaw := 0.35 * sin(t * 0.16); var wind := Vector2(sin(t * 0.7), cos(t * 0.9)) * 0.4
	var k := minf(260.0 * _nit(), 9.0) * smoothstep(0.0, 5.0, t); var dark := 1.0 - 0.55 * sin(PI * w)                       # they dim while they change places
	for i in FLEET:
		var j := fposmod(sin(i * 12.9898) * 43758.5, 1.0); var p := (a[0][i] as Vector2).lerp(b[0][i], w) + wind; var depth := sin(PI * w) * (j - 0.5) * 34.0
		var at2 := Vector2(p.x, 0).lerp(Vector2(((i % 25) - 12) * 4.0, 0), 1.0 - up); var lift := (far * 0.115 / size + p.y) * up + (1.0 - up) * 2.0
		var v: Color = (a[1][i] as Color).lerp(b[1][i], w); pts.put(i, at - o + side * at2.x * cos(yaw) * size + out * (at2.x * sin(yaw) + depth) * size + Vector3(0, lift * size, 0), 1.1, v * k * dark * (0.82 + 0.18 * sin(t * 1.7 - p.x * 0.09)))
	return true

func _nit() -> float: return heavens.main.rig.kcd_to_picture() / 1000.0 if heavens and heavens.main and heavens.main.rig.has_method("kcd_to_picture") else 0.05

func _beam(t: float, _c: Dictionary, o: Vector3) -> bool:
	for k in beams.size(): var b: Node3D = beams[k]; b.position = at - o + out.cross(Vector3.UP) * (k * 14.0); b.rotation = Vector3(1.05 + 0.16 * sin(t * 0.21 + k), atan2(-out.x, -out.z) + 0.75 * sin(t * 0.13 + k * 1.9), 0)
	return true

func _meteor(t: float, c: Dictionary, _o: Vector3) -> bool:
	var i := 0
	for m in (6 if many else 1):
		var t0 := 0.4 + m * 9.0 + (rng.seed % 40) * 0.05 * m; var a := (t - t0) / (3.8 if big else 0.9); var side := out.cross(Vector3.UP); var p0 := out * 3000.0 + side * (380.0 * sin(m * 2.3 + rng.seed % 7) - 450.0) + Vector3(0, 640.0 + 90.0 * cos(m * 1.7), 0); var d := side * 1000.0 + Vector3(0, -330.0, 0)
		for k in 24: var u := a - k * 0.012; var on := a > 0.0 and a < 1.25 and u > 0.0 and u < 1.0; pts.put(i, Vector3(c.eye) + p0 + d * u if on else Vector3(0, -999, 0), (26.0 if big else 7.0) * (1.0 - k / 30.0), Color(0.75, 1.0, 0.9) * (9.0 if big else 3.5) * pow(1.0 - k / 24.0, 1.5) * sin(clampf(u, 0.0, 1.0) * PI) if on else Color.BLACK); i += 1
	return true

func _rocket(t: float, c: Dictionary, _o: Vector3) -> bool:
	var side := out.cross(Vector3.UP); var f: Callable = func(u: float) -> Vector3: var h := 5.5 * u * u * 0.5; return out * 7000.0 + side * (h * h * 0.00016) + Vector3(0, h - 90.0, 0)
	for k in 60: var u := maxf(t - k * 0.9 * 0.5, 0.0); pts.put(k, Vector3(c.eye) + f.call(u), 14.0 + k * 1.6, (Color(1.0, 0.72, 0.35) * 14.0 if k == 0 else Color(1.0, 0.8, 0.62) * 0.55 * pow(1.0 - k / 60.0, 2.0) * lerpf(0.35, 1.0, c.night)))
	return t < 110.0

## The storm itself stands in heavens.gd, where the summer evenings put it by themselves too.
func _lightning(t: float, _c: Dictionary, _o: Vector3) -> bool:
	if heavens: heavens.far_for = 1.0; heavens.far_to = out
	return heavens != null and t < 58.0

func _moon(_t: float, c: Dictionary, _o: Vector3) -> bool: beams[0].position = Vector3(c.eye) + out.rotated(Vector3.UP, 0.12) * 8800.0 + Vector3(0, 1450.0, 0); return true

## The bow itself hangs in heavens.gd, where the showers put it by themselves too: never two of them.
func _rainbow(_t: float, c: Dictionary, _o: Vector3) -> bool:
	var sun: Vector3 = c.get("sun", Vector3(0, 0.5, 1)); if heavens: heavens.bow_for = 2.0
	return heavens != null and sun.y >= 0.03 and sun.y <= 0.6         # above 42 degrees of sun there is no bow

func _glow(t: float, c: Dictionary, _o: Vector3) -> bool:
	var side := out.cross(Vector3.UP)
	for k in 60: var u := k / 60.0 - 0.5; pts.put(k, Vector3(c.eye) + out * 7500.0 + side * (u * 1500.0 + 40.0 * sin(k * 2.7)) + Vector3(0, 60.0 + 26.0 * absf(sin(t * 0.7 + k * 1.3)), 0), 190.0 if k % 3 else 520.0, Color(1.0, 0.24, 0.04) * (0.75 if k % 3 else 0.12) * (0.8 + 0.2 * sin(t * 1.9 + k)) * (0.15 + c.night))
	return true

func _trail(_t: float, c: Dictionary, _o: Vector3) -> bool:
	var side := out.cross(Vector3.UP)
	for k in 60: var u := k / 60.0; pts.put(k, Vector3(c.eye) + out * 6500.0 + side * (u * 2600.0 - 1300.0) + Vector3(0, 1200.0 - u * 500.0 + 40.0 * sin(u * 19.0), 0), 95.0 + 40.0 * sin(k * 1.7), Color(0.9, 0.7, 0.6) * 0.10 * sin(u * PI))
	return true

func _shaft(t: float, c: Dictionary, _o: Vector3) -> bool:
	var sun: Vector3 = c.get("sun", Vector3.UP)
	for k in beams.size(): var foot := Vector3(c.eye) + out.rotated(Vector3.UP, (k - 1) * 0.22) * (900.0 + 240.0 * k) - Vector3(0, 40, 0); beams[k].look_at_from_position(foot + sun * 1600.0, foot, Vector3.RIGHT)
	return sun.y > 0.05

func _aurora(t: float, c: Dictionary, _o: Vector3) -> bool:
	var e := 0.35 + 0.65 * smoothstep(0.0, 14.0, t) * smoothstep(60.0, 44.0, t)
	for i in beams.size(): var d := out.rotated(Vector3.UP, (i - 1.5) * 0.14); beams[i].look_at_from_position(Vector3(c.eye) + d * (6500.0 + i * 500.0) + Vector3(0, 1500.0 + i * 130.0, 0), Vector3(c.eye) + Vector3(0, 1500.0, 0), Vector3.UP); beams[i].material_override.set_shader_parameter("power", e * float(c.night) * 0.6)
	return t < 60.0

func _alpen(t: float, c: Dictionary, _o: Vector3) -> bool:
	var sun: Vector3 = c.get("sun", Vector3.UP); flash.look_at_from_position(Vector3.ZERO, -Vector3(sun.x, 0.06, sun.z).normalized(), Vector3.UP); flash.light_energy = 1.4 * smoothstep(0.0, 40.0, t) * smoothstep(240.0, 180.0, t) * smoothstep(0.12, 0.0, sun.y); return t < 240.0
