extends SceneTree
## How many plant buffers a drive and a jump of place cost: godot --headless --path Runtime/nature/test --script res://nature/tools/buffers.gd      (needs cache/nature/built)
## A made-up street: palms and oaks on both sides every 9 m, hedges, on 24 tiles.
func _init() -> void: _run.call_deferred()
func _run() -> void:
	Nature.globals(); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.fov = 54.; root.size = Vector2i(1470, 956)
	for v: float in [14., 31.]:
		var f := NatureField.new(); root.add_child(f); f.clock = 10.; f.set_lod(1.); var kinds := Nature.info().keys().filter(func(k: String) -> bool: return Nature.info()[k].get("height", 0.) > .3).slice(0, 8)
		for j in 12: for i in 2:
			var P := {}
			for n in 224: P.get_or_add("%s|0" % kinds[(n * 5 + j) % kinds.size()], []).append_array([(9. if i == 0 else 247.) + sin(n) * 4. * (n % 3), 0., n * 1.14, n * .7, 1., .4, 0.])
			f.add_tile("t%d_%d" % [j, i], [-256. * i, 0., -256. * (j + 1)], P)
		var most := 0; var up := 0; var fr := 0; var row := func(z: float, force: bool) -> void: f.clock += 1. / 30.; cam.look_at_from_position(Vector3(0., 1.7, z), Vector3(sin(z * .02), 2.4, z - 10.)); f.follow(cam, Vector3.ZERO, force)
		row.call(-10., true); var start := f.fresh; up = f.uploads; fr = f.fresh
		for i in 300: var b := f.fresh; row.call(-10. - i * v / 30., false); most = maxi(most, f.fresh - b)
		print("BUFFERS %d m/s, %d kinds: first place %d new; drive %.0f uploads a second, %.0f of them into new buffers, at most %d new in a frame" % [v, kinds.size(), start, (f.uploads - up) / 10., (f.fresh - fr) / 10., most])
		var b := f.fresh; row.call(-1500., true); print("BUFFERS jump of place: %d new in that frame" % (f.fresh - b)); f.free()
	quit()
