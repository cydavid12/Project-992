extends SceneTree
## The air of Miami by hour and weather, in numbers. Headless.  godot --headless -s check_air.gd
var bad := 0
func ok(yes: bool, what: String) -> void:
	print(("ok    " if yes else "WRONG ") + what)
	if not yes: bad += 1
func _init() -> void:
	for n in ["aerial", "aerial_lut", "transmittance", "multiscatter", "skyview", "clouds", "cloud_shadow", "noise"]:
		var e: String = (load("res://light/shaders/%s.glsl" % n) as RDShaderFile).get_spirv().compile_error_compute
		if e != "": ok(false, "%s.glsl: %s" % [n, e])
	var src := FileAccess.get_file_as_string("res://light/shaders/aerial.glsl")
	ok(src.contains("vec4 was_px = imageLoad(img, px)") and src.rstrip("\n}").strip_edges().split("\n")[-1].contains("was_px.a"), "aerial.glsl hands the picture's alpha on")
	var rig := P992AppRig.new(); root.add_child(rig)
	await process_frame
	var last := []
	var step := 0.0
	var at := {}
	var numbers := 0
	for w: Dictionary in [{"cloud": 0.2, "visibility_m": 40000.0}, {"cloud": 0.5, "visibility_m": 700.0}]:
		w.merge({"rain": 0.0, "humidity": 0.4, "wind_x": 1.5, "wind_z": 0.0}); w["fog"] = clampf((log(30000.0) - log(w.visibility_m)) / (log(30000.0) - log(150.0)), 0.0, 1.0)
		last = []
		for m in range(0, 2880):   # two days: the luck of the day changes at midnight and must not show
			rig.update(1766638800.0 + m * 60.0, 25.78, -80.15, w, 60.0)   # from 0:00 in Miami on 25 December
			var fog := rig.gpu_params[18]; var haze := rig.gpu_params[16]
			numbers = rig.gpu_params.size() * 4
			var now := [log(rig.vis), log(haze), (haze + fog) * 1000.0, fog * 1000.0]
			if not last.is_empty(): for i in 3: step = maxf(step, absf(now[i] - last[i]))
			last = now
			if m % 60 == 0: at["%d %d" % [int(w.visibility_m), m / 60]] = {"vis": rig.vis / 1000.0, "fog": fog, "mist": rig.ground_mist}
	ok(numbers == P992AtmoGPU.UBO, "%d bytes of numbers for the shaders" % numbers)
	print("clear, visibility in km by hour: ", range(0, 24, 3).map(func(h): return snappedf(at["40000 %d" % h].vis, 0.1)))
	print("fog, the same:                   ", range(0, 24, 3).map(func(h): return snappedf(at["700 %d" % h].vis, 0.1)))
	ok(step < 0.12, "largest change of the air in one minute %.3f" % step)
	ok(at["40000 14"].vis > 1.3 * at["40000 7"].vis, "a clear afternoon sees farther than the morning")
	ok(at["40000 14"].vis > 20.0 and at["40000 14"].vis < 45.0, "a clear winter afternoon lies between 20 and 45 km")
	ok(at["40000 7"].mist > 5e-5 and at["40000 12"].mist == 0.0, "calm dawns leave mist, noon does not")
	ok(at["700 6"].vis < 1.0 and at["700 13"].vis > 2.0, "fog before sunrise, lifted at noon")
	var prev := 0.0
	var falls := 0
	for v in range(1000, 60000, 250):
		var q: float = 1.0 / P992Light._aerosol(float(v), 0.0).ext
		if q < prev - 1.0: falls += 1
		prev = q
	ok(falls == 0, "less haze with more visibility at every step")
	rig.update(1766683800.0, 68.2, 14.5, {"cloud": 0.2, "humidity": 0.5}, 0.0)
	ok(rig.clear_air == 2.2 and rig.ground_mist == 0.0, "other places keep their air")
	print("%d wrong" % bad)
	quit(bad)
