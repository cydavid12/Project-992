extends Node3D
## Everything that grows in one place: res://nature/nature_world.gd. The app adds it once and calls:
##   setup(dir)                 dir = <world>/nature written by Runtime/nature/place.py; returns false when there is nothing to show
##   follow(camera, origin)     every frame; origin = the app's moving origin (Vector3 or [x, y, z])
##   set_quality(q)             the preset's nature_lod (0.6 battery .. 1.8 ultra)
##   dress(tile_root, x, y)     optional: gives a tile's "grass", "dune" and "pitch" surfaces the scanned ground that matches the blades
const LOAD := 420.; const DROP := 520.; const GRASS := 130.
var dir := ""; var size := 256.; var have := {}; var on := {}; var grass := {}; var wear := .6; var field: NatureField; var cover: NatureCover; var _q := 1.; var _job := -1; var _got := {}; var _want := []; var _mats := {}
func setup(d: String) -> bool:
	Nature.globals(); dir = d; if not FileAccess.file_exists(d.path_join("index.json")): return false
	var j = JSON.parse_string(FileAccess.get_file_as_string(d.path_join("index.json"))); size = j.tile; wear = j.get("wear", .6); for t in j.tiles: have[Vector2i(int(t[0]), int(t[1]))] = true
	field = NatureField.new(); add_child(field); cover = NatureCover.new(); add_child(cover); return true
func set_quality(q: float) -> void: _q = q; if field: field.set_lod(q); cover.set_quality(clampf(q, .5, 1.2), clampf(q, .6, 1.4))
func follow(cam: Camera3D, origin = Vector3.ZERO, wait := false) -> void:
	if field == null: return
	Nature.msaa(get_viewport().msaa_3d != Viewport.MSAA_DISABLED)
	var o := Vector3(origin[0], origin[1], origin[2]); var x := cam.global_position.x + o.x; var z := cam.global_position.z + o.z; var r := ceili(LOAD / size); var c := Vector2i(floori(x / size), floori(z / size))
	for k: Vector2i in on.keys(): if _far(k, x, z) > DROP: field.remove_tile(k); on.erase(k)
	for k: Vector2i in grass.keys(): if _far(k, x, z) > GRASS + 60.: cover.remove_tile(k); grass.erase(k)
	var best := Vector2i.ZERO; var bd := INF
	for dy in range(-r, r + 1): for dx in range(-r, r + 1):
		var k := c + Vector2i(dx, dy); if not have.has(k) or on.has(k): continue
		var f := _far(k, x, z); if f < LOAD:
			if wait: _load(k); _enter(k)
			elif f < bd: bd = f; best = k
	if _job >= 0 and WorkerThreadPool.is_task_completed(_job): WorkerThreadPool.wait_for_task_completion(_job); _job = -1; for k in _got.keys(): _enter(k)
	if _job < 0 and bd < INF: _job = WorkerThreadPool.add_task(_load.bind(best))
	for k: Vector2i in on: if not grass.has(k) and _far(k, x, z) < GRASS: grass[k] = true; cover.add_tile(k, k.x * size, 0., k.y * size, size, on[k].mask, on[k].height, 2., on[k].wild, wear)
	field.follow(cam, o, wait); cover.follow(cam.global_position, o)
	var sw = NatureField._sw(); if sw: sw.pump(200)          # the rest of the tile's trunks arrive over the next pictures
func _far(k: Vector2i, x: float, z: float) -> float: return Vector2(maxf(maxf(k.x * size - x, x - (k.x + 1) * size), 0.), maxf(maxf(k.y * size - z, z - (k.y + 1) * size), 0.)).length()
func _load(k: Vector2i) -> void:       # worker thread: files only
	var p := dir.path_join("%d_%d" % [k.x, k.y]); var j = JSON.parse_string(FileAccess.get_file_as_string(p + ".json")); var im := Image.load_from_file(p + ".png"); var b := FileAccess.get_file_as_bytes(p + ".h"); var n := int(sqrt(b.size() / 4.)); _got[k] = [j, im, Image.create_from_data(n, n, false, Image.FORMAT_RF, b)]
func _enter(k: Vector2i) -> void:
	var g: Array = _got[k]; _got.erase(k); on[k] = {mask = ImageTexture.create_from_image(g[1]), height = ImageTexture.create_from_image(g[2]), wild = g[0].get("wild", "g_dune")}; field.add_tile(k, g[0].corner, g[0].plants)
func dress(root: Node, x: int, y: int) -> void:
	var k := Vector2i(x, y); if not have.has(k): return
	var mask: Texture2D = on[k].mask if on.has(k) else ImageTexture.create_from_image(Image.load_from_file(dir.path_join("%d_%d.png" % [x, y]))); var rect := Vector4(x * size, y * size, size, size); var made := {}
	for m: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		for s in m.mesh.get_surface_count():
			var mt := m.mesh.surface_get_material(s); var n: String = mt.resource_name if mt and mt.resource_name != "" else m.mesh.surface_get_name(s) if m.mesh is ArrayMesh else ""; if n == "" and mt: n = mt.resource_path.get_file().get_basename()
			if n in ["grass", "dune", "pitch", "sand"]:
				if not made.has(n): made[n] = NatureCover.ground("beach", "sand", "beach", .5, 0., mask, rect) if n == "sand" else NatureCover.ground("sand", "lawn_dry", "sand", .8, .1, mask, rect) if n == "dune" else NatureCover.ground("lawn", "lawn_dry", "soil", wear if n == "grass" else .15, .1, mask, rect)
				m.set_surface_override_material(s, made[n])
func _exit_tree() -> void: if _job >= 0: WorkerThreadPool.wait_for_task_completion(_job)
