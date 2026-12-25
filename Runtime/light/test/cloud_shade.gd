extends SceneTree
## Does the ground shade match the sky? At 60 places: what the cloud map lets through towards the sun (mean of 5x5 texels) against the shade the GPU reports at the camera.
func _init():
	var a := {"q": "low", "weather": "broken", "hour": "13"}
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	var cam := Camera3D.new(); cam.position.y = 2; cam.far = 60000; root.add_child(cam); cam.make_current(); root.size = Vector2i(64, 36)
	var rig := P992Light.new(); rig.quality = a.q; rig.manual = true; rig.wind = Vector2(1e-4, 0); rig.set_weather(a.weather, 0.0); rig.set_time({"year": 2026, "month": 12, "day": 25}, float(a.hour)); root.add_child(rig)
	for i in 4: rig.step(0.0); await process_frame
	var X := []; var Y := []
	for n in 60:
		cam.position = Vector3(n * 731.0, 2.0, n * 257.0); rig.snap()
		rig.step(0.0); await process_frame
		var out := []
		RenderingServer.call_on_render_thread(func():
			var id: RID = rig.gpu._rid["c%d" % rig._maps[1]]; var f: RDTextureFormat = rig.gpu._rd.texture_get_format(id)
			var v: PackedByteArray = rig.gpu._rd.texture_get_data(id, 0); var d: Vector3 = rig.state.sun_dir
			var az: float = wrapf(atan2(d.x, -d.z) - rig._meta[rig._maps[1]].az, -PI, PI); var lo := 0.0; var hi := 1.0
			for i in 40: var m := (lo + hi) / 2; if m + 3 * m * m * m < absf(az) * 4 / PI: lo = m
			else: hi = m
			var px := int((lo * signf(az) * 0.5 + 0.5) * f.width); var py := int(sqrt(asin(d.y) / (PI / 2)) * f.height); var s := 0.0
			for j in 25: s += v.decode_half(((py + j / 5 - 2) * f.width + px + j % 5 - 2) * 8 + 6)
			out.append(s / 25.0); var b := rig.gpu._rd.buffer_get_data(rig.gpu._buf); out.append(b.to_float32_array()[0]))
		RenderingServer.force_sync()
		X.append(out[0]); Y.append(out[1])
	var mx := 0.0; var my := 0.0; var ag := 0; var ad := 0.0
	for i in 60: mx += X[i] / 60; my += Y[i] / 60; ag += int((X[i] > 0.5) == (Y[i] > 0.5)); ad += absf(X[i] - Y[i]) / 60
	var c := 0.0; var vx := 0.0; var vy := 0.0
	for i in 60: c += (X[i] - mx) * (Y[i] - my); vx += (X[i] - mx) ** 2; vy += (Y[i] - my) ** 2
	print("SHADE %s: sky lets through %.3f, ground gets %.3f, mean difference %.3f, same side of one half in %d of 60, correlation %.3f" % [a.weather, mx, my, ad, ag, c / maxf(sqrt(vx * vy), 1e-9)]); quit()
