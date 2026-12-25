extends SceneTree
## Which tiles of nature_world.gd hold a ground mask: godot --headless --path Runtime/nature/test -s masks.gd. A made-up place of 12 x 12 tiles; exit code 1 when blades come late or without a mask.
class Field extends NatureField:
	func _ready() -> void: pass
	func add_tile(_k, _c, _p) -> void: pass
	func remove_tile(_k) -> void: pass
	func set_lod(_q) -> void: pass
	func follow(_c, _o = Vector3.ZERO, _w = false) -> void: pass
class Cover extends NatureCover:
	var got := {}; var blind := 0
	func add_tile(key, _x: float, _y: float, _z: float, _s: float, mask: Texture2D, height: Texture2D, _h := 2., _w := "", _r := 1., image: Image = null) -> void:
		got[key] = weakref(mask); if image == null or image.get_width() != 1024 or height == null: blind += 1
	func remove_tile(key) -> void: got.erase(key)
	func follow(_c: Vector3, _o := Vector3.ZERO) -> void: pass
	func set_quality(_d: float, _r: float) -> void: pass
func _initialize() -> void: _go.call_deferred()
func _go() -> void:
	var dir := OS.get_cache_dir().path_join("p992-nature"); DirAccess.make_dir_recursive_absolute(dir); var list := []
	var im := Image.create_empty(1024, 1024, false, Image.FORMAT_RGBA8); im.fill(Color(1, 0, 0, 0)); im.save_png(dir + "/m.png"); var h := PackedFloat32Array(); h.resize(129 * 129)
	for x in 12: for y in 12:
		list.append([x, y]); var p := "%s/%d_%d" % [dir, x, y]; DirAccess.copy_absolute(dir + "/m.png", p + ".png"); FileAccess.open(p + ".h", FileAccess.WRITE).store_buffer(h.to_byte_array())
		FileAccess.open(p + ".json", FileAccess.WRITE).store_string(JSON.stringify({"corner": [x * 256, 0, y * 256], "plants": {}}))
	var j := FileAccess.open(dir + "/index.json", FileAccess.WRITE); j.store_string(JSON.stringify({"tile": 256.0, "tiles": list})); j.close()
	var w: Node3D = load("res://nature/nature_world.gd").new(); root.add_child(w); w.dir = dir; w.size = 256.0; for t in list: w.have[Vector2i(t[0], t[1])] = true
	w.field = Field.new(); w.cover = Cover.new(); w.add_child(w.field); w.add_child(w.cover)
	var cam := Camera3D.new(); root.add_child(cam); cam.position = Vector3(1408, 2, 400); w.follow(cam, Vector3.ZERO, true)
	var bad := 0; var most := 0; var plants := 0; var late := 0
	for i in 1200:
		cam.position.z += 1.0; w.follow(cam); await process_frame
		var alive := 0; for k in w._masks: if w._masks[k].get_ref(): alive += 1
		most = maxi(most, alive); plants = maxi(plants, w.on.size())
		for k in w.on: if w._far(k, cam.position.x, cam.position.z) < 130.0 and not w.grass.has(k): late += 1
		for k in w.cover.got: if w.cover.got[k].get_ref() == null: bad += 1
	print("masks at most %d for %d tiles with plants; grass late in %d tile frames; blades without a mask %d, read back from the chip %d" % [most, plants, late, bad, w.cover.blind])
	quit(int(bad > 0 or w.cover.blind > 0 or late > 0 or most >= plants))
