extends SceneTree
## Pictures of the weather from the real app (light rig, Porsche, traffic) on the stand-in street or, where a packed city lies in user://worlds, in the city. Several in one start:
##   Tools/draw --path Runtime/app --resolution 1280x720 -s tests/weather_view.gd -- --shot=/abs/dir/x.png --frames=100000 --step=0.0333 --no-label --preset=balanced --scale=0.67 [--world-root=.. --km=..] --set=name:2026-07-14T21:30:rain[:frames],...
## Weather words are those of core/lab.gd; "off" after the word (rain+off) leaves the falling water out, for a picture to compare. A software renderer proves looks, never speed.
var main: Node3D
func _init() -> void: _go.call_deferred()
func _go() -> void:
	main = load("res://main.tscn").instantiate(); root.add_child(main); await process_frame
	if DisplayServer.get_name() == "headless": print("weather_view needs a picture"); quit(2); return
	main.fall.quality = 1.0; var dir: String = main.opt.text("shot").get_base_dir()
	for s: String in main.opt.text("set").split(","):
		var q: PackedStringArray = s.split(":"); var word: PackedStringArray = q[3].split("+"); main.fall.on = not "off" in word; main.weather_fixed = load("res://core/lab.gd").sky_for(word[0]); main.fall._veil.x = 0.0
		if word.size() > 1 and word[1].is_valid_float(): main.weather_fixed.rain = float(word[1])
		await process_frame; main._set_clock(q[1] + ":" + q[2]); main.resume_after_gap(); var began := Time.get_ticks_msec()
		for i in int(q[4]) if q.size() > 4 else 16: await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(dir.path_join(q[0] + ".png")); print("weather_view ", q[0], " ", main.fall.numbers, " veil ", main.fall._veil, " showers ", snappedf(main.fall._far, 0.01), " wipers ", main.wipers.shown, " grey card ", main.rig.grey_card(), " speed ", snappedf(main.director.ego().speed, 0.1), " ms a picture ", (Time.get_ticks_msec() - began) / 16)
	quit()
