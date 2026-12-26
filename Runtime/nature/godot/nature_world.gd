extends Node3D
## Everything that grows in one place: res://nature/nature_world.gd. The app adds it once and calls:
##   setup(dir)                 dir = <world>/nature written by Runtime/nature/place.py; returns false when there is nothing to show
##   follow(camera, origin)     every frame; origin = the app's moving origin (Vector3 or [x, y, z])
##   set_quality(q)             the preset's nature_lod (0.6 battery .. 1.8 ultra)
##   dress(tile_root, x, y)     optional: gives a tile's "grass", "dune" and "pitch" surfaces the scanned ground that matches the blades
const LOAD := 860.; const DROP := 980.; const GRASS := 130.; const GROUND := 260.          # plants (only their far pictures out there: two triangles a band), then grass, then the masks and heights grass needs
var dir := ""; var size := 256.; var have := {}; var on := {}; var ground := {}; var grass := {}; var wear := .6; var field: NatureField; var cover: NatureCover; var _q := 1.; var _job := -1; var _got := {}
func setup(d: String) -> bool:
	Nature.globals(); dir = d; if not FileAccess.file_exists(d.path_join("index.json")): return false
	var j = JSON.parse_string(FileAccess.get_file_as_string(d.path_join("index.json"))); size = j.tile; wear = j.get("wear", .6); for t in j.tiles: have[Vector2i(int(t[0]), int(t[1]))] = true
	field = NatureField.new(); add_child(field); cover = NatureCover.new(); add_child(cover); return true
func set_quality(q: float) -> void: _q = q; if field: field.set_lod(q); cover.set_quality(clampf(q, .5, 1.2), clampf(q, .6, 1.4))
func follow(cam: Camera3D, origin = Vector3.ZERO, wait := false) -> void:
	if field == null: return
	Nature.msaa(get_viewport().msaa_3d != Viewport.MSAA_DISABLED)
	var o := Vector3(origin[0], origin[1], origin[2]); var x := cam.global_position.x + o.x; var z := cam.global_position.z + o.z; var r := ceili(LOAD / size); var c := Vector2i(floori(x / size), floori(z / size))
	if wait and _job >= 0: WorkerThreadPool.wait_for_task_completion(_job); _job = -1; _enter()
	for k: Vector2i in on.keys(): if _far(k, x, z) > DROP: field.remove_tile(k); on.erase(k)
	for k: Vector2i in ground.keys(): if _far(k, x, z) > GROUND + 90.: ground.erase(k)
	for k: Vector2i in grass.keys(): if _far(k, x, z) > GRASS + 60.: cover.remove_tile(k); grass.erase(k)
	var best := Vector2i.ZERO; var bd := INF; var what := 0          # the nearest first; the ground of a tile near the camera before the plants of a far one
	for dy in range(-r, r + 1): for dx in range(-r, r + 1):
		var k := c + Vector2i(dx, dy); if not have.has(k): continue
		var f := _far(k, x, z); if f >= LOAD: continue
		for w in [0, 1]:
			if (on if w == 0 else ground).has(k) or w == 1 and f > GROUND: continue
			if wait: _load(k, w); _enter()
			elif f + w * .5 < bd: bd = f + w * .5; best = k; what = w
	if _job >= 0 and WorkerThreadPool.is_task_completed(_job): WorkerThreadPool.wait_for_task_completion(_job); _job = -1; _enter()
	if wait: for q: Vector2i in _undressed.keys(): _load(q, 2); _enter()
	elif _job < 0 and not _undressed.is_empty(): best = _undressed.keys()[0]; what = 2; bd = 0.
	if _job < 0 and bd < INF: _job = WorkerThreadPool.add_task(_load.bind(best, what))
	for k: Vector2i in ground: if not grass.has(k) and _far(k, x, z) < GRASS: var g: Dictionary = ground[k]; grass[k] = true; cover.add_tile(k, k.x * size, 0., k.y * size, size, g.mask, g.height, 2., g.wild, wear, g.im, g.read)
	field.follow(cam, o, wait); cover.follow(cam.global_position, o, wait)
func _far(k: Vector2i, x: float, z: float) -> float: return Vector2(maxf(maxf(k.x * size - x, x - (k.x + 1) * size), 0.), maxf(maxf(k.y * size - z, z - (k.y + 1) * size), 0.)).length()
func _load(k: Vector2i, w: int) -> void:       # worker thread: files, rows and pictures, nothing in the scene. w: 0 plants, 1 mask and heights of the ground, 2 the mask alone, for the ground of a tile that has just come
	var p := dir.path_join("%d_%d" % [k.x, k.y])
	if w == 2: _got = {k = k, w = 2, mask = ImageTexture.create_from_image(Image.load_from_file(p + ".png"))}; return
	if w == 0:
		var j = JSON.parse_string(FileAccess.get_file_as_string(p + ".json")); var hold := []; for q: String in j.plants: if Nature.info().has(q.get_slice("|", 0)): for l in 4: var f := Nature.HOME + "mesh/%s_%d.res" % [q.replace("|", "_"), l]; if ResourceLoader.exists(f): hold.append(load(f))
		for q: String in j.plants: Nature.prepare(q)
		_got = {k = k, w = 0, j = j, pack = NatureField.pack(j.plants), hold = hold}; return          # hold: the meshes, read here and not in the picture that needs them first
	var b := FileAccess.get_file_as_bytes(p + ".h"); var n := int(sqrt(b.size() / 4.)); var im := Image.load_from_file(p + ".png")
	_got = {k = k, w = 1, im = im, read = NatureCover.digest(im), mask = ImageTexture.create_from_image(im), height = ImageTexture.create_from_image(Image.create_from_data(n, n, false, Image.FORMAT_RF, b)), wild = JSON.parse_string(FileAccess.get_file_as_string(p + ".json")).get("wild", "g_dune")}
var _hold := {}
func _enter() -> void:
	if _got.is_empty(): return
	var g := _got; _got = {}; if g.w == 2: _put_mask(g.k, g.mask); return
	if g.w == 1: _put_mask(g.k, g.mask); ground[g.k] = g; return
	on[g.k] = true; for m: Resource in g.hold: _hold[m] = true
	field.enter(g.k, g.j.corner, g.pack)
func dress(root: Node, x: int, y: int) -> void:
	var k := Vector2i(x, y); if not have.has(k): return
	var mask: Texture2D = ground[k].mask if ground.has(k) else null; var rect := Vector4(x * size, y * size, size, size); var made := {}
	for m: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		for s in m.mesh.get_surface_count():
			var mt := m.mesh.surface_get_material(s); var n: String = mt.resource_name if mt and mt.resource_name != "" else m.mesh.surface_get_name(s) if m.mesh is ArrayMesh else ""; if n == "" and mt: n = mt.resource_path.get_file().get_basename()
			if n in ["grass", "dune", "pitch", "sand"]:
				if not made.has(n): made[n] = NatureCover.ground("beach", "sand", "beach", .5, 0., mask, rect) if n == "sand" else NatureCover.ground("sand", "lawn_dry", "sand", .8, .1, mask, rect) if n == "dune" else NatureCover.ground("lawn", "lawn_dry", "soil", wear if n == "grass" else .15, .1, mask, rect)
				m.set_surface_override_material(s, made[n])
	if mask == null and not made.is_empty(): _undressed[k] = made.values()
## The ground of a tile that came before its mask was read (a megabyte of PNG, 20 ms and more): worn and soiled places appear some pictures later, 260 m away or more.
var _undressed := {}
func _put_mask(k: Vector2i, mask: Texture2D) -> void:
	for m: ShaderMaterial in _undressed.get(k, []): m.set_shader_parameter("mask", mask); m.set_shader_parameter("has_mask", mask != null)
	_undressed.erase(k)
func _exit_tree() -> void: if _job >= 0: WorkerThreadPool.wait_for_task_completion(_job)
