class_name CastHeavens extends Node3D
## The sky's own life, always on: thunderstorms, public and private fireworks on their real nights, the rainbow after a shower, aircraft of the real airport, planets, fans of light at dusk.
## Follows clock and weather, not the lottery of events. cast.gd calls step() once a frame. Off: --no-skyshow. Interface for others: due() (sounds whose time has come), bow_for, lit().
const Plan := preload("res://cast/sky_plan.gd")
const BRIGHT := 13.0                                         # brightest picture value of a single light; more only feeds the glow
var main: Node
var storm := Storm.new(); var works := Fireworks.new(); var bow := Bow.new(); var planes := Aircraft.new(); var fans := Fans.new(); var far := FarStorm.new(); var trails := Trails.new()
var bow_for := 0.0                                           # an event asks for a rainbow for so many more seconds
var far_for := 0.0; var far_to := Vector3.FORWARD            # the same for a storm far away, in this direction
var flash := DirectionalLight3D.new()                        # one light for everything that flashes; it exists only while something does
var _t := 0.0; var _heard: Array = []; var _dir := Vector3.ZERO; var _lux := Vector3.ZERO; var _planet_day := -1; var _rained := 1e9; var _sky_lit := false; var _last := -1.0

func _init() -> void:
	name = "Heavens"; add_to_group("heavens"); flash.shadow_enabled = false; flash.visible = false; flash.light_volumetric_fog_energy = 0.0; flash.sky_mode = DirectionalLight3D.SKY_MODE_LIGHT_ONLY; flash.light_angular_distance = 4.0
	for n: Node3D in [flash, storm, works, bow, planes, fans, far, trails]: add_child(n)

## Sounds that arrive now: [[id, gain]]. Light is seen at once, thunder and bangs travel at 343 m/s.
func due() -> Array:
	var now := _heard.filter(func(q: Array) -> bool: return q[0] <= _t); _heard = _heard.filter(func(q: Array) -> bool: return q[0] > _t and q[0] < _t + 90.0)
	return now.map(func(q: Array) -> Array: return [q[1], q[2]])
func hear(after: float, id: String, gain: float) -> void: if _heard.size() < 24: _heard.append([_t + after, id, gain])
## Light on the street from direction `to` (towards the source), lux.
func lit(to: Vector3, lux: Vector3) -> void: _dir += to * lux.length(); _lux += lux
func clear() -> void: storm.clear(); works.clear(); far.stop(); _heard = []; _rained = 1e9; bow.power = 0.0; _planet_day = -1

func step(delta: float, c: Dictionary) -> void:
	_t += delta; _dir = Vector3.ZERO; _lux = Vector3.ZERO; var rig: Object = main.rig if main else null; if rig == null or not rig.has_method("kcd_to_picture"): return      # tests with a paper rig
	var s := {"k": rig.kcd_to_picture() / 1000.0, "haze": 3.912 / maxf(rig.vis, 200.0), "open": 1.0 - float(rig.enclosed), "origin": Vector3(c.origin[0], c.origin[1], c.origin[2]), "miami": c.slug == "miami", "rig": rig}; c = c.merged(s, true)      # k: picture value of one nit
	if _last >= 0.0 and absf(float(c.now) - _last - delta) > 20.0: clear()       # the clock jumped: sleep, or a test
	_last = c.now; storm.step(delta, c, self); works.step(delta, c, self); planes.step(c); fans.step(c); trails.step(c)
	_rained = 0.0 if c.rain > 0.12 else _rained + delta; bow_for = maxf(0.0, bow_for - delta)
	var shower: bool = _rained < 720.0 and c.rain < 0.45 and Plan.dice(int(float(c.now) / 3600.0) % 1000003, 31) < 0.6
	bow.step(delta, c, shower or bow_for > 0.0)
	far_for = maxf(0.0, far_for - delta); var heat := Plan.heat(c.now) if c.miami and far_for <= 0.0 and c.rain < 0.05 and rig.sun_dir.y < -0.09 else {}
	if far_for > 0.0: far.step(delta, c, far_to, 0.5, 5.0)
	elif not heat.is_empty(): far.step(delta, c, heat.to, 3.0, 14.0)
	elif far.on: far.stop()
	flash.visible = _lux.length() * c.open > 0.02
	if flash.visible:
		var top := maxf(_lux.x, maxf(_lux.y, _lux.z)); flash.light_color = Color(_lux.x / top, _lux.y / top, _lux.z / top).linear_to_srgb()
		if rig.physical: flash.light_intensity_lux = top * c.open
		else: flash.light_energy = top * c.open * c.k / PI
		flash.layers = P992Light.LAYER_EYE; flash.global_basis = Basis.looking_at(-_dir.normalized(), Vector3.UP if absf(_dir.normalized().y) < 0.98 else Vector3.RIGHT)      # LAYER_EYE: a probe drawn during a flash would keep it for minutes
	if storm.now_lit > 0.001 or _sky_lit:
		_sky_lit = storm.now_lit > 0.001; var deck: float = rig.sky_klux.y / PI; var b: float = storm.now_lit * (0.05 + 0.5 * deck) if _sky_lit else 0.0      # kcd/m2 in the middle of the lit cloud
		rig.sky_mat.set_shader_parameter("flash", Vector3(0.80, 0.86, 1.0) * b); rig.sky_mat.set_shader_parameter("flash_dir", Vector4(storm.to.x, storm.to.y, storm.to.z, storm.wide))
		var veil := storm.now_lit * storm.veil * 0.03 * PI; rig.air.esky += Color(veil * 0.80, veil * 0.86, veil, 0.0)                    # the rain in the air lights up with it (the rig writes esky afresh every frame)
	if int(float(c.now) / 86400.0) != _planet_day and rig.utc >= 0.0: _planet_day = int(float(c.now) / 86400.0); _planets(rig)

## The mirror of the bay is drawn every sixth frame; a flash must be in it at once.
func mirror_now() -> void: if main and main.get("ocean") and main.ocean.get("_mwait") != null: main.ocean._mwait = 0

## Four planets join the table of stars that the sky shader reads. Once a day, no cost afterwards.
func _planets(rig: Object) -> void:
	var im := Image.create_from_data(128, 128, false, Image.FORMAT_RGBAH, FileAccess.get_file_as_bytes(rig._here("data/stars.bin"))); var all := Plan.planets(rig.utc / 86400.0 - 10957.5)
	for p: Dictionary in all.values():
		var e: Vector3 = p.dir; var q := e / (absf(e.x) + absf(e.y) + absf(e.z)); var u := Vector2(q.x, q.y) if q.z >= 0.0 else Vector2((1.0 - absf(q.y)) * (1.0 if q.x >= 0.0 else -1.0), (1.0 - absf(q.x)) * (1.0 if q.y >= 0.0 else -1.0))
		var g := (u * 0.5 + Vector2(0.5, 0.5)) * 128.0; var cell := Vector2i(g.floor()).clamp(Vector2i.ZERO, Vector2i(127, 127)); im.set_pixelv(cell, Color(g.x - cell.x, g.y - cell.y, pow(10.0, -0.4 * float(p.mag)), p.bv))
	rig.sky_mat.set_shader_parameter("star_grid", ImageTexture.create_from_image(im))

## The clouds of now for what stands behind them (shaders/behind.gdshaderinc).
static func behind(m: ShaderMaterial, rig: Object) -> void: for k: String in ["map_a", "map_b", "map_mix", "shift_a", "shift_b", "has_clouds"]: m.set_shader_parameter(k, rig.sky_mat.get_shader_parameter(k))

static func shaded(shader: String, d := {}) -> ShaderMaterial:
	var m := ShaderMaterial.new(); m.shader = load("res://cast/shaders/%s.gdshader" % shader)
	for k: String in d: m.set_shader_parameter(k, d[k])
	return m

# ---------------------------------------------------------------- thunderstorm
class Storm extends Node3D:
	var now_lit := 0.0; var to := Vector3.UP; var wide := 0.4; var veil := 0.0; var on := {}; var shape := MeshInstance3D.new(); var _r := RandomNumberGenerator.new(); var _wait := 2.5; var _next := {}; var _mat: ShaderMaterial; var _stroke := -1; var flashes := 0; var force := {}
	func _init() -> void: _r.randomize(); _mat = CastHeavens.shaded("bolt"); shape.material_override = _mat; shape.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; shape.visible = false; add_child(shape)
	func clear() -> void: on = {}; now_lit = 0.0; shape.visible = false; _wait = 2.5

	## The next flash is prepared while nothing happens, so that its channel is not built in the frame that shows it.
	func _plan() -> Dictionary:
		var u := _r.randf(); var kind := "ground" if u < 0.34 else "crawler" if u < 0.46 else "cloud"; kind = force.get("kind", kind); var km: float = force.get("km", exp(_r.randf_range(log(1.1), log(9.0))) if kind != "crawler" else _r.randf_range(5.5, 9.0))
		var turn := _r.randf_range(-0.40, 0.40) if _r.randf() < 0.6 else _r.randf_range(-PI, PI); turn = force.get("turn", turn)
		return {"kind": kind, "km": km, "turn": turn, "s": CastHeavens.Plan.strokes(_r, km < 3.0), "mesh": channel(_r, kind == "crawler") if kind != "cloud" else null, "h": _r.randf_range(850.0, 1250.0)}

	func step(delta: float, c: Dictionary, sky: CastHeavens) -> void:
		var shower: bool = c.state == "heavy-rain" and c.rain > 0.5 and float(c.get("temperature", 20.0)) > 23.0 and CastHeavens.Plan.dice(int(float(c.now) / 7200.0) % 1000003, 61) < 0.6      # a warm cloudburst often has a few strokes of its own
		var raging: bool = c.state == "storm" and c.rain > 0.15 or shower or not force.is_empty()
		if on.is_empty():
			now_lit = 0.0
			if not raging: _next = {}; return
			if _next.is_empty(): _next = _plan()
			_wait -= delta
			if _wait > 0.0: return
			_wait = 1.6 - log(maxf(_r.randf(), 1e-6)) * (22.0 if shower else 9.0); on = _next; _next = {}; on.t = 0.0; _stroke = -1; flashes += 1
			var d := Vector3(c.fwd.x, 0, c.fwd.y).rotated(Vector3.UP, on.turn); on.at = Vector3(c.x, 0, c.z) + d * on.km * 1000.0
			var th: Array = CastHeavens.Plan.thunder(on.km); if not th.is_empty(): sky.hear(th[0], th[1], th[2])
			if on.mesh:
				shape.mesh = on.mesh; shape.basis = Basis(Vector3.UP, atan2(-d.x, -d.z)) * Basis.from_scale(Vector3(1, on.h / 1000.0, 1)); shape.visible = true
		else: on.t += delta
		var e: float = CastHeavens.Plan.glow(on.s, on.t); var last: float = on.s[-1][0]
		if on.t > last + 1.3: on = {}; now_lit = 0.0; shape.visible = false; return
		for i in on.s.size(): if on.t >= float(on.s[i][0]) and i > _stroke: _stroke = i; sky.mirror_now()
		var rel: Vector3 = on.at - c.origin; var eye: Vector3 = c.eye; var middle := Vector3(rel.x, eye.y + float(on.h), rel.z) - eye; to = middle.normalized(); var km: float = on.km; now_lit = e * clampf(3.2 / (1.0 + km * 0.45), 0.25, 2.6); wide = clampf(1.5 / km, 0.22, 0.75); veil = 1.0 / (1.0 + 0.10 * km * km)
		sky.lit(Vector3(to.x, maxf(to.y, 0.45), to.z).normalized(), Vector3(0.80, 0.86, 1.0) * e * minf(110.0 / (km * km + 0.6), 70.0))
		if shape.visible:
			shape.position = Vector3(rel.x, float(c.sea) - c.origin.y, rel.z); var through := exp(-km * 1000.0 * float(c.haze)); var b := minf(2.5e6 * pow(e, 1.5) * float(c.k) * through, 26.0 if on.kind == "ground" else 9.0)
			_mat.set_shader_parameter("light", Vector3(0.95, 0.90, 1.0) * b); _mat.set_shader_parameter("branches", 1.0 if _stroke == 0 or on.kind == "crawler" else 0.12)

	## The crooked path of a stroke as ribbons: from the cloud 1000 m up to the ground at the origin, with branches; or, lying, a crawler under the cloud.
	static func channel(r: RandomNumberGenerator, lying := false) -> ArrayMesh:
		var st := {"v": PackedVector3Array(), "n": PackedVector3Array(), "uv": PackedVector2Array(), "uv2": PackedVector2Array(), "i": PackedInt32Array()}
		var trunk := _crooked(r, Vector3(r.randf_range(-380, 380), 1000.0, r.randf_range(-300, 300)), Vector3.ZERO, 7) if not lying else _crooked(r, Vector3(-2600.0, 1010.0, r.randf_range(-500, 500)), Vector3(2600.0, 960.0, r.randf_range(-500, 500)), 7)
		_ribbon(st, trunk, 1.0, 1.0, 0.0 if not lying else 1.0, lying)
		for k in (r.randi_range(9, 14) if not lying else 13):
			var i := r.randi_range(4, 108 if not lying else 122); var p := trunk[i]; var d := (trunk[mini(i + 6, trunk.size() - 1)] - trunk[i]).normalized(); var away := Vector3(r.randf_range(-1, 1), r.randf_range(-0.35, 0.15) if not lying else r.randf_range(-0.10, 0.16), r.randf_range(-1, 1)).normalized()
			var l := r.randf_range(90.0, 380.0) * (1.15 - i / 128.0 if not lying else 3.0); var q := p + (d * 0.75 + away * 0.8).normalized() * l; if not lying: q.y = maxf(q.y, 40.0)
			var arm := _crooked(r, p, q, 5); _ribbon(st, arm, 0.55, 0.0, 1.0, lying)
			for j in r.randi_range(0, 2): var o := r.randi_range(6, 24); _ribbon(st, _crooked(r, arm[o], arm[o] + ((arm[mini(o + 4, 32)] - arm[o]).normalized() + away * r.randf_range(-0.9, 0.9)) * l * 0.35, 3), 0.25, 0.0, 1.0, lying)
		var a := []; a.resize(Mesh.ARRAY_MAX); a[Mesh.ARRAY_VERTEX] = st.v; a[Mesh.ARRAY_NORMAL] = st.n; a[Mesh.ARRAY_TEX_UV] = st.uv; a[Mesh.ARRAY_TEX_UV2] = st.uv2; a[Mesh.ARRAY_INDEX] = st.i
		var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a); m.custom_aabb = AABB(Vector3(-5000, -50, -5000), Vector3(10000, 2200, 10000)); return m
	static func _crooked(r: RandomNumberGenerator, a: Vector3, b: Vector3, levels: int) -> PackedVector3Array:
		var p := PackedVector3Array([a, b])
		for l in levels:
			var q := PackedVector3Array()
			for i in p.size() - 1: var w := (p[i + 1] - p[i]).length() * (0.13 if l < 2 else 0.19); q.append(p[i]); q.append((p[i] + p[i + 1]) * 0.5 + Vector3(r.randfn(0, w), r.randfn(0, w * 0.5), r.randfn(0, w)))
			q.append(p[-1]); p = q
		return p
	static func _ribbon(st: Dictionary, p: PackedVector3Array, w0: float, w1: float, branch: float, lying: bool) -> void:
		for i in p.size():
			var u := float(i) / (p.size() - 1); var d := (p[mini(i + 1, p.size() - 1)] - p[maxi(i - 1, 0)]).normalized(); var below := smoothstep(1000.0, 780.0, p[i].y) if not lying else 0.35 + 0.65 * smoothstep(0.35, 0.6, 0.5 + 0.5 * sin(p[i].x * 0.004 + 1.0)) * smoothstep(0.0, 0.12, u) * smoothstep(1.0, 0.8, u)
			var n: int = st.v.size()
			for s in 2: st.v.append(p[i]); st.n.append(d); st.uv.append(Vector2(s, lerpf(w0, w1, u))); st.uv2.append(Vector2(branch, below))
			if i > 0: for q: int in [-2, -1, 0, -1, 1, 0]: st.i.append(n + q)

# ---------------------------------------------------------------- fireworks
class Fireworks extends Node3D:
	const MOST := 26; const HUES := [Vector3(1.0, 0.09, 0.05), Vector3(1.0, 0.56, 0.16), Vector3(0.12, 0.95, 0.22), Vector3(0.16, 0.34, 1.0), Vector3(0.95, 0.92, 0.84), Vector3(0.78, 0.18, 0.95)]
	var shells := MultiMeshInstance3D.new(); var dots: CastFx.Points; var smoke: CastFx.Points; var live: Array = []; var puffs: Array = []; var own := []; var _beat := {}; var _town := -1; var _clock := 0.0
	func _init() -> void:
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_colors = true; mm.use_custom_data = true; mm.mesh = _mesh(); mm.instance_count = MOST; mm.visible_instance_count = 0; shells.multimesh = mm
		shells.material_override = CastHeavens.shaded("shell"); shells.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; shells.custom_aabb = AABB(Vector3.ONE * -12000.0, Vector3.ONE * 24000.0); add_child(shells)
		dots = CastFx.Points.new(MOST * 3); smoke = CastFx.Points.new(14); smoke.material_override.set_shader_parameter("dot", CastFx.puff_texture()); add_child(dots); add_child(smoke); visible = false
	func clear() -> void: live = []; puffs = []; own = []; _beat = {}; _town = -1; visible = false
	static func _mesh() -> ArrayMesh:
		var v := PackedVector3Array(); var x := PackedInt32Array(); const AT := [0.0, 0.12, 0.3, 0.55, 1.0]
		for k in 120:
			for s in AT.size():
				var n := v.size(); v.append(Vector3(k, AT[s], -1)); v.append(Vector3(k, AT[s], 1))
				if s > 0: for q: int in [-2, -1, 0, -1, 1, 0]: x.append(n + q)
		var a := []; a.resize(Mesh.ARRAY_MAX); a[Mesh.ARRAY_VERTEX] = v; a[Mesh.ARRAY_INDEX] = x; var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a); return m

	## A private display that begins now.
	func fire(at: Vector3, across: Vector3, r: float, length: float) -> void: _beat.erase(9); own = [{"which": 9, "t": 0.0, "length": length, "at": at, "across": across, "r": r}]
	## at: world place under the display, across: unit vector along which the shells spread
	func _public(which: int, t: float, length: float, at: Vector3, across: Vector3, r: float) -> void:
		var i := int(t / CastHeavens.Plan.SLOT) + 2; var from: int = _beat.get(which, i - 6)      # begun in the middle: what already burns is there at once
		for b in range(maxi(from + 1, i - 6), i + 1):
			for q: Dictionary in CastHeavens.Plan.beat(b, length, which):
				_add(at + across * float(q.side) * r * 2.2 + Vector3(0, r * (1.15 + 0.95 * float(q.up)), 0), _clock + float(q.t) - t, r * float(q.size), q.type, HUES[q.hue], true, fposmod(b * 7.31 + q.t * 3.7, 97.0))
		_beat[which] = maxi(from, i)
	func _add(p: Vector3, born: float, r: float, type: int, hue: Vector3, big: bool, seed_: float) -> void:
		if born < _clock - 4.5: return
		live.append({"p": p, "born": born, "r": r, "type": type, "hue": hue, "big": big, "seed": seed_, "open": born < _clock - 0.5})

	func step(delta: float, c: Dictionary, sky: CastHeavens) -> void:
		_clock += delta; var here := Vector3(c.x, 0, c.z); var ground: float = c.sea
		if c.miami and c.rain < 0.5:
			var t := CastHeavens.Plan.show_time(c.now)
			if t >= 0.0:
				var day := CastHeavens.Plan.day_key(c.now)
				for w in CastHeavens.Plan.SHOWS.size():
					var s: Dictionary = CastHeavens.Plan.SHOWS[w]; if not day in s.days: continue
					var q := CastHeavens.Plan.world(s.at[0], s.at[1]); var at := Vector3(q.x, ground, q.y); var gap := at - here; gap.y = 0.0
					if gap.length() < 10500.0: _public(w, t, CastHeavens.Plan.LENGTH[day], at, gap.normalized().cross(Vector3.UP), s.r)
			var busy := CastHeavens.Plan.backyard(c.now); var i := int(float(c.now) / 0.45)
			if busy > 0.0 and i != _town and delta > 0.0:                    # the whole town's own rockets: small, low, over the roofs in every direction
				_town = i; var D := func(k: int) -> float: return CastHeavens.Plan.dice(i % 1000003, 991, k)
				if D.call(1) < busy * 0.9:
					var f := Vector3(c.fwd.x, 0, c.fwd.y).rotated(Vector3.UP, D.call(2) * 1.5 - 0.75); var p: Vector3 = here + f * exp(lerpf(log(420.0), log(3800.0), D.call(3))); var y: float = c.y + 48.0 + 75.0 * D.call(4)
					_add(Vector3(p.x, y, p.z), _clock + 1.0, 16.0 + 24.0 * D.call(5), [0, 0, 1, 5, 6, 2][int(D.call(6) * 6.0)], HUES[int(D.call(7) * 6.0)], false, D.call(8) * 90.0)
		for q: Dictionary in own: _public(q.which, q.t, q.length, q.at, q.across, q.r); q.t += delta        # small ones: a wedding, a game, other places
		own = own.filter(func(q: Dictionary) -> bool: return q.t < q.length + 1.0)
		live = live.filter(func(q: Dictionary) -> bool: return _clock - float(q.born) < 5.4); visible = not live.is_empty() or not puffs.is_empty(); if not visible: return
		var f := Vector3(c.fwd.x, 0, c.fwd.y); var n := 0; var m := 0; var mm := shells.multimesh; var glow := Vector3.ZERO; var base := 170.0 * float(c.k)
		live.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.p.distance_squared_to(here) / (a.r * a.r) < b.p.distance_squared_to(here) / (b.r * b.r))
		for q: Dictionary in live:
			var a: float = _clock - q.born; var rel: Vector3 = q.p - c.origin; var way: Vector3 = rel - c.eye; var d := way.length(); var dim := exp(-d * c.haze); var ahead := way.dot(f) > -d * 0.2
			var env := smoothstep(-0.01, 0.02, a) * (exp(-a * 3.2) + (0.5 * exp(-a * 0.9) if q.type == 2 or q.type == 4 else 0.0)); var power: float = env * 2.6e6 * pow(q.r / 100.0, 2.0) * (2.5 if q.type == 6 else 1.0)
			if a > 0.0: var lux: Vector3 = (q.hue as Vector3).lerp(Vector3(1, 0.8, 0.6), 0.35) * power / maxf(d * d, 4e4) * dim; sky.lit(way / d, lux); glow += lux
			if not q.open and a >= 0.0:
				q.open = true; if d < 7000.0: sky.hear(d / 343.0, "firework_far", clampf(q.r / 100.0 * 1300.0 / d, 0.05, 1.0)); sky.mirror_now()
				if q.big and puffs.size() < 14: puffs.append({"p": q.p, "born": _clock, "r": q.r, "seed": q.seed})
			if not ahead or m >= MOST * 3 - 2: continue
			if a < 0.0:                                                                   # the shell on its way up, its spark dying as it slows
				var u := clampf(1.0 + a / (2.0 if q.big else 1.0), 0.0, 1.0); var y: float = q.p.y - ground; dots.put(m, rel - Vector3(sin(q.seed) * y * 0.06 * (1.0 - u), y * (1.0 - u) * (1.0 - u), 0), 1.5, Color(1.0, 0.62, 0.30) * minf(base * 0.7, BRIGHT) * dim * smoothstep(0.0, 0.08, u) * smoothstep(1.0, 0.75, u)); m += 1; continue
			if a < 0.5: var g: float = exp(-a * 13.0) * (2.2 if q.type == 6 else 0.8) * dim; dots.put(m, rel, q.r * 0.55, Color(1.0, 0.88, 0.74) * minf(base * 0.5, BRIGHT) * g); m += 1
			if n < MOST: var h: Vector3 = (q.hue as Vector3) * minf(base, BRIGHT); mm.set_instance_transform(n, Transform3D(Basis(), rel)); mm.set_instance_custom_data(n, Color(a, q.type, q.seed, q.r)); mm.set_instance_color(n, Color(h.x, h.y, h.z, dim)); n += 1
		mm.visible_instance_count = n; dots.multimesh.visible_instance_count = m
		puffs = puffs.filter(func(q: Dictionary) -> bool: return _clock - float(q.born) < 26.0); var w: Vector2 = c.wind; var k := 0
		for q: Dictionary in puffs:                                                       # smoke is seen only as far as the next shells light it
			var a: float = _clock - q.born; var rel: Vector3 = q.p + Vector3(w.x, -0.4, w.y) * a - c.origin; var near := Vector3.ZERO
			for l: Dictionary in live: var b: float = _clock - l.born; if b > 0.0 and b < 2.0: near += (l.hue as Vector3).lerp(Vector3(1, 0.85, 0.7), 0.4) * exp(-b * 2.2) * l.r * l.r / (l.r * l.r + 0.35 * (l.p as Vector3).distance_squared_to(q.p))
			var v := near * minf(0.022 * base, 0.22) * smoothstep(0.4, 3.5, a) * smoothstep(26.0, 8.0, a) * exp(-rel.distance_to(c.eye) * c.haze); smoke.put(k, rel, q.r * (0.9 + 1.5 * (1.0 - exp(-a * 0.16))), Color(v.x, v.y, v.z)); k += 1
		smoke.multimesh.visible_instance_count = k

# ---------------------------------------------------------------- rainbow
class Bow extends MeshInstance3D:
	const R := 2600.0                                        # houses nearer than the curtain of rain stand in front of it
	var power := 0.0; var _mat: ShaderMaterial
	func _make() -> void:
		var t := CastHeavens.Plan.bow_table(); var im := Image.create_empty(t.size(), 1, false, Image.FORMAT_RGBAH); for i in t.size(): im.set_pixel(i, 0, Color(t[i].x, t[i].y, t[i].z))
		_mat = CastHeavens.shaded("rainbow", {"bows": ImageTexture.create_from_image(im)}); material_override = _mat; cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; var v := PackedVector3Array(); var x := PackedInt32Array()
		for i in 97:
			var a := TAU * i / 96.0; for q: float in [30.0, 57.5]: var s := deg_to_rad(q); v.append(Vector3(sin(s) * cos(a), sin(s) * sin(a), -cos(s)) * R)
			if i > 0: for q: int in [-2, -1, 0, -1, 1, 0]: x.append(i * 2 + q)
		var arr := []; arr.resize(Mesh.ARRAY_MAX); arr[Mesh.ARRAY_VERTEX] = v; arr[Mesh.ARRAY_INDEX] = x; var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr); mesh = m
	func step(delta: float, c: Dictionary, wanted: bool) -> void:
		var sun: Vector3 = c.sun; var direct: Vector3 = c.rig.sun_klux; var fit := wanted and sun.y > 0.02 and sun.y < 0.66 and direct.y > 3.0
		power = move_toward(power, 1.0 if fit else 0.0, delta / 25.0); visible = power > 0.01; if not visible: return
		if _mat == null: _make()
		var anti := -sun.normalized(); global_transform = Transform3D(Basis.looking_at(anti, Vector3.UP), c.eye); var l := direct * 0.020 * 1000.0 * float(c.k) * smoothstep(0.0, 1.0, power)
		_mat.set_shader_parameter("light", l); _mat.set_shader_parameter("opposite", anti); _mat.set_shader_parameter("curtain", Vector2(fposmod(float(c.now) * 0.006, 628.0), 0.35))

# ---------------------------------------------------------------- aircraft
class Aircraft extends Node3D:
	const MOST := 14; const LAMPS := 7
	var lamps: CastFx.Points; var bodies := MultiMeshInstance3D.new()
	func _init() -> void:
		lamps = CastFx.Points.new(MOST * LAMPS); add_child(lamps); var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = airliner(); mm.instance_count = MOST; mm.visible_instance_count = 0; bodies.multimesh = mm; bodies.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; bodies.custom_aabb = AABB(Vector3.ONE * -13000.0, Vector3.ONE * 26000.0)
		var m := StandardMaterial3D.new(); m.vertex_color_use_as_albedo = true; m.roughness = 0.38; m.cull_mode = BaseMaterial3D.CULL_DISABLED; bodies.material_override = m; add_child(bodies)
	func step(c: Dictionary) -> void:
		var n := 0; var i := 0; visible = c.miami; if not visible: return
		var cam := get_viewport().get_camera_3d(); var px := 2.4 / (maxf(get_viewport().get_visible_rect().size.x, 64.0) * get_viewport().scaling_3d_scale * 1.9626) if cam else 0.001; var t := fposmod(float(c.now), 100000.0); var hidden := smoothstep(0.62, 0.9, float(c.rig.weather.get("cover", 0.0)))
		var ceiling := lerpf(9000.0, float(c.rig.weather.get("base", 1200.0)), hidden)
		for q: Dictionary in CastHeavens.Plan.aircraft(c.now, (c.wind as Vector2).x < 1.5):
			if n >= MOST: break
			var p: Vector3 = q.p + Vector3(0, c.sea, 0) - c.origin; var way: Vector3 = p - c.eye; var d := way.length(); if d > 11500.0 or way.dot(Vector3(c.fwd.x, 0, c.fwd.y)) < 0.35 * d: continue
			var seen := smoothstep(ceiling + 60.0, ceiling - 90.0, (q.p as Vector3).y); if seen <= 0.0: continue
			var b := Basis.looking_at(q.d, Vector3.UP); bodies.multimesh.set_instance_transform(n, Transform3D(b if seen > 0.5 else Basis.from_scale(Vector3.ONE * 0.001), p)); n += 1
			var dim := exp(-d * c.haze) * seen; var facing := maxf(0.0, (q.d as Vector3).dot(-way / d)); var off := rad_to_deg(acos(clampf(facing, 0.0, 1.0))); var beat := fposmod(t * 0.92 + float(q.id % 17) * 0.137, 1.0); var blink := 1.0 if beat < 0.045 or beat > 0.10 and beat < 0.145 else 0.0; var beacon := 1.0 if fposmod(t * 0.83 + float(q.id % 13) * 0.21, 1.0) < 0.12 else 0.0
			var beam := 9e5 * exp(-off * off / 160.0) + 2500.0 * facing + 20.0; var right: bool = (q.d as Vector3).cross(Vector3.UP).dot(way) < 0.0
			for l: Array in [[Vector3(0, -1.0, -14.0), beam, Vector3(1.0, 0.95, 0.86)], [Vector3(-17.4, 0.6, 4.0), 60.0 if not right else 5.0, Vector3(1.0, 0.05, 0.03)], [Vector3(17.4, 0.6, 4.0), 60.0 if right else 5.0, Vector3(0.05, 1.0, 0.35)], [Vector3(0, 1.2, 18.0), 45.0 * (1.0 - facing), Vector3(1.0, 0.95, 0.85)], [Vector3(0, -2.2, 0), 420.0 * beacon, Vector3(1.0, 0.05, 0.03)], [Vector3(-17.4, 0.6, 5.0), 2600.0 * blink, Vector3.ONE], [Vector3(17.4, 0.6, 5.0), 2600.0 * blink, Vector3.ONE]]:
				var least := d * px; var v: float = float(l[1]) / (least * least * 0.6) * float(c.k) * dim; var size := least * clampf(pow(v / BRIGHT, 0.22), 1.0, 3.2); v = minf(v, BRIGHT); var h: Vector3 = l[2]; lamps.put(i, p + b * (l[0] as Vector3), size, Color(h.x, h.y, h.z) * v if v > 0.004 else Color.BLACK); i += 1
		bodies.multimesh.visible_instance_count = n; lamps.multimesh.visible_instance_count = i
	## A twin-engined airliner of 37 m, nose to -Z: about 300 triangles, seen from half a kilometre at the nearest.
	static func airliner() -> ArrayMesh:
		var s := SurfaceTool.new(); s.begin(Mesh.PRIMITIVE_TRIANGLES); var white := Color(0.80, 0.81, 0.82); var grey := Color(0.42, 0.44, 0.47); var tail := Color(0.10, 0.17, 0.30)
		var tube := func(rings: Array, x: float, y: float, col: Color) -> void:       # rings: [z, radius, lift]
			for i in rings.size() - 1:
				for k in 10:
					var w := []
					for q: Array in [[0, 0], [1, 0], [0, 1], [0, 1], [1, 0], [1, 1]]: var g: Array = rings[i + q[1]]; var a: float = TAU * (k + q[0]) / 10.0; w.append([Vector3(x + cos(a) * g[1], y + g[2] + sin(a) * g[1], g[0]), Vector3(cos(a), sin(a), 0)])
					for e: Array in w: s.set_color(col if e[1].y > -0.5 else grey); s.set_normal(e[1]); s.add_vertex(e[0])
		tube.call([[-18.6, 0.05, -0.5], [-18.0, 0.75, -0.4], [-16.4, 1.5, -0.15], [-14.0, 1.97, 0.0], [8.0, 1.97, 0.0], [13.0, 1.45, 0.45], [18.6, 0.25, 1.1]], 0.0, 0.0, white)
		for x: float in [-5.8, 5.8]: tube.call([[-5.6, 0.95, 0.0], [-4.9, 1.12, 0.0], [-2.2, 1.0, 0.0], [-0.6, 0.55, 0.0]], x, -1.75, white)
		var fin := func(p: Array, col: Color) -> void:                                # four corners, seen from both sides
			var n := (p[1] - p[0]).cross(p[3] - p[0]).normalized() as Vector3; if n.y < 0.0: n = -n
			for k: int in [0, 1, 2, 0, 2, 3]: s.set_color(col); s.set_normal(n); s.add_vertex(p[k])
		for m: float in [-1.0, 1.0]:
			fin.call([Vector3(1.6 * m, -1.1, -4.8), Vector3(17.0 * m, 0.5, 4.6), Vector3(17.0 * m, 0.5, 6.1), Vector3(1.6 * m, -1.1, 2.6)], grey); fin.call([Vector3(17.0 * m, 0.5, 4.6), Vector3(17.5 * m, 2.6, 6.2), Vector3(17.5 * m, 2.6, 6.9), Vector3(17.0 * m, 0.5, 6.1)], tail); fin.call([Vector3(0.7 * m, 1.1, 13.6), Vector3(6.2 * m, 1.7, 17.2), Vector3(6.2 * m, 1.7, 18.5), Vector3(0.7 * m, 1.1, 16.8)], white)
		fin.call([Vector3(0, 1.7, 11.0), Vector3(0, 7.6, 16.6), Vector3(0, 7.6, 18.9), Vector3(0, 1.2, 17.0)], tail); return s.commit()

# ---------------------------------------------------------------- trails of high aircraft
## They stand in the sun while it is already below the horizon of the street: white by day, gold and rose for a quarter of an hour after sunset. One draw call when one is ahead, else none.
class Trails extends MeshInstance3D:
	const MOST := 3
	var _mat: ShaderMaterial
	func _init() -> void: visible = false; cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; custom_aabb = AABB(Vector3.ONE * -12000.0, Vector3.ONE * 24000.0)
	func step(c: Dictionary) -> void:
		visible = false; var high := rad_to_deg(asin(clampf((c.sun as Vector3).y, -1.0, 1.0))) + 3.3; if not c.miami or high < 0.0 or c.rain > 0.05: return      # up there the sun sets later
		var clear := smoothstep(0.75, 0.45, float(c.rig.weather.get("cover", 0.0))); if clear <= 0.0: return
		var eye: Vector3 = c.eye + c.origin; var f := Vector3(c.fwd.x, 0, c.fwd.y); var a := PackedVector3Array(); var b := PackedVector3Array(); var l := PackedVector3Array()
		var way := 1.0 / maxf(sin(deg_to_rad(high)), 0.035); var sun := Vector3(exp(-0.035 * way), exp(-0.075 * way), exp(-0.125 * way)) * 110.0 * smoothstep(0.0, 1.2, high); var glow := sun * 0.13 / PI * 1000.0 * float(c.k) * clear      # klux up there, a thin sheet of ice that scatters an eighth of it
		for q: Dictionary in CastHeavens.Plan.trails(c.now):
			var h: Vector3 = q.head - eye; var t: Vector3 = q.tail - eye; if a.size() == MOST: break
			if h.normalized().dot(f) < 0.5 and t.normalized().dot(f) < 0.5: continue
			a.append(h); b.append(t); l.append(glow)
		if a.is_empty(): return
		if _mat == null: _make()
		while a.size() < MOST: a.append(Vector3.ZERO); b.append(Vector3.ZERO); l.append(Vector3.ZERO)
		visible = true; CastHeavens.behind(_mat, c.rig); _mat.set_shader_parameter("head", a); _mat.set_shader_parameter("tail", b); _mat.set_shader_parameter("light", l)
	func _make() -> void:
		var v := PackedVector3Array(); var x := PackedInt32Array()
		for k in MOST:
			for i in 13:
				var n := v.size(); v.append(Vector3(i / 12.0, -1, k)); v.append(Vector3(i / 12.0, 1, k))
				if i > 0: for q: int in [-2, -1, 0, -1, 1, 0]: x.append(n + q)
		var r := []; r.resize(Mesh.ARRAY_MAX); r[Mesh.ARRAY_VERTEX] = v; r[Mesh.ARRAY_INDEX] = x; var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, r); mesh = m; _mat = CastHeavens.shaded("contrail"); material_override = _mat

# ---------------------------------------------------------------- fans of light at dawn and dusk
class Fans extends Node3D:
	var cards: Array = []
	func step(c: Dictionary) -> void:
		var sun: Vector3 = c.sun; var cover: float = c.rig.weather.get("cover", 0.0); var e := CastHeavens.Plan.fan_day(c.now) * smoothstep(-0.095, -0.03, sun.y) * smoothstep(0.16, 0.05, sun.y) * smoothstep(0.12, 0.3, cover) * smoothstep(0.85, 0.65, cover); visible = e > 0.02; if not visible: return
		if cards.is_empty():
			for i in 2: var m := MeshInstance3D.new(); var q := QuadMesh.new(); q.size = Vector2.ONE * 14600.0; m.mesh = q; m.material_override = CastHeavens.shaded("fans"); m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.custom_aabb = AABB(Vector3.ONE * -8000.0, Vector3.ONE * 16000.0); add_child(m); cards.append(m)
		for i in 2:
			var d := (sun if i == 0 else -sun).normalized(); var m: MeshInstance3D = cards[i]; m.look_at_from_position(c.eye + d * 7000.0, c.eye, Vector3.UP); m.rotate_object_local(Vector3.UP, PI); var sky: Vector3 = c.rig.sky_klux + c.rig.sun_klux * 0.05
			var l := Vector3(1.0, 0.62, 0.42) * sky.y / PI * 1000.0 * float(c.k) * e * (0.55 if i == 0 else 0.28); m.material_override.set_shader_parameter("light", l); m.material_override.set_shader_parameter("middle", d); m.material_override.set_shader_parameter("phase", fposmod(float(c.now) * 0.004, 31.0))

# ---------------------------------------------------------------- a storm far away
## Heat lightning: a thunderhead below the horizon's haze, 50 km off, that shows only when it flashes inside. No sound reaches this far.
class FarStorm extends MeshInstance3D:
	var on := false; var _r := RandomNumberGenerator.new(); var _s: Array = []; var _t := 0.0; var _wait := 0.8; var _mat: ShaderMaterial
	func _init() -> void: cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; custom_aabb = AABB(Vector3.ONE * -3000.0, Vector3.ONE * 6000.0); visible = false
	func stop() -> void: on = false; visible = false; _s = []
	func step(delta: float, c: Dictionary, to: Vector3, least: float, most: float) -> void:
		if not on:
			on = true; _r.seed = int(float(c.now) / 3600.0); _t = 0.0; _wait = 0.8
			if _mat == null: var q := QuadMesh.new(); q.size = Vector2(5200.0, 1500.0); mesh = q; _mat = CastHeavens.shaded("far_storm"); material_override = _mat
			_mat.set_shader_parameter("seed", _r.randf() * 89.0)
		_t += delta
		if _t > (float(_s[-1][0]) if not _s.is_empty() else 0.0) + _wait: _s = CastHeavens.Plan.strokes(_r, false); _t = 0.0; _wait = 0.9 + _r.randf_range(least, most); _mat.set_shader_parameter("from", Vector2(_r.randf_range(0.28, 0.72), _r.randf_range(0.2, 0.62)))
		var e := CastHeavens.Plan.glow(_s, _t); visible = e > 0.004; if not visible: return
		var at: Vector3 = c.eye + to * 11000.0 + Vector3(0, 660, 0); look_at_from_position(at, c.eye + Vector3(0, 660, 0), Vector3.UP); rotate_object_local(Vector3.UP, PI)
		CastHeavens.behind(_mat, c.rig); _mat.set_shader_parameter("light", Vector3(1.0, 0.86, 0.74) * e * minf(60.0 * float(c.k), 5.0) * exp(-6000.0 * float(c.haze)))
