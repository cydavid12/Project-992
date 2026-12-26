class_name Holiday extends Node3D
## The city on its days, Miami only, by the Mac's own date. ONE place says what is on which day: SETS. Everything hangs on what the city already has: palms from the plant lists of the
## tiles (nature_field.gd), hotel fronts from core/holiday.json (Runtime/facades/holiday.py). No lamp of the engine, no texture; see shaders/holiday_lights.gdshader.
## Cost while a set is on: 4 draw calls (palms with the pools at their feet, strings, swags, trees and wreaths), at most MOST_TRIANGLES in all; on other days nothing exists.
## Off: --no-holiday, or `Holiday.off = true`. A look at one day: --time=2026-12-26T19:30.
static var off := false
const REACH := 430.0                  # metres to which lamps are drawn; they fade in from here to 330 m, where a trunk is two pixels wide
const BEHIND := 90.0
const STEP := 16.0                    # metres between two choices of what is near
const MOST_TRIANGLES := 60000
const PALMS := 150; const LINES := 200; const SWAGS := 150; const TREES := 28
const WHITE := Color(1.0, 0.50, 0.165); const RED := Color(1.0, 0.045, 0.02); const GREEN := Color(0.06, 0.85, 0.10); const BLUE := Color(0.05, 0.16, 1.0); const COOL := Color(0.80, 0.86, 1.0)
const AMBER := Color(1.0, 0.36, 0.05); const VIOLET := Color(0.42, 0.06, 1.0); const PINK := Color(1.0, 0.10, 0.28); const CYAN := Color(0.05, 0.70, 0.85)
## from, to (month-day, both included; may run over New Year). pal: four colours of the lamps. bands: colours one above the other, else mixed. green: swags, wreaths and trees.
## streets: which of them take part ("" all). share: how many of the palms. The first line that fits counts.
const SETS := [
	{"id": "christmas", "from": 1201, "to": 106, "pal": [WHITE, WHITE, WHITE, WHITE], "green": true, "share": 0.94, "lines": 0.6},
	{"id": "valentine", "from": 212, "to": 214, "pal": [PINK, RED, PINK, WHITE], "streets": ["Ocean Drive"], "share": 0.4, "lines": 0.25},
	{"id": "pride", "from": 625, "to": 630, "pal": [RED, AMBER, GREEN, VIOLET], "bands": true, "streets": ["Ocean Drive"], "share": 0.6, "lines": 0.2},
	{"id": "independence", "from": 702, "to": 704, "pal": [RED, COOL, BLUE, COOL], "bands": true, "streets": ["Ocean Drive", "Brickell Avenue"], "share": 0.5, "lines": 0.3},
	{"id": "halloween", "from": 1024, "to": 1031, "pal": [AMBER, AMBER, VIOLET, AMBER], "streets": ["Ocean Drive", "Collins Avenue"], "share": 0.4, "lines": 0.3},
	{"id": "thanksgiving", "from": 0, "to": 0, "pal": [AMBER, WHITE, WHITE, AMBER], "streets": ["Ocean Drive", "Collins Avenue"], "share": 0.4, "lines": 0.3},
]

## The set of a local date, {} on an ordinary day. Thanksgiving is the fourth Thursday of November and the three days after it.
static func of(d: Dictionary) -> Dictionary:
	var n: int = d.month * 100 + d.day
	if int(d.month) == 11:
		var first: int = Time.get_datetime_dict_from_unix_time(Time.get_unix_time_from_datetime_string("%04d-11-01T12:00:00" % int(d.year))).weekday; var day := 1 + posmod(4 - first, 7) + 21
		return SETS[5] if d.day >= day and d.day <= day + 3 else {}
	for s: Dictionary in SETS:
		if s.from == 0: continue
		if n >= s.from and n <= s.to or s.from > s.to and (n >= s.from or n <= s.to): return s
	return {}

## New Year's Eve from the afternoon to three in the morning: more people on the pavements, lights from palm to palm.
static func eve(unix: float) -> bool:
	var d := Time.get_datetime_dict_from_unix_time(int(unix)); return d.month == 12 and d.day == 31 and d.hour >= 16 or d.month == 1 and d.day == 1 and d.hour < 3
static func crowd(unix: float) -> float: return 1.7 if not off and eve(unix) else 1.0

var main: Node
var now := {}                         # the set that is up
var party := false
var palms: MultiMeshInstance3D; var lines: MultiMeshInstance3D; var swags: MultiMeshInstance3D; var trees: MultiMeshInstance3D
var lamps: ShaderMaterial; var green: ShaderMaterial
var drawn := Vector4i.ZERO            # palms, strings, swags, trees and wreaths in the lists now
var _way := {}                        # 32 m cell -> [[x, z, metre, reach], ...] along the dressed streets
var _data := {}
var _tiles := {}                      # tile of a plant field -> [[x, y, z, twelve numbers, own, kind, metre, seed, top], ...]
var _base := Vector3.INF              # rows are metres from here; the node goes with the app's moving origin
var _at := Vector3.INF; var _ahead := Vector3.ZERO
var _check := 0.0; var _on := 0.0; var _snap := true      # at the start the lights are simply there; a set that begins at midnight comes on in six seconds
var _told := []; var _stale := true; var _look := 0.0
const CELL := 32.0

func _init() -> void: name = "Holiday"

func _process(delta: float) -> void:
	if main == null: main = get_parent()
	_check -= delta
	if _check <= 0.0: _check = 1.0; _date()
	if palms == null: return
	if now.is_empty():                # the season is over: the lamps go out, then everything goes
		_on = move_toward(_on, 0.0, delta / 4.0); _light()
		if _on <= 0.0: clear()
		return
	step(delta)

func _date() -> void:
	var want := {}; var u: float = main.civil_unix()
	if not off and main.slug == "miami" and main.director != null: want = of(Time.get_datetime_dict_from_unix_time(int(u)))
	var p := not want.is_empty() and eve(u)
	if p != party: party = p; _stale = true
	if want.get("id", "") == now.get("id", ""): return
	if not want.is_empty() and not now.is_empty(): clear()
	if not want.is_empty() and not _build(want): off = true; return
	now = want

## Everything of a set: four lists and two materials. false when the plants, whose wind the lamps follow, are not in this app.
func _build(s: Dictionary) -> bool:
	if not ResourceLoader.exists("res://nature/shaders/nature.gdshaderinc"): push_warning("holiday: no plants, no lights"); return false
	if _data.is_empty():
		var j: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://core/holiday.json"))
		if not j is Dictionary or j.get("schema", "") != "p992-holiday-1": push_warning("holiday.json does not read"); return false
		_data = j
		for q: Array in _data.way: _way.get_or_add(Vector2i(floori(q[0] / CELL), floori(q[1] / CELL)), []).append(q)
	lamps = ShaderMaterial.new(); lamps.shader = load("res://shaders/holiday_lights.gdshader"); lamps.render_priority = 3
	var t := PackedVector4Array(); var kinds: Array = _data.trunks.keys(); kinds.sort()
	for k: String in kinds: for r: Array in _data.trunks[k]: t.append(Vector4(r[0], r[1], r[2], r[3]))
	for i in 12: var u := i / 11.0; t.append(Vector4(0.0, lerpf(0.42, 2.34, u), 0.0, lerpf(0.60, 0.03, u)))      # the shell of a tree 2.4 m high
	lamps.set_shader_parameter("trunk", t); var pal := PackedVector3Array(); for c: Color in s.pal: pal.append(Vector3(c.r, c.g, c.b))
	lamps.set_shader_parameter("pal", pal); lamps.set_shader_parameter("order", 1 if s.get("bands", false) else 0); lamps.set_shader_parameter("reach", Vector2(REACH - 100.0, REACH))
	palms = _list(_sleeve(), PALMS + TREES, lamps); lines = _list(_strand(), LINES, lamps)
	if s.get("green", false): green = ShaderMaterial.new(); green.shader = load("res://shaders/holiday_green.gdshader"); swags = _list(_swag(), SWAGS, green); trees = _list(_tree(), TREES, green)
	_on = 0.0; _told = []; _stale = true; _base = Vector3.INF; _at = Vector3.INF; return true

func clear() -> void:
	for n: Node in [palms, lines, swags, trees]: if n: n.queue_free()
	palms = null; lines = null; swags = null; trees = null; lamps = null; green = null; _tiles.clear(); now = {}; _on = 0.0; drawn = Vector4i.ZERO; _told = []

func _list(m: Mesh, most: int, mat: ShaderMaterial) -> MultiMeshInstance3D:
	var n := MultiMeshInstance3D.new(); var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = m; mm.instance_count = most; mm.visible_instance_count = 0
	n.multimesh = mm; n.material_override = mat; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; n.custom_aabb = AABB(Vector3(-900, -60, -900), Vector3(1800, 260, 1800)); add_child(n); return n

func step(delta: float) -> void:
	var o := Vector3(main.origin[0], main.origin[1], main.origin[2]); var cam: Camera3D = main.cam; var eye := cam.global_position + o; var look := -cam.global_basis.z
	if _base == Vector3.INF or eye.distance_to(_base) > 3000.0: _base = Vector3(snappedf(eye.x, 256.0), 0.0, snappedf(eye.z, 256.0)); _stale = true
	position = _base - o
	_look -= delta
	if _look <= 0.0 or _stale: _look = 0.2; _gather()
	var up := _raised()
	if up != _open: _open = up; _stale = true      # a leaf moves: the lamps on its rails go with it
	if _stale or eye.distance_to(_at) > STEP or look.dot(_ahead) < 0.985: _choose(eye, look)
	var h: float = main.rig.sun_dir.y; var want := 1.0 - smoothstep(-0.02, 0.07, h)      # from a quarter of an hour before sunset, one string after the other
	_on = want if _snap else move_toward(_on, want, delta / 6.0); _snap = false; _light()

func _light() -> void:
	var rig: Object = main.rig; var level: float = rig.kcd_to_picture() / 1000.0 if rig.has_method("kcd_to_picture") else 0.05; var w: Dictionary = main.weather_fixed if not main.weather_fixed.is_empty() else main.director.weather()
	var fog := float(w.get("fog", 0.0)); var tell := [snappedf(_on, 0.01), snappedf(log(maxf(level, 1e-9)), 0.02), snappedf(fog, 0.02), 1.0 if rig.sun_dir.y > 0.02 else 0.25]
	if tell == _told: return          # each write uploads the material again
	_told = tell; lamps.set_shader_parameter("on", _on); lamps.set_shader_parameter("level", level); lamps.set_shader_parameter("haze", 0.00025 + 0.02 * fog * fog); lamps.set_shader_parameter("day", tell[3])
	if green: green.set_shader_parameter("on", _on)

## Palms of the plant tiles that have come, one tile five times a second; those of tiles that are gone are forgotten.
func _gather() -> void:
	var fields := []
	if main.nature != null and main.nature.get("field") != null: fields.append(main.nature.field)
	if is_instance_valid(main._tile_field): fields.append(main._tile_field)
	var there := {}; var fresh := 0
	for f: Node3D in fields:
		var b: Vector3 = f.get("_base")
		for k: Variant in f.tiles:
			var t: Dictionary = f.tiles[k]
			if not t.has("rows") or t.t < 0.0: continue
			var id := "%s %s" % [f.get_instance_id(), t.n]; there[id] = true
			if _tiles.has(id) or fresh > 0 and not _stale: continue
			fresh += 1; _tiles[id] = _dress(t, b); if not _tiles[id].is_empty(): _stale = true
	for id: String in _tiles.keys(): if not there.has(id): _tiles.erase(id); _stale = true

func _dress(t: Dictionary, b: Vector3) -> Array:
	var out := []; var kinds: Array = _data.trunks.keys(); kinds.sort(); var share: float = now.get("share", 1.0) if not now.is_empty() else 1.0
	for c: Vector2i in t.cells:
		for k: String in t.cells[c]:
			var kind := kinds.find(k)
			if kind < 0: continue
			var r: Vector2i = t.cells[c][k]
			for i in range(r.x, r.y):
				var a: PackedFloat32Array = t.rows.slice(i * 16, i * 16 + 16); var x := a[3] + b.x; var z := a[11] + b.z; var m := near(x, z)
				if m < 0: continue
				var seed := fposmod(sin(snappedf(x, 0.1) * 12.9 + snappedf(z, 0.1) * 78.2) * 43758.5, 1.0)
				if seed > share: continue
				out.append([Vector3(x, a[7] + b.y, z), a, kind, m, seed])
	return out

## The metre of the dressed street that a palm at x, z belongs to, -1 for none.
func near(x: float, z: float) -> int:
	var c := Vector2i(floori(x / CELL), floori(z / CELL)); var best := 1e9; var m := -1
	for dy in range(-1, 2): for dx in range(-1, 2):
		for q: Array in _way.get(c + Vector2i(dx, dy), []):
			var d := Vector2(q[0] - x, q[1] - z).length_squared()
			if d < best and d < float(q[3]) * float(q[3]): best = d; m = int(q[2])
	return m if m >= 0 and _takes(m) else -1
func _takes(m: int) -> bool:
	var s: Array = now.get("streets", [])
	return s.is_empty() or s.has(street(m))
static func street(m: int) -> String: return "Brickell Avenue" if m > 9000 and m < 14000 else "Collins Avenue" if m > 1360 and m < 1475 or m > 27000 and m < 29640 else "Ocean Drive"

func _choose(eye: Vector3, look: Vector3) -> void:
	_at = eye; _ahead = look; _stale = false; var flat := Vector2(look.x, look.z).normalized(); var pick := []
	for t: Array in _tiles.values():
		for p: Array in t:
			var d := Vector2(p[0].x - eye.x, p[0].z - eye.z); var l := d.length()
			if l < REACH and (l < BEHIND or d.dot(flat) > 0.55 * l): pick.append([l, p])
	pick.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	if pick.size() > PALMS: pick.resize(PALMS)
	var rows := PackedFloat32Array(); var strands := PackedFloat32Array(); var swag := PackedFloat32Array(); var tree := PackedFloat32Array()
	for q: Array in pick:
		var p: Array = q[1]; var a: PackedFloat32Array = p[1].duplicate(); a[3] = p[0].x - _base.x; a[7] = p[0].y - _base.y; a[11] = p[0].z - _base.z
		a[12] = p[2]; a[13] = a[14]; a[14] = p[4]; a[15] = 5.2 + 3.4 * fposmod(p[4] * 13.7, 1.0); rows.append_array(a)      # wound up to 5 to 9 m, as far as a ladder reaches
	if party: _festoons(pick, strands)
	var fronts := []
	for i in _data.fronts.size():
		var f: Dictionary = _data.fronts[i]; var at := Vector3(f.at[0], f.at[1], f.at[2]); var d := Vector2(at.x - eye.x, at.z - eye.z); var l := d.length()
		if l > REACH or l > BEHIND and d.dot(flat) < 0.45 * l or not _takes(int(f.m)): continue
		fronts.append([l, i])
	fronts.sort()      # the nearest first: when a list is full, the far ones stay dark
	for q: Array in fronts: _front(_data.fronts[q[1]], q[1], q[0], strands, swag, tree, rows)
	_bridges(eye, strands)
	drawn = Vector4i(_put(palms, rows), _put(lines, strands), _put(swags, swag) if swags else 0, _put(trees, tree) if trees else 0)

## What one hotel put up: always the same for the same house.
func _front(f: Dictionary, i: int, l: float, strands: PackedFloat32Array, swag: PackedFloat32Array, tree: PackedFloat32Array, rows: PackedFloat32Array) -> void:
	var share: float = now.get("lines", 0.5); var r := func(k: int) -> float: return fposmod(sin((i + 1) * 37.7 + k * 11.3) * 4375.85, 1.0)
	var here := Transform3D(Basis(Vector3.UP, f.yaw), Vector3(f.at[0], f.at[1], f.at[2]) - _base); var up := Vector3.UP; var out3 := here.basis.z
	if r.call(1) < share or party and r.call(1) < 0.9:
		for q: Array in f.roof:
			var a := here * Vector3(q[0], q[1], q[2]); var b := here * Vector3(q[3], q[1], q[2]); _row(strands, Basis(b - a, up, out3), a, [0.03, r.call(2), 0.24, 2.4 if r.call(7) > 0.18 else -2.0])      # every sixth house likes them coloured
	if green == null: 
		if r.call(3) < share: for q: Array in f.swag: var a := here * Vector3(q[0], q[1], q[2]); var b := here * Vector3(minf(q[3], q[0] + 60.0), q[1], q[2]); _row(strands, Basis(b - a, up, out3), a, [0.04, r.call(4), 0.20, 1.6])
		return
	if r.call(3) < 0.62 and l < 260.0:
		for j in mini(f.swag.size(), 2):
			var q: Array = f.swag[j]; var n := mini(int(q[4]), 12); var w := (float(q[3]) - float(q[0])) / float(q[4]); var x0: float = (float(q[0]) + float(q[3])) * 0.5 - n * w * 0.5
			for k in n:
				var a := here * Vector3(x0 + k * w, q[1], q[2]); var b := here * Vector3(x0 + (k + 1) * w, q[1], q[2]); var c := [0.10 * w + 0.06, r.call(5 + k), 0.0, 0.0]
				if l < 150.0: _row(swag, Basis(b - a, up, out3), a, c)
				_row(strands, Basis(b - a, up, out3), a + out3 * 0.10, [c[0], c[1], 0.15, 1.3])
	if l > 170.0: return
	if r.call(20) < 0.55 and f.tree != null:
		var s: float = f.tree[3] / 2.4 * (0.82 + 0.12 * r.call(21)); var t := here * Vector3(f.tree[0], f.tree[2], f.tree[1]); var turn := Basis(up, r.call(22) * TAU).scaled(Vector3.ONE * s)
		_row(tree, turn, t, [0.0, r.call(23), 0.0, 0.0]); _row(rows, turn, t, [16.0, r.call(23), r.call(24), 99.0])
	if r.call(25) < 0.6: for q: Array in f.wreath: _row(tree, here.basis, here * Vector3(q[0], q[1], q[2] + 0.06), [1.0, r.call(26), 0.0, 0.0])

## Coloured lamps along the outer rails of the two drawbridges; they rise with the leaves.
const RAILS := [[-13.95, 12.4], [-14.9, 14.9]]; const RAIL_UP := 1.22      # metres left and right of the bridge's axis and above its deck, measured on the tiles
var _open := []
func _raised() -> Array:
	var core: Variant = main.director.get("core"); var b: Object = core.get("bascule") if core else null
	return b.shown().map(func(r: Dictionary) -> float: return snappedf(r.open, 0.05)) if b else []
func _bridges(eye: Vector3, strands: PackedFloat32Array) -> void:
	if not now.get("green", false) or _open.is_empty(): return
	var list: Array = main.director.core.bascule.list
	for i in mini(mini(list.size(), RAILS.size()), _open.size()):
		var b: Dictionary = list[i]; var mid := Vector3(b.at.x, b.deck + RAIL_UP, b.at.y)
		if mid.distance_to(eye) > REACH: continue
		var along3 := Vector3(b.axis.x, 0, b.axis.y); var across := Vector3(b.axis.y, 0, -b.axis.x)
		for end in 2:
			var p := Vector3(b.pivots[end][0], b.pivots[end][1], b.pivots[end][2]); var t := BridgeShow.leaf(p, b.axis, end, _open[i]); var l: float = (p - mid).dot(along3)
			for c: float in RAILS[i]:
				var from := t * (mid + across * c + along3 * l) - _base; var to := t * (mid + across * c) - _base; _row(strands, Basis(to - from, Vector3.UP, across), from, [0.0, 0.31 + 0.2 * end, 0.30, -2.6])

## New Year's Eve: a string from palm to palm along the pavement, 3.6 m up.
func _festoons(pick: Array, strands: PackedFloat32Array) -> void:
	var near_ones := pick.filter(func(q: Array) -> bool: return q[0] < 260.0 and street(q[1][3]) == "Ocean Drive")
	for a: Array in near_ones:
		var best := 17.0; var to: Array = []
		for b: Array in near_ones:
			var dm: int = b[1][3] - a[1][3]; var d: float = Vector2(b[1][0].x - a[1][0].x, b[1][0].z - a[1][0].z).length()
			if dm > 0 and dm < 25 and d < best and d > 5.0 and absf(b[1][0].y - a[1][0].y) < 0.6 and d < dm + 7.0: best = d; to = b
		if to.is_empty(): continue
		var p := _trunk(a[1], 3.6) - _base; var q := _trunk(to[1], 3.6) - _base; _row(strands, Basis(q - p, Vector3.UP, Vector3.FORWARD), p, [0.045 * best, a[1][4], 0.42, 3.0])

## Where the middle of a palm's trunk is, `up` metres above its foot.
func _trunk(p: Array, up: float) -> Vector3:
	var a: PackedFloat32Array = p[1]; var kinds: Array = _data.trunks.keys(); kinds.sort(); var t: Array = _data.trunks[kinds[p[2]]]; var y := up / a[5]; var k := 0
	while k < t.size() - 2 and float(t[k + 1][1]) < y: k += 1
	var u := clampf((y - t[k][1]) / (t[k + 1][1] - t[k][1]), 0.0, 1.0); var x := lerpf(t[k][0], t[k + 1][0], u); var z := lerpf(t[k][2], t[k + 1][2], u)
	return p[0] + Vector3(a[0] * x + a[2] * z, minf(up, float(t[-1][1]) * a[5]), a[8] * x + a[10] * z)

static func _row(to: PackedFloat32Array, b: Basis, o: Vector3, c: Array) -> void:
	to.append_array([b.x.x, b.y.x, b.z.x, o.x, b.x.y, b.y.y, b.z.y, o.y, b.x.z, b.y.z, b.z.z, o.z, c[0], c[1], c[2], c[3]])
func _put(n: MultiMeshInstance3D, rows: PackedFloat32Array) -> int:
	var most := n.multimesh.instance_count; var k := mini(rows.size() / 16, most); rows.resize(most * 16)
	if n.material_override == green: n.multimesh.instance_count = 0; n.multimesh.instance_count = most      # a new buffer: rows change owner, and the engine would take the last owner's place for a movement (nature's FLASH.md)
	n.multimesh.buffer = rows; n.multimesh.visible_instance_count = k; n.visible = k > 0; return k

func triangles() -> int:
	var sum := 0
	for n: MultiMeshInstance3D in [palms, lines, swags, trees]: if n and n.visible: sum += n.multimesh.visible_instance_count * n.multimesh.mesh.get_faces().size() / 3
	return sum

# ---------------------------------------------------------------- shapes
static func _mesh(st: SurfaceTool) -> ArrayMesh: return st.commit()
static func _p(st: SurfaceTool, v: Vector3, uv: Vector2, uv2: Vector2, n := Vector3.BACK) -> void: st.set_uv(uv); st.set_uv2(uv2); st.set_normal(n); st.add_vertex(v)
static func _quad(st: SurfaceTool, a: Array, b: Array, c: Array, d: Array) -> void:
	for q: Array in [a, b, c, a, c, d]: _p(st, q[0], q[1], q[2], q[3] if q.size() > 3 else Vector3.BACK)

## 8 sides, 11 steps up, and a square on the ground: 178 triangles.
static func _sleeve() -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 11: for j in 8:
		var c := func(a: int, k: int) -> Array: var w := a / 8.0 * TAU; return [Vector3(cos(w), 0, sin(w)), Vector2(a / 8.0, 0), Vector2(0, k)]
		_quad(st, c.call(j, i), c.call(j + 1, i), c.call(j + 1, i + 1), c.call(j, i + 1))
	var g := func(x: float, z: float) -> Array: return [Vector3(x, 0, z), Vector2.ZERO, Vector2(1, 0)]
	_quad(st, g.call(-1, -1), g.call(1, -1), g.call(1, 1), g.call(-1, 1)); return st.commit()
## A string in 10 pieces, 20 triangles.
static func _strand() -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 10:
		var c := func(k: int, y: float) -> Array: return [Vector3(k / 10.0, y, 0), Vector2(k / 10.0, y), Vector2(2, 0)]
		_quad(st, c.call(i, -1), c.call(i, 1), c.call(i + 1, 1), c.call(i + 1, -1))
	return st.commit()
## Garland, half round, 8 pieces of 4 strips, and the bow at its beginning: 66 triangles.
static func _swag() -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 8: for j in 4:
		var c := func(k: int, m: int) -> Array: var y := m / 2.0 - 1.0; return [Vector3(k / 8.0, y, sqrt(maxf(1.0 - y * y, 0.0))), Vector2(k / 8.0, y), Vector2(0, 0), Vector3(0, y, 0.6)]
		_quad(st, c.call(i, j), c.call(i, j + 1), c.call(i + 1, j + 1), c.call(i + 1, j))
	var b := func(x: float, y: float) -> Array: return [Vector3(0, y, x), Vector2(x, y), Vector2(1, 0), Vector3.BACK]
	_quad(st, b.call(-1, -1), b.call(-1, 1), b.call(1, 1), b.call(1, -1)); return st.commit()
## A tree of 9 tiers in a basket with a star on top, 2.4 m; and a wreath 0.8 m wide with a bow. Each row shows one of the two.
static func _tree() -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); var n := 9
	for t in n:
		var y1 := lerpf(0.78, 2.32, t / float(n - 1)); var y0 := y1 - lerpf(0.46, 0.24, t / float(n - 1)); var ro := lerpf(0.64, 0.13, t / float(n - 1)); var ri := ro * 0.18
		for j in 14:
			var c := func(a: int, low: bool) -> Array: var w := a / 14.0 * TAU + t * 0.4; var r := ro if low else ri; return [Vector3(cos(w) * r, y0 if low else y1, sin(w) * r), Vector2(a / 14.0, 1.0 if low else 0.0), Vector2(2, t / 7.0), Vector3(cos(w), 0.55, sin(w)).normalized()]
			_quad(st, c.call(j, false), c.call(j + 1, false), c.call(j + 1, true), c.call(j, true))
	for j in 10:
		var c := func(a: int, k: float) -> Array: var w := a / 10.0 * TAU; var r := lerpf(0.17, 0.23, k); return [Vector3(cos(w) * r, k * 0.36, sin(w) * r), Vector2(a / 10.0, k), Vector2(3, 0), Vector3(cos(w), 0, sin(w))]
		_quad(st, c.call(j, 1.0), c.call(j + 1, 1.0), c.call(j + 1, 0.0), c.call(j, 0.0))
	for turn in 2:
		var c := func(x: float, y: float) -> Array: var v := Vector3(x * 0.12, 2.42 + y * 0.12, 0).rotated(Vector3.UP, turn * PI / 2.0); return [v, Vector2(x, y), Vector2(4, 0)]
		_quad(st, c.call(-1, -1), c.call(-1, 1), c.call(1, 1), c.call(1, -1))
	for i in 20: for j in 4:
		var c := func(a: int, m: int) -> Array: var w := a / 20.0 * TAU; var y := m / 2.0 - 1.0; var r := 0.32 + y * 0.115; return [Vector3(cos(w) * r, sin(w) * r, 0.08 * sqrt(maxf(1.0 - y * y, 0.0))), Vector2(a / 20.0, y), Vector2(5, 0), Vector3(cos(w) * y, sin(w) * y, 0.7).normalized()]
		_quad(st, c.call(i, j), c.call(i, j + 1), c.call(i + 1, j + 1), c.call(i + 1, j))
	var b := func(x: float, y: float) -> Array: return [Vector3(x * 0.20, -0.33 + y * 0.20, 0.10), Vector2(x, y), Vector2(6, 0)]
	_quad(st, b.call(-1, -1), b.call(-1, 1), b.call(1, 1), b.call(1, -1)); return st.commit()
