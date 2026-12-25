class_name NatureField
extends Node3D
## All trees, shrubs and hedges near the camera. Every plant has its own level of detail, chosen here with the same factor the shaders get per plant (INSTANCE_CUSTOM.w), so the two cannot disagree.
## add_tile(key, corner, file or Dictionary) when a tile streams in; remove_tile(key); follow(camera, origin) every frame, after the camera moved (work is done after 1 m of travel or 1.5 degrees of turn).
const CELL := 32.
const STEP := 1.                  # metres between two updates; every limit below is widened by it, so no plant lacks a level in between
const UNDER := 70.                # metres to which the ground below a crown is darkened by one flat card (two triangles): the sky it hides is in no shadow map
const NEAR_SHADE := 26.           # closer than this a plant casts its shadow with level 2, farther out with the shadow mesh
var tiles := {}                   # key -> {corner, cells: 32 m cell -> {species|variant: 7 numbers per plant}, far: impostors}
var sets := {}                    # species|variant|level or part -> MultiMeshInstance3D
const PROBE := 1 << 17; const EYE := 1 << 18          # rt/light: layers for probes only and for cameras only
var _split := false               # the camera leaves out the probe layer, so probes can get light meshes of their own
var _pos := Vector3.INF; var _dir := Vector3.ZERO          # what the plants shown now were chosen for; _pos = INF: something changed, choose again
var _cam := Vector3.INF; var _look := Vector3.ZERO; var _origin := Vector3.INF          # the camera of the last frame
var _chosen := Vector3.ZERO; var _job := -1; var _got := []               # the choice for the next frame, made on a worker thread
var threaded := true                          # false: choose on the main thread in the same frame, as before
var far_shadow := 90.
## plants: {"palm_coconut|0": [x, y, z, yaw, scale, hue, dry, ...], ...}, 7 numbers per plant, as written by Runtime/nature/place.py
func add_tile(key, corner: Array, plants: Dictionary) -> void: plants = _known(plants); remove_tile(key); tiles[key] = {c = corner, cells = _pack(plants), far = _far(plants)}; _pos = Vector3.INF
func remove_tile(key) -> void:
	if tiles.has(key) and tiles[key].get("far"): tiles[key].far.queue_free()
	tiles.erase(key); _pos = Vector3.INF
const ALIAS := {"palm_fan": "palm_sabal", "ficus": "liveoak", "bougain": "bougainvillea", "fir": "spruce", "pine": "stone_pine", "maple": "plane", "cherry": "zelkova", "cedar_sugi": "spruce", "scrub": "maquis"}
func _known(d: Dictionary) -> Dictionary:      # other tracks may name plants that are not built: use the nearest kind, else leave them out and say so once
	var o := {}
	for k: String in d:
		var sp := k.get_slice("|", 0); var to: String = sp if Nature.info().has(sp) else ALIAS.get(sp, "")
		if to == "" or not Nature.info().has(to):
			push_warning("nature has no plant " + sp); continue
		var k2 := to + "|" + k.get_slice("|", 1)
		if o.has(k2): o[k2] = Array(o[k2]) + Array(d[k])
		else: o[k2] = d[k]
	return o
func _far(d: Dictionary) -> Node3D:          # impostors never change, so they are built once per tile; the shader hides them where the meshes stand
	var n := Node3D.new(); add_child(n)
	for k: String in d:
		var sp := k.get_slice("|", 0); if not Nature.info()[sp].has("imp"): continue
		var a = d[k]; var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = Nature.impostor_mesh(sp, int(k.get_slice("|", 1))); mm.instance_count = a.size() / 7; var b := PackedFloat32Array(); b.resize(mm.instance_count * 16)
		for i in mm.instance_count: var j := i * 7; var o := i * 16; var wide: float = a[j + 4] * _wide(a[j + 5]); var sn: float = sin(a[j + 3]) * wide; var cs: float = cos(a[j + 3]) * wide; b[o] = cs; b[o + 2] = sn; b[o + 3] = a[j]; b[o + 5] = a[j + 4]; b[o + 7] = a[j + 1]; b[o + 8] = -sn; b[o + 10] = cs; b[o + 11] = a[j + 2]; b[o + 12] = _hue(a[j + 5]); b[o + 13] = a[j + 6]
		mm.buffer = b; var g := MultiMeshInstance3D.new(); g.multimesh = mm; g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; g.extra_cull_margin = 12.; g.set_instance_shader_parameter("field_q", _q); g.set_meta("kind", "card"); n.add_child(g)
	return n
## Crown width over height scale, carried in the whole part of the hue (place.py): 135.4 = 1.35 times as wide, hue .4
static func _wide(h: float) -> float: return floorf(h) * .01 if h >= 20. else 1.
static func _hue(h: float) -> float: return fposmod(h, 1.) if h >= 20. else h
static func _pack(d: Dictionary) -> Dictionary:
	var o := {}
	for k in d:
		var a = d[k]
		for i in range(0, a.size(), 7):
			var c: Dictionary = o.get_or_add(Vector2i(floori(a[i] / CELL), floori(a[i + 2] / CELL)), {}); if not c.has(k): c[k] = PackedFloat32Array()
			c[k].append_array(PackedFloat32Array(a.slice(i, i + 7)))
	return o
## Per kind: metres of the three hand-overs, reach of the crown, height, what casts the shadow. Changes only with the detail factor.
var _lim := {}
func _limits(k: String) -> Array:
	if not _lim.has(k):
		var I: Dictionary = Nature.info()[k.get_slice("|", 0)]; var r: Array = I.lod; _lim = _lim.duplicate()          # a new table: a worker may be reading the old one
		_lim[k] = [r[0] * _q, r[1] * _q, maxf(r[2] * _q, I.get("least", 0.)), I.radius + I.height * .5, I.height, I.height > .3, 0, I.has("imp"), I.radius, k.begins_with("palm")]
	return _lim[k]
## The choice takes some milliseconds with a full street, and the camera asks for a new one every metre. So it is made on a worker thread for the place where the camera will be one
## frame later, and shown there. Only a jump, a moved origin or `force` still chooses at once.
func follow(cam: Camera3D, origin := Vector3.ZERO, force := false) -> void:
	var p := cam.global_position; var d := -cam.global_basis.z; var step := p - _cam if _cam != Vector3.INF else Vector3.ZERO; var turn := d - _look if _look != Vector3.ZERO else Vector3.ZERO
	var cut := force or not threaded or _cam == Vector3.INF or origin != _origin or step.length_squared() > 64. or turn.length_squared() > .09; _cam = p; _look = d; _origin = origin
	if _job >= 0:
		WorkerThreadPool.wait_for_task_completion(_job); _job = -1
		if not cut: _apply(_got)
		_got = []
	if not cut: p += step; d = (d + turn).normalized()          # the next frame
	if not force and _pos != Vector3.INF and p.distance_squared_to(_pos) < STEP * STEP and d.dot(_dir) > .99966: return
	Nature.msaa(get_viewport().msaa_3d != Viewport.MSAA_DISABLED); _split = cam.cull_mask & PROBE == 0; _pos = p; _dir = d; _chosen = p; var vs := get_viewport().get_visible_rect().size; var asp := vs.x / vs.y; var tv := tan(deg_to_rad(cam.fov) * .5) / (asp if cam.keep_aspect == Camera3D.KEEP_WIDTH else 1.); var half := minf(atan(tv * sqrt(1. + asp * asp)) + .09, 1.5)
	var near := []; var reach := 330. * maxf(_q, 1.)
	for k in tiles.keys():                 # worldgen's tile.gd writes {c, p} straight into the table
		if not tiles[k].has("cells"): var raw: Dictionary = tiles[k]; add_tile(k, raw.c, raw.p); _pos = p
		var t: Dictionary = tiles[k]; if not t.has("kinds"): t.kinds = _kinds(t.cells)
		for n: String in t.kinds: _limits(n)
		var o := Vector3(t.c[0] - origin.x, t.c[1] - origin.y, t.c[2] - origin.z); if t.far: t.far.position = o
		if maxf(maxf(o.x - p.x, p.x - o.x - 256.), maxf(o.z - p.z, p.z - o.z - 256.)) <= reach: near.append([t.c[0] - origin.x, t.c[1] - origin.y, t.c[2] - origin.z, t.cells])
	var out := []; var work := _choose.bind(out, near, p, d, half, origin, _lim, _q, far_shadow)
	if cut: work.call(); _apply(out)
	else: _got = out; _job = WorkerThreadPool.add_task(work, true, "plants")
static func _kinds(cells: Dictionary) -> Array:
	var o := {}
	for c: Dictionary in cells.values(): for k: String in c: o[k] = true
	return o.keys()
func _exit_tree() -> void:
	if _job >= 0: WorkerThreadPool.wait_for_task_completion(_job); _job = -1; _got = []; _pos = Vector3.INF
## On a worker thread: reads only what it is given, touches no node. result: [set -> [rows, count, lowest, highest corner], rows of the shade below crowns]
static func _choose(result: Array, near: Array, p: Vector3, d: Vector3, half: float, origin: Vector3, lim: Dictionary, q: float, shadow_far: float) -> void:
	var cc := cos(half); var flat := Vector2(d.x, d.z).length(); var out := {}; var under := PackedFloat32Array(); var m := STEP + .1; var reach := 330. * maxf(q, 1.); var names := {}
	for t: Array in near:
		var ox: float = t[0]; var oy: float = t[1]; var oz: float = t[2]; var cells: Dictionary = t[3]
		for ck: Vector2i in cells:
			var mx := ox + (ck.x + .5) * CELL - p.x; var mz := oz + (ck.y + .5) * CELL - p.z; var md := sqrt(mx * mx + mz * mz); if md > reach + 23. or (md > shadow_far + 23. and mx * d.x + mz * d.z + 36. < md * cc * flat): continue
			var cell: Dictionary = cells[ck]
			for k: String in cell:
				var L: Array = lim[k]; var last: float = L[2] * 1.005 + m; var rad: float = L[3]
				if md - 23. - rad > maxf(last, shadow_far): continue
				var end := maxf(last, shadow_far); var tall: float = L[4]; var casts: bool = L[5]; var imp: bool = L[7]; var wide: float = L[8]; var dim := .13 if L[9] else .36
				var hi0: float = L[0]; var hi1: float = L[1]; var hi2: float = L[2]; var a: PackedFloat32Array = cell[k]; var N: Array = names.get(k, [])
				if N.is_empty(): N = [k + "|0", k + "|0f", k + "|1", k + "|1f", k + "|2", k + "|2f", k + "|n", k + "|a", k + "|b", k + "|c"]; names[k] = N
				for i in range(0, a.size(), 7):
					var x := a[i] + ox; var z := a[i + 2] + oz; var vx := x - p.x; var vz := z - p.z; if vx * vx + vz * vz > end * end + 1.: continue
					var s := a[i + 4]; var h := a[i + 5]; var ws := s * (floorf(h) * .01 if h >= 20. else 1.); var y := a[i + 1] + oy; var v := Vector3(vx, y - p.y, vz); var root := v.length(); if root > end: continue
					v.y += tall * .5 * s; var dist := v.length(); var along := v.dot(d); var seen := root < last and along + rad * maxf(s, ws) >= dist * cc; var shade := casts and root < shadow_far
					if not seen and not shade: continue
					var sn := sin(a[i + 3]) * ws; var cs := cos(a[i + 3]) * ws; var row := PackedFloat32Array([cs, 0., sn, x, 0., s, 0., y, -sn, 0., cs, z, fposmod(h, 1.) if h >= 20. else h, a[i + 6], fposmod(x * .713 + z * .371 + origin.x * .713 + origin.z * .371, 1.), q])
					if seen:
						if root <= hi0 * 1.005 + m: _push(out, N[0 if root < hi0 * .98 - m else 1], row, x, y, z)
						if root >= hi0 * .955 - m and root <= hi1 * 1.005 + m: _push(out, N[2 if root > hi0 * .98 + m and root < hi1 * .98 - m else 3], row, x, y, z)
						if root >= hi1 * .955 - m and root <= hi2 * 1.005 + m: _push(out, N[4 if root > hi1 * .98 + m and root < hi2 * (.98 if imp else .8) - m else 5], row, x, y, z)
					if tall * s > 1.6 and root < UNDER and along > -9.: var r: float = wide * ws * 1.2; under.append_array(PackedFloat32Array([r, 0., 0., x, 0., 1., 0., y + .12, 0., 0., r, z, dim, root, 0., 0.]))
					if shade: _push(out, N[6 if root < NEAR_SHADE else 7 if along < 0. else 8 if along < 42. else 9], row, x, y, z)
	result.append(out); result.append(under)
static func _push(out: Dictionary, k: String, row: PackedFloat32Array, x: float, y: float, z: float) -> void:
	var g: Variant = out.get(k); if g == null: out[k] = [row.duplicate(), Vector3(x, y, z), Vector3(x, y, z)]; return
	var all: PackedFloat32Array = g[0]; all.append_array(row); g[1] = (g[1] as Vector3).min(Vector3(x, y, z)); g[2] = (g[2] as Vector3).max(Vector3(x, y, z))
func _apply(got: Array) -> void:
	var out: Dictionary = got[0]; _shade(got[1])
	for k: String in sets: if not out.has(k): sets[k].visible = false
	for k: String in out: _show(k, out[k])
var _under: MultiMeshInstance3D
func _shade(b: PackedFloat32Array) -> void:
	if _under == null:
		_under = MultiMeshInstance3D.new(); _under.name = "under"; _under.set_meta("kind", "shade below crowns"); var q := PlaneMesh.new(); q.size = Vector2(2., 2.); var mt := ShaderMaterial.new(); mt.shader = load("res://nature/shaders/under.gdshader"); q.material = mt; var nm := MultiMesh.new(); nm.transform_format = MultiMesh.TRANSFORM_3D; nm.use_custom_data = true; nm.mesh = q; _under.multimesh = nm; _under.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; _under.layers = EYE | 1; add_child(_under)
	var n := b.size() / 16; _under.visible = n > 0; if n == 0: return
	var mm := _under.multimesh; if mm.instance_count < n or mm.instance_count > n * 3 + 16: mm.instance_count = n + 8
	b.resize(mm.instance_count * 16); mm.buffer = b; mm.visible_instance_count = n; _under.custom_aabb = AABB(_chosen - Vector3(90., 40., 90.), Vector3(180., 80., 180.))
var _q := 1.
## The detail factor of this field. It also sets the global nature_lod for shaders outside a field (Nature.group). Call it once after creating the field and whenever the preset changes.
func set_lod(q: float) -> void:
	_q = q; _lim = {}; RenderingServer.global_shader_parameter_set("nature_lod", q); _pos = Vector3.INF
	for t in tiles.values(): if t.get("far"): for g in t.far.get_children(): g.set_instance_shader_parameter("field_q", q)
## Parts: 0 1 2 = levels, "f" = in a change of level (the only ones whose shader may drop pixels); n a b c = shadow casters: near, behind the camera, up to 42 m, beyond, so that each shadow split draws only its own.
func _show(k: String, had: Array) -> void:
	var g: MultiMeshInstance3D = sets.get(k); var b: PackedFloat32Array = had[0]
	if g != null and g.get_meta("rows") == b: g.visible = true; return          # the same plants as before: nothing to send
	var f := k.split("|")
	if g == null:
		g = MultiMeshInstance3D.new(); var nm := MultiMesh.new(); nm.transform_format = MultiMesh.TRANSFORM_3D; nm.use_custom_data = true; var sh := not f[2].left(1).is_valid_int(); nm.mesh = Nature.mesh(f[0], int(f[1]), 2 if f[2] == "n" else int(Nature.info()[f[0]].get("shade", 2)) if sh else int(f[2]), 0, sh, f[2].ends_with("f")); g.multimesh = nm; g.name = k.replace("|", "_"); g.set_meta("kind", f[0] + (" shadow " if sh else " L") + f[2])
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if sh else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if _split and f[2] == "n": g.layers = PROBE; g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON          # near plants on all sides for the light probes too, with level 2 instead of level 0
		if _split and f[2].begins_with("0"): g.layers = EYE
		add_child(g); sets[k] = g
	var lo: Vector3 = had[1]; var hi: Vector3 = had[2]; var n := b.size() / 16; g.set_meta("rows", b)
	var L := _limits(f[0] + "|" + f[1]); var w: float = L[3] * 1.4 + 1.; g.custom_aabb = AABB(lo - Vector3(w, 1., w), hi - lo + Vector3(2. * w, L[4] * 1.4 + 2., 2. * w))
	var mm := g.multimesh; if mm.instance_count < n or mm.instance_count > n * 3 + 16: mm.instance_count = n + 8
	var full := b.duplicate(); full.resize(mm.instance_count * 16); mm.buffer = full; mm.visible_instance_count = n; g.visible = true
