extends SceneTree
## Director only: from the set drive to a tunnel when venue names another place, and back to the set drive after arriving by a tunnel.
##   ring.gd -- <miami.p9g> <folder of the matching paths/*.json>
func _init() -> void:
	var a := OS.get_cmdline_user_args(); var W: GDScript = load("res://director/world_director.gd"); var d: Object = W.new(); d.travel = false; d.fixed_place = "miami"; d.files["miami"] = a[0]; d.path_dir = a[1]
	d.begin("", "", Time.get_unix_time_from_datetime_string("2026-06-15T15:00:00"), 7); var bad := 0
	var ring: PackedInt32Array = d.path.duplicate(); print("set drive ", ring.size(), " roads"); if ring.is_empty(): print("FAIL no set drive"); quit(1); return
	d.host = {"place": "miami", "next": "amalfi", "left": 1e6}
	for i in 3000: d.tick()
	if d.path.is_empty() or d.leaving: bad += 1; print("FAIL gave up the set drive without a reason")      # a missed turn (off_path) is the director's own affair
	d.host = {"place": "amalfi", "next": "amalfi", "left": 0.0}; var n := 0
	while d.wants == "" and n < 40000: d.tick(); n += 1
	print("asked to leave: in the tunnel after ", n / 10.0, " s, wants '", d.wants, "', stuck ", d.report.stuck); if d.wants != "amalfi": bad += 1; print("FAIL never reached a tunnel")
	d.wants = ""; d.host = {"place": "miami", "next": "miami", "left": INF}; n = 0
	var s: Dictionary = d.state(); s.edge = d.graph.portals_in[2]; s.s = 6.0; d.resume(s); print("arrived on road ", d._edge, " portal ", s.edge, " lane edge ", d.graph.edge_of(d.sim.lane_of(0)))
	if d.graph.edge_of(d.sim.lane_of(0)) != s.edge: bad += 1; print("FAIL not at the portal")
	while not ring.has(d._edge) and n < 40000: d.tick(); n += 1
	print("back on the set drive after ", n / 10.0, " s"); if not ring.has(d._edge): bad += 1; print("FAIL never came back")
	for i in 2000: d.tick()
	if d.path.is_empty(): bad += 1; print("FAIL did not stay")
	print("venue ring: %d failed" % bad); quit(1 if bad else 0)
