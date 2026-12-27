extends SceneTree
## The evening as numbers: colour and strength of sun and shade, exposure and what asphalt becomes in the picture, by sun height, against outdoor values. Then no jump from minute to minute,
## evenings that differ, a storm that stays a storm. Headless. `print=1` writes the table.
const T0 := 1766620800.0 + 5.0 * 3600.0      # Miami, 25 December 2026, local midnight
const FAIR := {"cloud": 0.3, "rain": 0.0, "fog": 0.0, "humidity": 0.5}
static func cct(v: Vector3) -> float:        # McCamy, good to about 100 K between 2500 and 12000 K
	var X := v.x * .4124 + v.y * .3576 + v.z * .1805; var Y := v.dot(P992Light.LUMA); var Z := v.x * .0193 + v.y * .1192 + v.z * .9505
	var n := (X / (X + Y + Z) - .332) / (.1858 - Y / (X + Y + Z)); return 449.0 * n * n * n + 3525.0 * n * n + 6823.3 * n + 5520.33
func row(rig: P992AppRig, minute: float, w: Dictionary, day := 0) -> Dictionary:
	for i in 2: rig.update(T0 + day * 86400.0 + minute * 60.0, 25.78, -80.13, w, 0.0)
	var k := rig.kcd_to_picture(); var b: Vector3 = rig.lens.balance; var s: Vector3 = rig.sky_klux * b * k / PI; var u: Vector3 = rig.sun_klux * b * k / PI; var up := maxf(rig.state.sun_dir.y, 0.0)
	return {"alt": rad_to_deg(rig.state.sun_alt), "sun_k": cct(rig.sun_klux) if rig.sun_klux.y > 1e-3 else 0.0, "sun_lux": rig.sun_klux.dot(P992Light.LUMA) * 1000.0, "sky_lux": rig.sky_klux.dot(P992Light.LUMA) * 1000.0, "ev": rig.ev_target,
		"shade": s * .09, "ground": (s + u * up) * .09, "wall": (s * .5 + u * sqrt(1.0 - up * up)) * .4, "night": rig.lamp_level, "show": rig.sky_mat.get_shader_parameter("show"), "filter": rig.sky_mat.get_shader_parameter("show_filter"), "cirrus": rig.weather.ci_cover}
func _init():
	var bad := 0; var ok := func(c: bool, w: String): print(("ok    " if c else "FAIL  ") + w); return 0 if c else 1
	var rig := P992AppRig.new(); root.add_child(rig); await process_frame
	var L := P992Light.LUMA; var t := {}
	for m in [780, 960, 1000, 1020, 1032, 1045, 1055, 1060, 1065, 1070, 1075, 1084, 1095, 1110, 1140, 1320]:
		var r := row(rig, m, FAIR); t[m] = r
		if "print=1" in OS.get_cmdline_user_args(): print("%02d:%02d sun %5.1f deg | sun %4d K %6d lux, shade %5d lux | EV %5.2f | asphalt in shade %.3f, in sun %.3f, wall in sun (%.2f %.2f %.2f) = %d K | lamps %.2f" % [m / 60, m % 60, r.alt, r.sun_k, r.sun_lux, r.sky_lux, r.ev, r.shade.dot(L), r.ground.dot(L), r.wall.x, r.wall.y, r.wall.z, cct(r.wall), r.night])
	# Sunlight through 32 km air: 5000 to 5500 K at noon, about 3000 at 4 degrees, 2000 to 2500 at 2. Shade under open sky outdoors: 10 klux at noon, 2 to 4 at 4 degrees, 400 to 900 at sunset, about 3 (and what the city adds) at -6.
	for q in [[780, "sun_k", 4800, 5600], [1032, "sun_k", 2700, 3300], [1045, "sun_k", 1900, 2600], [780, "sky_lux", 8000, 16000], [1032, "sky_lux", 2000, 4500], [1055, "sky_lux", 400, 1000], [1070, "sky_lux", 30, 120], [1084, "sky_lux", 3, 30]]:
		bad += ok.call(t[q[0]][q[1]] >= q[2] and t[q[0]][q[1]] <= q[3], "%02d:%02d %s %d in %d .. %d" % [q[0] / 60, q[0] % 60, q[1], t[q[0]][q[1]], q[2], q[3]])
	bad += ok.call(t[1032].wall.dot(L) > 5.0 * t[1032].shade.dot(L) and cct(t[1032].wall) < 4300.0 and t[1032].shade.z > 1.08 * t[1032].shade.x, "low sun: a wall in it is warm (%d K) and %.1f times as bright as asphalt in shade, which stays blue" % [cct(t[1032].wall), t[1032].wall.dot(L) / t[1032].shade.dot(L)])
	var least := 9.0; var most := 0.0
	for m in t: if t[m].alt < 3.0 and t[m].alt > -7.0: least = minf(least, t[m].shade.dot(L)); most = maxf(most, t[m].shade.dot(L))
	bad += ok.call(least > 0.030 and most < 0.075, "from low sun to the blue hour asphalt stays readable: %.3f .. %.3f of white" % [least, most])
	for i in P992Light.HOUR.size() - 1: if P992Light.HOUR[i][0] >= P992Light.HOUR[i + 1][0]: bad += ok.call(false, "HOUR is out of order")
	# minute by minute through the evening, then across midnight, in three weathers
	for w in [FAIR, {"cloud": 0.6, "rain": 0.0, "humidity": 0.8}, {"cloud": 1.0, "rain": 0.9, "humidity": 0.9}]:
		var worst := [0.0, 0.0, 0.0, 0.0]; var was := {}
		for m in range(900, 1560):
			var r := row(rig, m, w)
			if not was.is_empty():
				worst[0] = maxf(worst[0], absf(r.ev - was.ev)); worst[1] = maxf(worst[1], absf(log(r.shade.dot(L) / was.shade.dot(L)) / log(2.0))); worst[2] = maxf(worst[2], absf(r.show.y - was.show.y)); worst[3] = maxf(worst[3], absf(r.filter.y - was.filter.y))
			was = r
		bad += ok.call(worst[0] < 0.36 and worst[1] < 0.16 and worst[2] < 0.05 and worst[3] < 0.04, "cloud %.1f: largest step in a minute: exposure %.2f, asphalt %.2f stops, sky colour %.3f, sky depth %.3f" % [w.cloud, worst[0], worst[1], worst[2], worst[3]])
	# evenings differ
	var g := []; for d in 365: g.append(P992AppRig.evening_of(20812.75 + d))
	var fine := g.filter(func(x): return x > 0.5).size() / 365.0
	bad += ok.call(fine > 0.27 and fine < 0.45 and g.min() < 0.01 and g.max() > 0.99, "%d %% of the evenings of a year are glorious" % roundi(fine * 100.0))
	var ice := []; for d in 14: ice.append(row(rig, 1060, FAIR, d).cirrus)
	bad += ok.call(ice.max() > 2.0 * ice.min(), "high cloud at sunset over two weeks: %.2f .. %.2f" % [ice.min(), ice.max()])
	row(rig, 1040, {"cloud": 0.95, "rain": 0.8, "humidity": 0.9}); bad += ok.call(rig.sun_gap < 0.01 and rig.weather.cover > 0.9, "a storm at sunset stays a storm")
	print("%d failed" % bad); quit(bad)
