extends Node
## The light of signs and floodlit fronts on roads, pavements and cars, without a lamp: keeps one picture of 256 x 256 m round the camera (neon_light.gdshaderinc),
## put together from the pictures that fx/neon.py worked out per 256 m of the district. Copying happens every 32 m of driving; nothing is worked out while driving.
## Switch off: --no-neon-light, or level = 0. wave() lets the signs come on one after the other (event neon_wave).
const SIZE := 256; const STEP := 32.0
var level := 1.0
var _tiles := {}; var _tile := 256; var _pic: Image; var _tex: ImageTexture; var _at := Vector2.INF; var _wave := 0.0; var _wave_at := Vector2.ZERO; var _wave_far := 0.0

## world_dir: the built city (user://worlds/miami). Returns how many pictures there are; 0 = this city has none and nothing is read.
func open(world_dir: String) -> int:
	close(); var d := world_dir.path_join("facades/neon")
	if not FileAccess.file_exists(d.path_join("neon.json")): return 0
	var j: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(d.path_join("neon.json"))); _tile = int(j.tile)
	for t: Array in j.tiles:
		var im := Image.new()
		if im.load_png_from_buffer(FileAccess.get_file_as_bytes(d.path_join("%d_%d.png" % [t[0], t[1]]))) == OK: im.convert(Image.FORMAT_RGBA8); _tiles[Vector2i(int(t[0]), int(t[1]))] = im
	_pic = Image.create_empty(SIZE * 2, SIZE, false, Image.FORMAT_RGBA8); _tex = ImageTexture.create_from_image(_pic)
	RenderingServer.global_shader_parameter_set("p992_neon_map", _tex); return _tiles.size()

func close() -> void:
	_tiles.clear(); _at = Vector2.INF; _wave = 0.0
	RenderingServer.global_shader_parameter_set("p992_neon_at", Vector4.ZERO); RenderingServer.global_shader_parameter_set("p992_neon_wave", Vector4.ZERO)

## Once a frame. eye: the camera in the moving world, origin: where that world lies on the map, night: 0..1 (p992_night).
func follow(eye: Vector3, ahead: Vector3, origin: PackedFloat64Array, night: float, delta: float) -> void:
	if _tiles.is_empty(): return
	var p := Vector2(eye.x + origin[0], eye.z + origin[2]) + Vector2(ahead.x, ahead.z).normalized() * 64.0; var c := (p / STEP).round() * STEP - Vector2.ONE * SIZE * 0.5
	if night > 0.01 and (_at == Vector2.INF or maxf(absf(p.x - _at.x - SIZE * 0.5), absf(p.y - _at.y - SIZE * 0.5)) > STEP * 0.75): _draw(c)
	if _wave > 0.0:
		_wave += delta; var r := _wave * 26.0; RenderingServer.global_shader_parameter_set("p992_neon_wave", Vector4(_wave_at.x, _wave_at.y, r, 1.0))
		if r > _wave_far: _wave = 0.0; RenderingServer.global_shader_parameter_set("p992_neon_wave", Vector4.ZERO)
	var on := smoothstep(0.15, 0.65, night) * level * (1.0 if _wave <= 0.0 else clampf(_wave * 0.3, 0.0, 1.0))
	RenderingServer.global_shader_parameter_set("p992_neon_at", Vector4(_at.x, _at.y, 1.0 / SIZE, on) if _at != Vector2.INF else Vector4.ZERO)

## All signs go dark and come on again outwards from here, 26 m a second. at: metres on the map. False: there are no signs near.
func wave(at: Vector2, far := 260.0) -> bool:
	if not _tiles.has(Vector2i((at / _tile).floor())): return false
	_wave_at = at; _wave_far = far; _wave = 0.001; return true

func _draw(corner: Vector2) -> void:
	_at = corner; _pic.fill(Color(0, 0, 0, 1)); var a := Vector2i((corner / _tile).floor()); var b := Vector2i(((corner + Vector2.ONE * (SIZE - 1)) / _tile).floor())
	for x in range(a.x, b.x + 1):
		for z in range(a.y, b.y + 1):
			var im: Image = _tiles.get(Vector2i(x, z))
			if im == null: continue
			var r := Rect2i(Vector2i(corner), Vector2i(SIZE, SIZE)).intersection(Rect2i(Vector2i(x, z) * _tile, Vector2i(_tile, _tile))); var from := r.position - Vector2i(x, z) * _tile; var to := r.position - Vector2i(corner)
			for half in 2: _pic.blit_rect(im, Rect2i(from + Vector2i(half * _tile, 0), r.size), to + Vector2i(half * SIZE, 0))
	_tex.update(_pic)
