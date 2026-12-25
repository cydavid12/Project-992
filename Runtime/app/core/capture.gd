extends Node
## --shot=<file.png> [--frames=N] [--times=07:30,12:00,...]: draw N frames per picture, save, quit. With several times the files are
## <name>_1.png, <name>_2.png, ... --headless draws nothing: it runs the frames and reports only.
var main: Node3D
func _ready() -> void:
	process_priority = 100
	if main.fixed_step <= 0.0: main.fixed_step = 1.0 / 30.0
	_shot()
func _shot() -> void:
	var blind := DisplayServer.get_name() == "headless"; var out: String = main.opt.text("shot", "user://shot.png"); var bad := 0
	var times: PackedStringArray = main.opt.text("times", main.opt.text("time")).split(",")
	for n in times.size():
		if main.opt.has("times"): main._set_clock(times[n])
		for i in int(main.opt.num("frames", 24)):
			if blind: await get_tree().process_frame
			else: await RenderingServer.frame_post_draw
		var p := out if times.size() == 1 else out.get_basename() + "_%d.png" % (n + 1)
		if not blind:
			var img := get_viewport().get_texture().get_image()
			if img.save_png(p) != OK: bad += 1
		print("P992 shot ", "none (headless)" if blind else p, " sun ", snappedf(rad_to_deg(asin(main.rig.sun_dir.y)), 0.1), " tiles ", main.tiles.loaded.size(), " stand-ins ", main.standins)
	get_tree().quit(1 if bad else 0)
