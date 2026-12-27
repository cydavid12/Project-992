extends SceneTree
## A car that was put on a road beside its drive is back on it within two seconds, and the picture was dark meanwhile.   godot --headless --path Runtime/app -s tests/back.gd
func _init() -> void: _go.call_deferred()
func _go() -> void:
	var m: Node3D = load("res://main.tscn").instantiate(); root.add_child(m)
	for i in 20: await process_frame
	var core: Object = m.director.get("core"); if core == null or core.path.is_empty(): print("no set drive here"); quit(2); return
	var g: Object = core.graph; var side := -1; var here: Vector2 = core.sim.ego_xy()
	for e: int in g.edges_near(here.x, here.y, 400.0): if not core.on_drive(e) and g.edge_len[e] > 60.0 and not g.edge_flags[e] & 15: side = e; break
	core.path_i = 30; core.sim.place(0, "porsche", g.edge_lane0[side], 9.0, 5.0); core.sim.route = PackedInt32Array([side]); core.sim.ridx = 0; core._edge = side; core._seen_i = 30
	var astray: bool = core.astray(); var dark := 0.0; var n := 0
	while n < 4000 and (m.way_back.times == 0 or m.way_back._t >= 0.0): await process_frame; n += 1; dark = maxf(dark, m.way_back._dark.modulate.a)
	core = m.director.core; var good: bool = astray and m.way_back.times == 1 and dark > 0.95 and not core.astray() and core.path.find(core.graph.edge_of(core.sim.lane_of(0))) >= 30
	print("ok   " if good else "FAIL ", "beside the drive on road %d, put back %d time(s), dark %.2f, now on road %d of the drive" % [side, m.way_back.times, dark, core.path.find(core.graph.edge_of(core.sim.lane_of(0)))])
	print("P992 back: %d failed" % int(not good)); quit(0 if good else 1)
