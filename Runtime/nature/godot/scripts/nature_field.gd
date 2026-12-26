class_name NatureField
extends Node3D
## All trees, shrubs and hedges near the camera. Every plant has its own level of detail, chosen here with the same factor the shaders get (instance uniform field_q of every set), so the two cannot disagree.
## add_tile(key, corner, file or Dictionary) when a tile streams in; remove_tile(key); follow(camera, origin) every frame, after the camera moved (work is done after 1 m of travel or 1.5 degrees of turn).
## CALM (FLASH.md): the engine takes the previous row of a MultiMesh for the previous place of the same plant. Rows here change owner all the time, so every changed set gets a NEW buffer, whose two halves are equal: a plant
## never has a false movement (that blurred and flashed whole crowns). An unchanged set is not touched. Rows are relative to _base and the field itself moves with the origin.
const CELL := 32.
const STEP := 1.                  # metres between two updates; every limit below is widened by it, so no plant lacks a level in between
const UNDER := 70.                # metres to which the ground below a crown is darkened by one flat card (two triangles): the sky it hides is in no shadow map
const NEAR_SHADE := 14.           # closer than this a plant casts its shadow with level 2, farther out with the shadow mesh
const IN_A := .90; const IN_B := .95; const OUT_B := 1.          # change of level as shares of the limit, as n_fade in nature.gdshaderinc
const TURN := .15                 # detail factor per second: a new preset moves the levels slowly, never all plants at once
const APPEAR := 1.5               # seconds in which the far pictures of a new tile come in, and those of a dropped one go
var tiles := {}                   # key -> {n: number, c: corner, rows: 16 numbers per plant, cells: 32 m cell -> {species|variant: Vector2i(first, end)}, cards: {species|variant: rows}, t: birth, or minus the time of death}
var sets := {}                    # species|variant|level or part -> MultiMeshInstance3D
const SUN_ONLY := 1 << 10          # core/shadow_plan.gd: lamps leave this layer out of their shadows
const PROBE := 1 << 17; const EYE := 1 << 18          # rt/light: layers for probes only and for cameras only
var _split := false               # the camera leaves out the probe layer, so probes can get light meshes of their own
var _pos := Vector3.INF; var _dir := Vector3.ZERO; var _origin := Vector3.INF
var far_shadow := 65.
var _base := Vector3.INF          # the corner of the first tile
var _by := {}                     # tile number -> rows
var _num := 0
var _wides := {}                  # crown radius of the plants in the sets below crowns
var _what := {}                   # set -> the plants in it, tile number << 16 | row
var _cards := true                # the far pictures have to be put together again
var _until := 0.                  # far pictures are fading until this time
var clock := -1.                  # seconds; tests set it, else the engine's clock is used
var uploads := 0                  # changed sets since the start, for the tests
func _now() -> float: return clock if clock >= 0. else Time.get_ticks_msec() * .001 + 10.
## plants: {"palm_coconut|0": [x, y, z, yaw, scale, hue, dry, ...], ...}, 7 numbers per plant, as written by Runtime/nature/place.py
func add_tile(key, corner: Array, plants: Dictionary) -> void: enter(key, corner, pack(plants))
## The same with the work of pack(), which may run on a worker thread, already done.
func enter(key, corner: Array, packed: Dictionary) -> void:
	if tiles.has(key): _erase(key)
	var c := Vector3(corner[0], corner[1], corner[2]); if _base == Vector3.INF: _base = c
	var t := {n = _num, c = corner, at = c - _base, rows = packed.rows, cells = packed.cells, cards = packed.cards, t = _now()}; _num = (_num + 1) & 0x7fffffff
	for k in tiles.keys():          # another version of a tile that stands here already, or stood here a moment ago: nothing fades
		var o: Dictionary = tiles[k]
		if o.has("rows") and o.c == corner: t.t = minf(absf(o.t), t.t); if o.t < 0.: _erase(k)
	tiles[key] = t; var rows: PackedFloat32Array = t.rows; var d: Vector3 = t.at
	for i in range(0, rows.size(), 16): rows[i + 3] += d.x; rows[i + 7] += d.y; rows[i + 11] += d.z
	t.rows = rows; _by[t.n] = rows; _changed(t); _until = _now() + APPEAR
	for k: String in t.cards: _ask(k)
func remove_tile(key) -> void:
	if not tiles.has(key): return
	if not tiles[key].has("rows"): tiles.erase(key); return
	var t: Dictionary = tiles[key]; tiles.erase(key); t.t = -_now(); tiles["gone %d" % t.n] = t; _changed(t); _until = _now() + APPEAR
func _erase(key) -> void:
	if tiles[key].has("n"): _by.erase(tiles[key].n); _changed(tiles[key])
	tiles.erase(key)
## A tile came or went. Its kinds of far pictures are put together again; the near plants are chosen anew only when it lies within their reach: most tiles come at 860 m, and choosing takes the longest.
var _stale := {}
func _changed(t: Dictionary) -> void:
	_cards = true; for k: String in t.get("cards", {}): _stale[k] = true
	if _pos == Vector3.INF or _base == Vector3.INF: return
	var e := _pos - position; var ox: float = t.at.x - e.x; var oz: float = t.at.z - e.z
	if maxf(maxf(ox, -ox - 256.), maxf(oz, -oz - 256.)) < 360. * maxf(maxf(_q, _want), 1.): _pos = Vector3.INF
const ALIAS := {"palm_fan": "palm_sabal", "ficus": "liveoak", "bougain": "bougainvillea", "fir": "spruce", "pine": "stone_pine", "maple": "plane", "cherry": "zelkova", "cedar_sugi": "spruce", "scrub": "maquis"}
static func _known(d: Dictionary) -> Dictionary:      # other tracks may name plants that are not built: use the nearest kind, else leave them out and say so once
	var o := {}
	for k: String in d:
		var sp := k.get_slice("|", 0); var to: String = sp if Nature.info().has(sp) else ALIAS.get(sp, "")
		if to == "" or not Nature.info().has(to):
			push_warning("nature has no plant " + sp); continue
		var k2 := to + "|" + k.get_slice("|", 1)
		if o.has(k2): o[k2] = Array(o[k2]) + Array(d[k])
		else: o[k2] = d[k]
	return o
## Crown width over height scale, carried in the whole part of the hue (place.py): 135.4 = 1.35 times as wide, hue .4
static func _wide(h: float) -> float: return floorf(h) * .01 if h >= 20. else 1.
static func _hue(h: float) -> float: return fposmod(h, 1.) if h >= 20. else h
## One tile's plants as rows of the graphics buffer, sorted by cell and kind. Last number of a row: the larger of height and width scale. Reads only what is loaded before (Nature.info), so a worker thread may do it.
static func pack(raw: Dictionary) -> Dictionary:
	var d := _known(raw); var by := {}; var rows := PackedFloat32Array(); var cells := {}; var cards := {}
	for k: String in d:
		var a = d[k]
		for i in range(0, a.size(), 7): by.get_or_add(Vector2i(floori(a[i] / CELL), floori(a[i + 2] / CELL)), {}).get_or_add(k, []).append(i)
	for c: Vector2i in by:
		cells[c] = {}
		for k: String in by[c]:
			var a = d[k]; var first := rows.size() / 16
			for j: int in by[c][k]:
				var s: float = a[j + 4]; var w: float = s * _wide(a[j + 5]); var cs: float = cos(a[j + 3]) * w; var sn: float = sin(a[j + 3]) * w; var x: float = a[j]; var z: float = a[j + 2]
				rows.append_array([cs, 0., sn, x, 0., s, 0., a[j + 1], -sn, 0., cs, z, _hue(a[j + 5]), a[j + 6], fposmod(x * .713 + z * .371 + s * 7.1, 1.), maxf(s, w)])
			cells[c][k] = Vector2i(first, rows.size() / 16); cards.get_or_add(k, []).append(cells[c][k])
	return {rows = rows, cells = cells, cards = cards}
## Per kind: metres of the three hand-overs, reach of the crown, height, what casts the shadow. Changes only with the detail factor.
var _lim := {}
func _limits(k: String) -> Array:
	if not _lim.has(k):
		var I: Dictionary = Nature.info()[k.get_slice("|", 0)]; var r: Array = I.lod; _lim[k] = [r[0] * _q, r[1] * _q, maxf(r[2] * _q, I.get("least", 0.)), I.radius + I.height * .5, I.height, I.height > .3, 0, I.has("imp"), I.radius, k.begins_with("palm"), I.get("mid", 0.) * _q]
	return _lim[k]
var _last := 0.
func follow(cam: Camera3D, origin := Vector3.ZERO, force := false) -> void:
	var now := _now(); var dt := clampf(now - _last, 0., .1); _last = now; for k in tiles.keys():                 # worldgen's tile.gd writes {c, p} straight into the table
		if not tiles[k].has("rows"): var raw: Dictionary = tiles[k]; tiles.erase(k); add_tile(k, raw.c, raw.p)
		elif tiles[k].t < 0. and now + tiles[k].t > APPEAR: _erase(k)
	if _base == Vector3.INF: return
	if origin != _origin: position = _base - origin; _origin = origin; _pos = Vector3.INF
	if _q != _want: _set_q(_want if force else move_toward(_q, _want, TURN * dt)); _pos = Vector3.INF
	if force: for t in tiles.values(): t.t = minf(t.t, now - APPEAR); _changed(t)
	if _cards: _far(); _cards = false
	if _until > 0.: _fade(now if now < _until else 1e9); if now >= _until: _until = 0.
	_make(99 if force else 1)
	var p := cam.global_position; var d := -cam.global_basis.z
	if not force and _pos != Vector3.INF and p.distance_squared_to(_pos) < STEP * STEP and d.dot(_dir) > .99966: return
	Nature.msaa(get_viewport().msaa_3d != Viewport.MSAA_DISABLED); _split = cam.cull_mask & PROBE == 0; var m := STEP + .1 + (minf(p.distance_to(_pos), 4.) if _pos != Vector3.INF else 0.)          # a slow picture rate moves farther between two looks
	_pos = p; _dir = d; var vs := get_viewport().get_visible_rect().size; var asp := vs.x / vs.y; var tv := tan(deg_to_rad(cam.fov) * .5) / (asp if cam.keep_aspect == Camera3D.KEEP_WIDTH else 1.); var half := minf(atan(tv * sqrt(1. + asp * asp)) + .09, 1.5); var cc := cos(half); var flat := Vector2(d.x, d.z).length(); var out := {}; var reach := 330. * maxf(_q, 1.); var e := p - position
	_wides = {"under": PackedFloat32Array(), "under palm": PackedFloat32Array()}
	for t in tiles.values():
		if t.t < 0.: continue
		var ox: float = t.at.x - e.x; var oz: float = t.at.z - e.z; if maxf(maxf(ox, -ox - 256.), maxf(oz, -oz - 256.)) > reach: continue
		var a: PackedFloat32Array = t.rows; var id: int = t.n << 16
		for ck: Vector2i in t.cells:
			var mx := ox + (ck.x + .5) * CELL; var mz := oz + (ck.y + .5) * CELL; var md := sqrt(mx * mx + mz * mz); if md > reach + 23. or (md > far_shadow + 23. and mx * d.x + mz * d.z + 36. < md * cc * flat): continue
			for k: String in t.cells[ck]:
				var L := _limits(k); var last: float = L[2] * OUT_B + m; var rad: float = L[3]
				if md - 23. - rad > maxf(last, far_shadow): continue
				var r: Vector2i = t.cells[ck][k]
				for n in range(r.x, r.y):
					var i := n * 16; var s := a[i + 5]; var v := Vector3(a[i + 3] - e.x, a[i + 7] - e.y, a[i + 11] - e.z); var root := v.length(); if root > last and root > far_shadow: continue
					v.y += L[4] * .5 * s; var dist := v.length(); var along := v.dot(d); var seen := root < last and along + rad * a[i + 15] >= dist * cc; var shade: bool = L[5] and root < far_shadow
					if not seen and not shade: continue
					if seen:
						for l in (4 if L[10] > 0. else 3):
							var end: bool = l == 3 or l == 2 and L[10] <= 0.; var lo: float = 0. if l == 0 else L[10] if l == 3 else L[l - 1]; var hi: float = L[2] if end else L[10] if l == 2 else L[l]; if root < lo * IN_A - m or root > hi * OUT_B + m: continue
							var whole: bool = (l == 0 or root > lo * IN_B + m) and root < hi * (IN_B if not end or L[7] else .8) - m; _push(out, k + ("|%d" if whole else "|%df") % (4 if l == 3 else l), id | n)
					if L[4] * s > 1.6 and root < UNDER and along > -9.: var u := "under palm" if L[9] else "under"; _push(out, u, id | n); _wides[u].append(L[8])
					if shade: _push(out, k + ("|n" if root < NEAR_SHADE else "|a" if along < 0. else "|b" if along < 42. else "|c"), id | n)
	for k in sets: if not out.has(k) and not k.ends_with("|card"): sets[k].visible = false
	for k in out: _show(k, out[k])
## The far pictures of all tiles, one set per kind and variant. They change only when a tile comes or goes. Third number of the last four: when the plant came, or minus when it goes.
func _far() -> void:
	var all := {}; var box := {}
	for k: String in _stale: if Nature.info()[k.get_slice("|", 0)].has("imp"): all[k] = PackedFloat32Array(); box[k] = [Vector3.INF, -Vector3.INF]
	_stale.clear(); if all.is_empty(): return
	for t in tiles.values():
		if not t.has("cards"): continue
		for k: String in all:
			if not t.cards.has(k): continue
			var f: Array = t.get_or_add("far", {}).get(k, [])          # a tile's own rows and their corners are kept until its time changes: the other tiles need not be gone through again
			if f.is_empty() or f[0] != t.t:
				var b := PackedFloat32Array(); for r: Vector2i in t.cards[k]: b.append_array(t.rows.slice(r.x * 16, r.y * 16))
				var lo := Vector3.INF; var hi := -Vector3.INF
				for i in range(0, b.size(), 16): b[i + 14] = t.t; b[i + 15] = 0.; var q := Vector3(b[i + 3], b[i + 7], b[i + 11]); lo = lo.min(q); hi = hi.max(q)
				f = [t.t, b, lo, hi]; t.far[k] = f
			all[k].append_array(f[1]); box[k][0] = (box[k][0] as Vector3).min(f[2]); box[k][1] = (box[k][1] as Vector3).max(f[3])
	for k: String in all:
		if all[k].is_empty():
			if sets.has(k + "|card"): sets[k + "|card"].visible = false
			continue
		var g := _node(k + "|card"); _fill(g, all[k]); var L := _limits(k); var w: float = L[3] * 1.6 + 12.; var h: float = L[4] * 1.6 + 12.
		g.custom_aabb = AABB(box[k][0] - Vector3(w, 1., w), box[k][1] - box[k][0] + Vector3(2. * w, h + 2., 2. * w)); _on(g)
func _fade(now: float) -> void: for k: String in sets: if k.ends_with("|card"): sets[k].set_instance_shader_parameter("field_now", now)
static func _box(b: PackedFloat32Array, w: float, h: float) -> AABB:
	var lo := Vector3.INF; var hi := -Vector3.INF; for i in range(0, b.size(), 16): var q := Vector3(b[i + 3], b[i + 7], b[i + 11]); lo = lo.min(q); hi = hi.max(q)
	return AABB(lo - Vector3(w, 1., w), hi - lo + Vector3(2. * w, h + 2., 2. * w))
## Seen plants: a new buffer each time, on purpose: see CALM above. Shadow casters and the shade cards write no movement into the picture, so they keep their buffer
## and its spare rows (`keep`): each new buffer is two made and two freed by the engine, with its uniform sets.
var fresh := 0                    # of the uploads: into a new buffer
func _fill(g: MultiMeshInstance3D, b: PackedFloat32Array, keep := false) -> void:
	var mm := g.multimesh; var n := b.size() / 16; uploads += 1
	if not keep: mm.instance_count = 0; mm.instance_count = n; mm.buffer = b; fresh += 1; return
	if mm.instance_count < n or mm.instance_count > n * 4 + 64: mm.instance_count = n + n / 4 + 8; fresh += 1
	b.resize(mm.instance_count * 16); mm.visible_instance_count = n; mm.buffer = b
var _q := 1.; var _want := 1.
## The detail factor of this field. It also sets the global nature_lod for shaders outside a field (Nature.group). Call it once after creating the field and whenever the preset changes: before the first look it holds at once, later the levels move there slowly.
func set_lod(q: float) -> void:
	_want = q; RenderingServer.global_shader_parameter_set("nature_lod", q); if _pos == Vector3.INF and _last == 0.: _set_q(q)
func _set_q(q: float) -> void: _q = q; _lim.clear(); for g in sets.values(): g.set_instance_shader_parameter("field_q", q)
func _push(out: Dictionary, k: String, id: int) -> void:
	if not out.has(k): out[k] = PackedInt64Array([id])
	else: out[k].append(id)
## Sets are made, one per picture, when a tile brings a new kind, so that no mesh is loaded and no pipeline built at the moment a plant changes its level.
var _asked := {}; var _todo := []
func _ask(k: String) -> void:
	if _asked.has(k): return
	_asked[k] = true; var I: Dictionary = Nature.info()[k.get_slice("|", 0)]; var parts := ["2", "2f", "1", "1f", "0", "0f"] + (["4", "4f"] if I.has("mid") else []) + (["n", "a", "b", "c"] if I.height > .3 else []); for q in parts: _todo.append(k + "|" + q)
func _make(n: int) -> void: while n > 0 and _todo: var k: String = _todo.pop_front(); if not sets.has(k): _node(k).visible = false; n -= 1
## Parts: 0 1 2 = levels, 4 = the last model of a palm, "f" = in a change of level (the only ones whose shader may drop pixels); n a b c = shadow casters: near, behind the camera, up to 42 m, beyond, so that each shadow split draws only its own; card = far picture; under = shade below a crown.
func _node(k: String) -> MultiMeshInstance3D:
	if sets.has(k): return sets[k]
	var g := MultiMeshInstance3D.new(); var f := k.split("|"); var nm := MultiMesh.new(); nm.transform_format = MultiMesh.TRANSFORM_3D; nm.use_custom_data = true; g.multimesh = nm; g.name = k.replace("|", "_"); g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if k.begins_with("under"):
		var q := PlaneMesh.new(); q.size = Vector2(2., 2.); var mt := ShaderMaterial.new(); mt.shader = load("res://nature/shaders/under.gdshader"); mt.set_shader_parameter("share", .13 if k == "under palm" else .36); q.material = mt; nm.mesh = q; g.layers = EYE | 1; g.set_meta("kind", "shade below crowns")
	elif f[2] == "card": nm.mesh = Nature.impostor_mesh(f[0], int(f[1])); g.set_meta("kind", "card"); g.set_instance_shader_parameter("field_now", 1e9)
	else:
		var sh := not f[2].left(1).is_valid_int(); nm.mesh = Nature.mesh(f[0], int(f[1]), 2 if f[2] == "n" else int(Nature.info()[f[0]].get("shade", 2)) if sh else int(f[2]), 0, sh, f[2].ends_with("f")); g.set_meta("kind", f[0] + (" shadow " if sh else " L") + f[2])
		if sh: g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; g.set_instance_shader_parameter("shade_far", far_shadow)
		if _split and f[2] == "n": g.layers = PROBE; g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON          # near plants on all sides for the light probes too, with level 2 instead of level 0
		if _split and f[2].begins_with("0"): g.layers = EYE
	if not k.begins_with("under"): g.set_instance_shader_parameter("field_q", _q)
	if f.size() > 2 and f[2] in ["a", "c"]: g.layers = SUN_ONLY      # behind the camera or more than 42 m ahead: no lamp whose shadow is drawn stands there, yet each lamp drew them again
	add_child(g); RenderingServer.instance_teleport(g.get_instance()); sets[k] = g; return g
## The engine hears nothing of the place of a hidden node. Shown, it seems to have come in this one picture from where it was made (the origin of the world, a kilometre away): the motion blur and the upscaler tore every plant
## of the set across the picture once, a flash (FLASH.md, 8). instance_teleport says: it was here before.
func _on(g: MultiMeshInstance3D) -> void:
	if not g.visible: g.visible = true; RenderingServer.instance_teleport(g.get_instance())
func _show(k: String, ids: PackedInt64Array) -> void:
	var g := _node(k); _on(g); if _what.get(k) == ids: return
	_what[k] = ids; var b := PackedFloat32Array()
	for id in ids: var i := (id & 0xffff) * 16; b.append_array(_by[id >> 16].slice(i, i + 16))
	if k.begins_with("under"):
		for i in ids.size(): var o := i * 16; var w: float = _wides[k][i] * Vector2(b[o], b[o + 2]).length() * 1.2; b[o] = w; b[o + 2] = 0.; b[o + 5] = 1.; b[o + 7] += .12; b[o + 8] = 0.; b[o + 10] = w
		g.custom_aabb = _box(b, 20., 2.); _fill(g, b, true); return
	var f := k.split("|"); var L := _limits(f[0] + "|" + f[1]); g.custom_aabb = _box(b, L[3] * 1.4 + 1., L[4] * 1.4); _fill(g, b, f[2] in ["n", "a", "b", "c"])
