extends SceneTree
## The eye and the grade without a picture: right way, bounded, no steps over sun, weather and light, calm under a row of trees. Headless.
func _init():
	var bad := 0; var ok := func(c: bool, w: String): print(("ok    " if c else "FAIL  ") + w); return 0 if c else 1
	var card := func(a: float, lux: float) -> float: return a * lux / PI / 1000.0   # kcd/m2 of a grey `a` in `lux`
	bad += ok.call(absf(P992Light.eye_stops(card.call(0.09, 60000.0), 60000.0)) < 0.01, "an open street changes nothing")
	bad += ok.call(absf(P992Light.eye_stops(card.call(0.02, 60000.0), 60000.0) - 1.7) < 0.2 and P992Light.eye_stops(card.call(0.02, 900.0), 900.0) > 1.2, "a street in deep shade opens by about 1.7 stops, in sun or gloom")
	bad += ok.call(P992Light.eye_stops(card.call(0.28, 60000.0), 60000.0) < -0.2, "a pale causeway closes a little")
	var worst := 0.0; var last := INF; var lo := 9.0; var hi := -9.0; var falls := true
	for i in 2000:
		var v: float = P992Light.eye_stops(card.call(pow(2.0, -12.0 + i * 0.007), 60000.0), 60000.0)
		if last != INF: worst = maxf(worst, absf(v - last)); falls = falls and v <= last + 1e-6
		last = v; lo = minf(lo, v); hi = maxf(hi, v)
	bad += ok.call(worst < 0.01 and falls and lo >= -0.4 and hi <= 2.2, "no step, always the right way, between %.2f and %.2f stops" % [lo, hi])
	bad += ok.call(is_finite(P992Light.eye_stops(0.0, 0.0)), "no light at all is a number")
	# the grade over every sun height, deck, rain, air and shade
	var step := 0.0; var out := false
	for closed in [0.0, 0.5, 1.0]: for rain in [0.0, 1.0]: for vis in [1500.0, 9000.0, 40000.0]: for shade in [-0.4, 0.0, 2.0]:
		var was := {}
		for k in 1000:
			var g := P992Light.grade(-10.0 + k * 0.1, closed, rain, vis, shade)
			if g.contrast < 1.25 or g.contrast > 1.55 or g.veil < 0.01 or g.veil > 0.05 or g.colour < 1.0: out = true
			if not was.is_empty(): step = maxf(step, absf(g.contrast - was.contrast))
			was = g
	bad += ok.call(not out and step < 0.01, "grade stays in its limits, largest step %.4f per 0.1 degrees of sun" % step)
	var jump := 0.0; var falls2 := true; var pt := P992Light.split(-30.0, 0.0)
	for k in 1200:
		var t := P992Light.split(-30.0 + k * 0.1, 0.0)
		for c in 6: jump = maxf(jump, absf(t[c] - pt[c])); if absf(t[c]) > 0.06: falls2 = false
		pt = t
	bad += ok.call(jump < 0.002 and falls2, "split tone: no step over the day, small everywhere (largest step %.4f)" % jump)
	# a drive: open, dark, a row of trees every second, open again
	var rig := P992Light.new(); rig.manual = true; rig.use_meter = true; root.add_child(rig)
	await process_frame
	rig.set_time({"year": 2026, "month": 12, "day": 25}, 12.0); rig.set_weather("clear", 0.0); rig.step(0.0)
	var up: float = maxf(rig.state.sun_dir.y, 0.0); var lux := (rig.sky_klux.dot(P992Light.LUMA) + rig.sun_klux.dot(P992Light.LUMA) * (up + 0.3 * (1.0 - up))) * 1000.0   # as the rig counts it
	rig._snap = 0; rig._eye_direct = 0   # without a renderer the jump of the start never ends
	var ev := rig.ev; var most := 0.0; var swing := [9.0, -9.0]; var at_dark := 0.0
	for i in 1800:
		var t := i / 30.0; var a := 0.09 if t < 5.0 or t > 45.0 else 0.018 if t < 20.0 else (0.09 if fmod(t, 1.0) < 0.5 else 0.03)
		if i % 4 == 0: rig.air.met = Vector3(log(card.call(a, lux)) / log(2.0), 300, 700); rig.air.met_n += 1
		rig.step(1.0 / 30.0); most = maxf(most, absf(rig.ev - ev)); ev = rig.ev
		if i == 590: at_dark = rig.eye
		if t > 30.0 and t < 44.0: swing = [minf(swing[0], rig.eye), maxf(swing[1], rig.eye)]
	bad += ok.call(at_dark > 1.1, "15 s in shade: the eye has opened %.2f stops" % at_dark)
	bad += ok.call(most <= 0.031, "largest change in one picture %.3f stops" % most)
	bad += ok.call(swing[1] - swing[0] < 0.12, "under a row of trees, light and dark by the half second, it breathes by %.2f stops" % (swing[1] - swing[0]))
	bad += ok.call(absf(rig.eye) < 0.1, "back in the open: %.2f" % rig.eye)
	rig.set_time({"year": 2026, "month": 12, "day": 25}, 23.0); rig.step(0.0)
	for v in [[0.03, 0.0, "a lit street at night keeps its measured exposure and curve"], [0.0015, 1.5, "a lane without lamps opens by 1.5 stops"]]:
		for i in 200: rig.air.met = Vector3(log(v[0] * 1.2 * pow(2.0, rig._ev_open) / 1000.0) / log(2.0), 300, 700); rig.air.met_n += 1; rig.step(0.1)
		bad += ok.call(absf(rig.eye - v[1]) < 0.03 and absf(rig.env.tonemap_agx_contrast - 1.25) < 0.001, "%s (%.2f)" % [v[2], rig.eye])
	print("%d failed" % bad); quit(bad)
