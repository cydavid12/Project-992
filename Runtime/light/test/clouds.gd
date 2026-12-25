extends SceneTree
## Clouds alone: no street, so pictures take seconds. args key=value
## mode=still|shape|fade out=PREFIX q= size=WxH hour= weather= cam=yaw,pitch,fov
## The first two cycles after the start (128 frames) blend maps of the same moment: use skip=128 and look at the frames after it.
## switch=20:high,60:low changes the quality at those frames of fade.
## shape: the same view at t = 0, 2, 5, 10 minutes of cloud time without wind (PREFIX_0.png ...). fade: `frames` consecutive pictures at 30 a second, normal wind, car at `speed` m/s.
var a := {"mode": "still", "out": "clouds", "q": "low", "size": "1280x720", "hour": "13", "weather": "broken", "cam": "0,16,40", "frames": "130", "speed": "14", "date": "2026-12-25", "place": "miami", "at": "0,2,5,10", "clock": "0", "switch": "", "skip": "0"}
func _init():
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	var sz: PackedStringArray = a.size.split("x"); var c: PackedStringArray = a.cam.split(","); var d: PackedStringArray = a.date.split("-")
	await process_frame   # before the first frame the window still takes the size of the project
	root.size = Vector2i(int(sz[0]), int(sz[1]))
	var cam := Camera3D.new(); cam.position = Vector3(0, 2, 0); cam.rotation_degrees = Vector3(float(c[1]), -float(c[0]), 0); cam.fov = float(c[2]); cam.far = 30000
	root.add_child(cam); cam.make_current()
	var rig := P992Light.new(); rig.quality = a.q; rig.manual = true; rig.set_place(a.place); rig.set_weather(a.weather, 0.0)
	rig.set_time({"year": int(d[0]), "month": int(d[1]), "day": int(d[2])}, float(a.hour)); rig.clock = float(a.clock)
	if a.mode == "shape": rig.wind = Vector2(1e-4, 0)
	root.add_child(rig); rig.env.ssao_enabled = false; rig.env.ssil_enabled = false; rig.env.ssr_enabled = false
	if a.mode == "fade":
		for i in 6: rig.step(0.0); await process_frame
		for i in int(a.frames):
			for x in a.switch.split(",", false):
				if int(x.get_slice(":", 0)) == i: rig.apply_quality(x.get_slice(":", 1)); rig.env.ssao_enabled = false; rig.env.ssil_enabled = false; rig.env.ssr_enabled = false
			cam.position.z -= float(a.speed) / 30.0; rig.step(1.0 / 30.0); rig.finish.set_shader_parameter("grain", 0.0)
			await RenderingServer.frame_post_draw
			if i < int(a.skip): continue
			root.get_texture().get_image().save_png("%s_%03d.png" % [a.out, i]); print("phase ", rig._phase, " maps ", rig.gpu.get("map_sizes"))
	else:
		var t0 := rig.clock
		for m in a.at.split(",") if a.mode == "shape" else PackedStringArray(["0"]):
			rig.clock = t0 + float(m) * 60.0; rig.snap()
			for i in 7: rig.step(0.0); rig.finish.set_shader_parameter("grain", 0.0); await process_frame
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png("%s%s.png" % [a.out, "_" + m if a.mode == "shape" else ""])
	quit()
