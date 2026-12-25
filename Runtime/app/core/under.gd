class_name Under extends Node3D
## What changes when the drive goes under a bridge: the eye opens slowly, the road below is dark and stays dry, lamps burn under the deck, rain stops and
## runs off its edge. One table per place, made by Runtime/worldgen/wg_under.py: <world>/under.json from the built decks, else core/under_<slug>.json from the laser scan (no lamps).
## For others, every frame: `cover` 0..1 share of the sky lost at the car, `echo` 0..1 and `room` for the sound, `roof` metres above the road (0 = open).
var main: Node3D
var sites: Array = []
var cover := 0.0
var roof := 0.0
var echo := 0.0                       # follows in a third of a second, like the ear
var room := {"rt60": 0.0, "predelay_ms": 0.0}
var opened := 0.0                     # stops this script has put on rig.ev_bias; stays 0 when the rig has a light meter of its own ("eye")
var lit := 0                          # lamps now shining
var flow := 0.0                       # water running off the edges
const LAMP_CD := 950.0                # 8000 lumen, half of it wide: 25 to 40 lux on the road, as under real viaducts
const LAMP_NITS := 9000.0
const REAL := 4                       # lights at once, without shadows
const NEAR := 95.0
var _lights: Array[OmniLight3D] = []
var _glass: ShaderMaterial
var _drip: ShaderMaterial
var _origin := Vector3.INF
var _known := {}

## Stops to open for the light lost at the car. sun: 1 when the sun shone on the road outside. Two thirds, as an eye does; the first half stop is left alone.
static func stops(sky: float, sun: float, lost: float) -> float:
	var all := sky + sun
	if all <= 0.0: return 0.0
	var here := sky * (1.0 - lost) + sun * (1.0 - smoothstep(0.25, 0.75, lost)) + 0.03 * all      # what sunlit ground outside throws in
	return clampf(0.66 * (log(all / here) / log(2.0) - 0.5), 0.0, 2.0)

static func read(slug: String, dir: String) -> Array:
	for p: String in [dir.path_join("under.json") if dir != "" else "", "res://core/under_%s.json" % slug]:
		if p == "" or not FileAccess.file_exists(p): continue
		var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(p))
		if d is Dictionary and d.get("schema", "") == "p992.under/1": return d.sites
	return []

func open(slug: String, dir := "") -> void:
	for c in get_children(): c.queue_free()
	_lights.clear(); cover = 0.0; roof = 0.0; echo = 0.0; _origin = Vector3.INF; _known = {}
	sites = read(slug, dir)
	for s: Dictionary in sites: _build(s)
	if sites.any(func(s: Dictionary) -> bool: return not s.lamps.is_empty()):
		for i in REAL:
			var l := OmniLight3D.new(); l.omni_range = 19.0; l.omni_attenuation = 2.0; l.shadow_enabled = false; l.light_specular = 0.6; l.visible = false
			add_child(l); _lights.append(l)

func _build(s: Dictionary) -> void:
	var root := Node3D.new(); add_child(root); s.node = root
	var m: Dictionary = s.map; var n := int(m.n); var lost := Marshalls.base64_to_raw(m.lost); var dry := Marshalls.base64_to_raw(m.dry)
	# The dark below. A decal gives the road its missing sky (occlusion) and takes the wet shine off it, without a change to any road shader. Cars are left out: they lie on layer 2.
	var a := Image.create(n, n, false, Image.FORMAT_RGBA8); var o := Image.create(4, 4, false, Image.FORMAT_RGBA8); o.fill(Color(0.0, 0.88, 0.0))
	for y in n:
		for x in n:
			var i := y * n + x; var k := lost[i] / 255.0; var edge := minf(minf(x, y), minf(n - 1 - x, n - 1 - y)) / 6.0
			a.set_pixel(x, y, Color(0.5, 0.5, 0.5, clampf((k - 0.04) * 0.98, 0.0, 0.92) * clampf(edge, 0.0, 1.0)))
	a.generate_mipmaps(); o.generate_mipmaps()
	var d := Decal.new(); var tall := float(m.high) - float(m.low) + 2.4
	d.size = Vector3(2.0 * float(m.half), tall, 2.0 * float(m.half)); d.position = Vector3(m.x, (float(m.high) + float(m.low)) / 2.0, m.z)
	d.texture_albedo = ImageTexture.create_from_image(a); d.texture_orm = ImageTexture.create_from_image(o); d.albedo_mix = 0.0
	d.upper_fade = 0.02; d.lower_fade = 0.02; d.normal_fade = 0.0; d.cull_mask = 1; d.distance_fade_enabled = true; d.distance_fade_begin = 220.0; d.distance_fade_length = 60.0
	root.add_child(d); s.decal = d; s.dry_bits = dry; s.n = n
	var at: Array = s.lamps
	if not at.is_empty(): _fittings(root, s)
	_edges(root, s)

## Flat steel boxes with a pane, bolted under the deck; about one in nine has failed.
func _fittings(root: Node3D, s: Dictionary) -> void:
	if _glass == null:
		_glass = ShaderMaterial.new(); var sh := Shader.new()
		sh.code = "shader_type spatial;\nuniform float glow = 0.0;\nuniform vec3 tone = vec3(1.0, 0.93, 0.80);\nvoid fragment() { bool pane = COLOR.r > 0.5; ALBEDO = pane ? vec3(0.5) : vec3(0.21, 0.215, 0.21); ROUGHNESS = pane ? 0.3 : 0.6; METALLIC = 0.0; EMISSION = pane ? tone * glow * COLOR.g : vec3(0.0); }"
		_glass.shader = sh
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in s.lamps.size():
		var l: Array = s.lamps[i]; var ok := 0.0 if absi(hash([int(l[0]), int(l[2]), 9])) % 9 == 0 else 1.0
		l.append(ok); var c := Vector3(float(l[0]) - float(s.map.x), l[1], float(l[2]) - float(s.map.z)); var u := Vector3(l[3], 0, l[4]).normalized(); var v := u.cross(Vector3.UP)
		_box(st, c + Vector3.DOWN * 0.13, u * 0.34, v * 0.17, 0.13, Color(0, 0, 0)); _box(st, c + Vector3.DOWN * 0.285, u * 0.27, v * 0.12, 0.025, Color(1, ok, 0))
	var mi := MeshInstance3D.new(); mi.mesh = st.commit(); mi.material_override = _glass; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.position = Vector3(s.map.x, 0, s.map.z); mi.visibility_range_end = 400.0; root.add_child(mi); s.fittings = mi

static func _box(st: SurfaceTool, c: Vector3, u: Vector3, v: Vector3, h: float, col: Color) -> void:
	var y := Vector3.UP * h
	for f: Array in [[u, v, y], [-u, -v, y], [v, -u, y], [-v, u, y], [-y, u, v], [y, v, u]]:
		var n: Vector3 = f[0]; var a: Vector3 = f[1]; var b: Vector3 = f[2]; var q := [c + n - a - b, c + n + a - b, c + n + a + b, c + n - a + b]
		if (a.cross(b)).dot(n) > 0.0: q.reverse()      # clockwise seen from outside is the front here
		for k: int in [0, 1, 2, 0, 2, 3]: st.set_color(col); st.set_normal(n.normalized()); st.add_vertex(q[k])

func _edges(root: Node3D, s: Dictionary) -> void:
	if s.edges.is_empty(): return
	if _drip == null:
		_drip = ShaderMaterial.new(); _drip.shader = load("res://shaders/under_drip.gdshader"); var f := FastNoiseLite.new(); f.frequency = 0.03; f.seed = 992
		_drip.set_shader_parameter("noise_t", ImageTexture.create_from_image(f.get_seamless_image(64, 64)))
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); var o := Vector3(s.map.x, 0, s.map.z)
	for e: Array in s.edges:
		var run := 0.0
		for i in e.size() - 1:
			var a := Vector3(e[i][0], e[i][1], e[i][2]) - o; var b := Vector3(e[i + 1][0], e[i + 1][1], e[i + 1][2]) - o; var l := a.distance_to(b); var ha: float = a.y - float(e[i][3]); var hb: float = b.y - float(e[i + 1][3])
			for q: Array in [[a, run, 0.0], [b, run + l, 0.0], [b + Vector3.DOWN * hb, run + l, hb], [a, run, 0.0], [b + Vector3.DOWN * hb, run + l, hb], [a + Vector3.DOWN * ha, run, ha]]: st.set_uv(Vector2(q[1], q[2])); st.set_normal(Vector3.UP); st.add_vertex(q[0])
			run += l
	var mi := MeshInstance3D.new(); mi.mesh = st.commit(); mi.material_override = _drip; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; mi.layers = 2; mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	mi.position = o; mi.visibility_range_end = 160.0; mi.visible = false; root.add_child(mi); s.water = mi

## Sky lost and roof at a place of the world (metres, not the moving origin): along the drive from the table, blended between its points.
func at(x: float, z: float) -> Vector2:
	for s: Dictionary in sites:
		if absf(x - float(s.map.x)) > float(s.map.half) or absf(z - float(s.map.z)) > float(s.map.half): continue
		var best := 900.0; var out := Vector2.ZERO; var w: Array = s.way
		for i in w.size() - 1:
			var a := Vector2(w[i][0], w[i][2]); var b := Vector2(w[i + 1][0], w[i + 1][2]); var ab := b - a; var t := clampf((Vector2(x, z) - a).dot(ab) / maxf(ab.length_squared(), 1e-6), 0.0, 1.0)
			var d := (a + ab * t).distance_squared_to(Vector2(x, z))
			if d < best: best = d; out = Vector2(lerpf(w[i][3], w[i + 1][3], t), w[i][4] if t < 0.5 else w[i + 1][4])
		if best < 900.0: return out
	return Vector2.ZERO

## Is the road dry here, right under a deck?
func dry(x: float, z: float) -> bool:
	for s: Dictionary in sites:
		var c := 2.0 * float(s.map.half) / s.n; var i := int((x - float(s.map.x) + float(s.map.half)) / c); var j := int((z - float(s.map.z) + float(s.map.half)) / c)
		if i < 0 or j < 0 or i >= s.n or j >= s.n: continue
		var k: int = j * s.n + i
		return (s.dry_bits[k >> 3] >> (7 - (k & 7))) & 1 == 1
	return false

## Once a frame, after the camera has its place and before rain is drawn. e: the car, w: the weather of this frame (a copy with less rain comes back while the camera is under a roof).
func frame(e: Dictionary, w: Dictionary, origin: PackedFloat64Array, cam: Camera3D, delta: float) -> Dictionary:
	if sites.is_empty(): return w
	var rig: Node = main.rig; var o := Vector3(origin[0], origin[1], origin[2])
	if o != _origin: _origin = o; position = -o
	var here := at(e.x, e.z); var c := cam.global_position + o; var eye := at(c.x, c.z)
	cover = here.x; roof = here.y
	var want := smoothstep(0.35, 0.85, here.x) * (1.0 - smoothstep(9.0, 22.0, here.y)); echo = want if delta <= 0.0 else move_toward(echo, want, delta / 0.33)
	room.predelay_ms = 2.0 * maxf(roof if roof > 0.0 else 6.0, 3.0) / 0.343; room.rt60 = lerpf(0.35, 1.1, here.x) if echo > 0.0 else 0.0
	# The eye. A rig that measures its own picture (field "eye") does this better; then nothing is added.
	var day: float = 1.0 - rig.night; var sky: float = rig.sky_klux.dot(Vector3(0.2126, 0.7152, 0.0722)); var sun: float = rig.sun_klux.dot(Vector3(0.2126, 0.7152, 0.0722)) * maxf(rig.sun_dir.y, 0.0)
	var more := 0.0 if "eye" in rig else stops(sky, sun, lerpf(eye.x, here.x, 0.5)) * day
	if more != opened: rig.ev_bias += more - opened; opened = more
	_shine(rig, c, o)
	# Water: starts with the rain, goes on for minutes after it.
	var rain: float = w.get("rain", 0.0); var wish := clampf(rain * 1.25 + 0.3 * maxf(float(w.get("wetness", 0.0)) - 0.35, 0.0), 0.0, 1.0); flow = wish if delta <= 0.0 else move_toward(flow, wish, delta / 8.0)
	if _drip and flow > 0.03: var g: Color = rig.grey_card(); _drip.set_shader_parameter("flow", flow); _drip.set_shader_parameter("light", Vector3(g.r, g.g, g.b) * 2.2)
	for s: Dictionary in sites: if s.has("water"): s.water.visible = flow > 0.03
	if eye.y > 0.0 and maxf(rain, w.get("snowfall", 0.0)) > 0.0:
		w = w.duplicate(); var k := 1.0 - smoothstep(0.35, 0.65, eye.x)
		w.rain = rain * k; w.snowfall = float(w.get("snowfall", 0.0)) * k
	return w

## Lamps under a deck burn by day as well where it is long or low enough to be dark; everywhere from dusk.
static func burns(s: Dictionary, night: float) -> float:
	return 1.0 if float(s.deep) > 0.6 and float(s.under_m) >= 14.0 else smoothstep(0.05, 0.3, night)

func _shine(rig: Node, eye: Vector3, o: Vector3) -> void:
	lit = 0
	if _lights.is_empty(): return
	var near := []; var glow := 0.0
	for s: Dictionary in sites:
		var on := burns(s, rig.night)
		if absf(eye.x - float(s.map.x)) > float(s.map.half) + 330.0 or absf(eye.z - float(s.map.z)) > float(s.map.half) + 330.0: continue
		glow = maxf(glow, on)
		for l: Array in s.lamps:
			if l[5] <= 0.0 or on <= 0.0: continue
			var p := Vector3(l[0], l[1], l[2]); var d := p.distance_to(eye)
			if d < NEAR: near.append([d, p, on])
	if _glass: _glass.set_shader_parameter("glow", glow * LAMP_NITS * (1.0 if rig.physical else rig.kcd_to_picture() / 1000.0))
	near.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	var reach: float = near[REAL][0] if near.size() > REAL else NAN; if is_nan(reach): reach = NEAR
	for i in _lights.size():
		var l := _lights[i]; l.visible = i < near.size()
		if not l.visible: continue
		l.position = near[i][1] + Vector3.DOWN * 0.5; l.light_color = Color(1.0, 0.93, 0.80).linear_to_srgb()
		rig.set_candela(l, LAMP_CD * near[i][2] * (1.0 - smoothstep(reach * 0.75, reach, near[i][0]))); lit += 1
