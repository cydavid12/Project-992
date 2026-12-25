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
var _pos := Vector3.INF; var _dir := Vector3.ZERO
var far_shadow := 90.
## plants: {"palm_coconut|0": [x, y, z, yaw, scale, hue, dry, ...], ...}, 7 numbers per plant, as written by Runtime/nature/place.py
func add_tile(key, corner: Array, plants: Dictionary) -> void: plants = _known(plants); remove_tile(key); tiles[key] = {c = corner, cells = _pack(plants), far = _far(plants)}; _pos = Vector3.INF; _trunks(key, corner, plants)
func remove_tile(key) -> void:
	if tiles.has(key) and tiles[key].get("far"): tiles[key].far.queue_free()
	tiles.erase(key); _pos = Vector3.INF
	var s = _sw(); if s: s.remove(_skey(key))   # the tile's trunks leave with it, including ones still waiting
static func _skey(key) -> String:
	return "n:%s" % str(key)                    # a street tile is also a Vector2i; the same index must not erase these trunks
static var _ss = null; static var _tried := false
static func _sw():                               # the app's solids hash, when this field is running inside it. A nature-only view has none.
	if not _tried:
		_tried = true
		if ResourceLoader.exists("res://director/solids.gd"): _ss = load("res://director/solids.gd")
	return null if _ss == null else _ss.world
## Trunk radius in metres of the built plants at scale 1 (plants.py and World/vegetation_plants.py), bark included. What is missing here gives way to a car: grass, hedges, bushes.
const TRUNK := {"liveoak": .33, "seagrape": .30, "locust": .155, "plane": .23, "zelkova": .19, "ginkgo": .175, "birch": .095, "lemon": .08, "olive": .19, "spruce": .19, "larch": .19, "cypress": .17, "stone_pine": .30, "cedar_lebanon": .46, "palm_coconut": .15, "palm_royal": .23, "palm_date": .24, "palm_sabal": .18, "rock": .45}
## The trunks as rows for Runtime/app/director/solids.gd, which takes them in small slices over the next pictures.
func _trunks(key, corner: Array, plants: Dictionary) -> void:
	var s = _sw(); if s == null: return
	var w := PackedFloat32Array(); var of := []
	for k: String in plants:
		var sp := k.get_slice("|", 0); if not TRUNK.has(sp): continue
		var rad: float = TRUNK[sp]; var h: float = Nature.info()[sp].get("height", 4.); var a = plants[k]
		for i in range(0, a.size(), 7): if h * a[i + 4] > .6: w.append_array([0., a[i], a[i + 1], a[i + 2], 1., 0., 0., rad * a[i + 4], h * a[i + 4]]); of.append(k)
	s.stream(_skey(key), w, Vector3(corner[0], corner[1], corner[2]), _lost.bind(key, w, of))
## A trunk stood in a lane (the build looks for these, so this is rare): it is moved with its solid or not drawn, near and far picture alike.
func _lost(row: int, shift: Vector2, gone: bool, key, w: PackedFloat32Array, of: Array) -> void:
	if not tiles.has(key): return
	var t: Dictionary = tiles[key]; var k: String = of[row]; var x := w[row * 9 + 1]; var z := w[row * 9 + 3]; var c: Dictionary = t.cells.get(Vector2i(floori(x / CELL), floori(z / CELL)), {}); if not c.has(k): return
	var a: PackedFloat32Array = c[k]
	for i in range(0, a.size(), 7):
		if a[i] != x or a[i + 2] != z: continue
		if gone: a = a.slice(0, i) + a.slice(i + 7)
		else: a[i] += shift.x; a[i + 2] += shift.y
		break
	c[k] = a; var all := {}
	for q: Dictionary in t.cells.values():
		for n: String in q: var u: PackedFloat32Array = all.get(n, PackedFloat32Array()); u.append_array(q[n]); all[n] = u
	if t.far: t.far.queue_free()
	t.far = _far(all); _pos = Vector3.INF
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
		var I: Dictionary = Nature.info()[k.get_slice("|", 0)]; var r: Array = I.lod; _lim[k] = [r[0] * _q, r[1] * _q, maxf(r[2] * _q, I.get("least", 0.)), I.radius + I.height * .5, I.height, I.height > .3, 0, I.has("imp"), I.radius, k.begins_with("palm")]
	return _lim[k]
func follow(cam: Camera3D, origin := Vector3.ZERO, force := false) -> void:
	var p := cam.global_position; var d := -cam.global_basis.z
	if not force and _pos != Vector3.INF and p.distance_squared_to(_pos) < STEP * STEP and d.dot(_dir) > .99966: return
	Nature.msaa(get_viewport().msaa_3d != Viewport.MSAA_DISABLED); _split = cam.cull_mask & PROBE == 0; _pos = p; _dir = d; var vs := get_viewport().get_visible_rect().size; var asp := vs.x / vs.y; var tv := tan(deg_to_rad(cam.fov) * .5) / (asp if cam.keep_aspect == Camera3D.KEEP_WIDTH else 1.); var half := minf(atan(tv * sqrt(1. + asp * asp)) + .09, 1.5); var cc := cos(half); var flat := Vector2(d.x, d.z).length(); var out := {}; var under := PackedFloat32Array(); var m := STEP + .1; var reach := 330. * maxf(_q, 1.)
	for k in tiles.keys():                 # worldgen's tile.gd writes {c, p} straight into the table
		if not tiles[k].has("cells"): var raw: Dictionary = tiles[k]; add_tile(k, raw.c, raw.p); _pos = p
	for t in tiles.values():
		var ox: float = t.c[0] - origin.x; var oy: float = t.c[1] - origin.y; var oz: float = t.c[2] - origin.z; if t.far: t.far.position = Vector3(ox, oy, oz)
		if maxf(maxf(ox - p.x, p.x - ox - 256.), maxf(oz - p.z, p.z - oz - 256.)) > reach: continue
		for ck: Vector2i in t.cells:
			var mx := ox + (ck.x + .5) * CELL - p.x; var mz := oz + (ck.y + .5) * CELL - p.z; var md := sqrt(mx * mx + mz * mz); if md > reach + 23. or (md > far_shadow + 23. and mx * d.x + mz * d.z + 36. < md * cc * flat): continue
			for k: String in t.cells[ck]:
				var L := _limits(k); var last: float = L[2] * 1.005 + m; var rad: float = L[3]
				if md - 23. - rad > maxf(last, far_shadow): continue
				var a: PackedFloat32Array = t.cells[ck][k]
				for i in range(0, a.size(), 7):
					var s := a[i + 4]; var ws := s * _wide(a[i + 5]); var x := a[i] + ox; var y := a[i + 1] + oy; var z := a[i + 2] + oz; var v := Vector3(x - p.x, y - p.y, z - p.z); var root := v.length(); if root > last and root > far_shadow: continue
					v.y += L[4] * .5 * s; var dist := v.length(); var along := v.dot(d); var seen := root < last and along + rad * maxf(s, ws) >= dist * cc; var shade: bool = L[5] and root < far_shadow
					if not seen and not shade: continue
					var sn := sin(a[i + 3]) * ws; var cs := cos(a[i + 3]) * ws; var row := PackedFloat32Array([cs, 0., sn, x, 0., s, 0., y, -sn, 0., cs, z, _hue(a[i + 5]), a[i + 6], fposmod(x * .713 + z * .371 + origin.x * .713 + origin.z * .371, 1.), _q])
					if seen:
						for l in 3:
							var lo: float = 0. if l == 0 else L[l - 1]; var hi: float = L[l]; if root < lo * .955 - m or root > hi * 1.005 + m: continue
							var whole: bool = (l == 0 or root > lo * .98 + m) and root < hi * (.98 if l < 2 or L[7] else .8) - m; _push(out, k + ("|%d" % l if whole else "|%df" % l), row)
					if L[4] * s > 1.6 and root < UNDER and along > -9.: var r: float = L[8] * ws * 1.2; under.append_array(PackedFloat32Array([r, 0., 0., x, 0., 1., 0., y + .12, 0., 0., r, z, .13 if L[9] else .36, root, 0., 0.]))
					if shade: _push(out, k + ("|n" if root < NEAR_SHADE else "|a" if along < 0. else "|b" if along < 42. else "|c"), row)
	_shade(under)
	for k in sets: if not out.has(k): sets[k].visible = false
	for k in out: _show(k, out[k])
var _under: MultiMeshInstance3D
func _shade(b: PackedFloat32Array) -> void:
	if _under == null:
		_under = MultiMeshInstance3D.new(); _under.name = "under"; _under.set_meta("kind", "shade below crowns"); var q := PlaneMesh.new(); q.size = Vector2(2., 2.); var mt := ShaderMaterial.new(); mt.shader = load("res://nature/shaders/under.gdshader"); q.material = mt; var nm := MultiMesh.new(); nm.transform_format = MultiMesh.TRANSFORM_3D; nm.use_custom_data = true; nm.mesh = q; _under.multimesh = nm; _under.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; _under.layers = EYE | 1; add_child(_under)
	var n := b.size() / 16; _under.visible = n > 0; if n == 0: return
	var mm := _under.multimesh; if mm.instance_count < n or mm.instance_count > n * 3 + 16: mm.instance_count = n + 8
	b.resize(mm.instance_count * 16); mm.buffer = b; mm.visible_instance_count = n; _under.custom_aabb = AABB(_pos - Vector3(90., 40., 90.), Vector3(180., 80., 180.))
var _q := 1.
## The detail factor of this field. It also sets the global nature_lod for shaders outside a field (Nature.group). Call it once after creating the field and whenever the preset changes.
func set_lod(q: float) -> void:
	_q = q; _lim.clear(); RenderingServer.global_shader_parameter_set("nature_lod", q); _pos = Vector3.INF
	for t in tiles.values(): if t.get("far"): for g in t.far.get_children(): g.set_instance_shader_parameter("field_q", q)
func _push(out: Dictionary, k: String, row: PackedFloat32Array) -> void:
	if not out.has(k): out[k] = [row]
	else: out[k].append(row)
## Parts: 0 1 2 = levels, "f" = in a change of level (the only ones whose shader may drop pixels); n a b c = shadow casters: near, behind the camera, up to 42 m, beyond, so that each shadow split draws only its own.
func _show(k: String, rows: Array) -> void:
	var g: MultiMeshInstance3D = sets.get(k); var f := k.split("|")
	if g == null:
		g = MultiMeshInstance3D.new(); var nm := MultiMesh.new(); nm.transform_format = MultiMesh.TRANSFORM_3D; nm.use_custom_data = true; var sh := not f[2].left(1).is_valid_int(); nm.mesh = Nature.mesh(f[0], int(f[1]), 2 if f[2] == "n" else int(Nature.info()[f[0]].get("shade", 2)) if sh else int(f[2]), 0, sh, f[2].ends_with("f")); g.multimesh = nm; g.name = k.replace("|", "_"); g.set_meta("kind", f[0] + (" shadow " if sh else " L") + f[2])
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if sh else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if _split and f[2] == "n": g.layers = PROBE; g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON          # near plants on all sides for the light probes too, with level 2 instead of level 0
		if _split and f[2].begins_with("0"): g.layers = EYE
		add_child(g); sets[k] = g
	var b := PackedFloat32Array(); var lo := Vector3.INF; var hi := -Vector3.INF
	for r: PackedFloat32Array in rows: b.append_array(r); var q := Vector3(r[3], r[7], r[11]); lo = lo.min(q); hi = hi.max(q)
	var L := _limits(f[0] + "|" + f[1]); var w: float = L[3] * 1.4 + 1.; g.custom_aabb = AABB(lo - Vector3(w, 1., w), hi - lo + Vector3(2. * w, L[4] * 1.4 + 2., 2. * w))
	var mm := g.multimesh; if mm.instance_count < rows.size() or mm.instance_count > rows.size() * 3 + 16: mm.instance_count = rows.size() + 8
	b.resize(mm.instance_count * 16); mm.buffer = b; mm.visible_instance_count = rows.size(); g.visible = true
