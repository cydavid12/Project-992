class_name CastSkyShow extends Node3D
## Lights in the sky: fireworks, a drone show, beams, meteors, a rocket far away, lightning. Everything is a function of time.
var kind := ""; var out := Vector3.FORWARD; var pts: CastFx.Points; var rng := RandomNumberGenerator.new(); var shells: Array = []; var at := Vector3.ZERO; var beams: Array = []; var flash: DirectionalLight3D; var strikes: Array = []; var big := false; var far := 1000.0; var many := false; var tail: GPUParticles3D
const SHELL := 90
const COLOURS := [Color(1.0, 0.55, 0.16), Color(1.0, 0.12, 0.06), Color(0.20, 0.85, 0.30), Color(0.25, 0.45, 1.0), Color(0.95, 0.85, 0.70), Color(0.85, 0.20, 0.75)]

func start(s: Dictionary, dir: Vector3, c: Dictionary) -> void:
	kind = s.f; var ahead: Vector2 = c.get("look", c.fwd); out = Vector3(ahead.x, 0, ahead.y).rotated(Vector3.UP, -clampf(float(s.e.bearing), -0.6, 0.6) * 0.22);      # in the slot of sky above the street
	if dir == Vector3.ZERO: return
	rng.seed = int(s.e.seed); big = s.get("big", false); many = s.get("many", false); var r = float(s.e.distance)
	match kind:
		"fireworks": at = Vector3(c.x, 0, c.z) + out * clampf(r, 900.0, 2000.0); far = (at - Vector3(c.x, 0, c.z)).length(); pts = CastFx.Points.new(12 * SHELL * 3); add_child(pts)
		"drones": at = Vector3(c.x, 0, c.z) + out * clampf(r, 700.0, 1400.0); far = (at - Vector3(c.x, 0, c.z)).length(); pts = CastFx.Points.new(260); add_child(pts)
		"beam":
			at = Vector3(c.x, 20, c.z) + out * clampf(r, 400.0, 1600.0)
			for k in 2: var b := CastFx.beam(1500.0, 3.0, 75.0, Color(0.75, 0.85, 1.0, 0.07)); add_child(b); beams.append(b)
		"meteor": pts = CastFx.Points.new(24 * (6 if many else 1)); add_child(pts)
		"moon":
			var m := MeshInstance3D.new(); var b := SphereMesh.new(); b.radius = 330.0; b.height = 660.0; m.mesh = b; var t := StandardMaterial3D.new(); var n := NoiseTexture2D.new(); var f := FastNoiseLite.new(); f.noise_type = FastNoiseLite.TYPE_CELLULAR; f.frequency = 0.02; f.fractal_octaves = 4; n.noise = f; n.seamless = true; t.albedo_texture = n; t.albedo_color = Color(0.85, 0.72, 0.62); t.roughness = 1.0; t.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; t.disable_fog = true; m.material_override = t; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(m); beams.append(m)
		"rainbow":
			var m := MeshInstance3D.new(); var q := QuadMesh.new(); q.size = Vector2.ONE * 5600.0; m.mesh = q; var t := ShaderMaterial.new(); t.shader = load("res://cast/shaders/rainbow.gdshader"); m.material_override = t; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(m); beams.append(m)
		"glow", "trail": pts = CastFx.Points.new(60); add_child(pts)
		"shaft": for i in 3: var b := CastFx.beam(1600.0, 26.0, 120.0, Color(1.0, 0.86, 0.62, 0.10)); add_child(b); beams.append(b)
		"aurora":
			for i in 4: var m := MeshInstance3D.new(); var q := PlaneMesh.new(); q.orientation = PlaneMesh.FACE_Z; q.size = Vector2(9000, 1700); q.subdivide_width = 96; m.mesh = q; var t := ShaderMaterial.new(); t.shader = load("res://cast/shaders/aurora.gdshader"); t.set_shader_parameter("seed", float(i) * 3.7); t.set_shader_parameter("crown", s.get("crown", false)); m.material_override = t; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.custom_aabb = AABB(Vector3.ONE * -9000.0, Vector3.ONE * 18000.0); add_child(m); beams.append(m)
		"alpen": flash = DirectionalLight3D.new(); flash.light_color = Color(1.0, 0.36, 0.26); flash.light_energy = 0.0; flash.shadow_enabled = false; add_child(flash)
		"rocket": pts = CastFx.Points.new(60); add_child(pts)
		"lightning":
			flash = DirectionalLight3D.new(); flash.light_energy = 0.0; flash.light_color = Color(0.72, 0.80, 1.0); flash.shadow_enabled = false; flash.rotation.y = atan2(-out.x, -out.z) + PI; flash.rotation.x = -0.35; add_child(flash); pts = CastFx.Points.new(26); add_child(pts); var t := 0.6
			while t < 60.0: strikes.append([t, rng.randf_range(-0.2, 0.2), rng.randf_range(0.5, 1.0)]); t += rng.randf_range(1.4, 7.0)

func run(t: float, _delta: float, c: Dictionary, _ev: Node3D) -> bool:
	var o := Vector3(c.origin[0], c.origin[1], c.origin[2]); return call("_" + kind, t, c, o)

## A show over the bay keeps its distance while we drive towards it: at 90 km/h it would stand over our heads, out of the picture, within half a minute.
func _keep(c: Dictionary) -> void:
	var v := at - Vector3(c.x, at.y, c.z); if v.length() < far * 0.85: at = Vector3(c.x, at.y, c.z) + v.normalized() * far * 0.85

func _fireworks(t: float, c: Dictionary, o: Vector3) -> bool:
	_keep(c)
	var h := 1.0
	while shells.size() < 400 and (shells.is_empty() or float(shells[-1].t) < t + 6.0):
		var last: float = shells[-1].t if not shells.is_empty() else 0.0; var side := out.cross(Vector3.UP); shells.append({"t": last + rng.randf_range(0.25, 1.5), "p": side * rng.randf_range(-0.20, 0.20) * far + Vector3(0, rng.randf_range(0.075, 0.155) * far, 0), "c": COLOURS[rng.randi() % 6], "c2": COLOURS[rng.randi() % 6], "v": rng.randf_range(48, 86), "k": rng.randi() % 3, "seed": rng.randi()})
	var live = shells.filter(func(s: Dictionary) -> bool: return t > s.t - 1.4 and t < s.t + 3.4); var i := 0
	for s: Dictionary in live.slice(0, 12):
		var a: float = t - s.t; var base: Vector3 = at - o + s.p; base.y = s.p.y - o.y
		if a < 0.0:                                                    # rising
			var u := (a + 1.4) / 1.4; pts.put(i, base - Vector3(0, s.p.y * (1.0 - u) * (1.0 - u) * 0.9, 0), 1.6, Color(1.0, 0.6, 0.3) * 2.5); i += 1; continue
		for k in SHELL:
			var z := 1.0 - 2.0 * (k + 0.5) / SHELL; var f = k * 2.39996 + (s.seed % 100); var q := sqrt(1.0 - z * z); var d := Vector3(q * cos(f), z, q * sin(f)); var v: float = s.v * (1.0 if s.k != 1 else (0.55 if k % 2 else 1.0)) * (0.93 + 0.14 * fposmod(sin(k * 78.233 + s.seed % 1000) * 43758.5, 1.0)); var col: Color = s.c if s.k == 0 or k % 2 == 0 else s.c2; var life := clampf(1.0 - a / 3.2, 0.0, 1.0)
			for j in 3:                                            # the spark and its fading trail
				var b := maxf(a - j * 0.07 * (1.0 + a), 0.0); var e := (1.0 - exp(-1.35 * b)) / 1.35; var twinkle = 1.0 if s.k != 2 or a < 1.3 else (1.0 if fposmod(sin(k * 12.9 + floorf(t * 14.0)) * 43758.5, 1.0) > 0.6 else 0.05)
				pts.put(i, base + d * v * e - Vector3(0, 4.9 * b * b * 0.45, 0), 2.6 - j * 0.6, col.lerp(Color(1, 0.9, 0.75), clampf(0.7 - a * 1.6, 0.0, 0.7)) * (14.0 * life * life * h * twinkle * [1.0, 0.45, 0.2][j])); i += 1
	for k in range(i, pts.multimesh.instance_count): pts.put(k, Vector3(0, -999, 0), 0.001, Color.BLACK)
	return true

func _shape(n: int, k: int, t: float) -> Vector3:              # own simple figures: ring, wave sheet, sphere, spiral
	var u := (k + 0.5) / 260.0
	match n % 4:
		0: var a := TAU * u * 3.0; var r := 42.0 + 10.0 * floorf(u * 3.0); return Vector3(cos(a + t * 0.25) * r, sin(a + t * 0.25) * r, 0)
		1: return Vector3((k % 26 - 12.5) * 6.0, sin((k % 26) * 0.45 + t * 1.3) * 11.0 + (k / 26 - 4.5) * 7.0, cos((k % 26) * 0.4 + t) * 12.0)
		2: var z := 1.0 - 2.0 * u; var a := k * 2.39996 + t * 0.4; var q := sqrt(1.0 - z * z); return Vector3(q * cos(a), z, q * sin(a)) * 48.0
	var a := TAU * u * 5.0 + t * 0.5; return Vector3(cos(a) * 60.0 * u, (u - 0.5) * 110.0, sin(a) * 60.0 * u)

func _drones(t: float, c: Dictionary, o: Vector3) -> bool:
	_keep(c)
	var n := int(t / 14.0); var w := smoothstep(9.5, 14.0, fmod(t, 14.0)); var side := out.cross(Vector3.UP); var up := smoothstep(0.0, 9.0, t)
	for k in 260:
		var p := _shape(n, k, t).lerp(_shape(n + 1, k, t), w); var col: Color = COLOURS[(n * 2 + k / 90) % 6].lerp(COLOURS[(n * 2 + 2 + k / 90) % 6], w); pts.put(k, at - o + side * p.x * far / 1000.0 + Vector3(0, (far * 0.115 + p.y * far / 1000.0) * up, 0) + out * p.z, 1.3, col * 14.0)
	return true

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

func _lightning(t: float, c: Dictionary, _o: Vector3) -> bool:
	var e := 0.0; var az := 0.0; var last := 0.0
	for s: Array in strikes:
		last = maxf(last, float(s[0])); var a: float = t - s[0]
		if a > 0.0 and a < 0.9: var q: float = s[2] * (exp(-a * 9.0) + 0.7 * exp(-absf(a - 0.22) * 16.0)); if q > e: e = q; az = s[1]
	flash.light_energy = 0.02 * e      # it is far away: the clouds light up, the street hardly
	var d := out.rotated(Vector3.UP, clampf(az, -0.2, 0.2)) ## keep the bolt inside the chase slot; height stays under about 11 deg
	for k in 26: var h := 500.0 + 480.0 * fposmod(sin(k * 7.7) * 91.0, 1.0); pts.put(k, Vector3(c.eye) + d * 7000.0 + d.cross(Vector3.UP) * (sin(k * 2.1) * 180.0) + Vector3(0, h, 0), 240.0, Color(0.66, 0.72, 1.0) * 0.55 * e * (0.5 + 0.5 * sin(k * 1.3)))
	return t < last + 1.1

func _moon(_t: float, c: Dictionary, _o: Vector3) -> bool: beams[0].position = Vector3(c.eye) + out.rotated(Vector3.UP, 0.12) * 8800.0 + Vector3(0, 1450.0, 0); return true

func _rainbow(t: float, c: Dictionary, _o: Vector3) -> bool:
	var sun: Vector3 = c.get("sun", Vector3(0, 0.5, 1)); var anti := -sun.normalized(); var m: MeshInstance3D = beams[0]
	if sun.y < 0.03 or sun.y > 0.6: return false                    # above 42 degrees of sun there is no bow
	m.position = Vector3(c.eye) + anti * 2800.0; m.look_at_from_position(m.position, Vector3(c.eye), Vector3.UP); (m.material_override as ShaderMaterial).set_shader_parameter("power", smoothstep(0.0, 12.0, t) * 0.10 * (1.0 - c.night)); return true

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
