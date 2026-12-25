extends SceneTree
## Do the light sources themselves run smoothly while the car drives? 30 frames a second, 14 m/s, 20 s, no picture needed (small window, needs a GPU or the
## software rasteriser). run.sh SECONDS steady_light.gd [q=medium] [hour=21] [cloud=0.5]. Prints the largest change of a source from one frame to the next.
var a := {"q": "medium", "hour": "21", "cloud": "0.5", "seconds": "20"}
func _init() -> void:
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	root.size = Vector2i(64, 36)
	var cam := Camera3D.new(); root.add_child(cam); cam.position = Vector3(0, 1.6, 0); cam.make_current()
	var rig := P992AppRig.new(); rig.quality = a.q; root.add_child(rig)
	await process_frame
	var utc := 1766620800.0 + (float(a.hour) + 5.0) * 3600.0; var w := {"cloud": float(a.cloud), "rain": 0.0, "fog": 0.0, "humidity": 0.5, "wind_x": 6.0, "wind_z": 3.0}; var dt := 1.0 / 30.0
	var at: Array[Transform3D] = []
	for i in 60: at.append(Transform3D(Basis.looking_at(Vector3(1 if i % 2 else -1, 0, 0)), Vector3(9.6 if i % 2 else -9.6, 9.5, 60.0 - 15.0 * i)))
	var last := {}; var worst := {}; var shadows := {}; var steps := {}; var jumps := {}; var n := int(float(a.seconds) / dt)
	for f in n + 90:
		var z := -14.0 * dt * f; cam.position.z = z - 0.0
		rig.update(utc + f * dt, 25.78, -80.13, w, dt)
		var way := PackedFloat64Array()
		for i in 30: way.append_array([0.0, 0.0, z - 10.0 * (i + 1)])
		rig.travel(Vector3(0, 0, z), way, PackedFloat64Array([0, 0, 0]), dt)
		if f == 0: rig.lamps.add_group("row", at, "led_warm")
		await process_frame
		if f < 90: continue   # probes, lamps and the cloud shade settle
		var now := {"exposure (stops)": rig.ev, "sun and moon (stops)": log(maxf(rig.sun.light_energy if not rig.physical else rig.sun.light_intensity_lux, 1e-6)) / log(2.0) if rig.sun.visible else 0.0, "cloud shade in use": rig.air.esun.a}
		var unit := rig.kcd_to_picture() / 1000.0 / PI; var shaded := {}
		for l: SpotLight3D in rig.lamps._pool:
			if not l.visible: continue
			var key := "lamp %d" % roundi((60.0 - l.global_position.z) / 15.0)
			now[key] = (l.light_intensity_lumens / PI if rig.physical else l.light_energy / unit) / P992StreetLamps.beam(P992StreetLamps.KIND.led_warm)
			if l.shadow_enabled: shaded[key] = l.shadow_opacity
		var p := 0.0
		for c in rig.probes.get_children(): p += c.intensity if c.visible else 0.0
		now["probes, sum of strengths"] = p
		for k in shadows.keys() + shaded.keys(): now["shadow " + k] = shaded.get(k, 0.0)
		for k in last: if not now.has(k): now[k] = 0.0
		for k in now:
			if f == 90 or k.begins_with("lamp ") and 60.0 - 15.0 * int(k.get_slice(" ", 1)) - z > 42.0: continue   # behind the camera and out of reach of the picture
			var d := absf(now[k] - last.get(k, 0.0))
			var g: String = "a lamp of 1" if k.begins_with("lamp ") else "a lamp's shadow of 1" if k.begins_with("shadow ") else k
			if d > worst.get(g, [0.0])[0]: worst[g] = [d, f - 90, k]
			if d > 0.02: jumps[g] = jumps.get(g, 0) + 1
			if d > 1e-5: steps[g] = steps.get(g, 0) + 1
		shadows = shaded; last = now
	for g in worst: print("%-26s largest change in one frame %.4f (frame %d, %s), %d changes in %d frames, %d of more than 0.02" % [g, worst[g][0], worst[g][1], worst[g][2], steps.get(g, 0), n, jumps.get(g, 0)])
	quit()
