extends SceneTree
## Pictures of the sea in the real app from chosen metres of the set path, several in one start:
##   tools/play.sh 960x540 -s res://ocean/app_shot.gd -- --world=miami --no-label --shot=/abs/unused.png --frames=999999 --out=/abs/name --draw=24 --views=4900:14:00:clear,21200:21:30:rain:-60
## A view is metre:hour:minute:weather[:turn of the camera in degrees, left positive[:its height above the road]]; without a turn it is exactly the app's chase camera.
## --hold-boat=distance,side,speed puts a motor boat there (metres ahead, to the right). --no-car hides the car.
func _initialize() -> void:
	var main: Node = (load("res://main.tscn") as PackedScene).instantiate(); root.add_child(main); await process_frame; await process_frame
	var o: Options = main.opt; var d: Node = main.director; var p: Node = load("res://ocean/on_path.gd").new(); p.core = d.core; p.now = d.now; p.line = JSON.parse_string(FileAccess.get_file_as_string("res://director/paths/%s.json" % main.slug)).line; main.add_child(p); main.director = p; main.fixed_step = 1.0 / 30.0
	main.set_process(false); var n := 0
	for v in o.text("views").split(","):
		var q := v.split(":"); n += 1; p.at_m = float(q[0]); main.weather_fixed = load("res://core/lab.gd").sky_for(q[3]); main._set_clock("%s:%s" % [q[1], q[2]]); main.director.step(0.0, main._clock()); main._rebase(p.ego()); main.cam.cut(); main.rig.cut(); main._frame(0.0, true)
		main.car.visible = not o.has("no-car")
		for i in int(o.num("draw", 24)):
			if o.has("hold-boat"): var h := o.text("hold-boat").split(","); var e: Dictionary = p.ego(); var f := Vector2(-sin(e.yaw), -cos(e.yaw)); var r := Vector2(cos(e.yaw), -sin(e.yaw)); var at := Vector2(e.x, e.z) + f * float(h[0]) + r * float(h[1]); main.ocean.boats = [{"x": at.x, "z": at.y, "yaw": e.yaw, "speed": float(h[2]), "length": 9.0, "beam": 2.8, "draught": .5}]
			main._frame(1.0 / 30.0, false)
			if q.size() > 4:
				main.cam.rotate_y(deg_to_rad(float(q[4]))); main.cam.position = main.car.position + Vector3(0, float(q[5]) if q.size() > 5 else 1.75, 0); main.car.hide(); if main.ocean.has_method("_look_far"): main.ocean._mwait = 0; main.ocean._look_far(main.cam.global_position)
			await RenderingServer.frame_post_draw
		if o.has("mirror") and main.ocean._mirror: var im: Image = main.ocean._mirror.get_texture().get_image(); print("mirror ", im.get_format(), " ", im.get_pixel(384, 40), " ", im.get_pixel(384, 283)); im.linear_to_srgb(); im.convert(Image.FORMAT_RGB8); im.save_png("%s_m%d.png" % [o.text("out"), n])
		root.get_texture().get_image().save_png("%s_%d.png" % [o.text("out"), n]); print("OCEAN shot ", n, " ", v, " at ", p.ego().x, ", ", p.ego().z, " night ", main.rig.night, " ev ", main.rig.ev, " shore solver ", main.ocean.get("_shore_on"))
	quit()
