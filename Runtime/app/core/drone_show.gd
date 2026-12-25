class_name DroneShow extends MultiMeshInstance3D
## Letters of light over the bay, as a real drone show writes them: outlined letters, one lamp every few metres, up from the water, a heart, the
## words, a heart again, down. The flight is worked out in the shader; the processor only starts each figure. One draw call, two triangles a drone.
const MOST := 640
const LETTER := 24.0          # height of a capital, metres
const TURN := 5.0             # s from one figure to the next
const PLAN := [["heart", 7.0], ["words", 46.0], ["heart", 9.0], ["down", 8.0]]
const FAR := 1500.0           # metres from the car at the start
const ROSE := Color(1.0, 0.16, 0.30); const GOLD := Color(1.0, 0.66, 0.24); const ICE := Color(0.45, 0.75, 1.0)
var words := PackedStringArray()
var at := PackedFloat64Array([0.0, 0.0, 0.0])      # world position of the figures' middle
var right := Vector3.RIGHT
var t := 0.0
var _step := -1
var _since := 0.0
var _here := PackedVector3Array()
var _mat := ShaderMaterial.new()

## Points along the outlines of a line of text, `gap` metres apart, middle at (0, 0), x to the right, y up.
static func outline(line: String, height: float, gap: float) -> PackedVector2Array:
	var out := PackedVector2Array(); var ts := TextServerManager.get_primary_interface(); var font: RID = ThemeDB.fallback_font.get_rids()[0]; var x := 0.0
	var cap := 0.0; for p: Vector3 in ts.font_get_glyph_contours(font, 64, ts.font_get_glyph_index(font, 64, 72, 0)).points: cap = maxf(cap, -p.y)      # an H
	var k := height / cap
	for i in line.length():
		var g := ts.font_get_glyph_index(font, 64, line.unicode_at(i), 0); var c := ts.font_get_glyph_contours(font, 64, g); var from := 0
		for end: int in c.get("contours", PackedInt32Array()):
			var ring := _round(c.points.slice(from, end + 1)); from = end + 1; var whole := 0.0
			for q in ring.size(): whole += ring[q].distance_to(ring[(q + 1) % ring.size()])
			var n := maxi(3, roundi(whole * k / gap)); var each := whole / n; var due := 0.0; var gone := 0.0; var left := n
			for q in ring.size():
				var a := ring[q]; var b := ring[(q + 1) % ring.size()]; var l := a.distance_to(b)
				while due < gone + l and left > 0: left -= 1; out.append((a.lerp(b, (due - gone) / l) + Vector2(x, 0.0)) * Vector2(k, -k)); due += each
				gone += l
		x += ts.font_get_glyph_advance(font, 64, g).x + 2.0
	for i in out.size(): out[i] -= Vector2((x - 2.0) * k * 0.5, height * 0.5)
	return out

## One closed outline of a font (quadratic curves) as a polygon.
static func _round(p: Array) -> PackedVector2Array:
	var full: Array[Vector3] = []; var n := p.size()
	for i in n:
		var a: Vector3 = p[i]; var b: Vector3 = p[(i + 1) % n]; full.append(a)
		if a.z == 0.0 and b.z == 0.0: full.append(Vector3((a.x + b.x) * 0.5, (a.y + b.y) * 0.5, 1.0))      # the point left out between two handles
	var first := 0; while first < full.size() and full[first].z != 1.0: first += 1
	var out := PackedVector2Array(); n = full.size()
	for i in n:
		var a := full[(first + i) % n]; var b := full[(first + i + 1) % n]
		if a.z != 1.0: continue
		out.append(Vector2(a.x, a.y))
		if b.z == 0.0: var c := full[(first + i + 2) % n]; for u: float in [0.2, 0.4, 0.6, 0.8]: out.append(Vector2(a.x, a.y).lerp(Vector2(b.x, b.y), u).lerp(Vector2(b.x, b.y).lerp(Vector2(c.x, c.y), u), u))
	return out

static func heart(n: int, size: float) -> PackedVector2Array:
	var out := PackedVector2Array(); var rows := 3
	for i in n:
		var r := 1.0 - 0.26 * (i % rows); var a := TAU * i / n; out.append(Vector2(16.0 * pow(sin(a), 3.0), 13.0 * cos(a) - 5.0 * cos(2.0 * a) - 2.0 * cos(3.0 * a) - cos(4.0 * a) + 2.0) * r * size / 32.0)
	return out

## `dir`: the way the car looks; `ground`: height of the water or road there.
func start(lines: PackedStringArray, from: PackedFloat64Array, dir: Vector3) -> void:
	words = lines; dir.y = 0.0; dir = dir.normalized(); right = dir.cross(Vector3.UP); at = PackedFloat64Array([from[0] + dir.x * FAR, from[1] + 165.0, from[2] + dir.z * FAR])
	var gap := 2.6; var all := PackedVector2Array()
	while true:                                       # long names: a little wider apart, never more lamps
		all = PackedVector2Array()
		for i in lines.size():
			var l := outline(lines[i], LETTER, gap); var y := ((lines.size() - 1) * 0.5 - i) * LETTER * 1.55
			for p in l: all.append(p + Vector2(0.0, y))
		if all.size() <= MOST: break
		gap *= 1.08
	_words = all; multimesh = MultiMesh.new(); multimesh.transform_format = MultiMesh.TRANSFORM_3D; multimesh.use_colors = true; multimesh.use_custom_data = true
	var q := QuadMesh.new(); q.size = Vector2.ONE; multimesh.mesh = q; multimesh.instance_count = all.size(); _mat.shader = load("res://shaders/drone.gdshader"); material_override = _mat
	cast_shadow = SHADOW_CASTING_SETTING_OFF; gi_mode = GI_MODE_DISABLED; custom_aabb = AABB(Vector3.ONE * -700.0, Vector3.ONE * 1400.0); _here = _pad()
	t = 0.0; _step = -1; _since = 0.0; _next()
var _words := PackedVector2Array()

## Where they stand before and after: rows on a barge, on the water below the figures.
func _pad() -> PackedVector3Array:
	var out := PackedVector3Array(); var side := ceili(sqrt(_words.size() * 3.0))
	for i in _words.size(): out.append(right * ((i % side) - side * 0.5) * 1.6 + right.cross(Vector3.UP) * (i / side) * 1.6 + Vector3(0, -163.0, 0))
	return out

func _next() -> bool:
	_step += 1; _since = 0.0
	if _step >= PLAN.size(): return false
	var kind: String = PLAN[_step][0]; var to := PackedVector3Array(); var n := _words.size()
	if kind == "down": to = _pad()
	else:
		var flat := _words if kind == "words" else heart(n, 92.0)
		for p in flat: to.append(right * p.x + Vector3(0, p.y, 0))
	for i in n:
		multimesh.set_instance_transform(i, Transform3D(Basis(), to[i])); var d := _here[i] - to[i]; multimesh.set_instance_custom_data(i, Color(d.x, d.y, d.z, fposmod(sin(i * 12.9898) * 43758.5453, 1.0)))
		var c := ROSE if kind == "heart" else GOLD if kind == "down" or to[i].y > 0.0 or words.size() == 1 else ICE; multimesh.set_instance_color(i, c)
	_here = to; return true

## False when it is over. `origin` is the app's moving origin.
func fly(delta: float, origin: PackedFloat64Array, wind: float) -> bool:
	t += delta; _since += delta; position = Vector3(at[0] - origin[0], at[1] - origin[1], at[2] - origin[2])
	if _since >= PLAN[_step][1] and not _next(): return false
	var u := clampf(_since / TURN, 0.0, 1.0); var down: bool = PLAN[_step][0] == "down"
	_mat.set_shader_parameter("rise", u); _mat.set_shader_parameter("clock", t); _mat.set_shader_parameter("gust", clampf(wind * 0.04, 0.05, 0.4)); _mat.set_shader_parameter("dark", 0.2 if _step == 0 else 0.7)
	_mat.set_shader_parameter("power", 11.0 * (1.0 - smoothstep(4.5, 8.0, _since) if down else 1.0)); return true
static func seconds() -> float: return PLAN.reduce(func(s: float, p: Array) -> float: return s + p[1], 0.0)
