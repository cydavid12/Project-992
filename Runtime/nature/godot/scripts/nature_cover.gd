class_name NatureCover
extends Node3D
## Grass and small growth around the camera. add_tile() when a tile streams in, remove_tile() when it leaves, follow() every frame (cheap: only moves cells).
const CELL := 8.
const LAYERS := [   # species, lod, near, far, per m2, mask channel, layer wear
	["g_lawn", 0, 0., 8., 62., Vector4(1, 0, 0, 0)], ["g_lawn", 1, 8., 24., 48., Vector4(1, 0, 0, 0)], ["g_lawn", 2, 24., 46., 14., Vector4(1, 0, 0, 0)],
	["g_rough", 0, 0., 14., 9., Vector4(0, 0, 0, 1)], ["g_rough", 1, 14., 34., 7., Vector4(0, 0, 0, 1)], ["g_dry", 0, 0., 12., 2.2, Vector4(0, 0, 0, .35)],
	["{wild}", 0, 0., 20., 3.4, Vector4(0, 0, 1, 0)], ["{wild}", 1, 20., 55., 2.6, Vector4(0, 0, 1, 0)], ["{wild}", 2, 55., 120., 1.2, Vector4(0, 0, 1, 0)]]
static var _mm := {}
var tiles := {}          # key -> {rect, mats, wild, size}
var pool := []           # one Dictionary cell -> MultiMeshInstance3D per layer
var last := Vector2i(1 << 30, 0)
var density := 1.
## key: any id. corner: world position of the tile's corner (doubles in GDScript floats). mask: RGBA8 image texture, height: RF texture with one texel every height_step metres, relative to corner.y
func add_tile(key, corner_x: float, corner_y: float, corner_z: float, size: float, mask: Texture2D, height: Texture2D, height_step := 2., wild := "g_dune", wear := 1.) -> void:
	var mats := []; for L in LAYERS:
		var sp: String = L[0].replace("{wild}", wild); var d: Dictionary = Nature.info()["_materials"]["leaf." + sp].p; var m := ShaderMaterial.new(); m.shader = load("res://nature/shaders/cover.gdshader")
		for k in d: if k != "card": m.set_shader_parameter(k, Color(d[k]) if d[k] is String else d[k])
		for q in [["mask", mask], ["height_map", height], ["height_step", height_step], ["tile_rect", Vector4(corner_x, corner_z, size, size)], ["tile_y", corner_y], ["want", L[5]], ["lod_range", Vector2(L[2], L[3])], ["lawn_wear", wear]]: m.set_shader_parameter(q[0], q[1])
		mats.append(m)
	tiles[key] = {r = Rect2(corner_x, corner_z, size, size), m = mats, wild = wild, y = corner_y}; last = Vector2i(1 << 30, 0)
func remove_tile(key) -> void: tiles.erase(key); last = Vector2i(1 << 30, 0)
static func cell_mesh(sp: String, lod: int, per_m2: float, seed: int) -> MultiMesh:
	var key := "%s%d_%.1f_%d" % [sp, lod, per_m2, seed]
	if not _mm.has(key):
		var g := RandomNumberGenerator.new(); g.seed = hash(key); var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = load(Nature.HOME + "mesh/%s_%d_%d.res" % [sp, seed % 4, lod]); mm.instance_count = int(per_m2 * CELL * CELL); var n := ceili(sqrt(mm.instance_count)); var f := (1.4 if lod == 2 else 1.)
		for i in mm.instance_count: mm.set_instance_transform(i, Transform3D(Basis(Vector3.UP, g.randf() * TAU).scaled(Vector3(f, 1., f)), Vector3((i % n + g.randf()) / n * CELL, 0., (i / n + g.randf()) / n * CELL)))
		mm.custom_aabb = AABB(Vector3(-1, -30, -1), Vector3(CELL + 2, 62, CELL + 2)); _mm[key] = mm
	return _mm[key]
func follow(cam: Vector3, origin := Vector3.ZERO) -> void:     # cam in scene coordinates; origin = the app's moving origin
	var w := Vector2(cam.x + origin.x, cam.z + origin.z); var c := Vector2i(floori(w.x / CELL), floori(w.y / CELL))
	if c == last: return
	last = c; while pool.size() < LAYERS.size(): pool.append({})
	for li in LAYERS.size():
		var L: Array = LAYERS[li]; var R := ceili(L[3] / CELL) + 1; var P: Dictionary = pool[li]; var keep := {}
		for dz in range(-R, R + 1): for dx in range(-R, R + 1):
			var k := c + Vector2i(dx, dz); var mid := (Vector2(k) + Vector2(.5, .5)) * CELL; var dist := mid.distance_to((Vector2(c) + Vector2(.5, .5)) * CELL)
			if dist > L[3] + CELL * 1.6 or dist < L[2] - CELL * 1.6: continue
			for t in tiles.values(): if t.r.has_point(mid): keep[k] = t; break
		for k in P.keys(): if not keep.has(k): P[k].queue_free(); P.erase(k)
		for k in keep:
			if not P.has(k):
				var g := MultiMeshInstance3D.new(); g.multimesh = cell_mesh(L[0].replace("{wild}", keep[k].wild), L[1], L[4] * density, posmod(k.x * 7 + k.y * 13, 8)); g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; g.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; add_child(g); P[k] = g
			P[k].material_override = keep[k].m[li]; P[k].position = Vector3(k.x * CELL - origin.x, keep[k].y - origin.y, k.y * CELL - origin.z)
## A ground material by layer name: "lawn", "sand", "beach", "gravel", ... Uses the same mask as the grass when a tile has one.
static func ground(base: String, worn := "lawn_dry", soil := "soil", wear := 1., litter := .25, mask: Texture2D = null, rect := Vector4(0, 0, 256, 256)) -> ShaderMaterial:
	var G: Dictionary = Nature.info()["_ground"]; var m := ShaderMaterial.new(); m.shader = load("res://nature/shaders/ground.gdshader")
	for q in [["ground_a", Nature.layers("a")], ["ground_n", Nature.layers("n")], ["litter_a", load(Nature.HOME + "tex/litter_leaves.res")], ["base", int(G[base].i)], ["worn", int(G[worn].i)], ["soil", int(G[soil].i)], ["tiles", Vector3(G[base].tile, G[worn].tile, G[soil].tile)], ["wear", wear], ["litter", litter], ["has_mask", mask != null], ["mask", mask], ["tile_rect", rect]]: m.set_shader_parameter(q[0], q[1])
	return m
