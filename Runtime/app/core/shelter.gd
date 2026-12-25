class_name Shelter extends RefCounted
## Where the rain does not reach the ground: awnings, umbrellas, canopies and bridge decks (baked into each tile by the packers), and tree crowns (from rt/nature while driving).
## A tile carries the meta "shelter": {block number: packed bytes}, 8 x 8 blocks of 32 m, 25 cm per pixel, two bytes per pixel: height / 32 m, how much rain is stopped. Only covered blocks exist.
## While something is wet the 5 x 5 blocks round the car stand in one texture (640 x 640, 0.8 MB), renewed when the car enters another block.
const BLOCK := 32.0; const PX := 128; const N := 5; const TILE := 256.0; const PER := 8; const TOP := 32.0
var _tex: ImageTexture; var _at := Vector2i(1 << 30, 0); var _have := -1; var _on := false; var _discs := {}

## Packer: draws triangles (three points each, tile metres) into a tile's blocks. blocks: {number: Image}.
static func stamp(blocks: Dictionary, tri: PackedVector3Array, stops := 1.0) -> void:
	var k := BLOCK / PX
	for i in range(0, tri.size() - 2, 3):
		var a := tri[i]; var b := tri[i + 1]; var c := tri[i + 2]; var area := (b.x - a.x) * (c.z - a.z) - (c.x - a.x) * (b.z - a.z)
		if absf(area) < 0.002: continue            # upright
		for y in range(maxi(ceili(minf(a.z, minf(b.z, c.z)) / k - 0.5), 0), mini(floori(maxf(a.z, maxf(b.z, c.z)) / k - 0.5), PER * PX - 1) + 1):
			for x in range(maxi(ceili(minf(a.x, minf(b.x, c.x)) / k - 0.5), 0), mini(floori(maxf(a.x, maxf(b.x, c.x)) / k - 0.5), PER * PX - 1) + 1):
				var px := (x + 0.5) * k; var pz := (y + 0.5) * k; var v := ((px - a.x) * (c.z - a.z) - (c.x - a.x) * (pz - a.z)) / area; var w := ((b.x - a.x) * (pz - a.z) - (px - a.x) * (b.z - a.z)) / area
				if v < 0.0 or w < 0.0 or v + w > 1.0: continue
				var n := (y / PX) * PER + x / PX
				if not blocks.has(n): blocks[n] = Image.create_empty(PX, PX, false, Image.FORMAT_RG8)
				var h := clampf((a.y + (b.y - a.y) * v + (c.y - a.y) * w) / TOP, 0.0, 1.0); var im: Image = blocks[n]; var old := im.get_pixel(x % PX, y % PX)
				if h > old.r: im.set_pixel(x % PX, y % PX, Color(h, maxf(stops, old.g), 0.0))

## Packer: the triangles of one surface, moved by t.
static func triangles(m: ArrayMesh, s: int, t := Transform3D.IDENTITY) -> PackedVector3Array:
	var arr := m.surface_get_arrays(s); var v: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]; var out := PackedVector3Array()
	if arr[Mesh.ARRAY_INDEX] == null: out = v
	else: for i: int in arr[Mesh.ARRAY_INDEX]: out.append(v[i])
	return t * out

static func pack(blocks: Dictionary) -> Dictionary:
	var o := {}
	for n: int in blocks: o[n] = (blocks[n] as Image).get_data().compress(FileAccess.COMPRESSION_ZSTD)
	return o
static func unpack(p: Dictionary) -> Dictionary:
	var o := {}
	for n: int in p: o[n] = _image(p[n])
	return o
static func _image(b: PackedByteArray) -> Image: return Image.create_from_data(PX, PX, false, Image.FORMAT_RG8, b.decompress(PX * PX * 2, FileAccess.COMPRESSION_ZSTD))

## Every frame. loaded: Streamer.loaded; nature: nature_world or null; x, z: the car in world metres. Returns true when the texture was made anew.
func follow(wet: bool, loaded: Dictionary, nature: Node, x: float, z: float) -> bool:
	if not wet:
		if _on: _on = false; RenderingServer.global_shader_parameter_set("p992_dry_at", Vector4.ZERO)
		return false
	var c := Vector2i(floori(x / BLOCK), floori(z / BLOCK)); var trees: Dictionary = nature.field.tiles if nature and nature.get("field") else {}; var have := loaded.size() * 1000 + trees.size()
	if _on and c == _at and have == _have: return false
	_at = c; _have = have; _on = true
	var im := compose(loaded, trees, c)
	if _tex == null: _tex = ImageTexture.create_from_image(im); RenderingServer.global_shader_parameter_set("p992_dry_t", _tex)
	else: _tex.update(im)
	RenderingServer.global_shader_parameter_set("p992_dry_at", Vector4((c.x - N / 2) * BLOCK, (c.y - N / 2) * BLOCK, 1.0 / (N * BLOCK), 1.0)); return true

func compose(loaded: Dictionary, trees: Dictionary, c: Vector2i) -> Image:
	var im := Image.create_empty(N * PX, N * PX, false, Image.FORMAT_RG8); var corner := c - Vector2i(N / 2, N / 2)
	for t: Vector2i in trees:                    # crowns first: what is built stands over them and stops more
		var at: Array = trees[t].c; var cells: Dictionary = trees[t].cells
		for q: Vector2i in cells:
			var o := Vector2(at[0] + q.x * BLOCK, at[2] + q.y * BLOCK) / BLOCK - Vector2(corner)
			if o.x < -1.5 or o.y < -1.5 or o.x > N + 0.5 or o.y > N + 0.5: continue
			for k: String in cells[q]: _crowns(im, k, cells[q][k], Vector2(at[0] - corner.x * BLOCK, at[2] - corner.y * BLOCK), at[1])
	for y in N: for x in N:
		var b := corner + Vector2i(x, y); var t := Vector2i(floori(b.x / float(PER)), floori(b.y / float(PER)))
		if not loaded.has(t): continue
		var p: Dictionary = (loaded[t].node as Node).get_meta("shelter", {}); var n := (b.y - t.y * PER) * PER + b.x - t.x * PER
		if p.has(n): var s := _image(p[n]); im.blit_rect_mask(s, _mask(s), Rect2i(0, 0, PX, PX), Vector2i(x, y) * PX)
	return im

func _mask(s: Image) -> Image:                 # the engine copies where the mask's alpha is not zero: the second byte (how much is stopped) is that alpha
	return Image.create_from_data(PX, PX, false, Image.FORMAT_LA8, s.get_data())

func _crowns(im: Image, k: String, rows: PackedFloat32Array, off: Vector2, base: float) -> void:
	var info: Dictionary = (load("res://nature/scripts/nature_lib.gd") as GDScript).info().get(k.get_slice("|", 0), {})
	if float(info.get("height", 0.0)) < 3.5: return
	var palm := k.begins_with("palm")
	for i in range(0, rows.size() - 6, 7):
		var wide := floorf(rows[i + 5]) * 0.01 if rows[i + 5] >= 20.0 else 1.0; var r: float = info.radius * rows[i + 4] * wide * (0.7 if palm else 0.9)
		var d := _disc(clampi(roundi(r * PX / BLOCK / 4.0) * 4, 4, 60), clampf(snappedf(base + rows[i + 1] + info.height * rows[i + 4] * 0.6, 2.0) / TOP, 0.05, 1.0), 0.35 if palm else 0.7)
		var h: int = d[0].get_width() / 2; im.blit_rect_mask(d[0], d[1], Rect2i(0, 0, h * 2, h * 2), Vector2i(((Vector2(rows[i], rows[i + 2]) + off) * PX / BLOCK).round()) - Vector2i(h, h))

## A ragged round crown, kept per size and height so that a street of trees costs copies only.
func _disc(r: int, height: float, stops: float) -> Array:
	var hb := roundi(height * 255.0); var key := r * 100000 + hb * 100 + int(stops * 10.0)
	if _discs.has(key): return _discs[key]
	if _discs.size() > 400: _discs.clear()
	var b := PackedByteArray(); b.resize(r * r * 8)
	for y in r * 2: for x in r * 2:
		var v := Vector2(x - r + 0.5, y - r + 0.5); var a := v.angle(); var edge := r * (0.84 + 0.10 * sin(a * 5.0 + r) + 0.06 * sin(a * 11.0 + r * 2.0))
		if v.length() < edge: b[(y * r * 2 + x) * 2] = hb; b[(y * r * 2 + x) * 2 + 1] = int(255.0 * stops * minf((edge - v.length()) * 0.25 + 0.3, 1.0))
	_discs[key] = [Image.create_from_data(r * 2, r * 2, false, Image.FORMAT_RG8, b), Image.create_from_data(r * 2, r * 2, false, Image.FORMAT_LA8, b)]; return _discs[key]
