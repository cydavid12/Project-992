extends SceneTree
## Logic of NatureField without a graphics card: godot --headless --path Runtime/nature/test --script res://nature/tools/calm_test.gd      (needs cache/nature/built)
var bad := 0
func _init() -> void: _run.call_deferred()
func _is(ok: bool, what: String) -> void:
	print("ok    " if ok else "FAIL  ", what); if not ok: bad += 1
func _run() -> void:
	_is(Nature.info()["liveoak"].has("imp") and Nature.info()["palm_coconut"].has("imp"), "the far pictures are built (without them everything beyond 60 m is missing)"); Nature.globals(); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = 54.; root.size = Vector2i(1280, 720); var f := NatureField.new(); root.add_child(f); f.clock = 10.; f.set_lod(1.)
	var P := {"palm_coconut|0": [], "liveoak|1": [], "hedge|0": []}; for i in 60: for k: String in P: P[k].append_array([{"p": 9., "l": 245., "h": 236.}[k[0]], 0., 4. + i * 4.2, i * .7, 1. + .1 * sin(i), 120.4 if k[0] == "l" else .4, 0.])
	for j in 3: f.add_tile("t%d" % j, [0., 0., -256. * (j + 1)], P); f.add_tile("w%d" % j, [-256., 0., -256. * (j + 1)], P)
	# 1: at every step of a drive each plant in the picture has at least one level that is whole, also at 14 pictures per second and 31 m/s, also while the detail factor moves
	var holes := 0; var looks := 0; var o := Vector3.ZERO; var jumps := 0; var q0 := f._q
	for i in 260:
		var dt := 1. / 14. if i > 120 else 1. / 30.; f.clock += dt; var z := -10. - i * (1.1 if i <= 120 else 2.2); if i == 60: f.set_lod(1.3)
		if i == 200: o = Vector3(0., 0., -256.)          # the app moves its origin
		cam.look_at_from_position(Vector3(0., 1.7, z) - o, Vector3(sin(i * .05) * 3., 2.4, z - 10.) - o); f.follow(cam, o); if absf(f._q - q0) > .15 * dt + 1e-4: jumps += 1
		q0 = f._q; var held := {}; for k: String in f.sets: if f.sets[k].visible and f._what.has(k): for id: int in f._what[k]: held["%s%d" % [k, id]] = true
		for t in f.tiles.values(): for ck in t.cells: for k: String in t.cells[ck]:
			var I: Dictionary = Nature.info()[k.get_slice("|", 0)]
			for n in range(t.cells[ck][k].x, t.cells[ck][k].y):
				var at := Vector3(t.rows[n * 16 + 3], t.rows[n * 16 + 7], t.rows[n * 16 + 11]) + f.position; if not cam.is_position_in_frustum(at + Vector3(0., 1., 0.)): continue
				var d := at.distance_to(cam.global_position); var id: int = t.n << 16 | n; var best := 0.
				if not I.has("imp"): if d > I.lod[2] * f._q * .8: continue
				# hand-overs of this kind as pairs (part, near limit, far limit); a palm has one level more before its far picture
				var q: float = f._q; var last: float = maxf(I.lod[2] * q, I.get("least", 0.)); var mid: float = I.get("mid", 0.) * q; var lv := [["0", 0., I.lod[0] * q], ["1", I.lod[0] * q, I.lod[1] * q], ["2", I.lod[1] * q, mid if mid > 0. else last]] + ([["4", mid, last]] if mid > 0. else [])
				for e in lv:
					if held.has("%s|%s%d" % [k, e[0], id]): best = maxf(best, 1.)
					elif held.has("%s|%sf%d" % [k, e[0], id]): best = maxf(best, _band(d, e[1], e[2]))
				if I.has("imp") and f.sets.has(k + "|card"): best = maxf(best, _band(d, last, 0.))
				looks += 1; if best < .999: holes += 1
	_is(looks > 5000 and holes == 0, "%d looks at plants in the picture, %d without a whole level" % [looks, holes]); _is(jumps == 0 and is_equal_approx(f._q, 1.3), "the detail factor moves slowly to its new value")
	# 2: nothing is uploaded when nothing changes; a moved origin uploads nothing either
	f._pos = Vector3.INF; f.follow(cam, o); var u := f.uploads; f._pos = Vector3.INF; f.follow(cam, o); _is(f.uploads == u, "a second look from the same place changes no buffer")
	cam.position += o; o = Vector3.ZERO; f.follow(cam, o); _is(f.uploads == u, "a moved origin changes no buffer (%d)" % (f.uploads - u))
	# 3: the same tile in another version does not fade, a new one does, a dropped one goes
	f.add_tile("t1b", f.tiles.t1.c, P); f.remove_tile("t1"); f.follow(cam, o); _is(f.tiles.t1b.t < f.clock - 1.5, "a tile that changes its version stays"); f.clock += .1
	f.add_tile("new", [0., 0., -1024.], P); f.follow(cam, o); _is(is_equal_approx(f.tiles["new"].t, f.clock) and f._until > f.clock, "a new tile fades in"); f.clock += 2.; f.remove_tile("new"); f.follow(cam, o); _is(f.tiles.values().any(func(t): return t.t < 0.), "a dropped tile is still there while it fades")
	f.clock += 2.; f.follow(cam, o); f.follow(cam, o); _is(not f.tiles.values().any(func(t): return t.t < 0.), "and is gone after that")
	print("CALM %s" % ("all good" if bad == 0 else "%d FAILED" % bad)); quit(bad)
## Share of a level that is drawn at this distance, as n_fade in nature.gdshaderinc
func _band(d: float, near: float, far: float) -> float: return minf(1. if near <= 0. else smoothstep(near * .90, near * .95, d), 1. if far <= 0. else 1. - smoothstep(far * .95, far, d))
