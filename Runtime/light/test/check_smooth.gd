extends SceneTree
## No steps: runs a day minute by minute and weather changes second by second and reports the largest jump of exposure and light. Headless.
func _init():
	var rig := P992AppRig.new(); root.add_child(rig)
	await process_frame
	var bad := 0
	for pl in [[25.78, -80.13, "miami"], [68.2, 14.5, "norway"], [25.2, 55.27, "dubai"]]:
		var w := {"cloud": 0.2, "rain": 0.0, "fog": 0.0, "humidity": 0.5, "wind_x": 3.0, "wind_z": 1.0}
		var t0 := 1766620800.0; var last := []; var worst := [0.0, 0.0, 0.0]; var at := [0, 0, 0]
		for m in range(0, 1440, 1):
			rig.update(t0 + m * 60.0, pl[0], pl[1], w, 60.0)
			rig.ev = rig.ev_target
			var now := [rig.ev, log(rig.sun_klux.y + rig.sky_klux.y + 1e-5) / log(2.0), rig.lamp_level * 2.0]
			if not last.is_empty(): for i in 3: if absf(now[i] - last[i]) > worst[i]: worst[i] = absf(now[i] - last[i]); at[i] = m
			last = now
		print("%s day, largest change in one minute: exposure %.2f stops (minute %d), light %.2f stops (minute %d), lamps %.2f (minute %d)" % [pl[2], worst[0], at[0], worst[1], at[1], worst[2] / 2.0, at[2]])
		last = []; worst = [0.0, 0.0, 0.0]
		for s in 400:
			var k := 1.0 if s >= 20 else 0.0
			rig.update(t0 + 18.0 * 3600.0 + s, pl[0], pl[1], {"cloud": 0.2 + 0.8 * k, "rain": 0.9 * k, "fog": 0.3 * k, "humidity": 0.9}, 1.0)
			var now := [rig.ev, log(rig.sky_klux.y + 1e-5) / log(2.0), log(rig.weather.vis_km) / log(2.0)]
			if not last.is_empty(): for i in 3: worst[i] = maxf(worst[i], absf(now[i] - last[i])) if is_finite(now[i] - last[i]) and is_finite(worst[i]) else NAN
			last = now
		print("  sudden storm at noon, largest change in one second: exposure %.2f stops, sky light %.2f stops, visibility %.2f stops" % worst)
		if not (worst[0] <= 0.35 and is_finite(worst[1])): bad += 1
	# Every place, a whole day, clear and under a fully closed deck: no number may be lost (0 / 0 in the sky light once broke exposure and white balance).
	var lost := 0
	for slug: String in rig._tables.places:
		var q: Dictionary = rig._tables.places[slug]
		for w in [{"cloud": 0.0, "humidity": 0.5}, {"cloud": 1.0, "rain": 0.9, "fog": 0.3, "humidity": 0.9}]:
			for m in range(0, 1440, 10):
				rig.update(1766620800.0 + m * 60.0, q.lat, q.lon, w, 0.0)
				if not (is_finite(rig.ev) and rig.sky_klux.is_finite() and rig.sun_klux.is_finite() and rig.lens.balance.is_finite()): lost += 1
	print("all places, clear and closed deck, every 10 minutes: %d moments with a lost number" % lost)
	if lost: bad += 1
	quit(bad)
