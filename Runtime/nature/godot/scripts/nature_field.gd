class_name NatureField
extends Node3D
## All trees, shrubs and hedges near the camera. Every plant has its own level of detail; levels cross-fade by dither.
## add_tile(key, corner, file or Dictionary) when a tile streams in; remove_tile(key); follow(camera, origin) every frame (the work is done about 6 times a second).
const NEAR := 45.                 # closer than this a plant stays loaded behind the camera too: it throws shadows into the picture
const CELL := 32.
var tiles := {}                   # key -> {corner, cells: 32 m cell -> {species|variant: 7 numbers per plant}, far: impostors}
var sets := {}                    # species|variant|lod -> MultiMeshInstance3D
var _t := 0.; var _pos := Vector3.INF; var _dir := Vector3.ZERO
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
		for i in mm.instance_count: var j := i * 7; var o := i * 16; var sn: float = sin(a[j + 3]) * a[j + 4]; var cs: float = cos(a[j + 3]) * a[j + 4]; b[o] = cs; b[o + 2] = sn; b[o + 3] = a[j]; b[o + 5] = a[j + 4]; b[o + 7] = a[j + 1]; b[o + 8] = -sn; b[o + 10] = cs; b[o + 11] = a[j + 2]; b[o + 12] = a[j + 5]; b[o + 13] = a[j + 6]
		mm.buffer = b; var g := MultiMeshInstance3D.new(); g.multimesh = mm; g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; g.extra_cull_margin = 12.; n.add_child(g)
	return n
static func _pack(d: Dictionary) -> Dictionary:
	var o := {}
	for k in d:
		var a = d[k]
		for i in range(0, a.size(), 7):
			var c: Dictionary = o.get_or_add(Vector2i(floori(a[i] / CELL), floori(a[i + 2] / CELL)), {}); if not c.has(k): c[k] = PackedFloat32Array()
			c[k].append_array(PackedFloat32Array(a.slice(i, i + 7)))
	return o
func follow(cam: Camera3D, origin := Vector3.ZERO, force := false) -> void:
	var p := cam.global_position; var d := -cam.global_basis.z; var now := Time.get_ticks_msec() * .001
	if not force and _pos != Vector3.INF and (now - _t < .16 or (p.distance_to(_pos) < .5 and d.dot(_dir) > .9995)): return
	Nature.msaa(get_viewport().msaa_3d != Viewport.MSAA_DISABLED); _t = now; _pos = p; _dir = d; var q := _lod(); var vs := get_viewport().get_visible_rect().size; var half := atan(tan(deg_to_rad(cam.fov) * .5) * sqrt(1. + pow(vs.x / vs.y, 2.))) + .12; var cc := cos(minf(half, 1.5)); var out := {}
	for k in tiles.keys():                 # worldgen's tile.gd writes {c, p} straight into the table
		if not tiles[k].has("cells"): var raw: Dictionary = tiles[k]; add_tile(k, raw.c, raw.p); _pos = p
	for t in tiles.values():
		var ox: float = t.c[0] - origin.x; var oy: float = t.c[1] - origin.y; var oz: float = t.c[2] - origin.z; if t.far: t.far.position = Vector3(ox, oy, oz)
		if maxf(maxf(ox - p.x, p.x - ox - 256.), maxf(oz - p.z, p.z - oz - 256.)) > 330. * q: continue
		for ck: Vector2i in t.cells:
			var mx := ox + (ck.x + .5) * CELL - p.x; var mz := oz + (ck.y + .5) * CELL - p.z; var md := sqrt(mx * mx + mz * mz); if md > 330. * q + 23. or (md > NEAR + 23. and mx * d.x + mz * d.z + 36. < md * cc * Vector2(d.x, d.z).length()): continue
			for k: String in t.cells[ck]:
				var a: PackedFloat32Array = t.cells[ck][k]; var sp := k.get_slice("|", 0); var I: Dictionary = Nature.info()[sp]; var r: Array = I.lod; var rad: float = I.radius + I.height * .5; var last: float = r[2] * q * 1.07 + rad
				if md - 23. > last: continue
				for i in range(0, a.size(), 7):
					var x := a[i] + ox; var y := a[i + 1] + oy; var z := a[i + 2] + oz; var v := Vector3(x - p.x, y + I.height * .5 * a[i + 4] - p.y, z - p.z); var dist := v.length()
					if dist > last: continue
					if dist > NEAR and v.dot(d) + rad < dist * cc: continue
					var s := a[i + 4]; var sn := sin(a[i + 3]) * s; var cs := cos(a[i + 3]) * s; var row := PackedFloat32Array([cs, 0., sn, x, 0., s, 0., y, -sn, 0., cs, z, a[i + 5], a[i + 6], fposmod(x * .713 + z * .371 + origin.x * .713 + origin.z * .371, 1.), 0.]); var root := Vector3(x, y, z).distance_to(p) / q
					for l in 3:
						if root >= (0. if l == 0 else r[l - 1] * .9) and root <= r[l] * 1.06: _push(out, k + "|%d" % l, row)
					if dist < far_shadow: _push(out, k + ("|s" if dist < 24. else "|t"), row)
	for k in sets: if not out.has(k): sets[k].visible = false
	for k in out: _show(k, out[k])
func _lod() -> float: return _q
var _q := 1.
func set_lod(q: float) -> void: _q = q; RenderingServer.global_shader_parameter_set("nature_lod", q); _pos = Vector3.INF      # keep in step with the preset's nature_lod
func _push(out: Dictionary, k: String, row: PackedFloat32Array) -> void:
	if not out.has(k): out[k] = [row]
	else: out[k].append(row)
func _show(k: String, rows: Array) -> void:
	var g: MultiMeshInstance3D = sets.get(k)
	if g == null:
		var f := k.split("|"); g = MultiMeshInstance3D.new(); var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; var sh := f[2] in ["s", "t"]; mm.mesh = Nature.mesh(f[0], int(f[1]), (1 if f[2] == "s" else 2) if sh else int(f[2]), 0, sh); g.multimesh = mm; g.name = k.replace("|", "_"); g.extra_cull_margin = 4.
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if sh else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(g); sets[k] = g
	var b := PackedFloat32Array(); for r in rows: b.append_array(r)
	var mm := g.multimesh; if mm.instance_count < rows.size() or mm.instance_count > rows.size() * 3 + 16: mm.instance_count = rows.size() + 8
	var full := mm.instance_count * 16; b.resize(full); mm.buffer = b; mm.visible_instance_count = rows.size(); g.visible = true
