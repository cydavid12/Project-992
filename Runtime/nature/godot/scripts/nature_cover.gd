class_name NatureCover
extends Node3D
## Grass and small growth around the camera. add_tile() when a tile streams in, remove_tile() when it leaves, follow() every frame (cheap: only moves cells).
const LAYERS := [   # species, lod, near, far, per m2, mask channel, cell size m (cells divide a 256 m tile), last level of its kind
	["g_lawn", 0, 0., 7., 52., Vector4(1, 0, 0, 0), 4., false], ["g_lawn", 1, 7., 22., 44., Vector4(1, 0, 0, 0), 8., false], ["g_lawn", 2, 22., 44., 13., Vector4(1, 0, 0, 0), 16., true],
	["g_rough", 0, 0., 12., 8., Vector4(0, 0, 0, 1), 8., false], ["g_rough", 1, 12., 32., 6., Vector4(0, 0, 0, 1), 16., true], ["g_dry", 0, 0., 12., 2., Vector4(0, 0, 0, .35), 8., true],
	["g_leaf", 0, 0., 14., .9, Vector4(0, 1, 0, 0), 8., false], ["g_leaf", 1, 14., 45., .7, Vector4(0, 1, 0, 0), 16., true],
	["{wild}", 0, 0., 18., 3.2, Vector4(0, 0, 1, 0), 8., false], ["{wild}", 1, 18., 50., 2.4, Vector4(0, 0, 1, 0), 16., false], ["{wild}", 2, 50., 110., 1.1, Vector4(0, 0, 1, 0), 32., true]]
static var _mm := {}
var tiles := {}          # key -> {rect, mats, wild, size}
var pool := []           # one Dictionary cell -> MultiMeshInstance3D per layer
var last := Vector2i(1 << 30, 0)          # 2 m cell of the last update
var density := 1.
var reach := 1.          # factor on all distances
## density: share of the tufts; reach: factor on the distances. From the preset, by nature_world.gd. Nothing that stands is thrown away: cells that come later have the new density, and the distances move there slowly.
var _want := 1.
func set_quality(d: float, r: float) -> void:
	density = d; _want = r; if pool.is_empty(): _set_reach(r)
func _set_reach(r: float) -> void: reach = r; last = Vector2i(1 << 30, 0); RenderingServer.global_shader_parameter_set("nature_reach", r)
## key: any id. corner: world position of the tile's corner (doubles in GDScript floats). mask: RGBA8 image texture, height: RF texture with one texel every height_step metres, relative to corner.y
func add_tile(key, corner_x: float, corner_y: float, corner_z: float, size: float, mask: Texture2D, height: Texture2D, height_step := 2., wild := "g_dune", wear := 1., im: Image = null, read := {}) -> void:
	var mats := []; for L in LAYERS:
		var sp: String = L[0].replace("{wild}", wild); var d: Dictionary = Nature.info()["_materials"]["leaf." + sp].p; var pair := []
		for whole in [false, true]:
			var m := ShaderMaterial.new(); m.shader = load("res://nature/shaders/cover%s.gdshader" % ("_solid" if whole else "")); pair.append(m)
			for k in d: if k != "card": m.set_shader_parameter(k, Color(d[k]) if d[k] is String else d[k])
			for q in [["mask", mask], ["height_map", height], ["height_step", height_step], ["tile_rect", Vector4(corner_x, corner_z, size, size)], ["tile_y", corner_y], ["want", L[5]], ["lod_range", Vector2(L[2], L[3])], ["ends", L[7]], ["lawn_wear", wear]]: m.set_shader_parameter(q[0], q[1])
		mats.append(pair)
	if read.is_empty(): read = digest(im if im else mask.get_image())          # reading a texture back waits for the graphics chip: give the picture itself while driving, or better its digest
	tiles[key] = {occ = read.occ, px = read.px, full = read.full, r = Rect2(corner_x, corner_z, size, size), m = mats, wild = wild, y = corner_y}; last = Vector2i(1 << 30, 0)
## What the cells ask of a mask picture. Some milliseconds for one of 1024 x 1024, so nature_world.gd has a worker thread do it.
static func digest(im: Image) -> Dictionary:
	im = im.duplicate(); im.convert(Image.FORMAT_RGBA8); if im.has_mipmaps(): im.clear_mipmaps()
	var full := im.get_data(); var px := im.get_width(); im.resize(64, 64, Image.INTERPOLATE_TRILINEAR); return {full = full, px = px, occ = im.get_data()}          # occ: 4 m cells, which channels are used at all
func remove_tile(key) -> void: tiles.erase(key); last = Vector2i(1 << 30, 0)
static func cell_mesh(sp: String, lod: int, per_m2: float, seed: int, CELL: float) -> MultiMesh:
	var key := "%s%d_%.1f_%d_%d" % [sp, lod, per_m2, seed, CELL]
	if not _mm.has(key):
		var g := RandomNumberGenerator.new(); g.seed = hash(key); var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = load(Nature.HOME + "mesh/%s_%d_%d.res" % [sp, seed % 4, lod]); mm.instance_count = int(per_m2 * CELL * CELL); var n := ceili(sqrt(mm.instance_count)); var f := (1.4 if lod == 2 else 1.)
		for i in mm.instance_count: mm.set_instance_transform(i, Transform3D(Basis(Vector3.UP, g.randf() * TAU).scaled(Vector3(f, 1., f)), Vector3((i % n + g.randf()) / n * CELL, 0., (i / n + g.randf()) / n * CELL)))
		mm.custom_aabb = AABB(Vector3(-1, -30, -1), Vector3(CELL + 2, 62, CELL + 2)); _mm[key] = mm
	return _mm[key]
## Fallen leaves, edge grass and wild growth stand only on a small part of a cell. Their tufts are sorted out here, with a little to spare; the shader makes the exact choice.
func _sparse(all: MultiMesh, t: Dictionary, k: Vector2i, CELL: float, want: Vector4) -> MultiMesh:
	var src := all.buffer; var out := PackedFloat32Array(); var f: PackedByteArray = t.full; var n: int = t.px; var s: float = n / t.r.size.x; var x0: float = k.x * CELL - t.r.position.x; var y0: float = k.y * CELL - t.r.position.y
	for i in range(0, src.size(), 12):
		var o := (clampi(int((y0 + src[i + 11]) * s), 0, n - 1) * n + clampi(int((x0 + src[i + 3]) * s), 0, n - 1)) * 4
		if (want.w > 0. and f[o] > 0 and f[o + 1] < 36) or (want.z > 0. and f[o + 2] > 0) or (want.y > 0. and f[o] + f[o + 2] > 50): out.append_array(src.slice(i, i + 12))
	if out.is_empty(): return null
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = all.mesh; mm.instance_count = out.size() / 12; mm.buffer = out; mm.custom_aabb = all.custom_aabb; return mm
func follow(cam: Vector3, origin := Vector3.ZERO, force := false) -> void:     # cam in scene coordinates; origin = the app's moving origin
	if reach != _want: _set_reach(_want if force else move_toward(reach, _want, .005))
	var w := Vector2(cam.x + origin.x, cam.z + origin.z); var c4 := Vector2i(floori(w.x / 2.), floori(w.y / 2.)); var o := Vector2(origin.x, origin.z)
	if c4 == last and o == _origin: return
	last = c4; _origin = o; while pool.size() < LAYERS.size(): pool.append({})
	for li in LAYERS.size():
		var L: Array = LAYERS[li]; var CELL: float = L[6]; var near: float = L[2] * reach; var far: float = L[3] * reach; var c := Vector2i(floori(w.x / CELL), floori(w.y / CELL)); var R := ceili(far / CELL) + 1; var P: Dictionary = pool[li]; var keep := {}; var half := CELL * .71 + 3.          # 3 m: the camera moves 2 m x 2 m before the next look
		for dz in range(-R, R + 1): for dx in range(-R, R + 1):
			var k := c + Vector2i(dx, dz); var mid := (Vector2(k) + Vector2(.5, .5)) * CELL; var dist := mid.distance_to(w)
			if dist > far + half or dist < near * .90 - half: continue
			for t in tiles.values(): if t.r.has_point(mid): if _used(t, k, CELL, L[5]): keep[k] = t; break
		for k in P.keys():
			if keep.has(k): continue
			if P[k]: P[k].queue_free()
			P.erase(k)
		for k in keep:
			if not P.has(k):
				var mm := cell_mesh(L[0].replace("{wild}", keep[k].wild), L[1], L[4] * density, posmod(k.x * 7 + k.y * 13, 4), CELL); if L[5].x == 0.: mm = _sparse(mm, keep[k], k, CELL, L[5])
				P[k] = null; if mm: var g := MultiMeshInstance3D.new(); g.multimesh = mm; g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; g.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; g.set_meta("kind", "grass %s L%d" % [L[0], L[1]]); add_child(g); P[k] = g
			if P[k] == null: continue
			var dist := ((Vector2(k) + Vector2(.5, .5)) * CELL).distance_to(w); var whole: bool = (near == 0. or dist > near * .95 + half) and dist < far * (.8 if L[7] else .95) - half
			P[k].material_override = keep[k].m[li][1 if whole else 0]; P[k].position = Vector3(k.x * CELL - origin.x, keep[k].y - origin.y, k.y * CELL - origin.z)
var _origin := Vector2.INF
func _used(t: Dictionary, k: Vector2i, cell: float, want: Vector4) -> bool:
	var n := int(cell / 4.); var x0 := int((k.x * cell - t.r.position.x) / t.r.size.x * 64.); var y0 := int((k.y * cell - t.r.position.y) / t.r.size.y * 64.); var ch := 2 if want.z > 0. else 0
	for y in range(y0, mini(64, y0 + n)): for x in range(x0, mini(64, x0 + n)): if t.occ[(y * 64 + x) * 4 + ch] > 1: return true
	return false
## A ground material by layer name: "lawn", "sand", "beach", "gravel", ... Uses the same mask as the grass when a tile has one.
static func ground(base: String, worn := "lawn_dry", soil := "soil", wear := 1., litter := .25, mask: Texture2D = null, rect := Vector4(0, 0, 256, 256)) -> ShaderMaterial:
	var G: Dictionary = Nature.info()["_ground"]; var m := ShaderMaterial.new(); m.shader = load("res://nature/shaders/ground.gdshader")
	for q in [["ground_a", Nature.layers("a")], ["ground_n", Nature.layers("n")], ["litter_a", load(Nature.HOME + "tex/litter_leaves.res")], ["base", int(G[base].i)], ["worn", int(G[worn].i)], ["soil", int(G[soil].i)], ["tiles", Vector3(G[base].tile, G[worn].tile, G[soil].tile)], ["wear", wear], ["litter", litter], ["has_mask", mask != null], ["mask", mask], ["tile_rect", rect]]: m.set_shader_parameter(q[0], q[1])
	return m
