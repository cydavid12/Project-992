extends SceneTree
## Packed PNG scans -> GPU texture arrays in res://streets/gen. godot --path <project> -s streets/bake.gd -- <pack dir> [bptc|raw] [size]
## Needs a real or software GPU (not --headless: the dummy renderer saves empty arrays).
## bptc is for the shipped build (BC7, good normals); raw is fast and used on machines without a GPU.
func _initialize():
	var a := OS.get_cmdline_user_args(); var dir := a[0]; var bptc := a.size() > 1 and a[1] == "bptc"; var size := int(a[2]) if a.size() > 2 else 1024
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://streets/gen"))
	for s in (a[3].split(",") if a.size() > 3 else ["road", "pave", "macro", "decal"]):
		for m in ["ah", "nra"]:
			var L: Array[Image] = []
			var i := 0
			while FileAccess.file_exists("%s/%s_%02d_%s.png" % [dir, s, i, m]):
				L.append(_img("%s/%s_%02d_%s.png" % [dir, s, i, m], size, bptc)); i += 1
			var t := Texture2DArray.new(); t.create_from_images(L)
			ResourceSaver.save(t, "res://streets/gen/%s_%s.res" % [s, m], ResourceSaver.FLAG_COMPRESS); print(s, m, " ", L.size())
	for n in (["wear", "glyph", "signs"] if a.size() < 5 or a[4] == "masks" else []):
		ResourceSaver.save(ImageTexture.create_from_image(_img("%s/%s.png" % [dir, n], 0, bptc)), "res://streets/gen/%s.res" % n, ResourceSaver.FLAG_COMPRESS)
	quit()
func _img(p: String, size: int, bptc: bool) -> Image:
	var im: Image; var own := p.replace(".png", ".mip")
	if size > 0 and FileAccess.file_exists(own):          # 2048 px and down, made by fetch.py; a smaller size starts further down the chain
		var b := FileAccess.get_file_as_bytes(own); var n := 2048; var o := 0
		while n > size: o += n * n * 4; n /= 2
		im = Image.create_from_data(n, n, true, Image.FORMAT_RGBA8, b.slice(o))
	else:
		im = Image.load_from_file(p)
		if size > 0 and im.get_width() != size: im.resize(size, size, Image.INTERPOLATE_LANCZOS)
		im.generate_mipmaps()
	# BC7 weighs red, green and blue as the eye sees them unless told "RG": then all four channels count the same, which data needs (measured: worst channel of normals 11 of 255 off, now 5)
	if bptc: im.compress_from_channels(Image.COMPRESS_BPTC, Image.USED_CHANNELS_RG if p.ends_with("_nra.png") or p.ends_with("wear.png") else Image.USED_CHANNELS_RGBA)
	return im
