extends SceneTree
## Writes where the lanes wait at the level crossings, for worldgen/wg_rail.py (places of the masts):  godot --headless --path Runtime/app -s ../director/tests/rail_dump.gd -- <graph.p9g> <out.json>
func _init() -> void:
	var a := OS.get_cmdline_user_args(); var D = preload("res://director/world_director.gd").new(); D.files = {"miami": a[0]}; D.fixed_place = "miami"; D.solid_world = false; D.begin("", "user://rail_dump.json", 1767294000.0, 5)
	var g = D.graph; var out := []
	for q: Dictionary in D.rail.gates:
		var ls := []
		for w: Dictionary in q.lanes:
			var p := PackedFloat32Array(); var n: int = g.lane_pn[w.l]; var b: int = g.lane_p0[w.l]
			for i in n: p.append_array([g.px[b + i], g.py[b + i], g.pz[b + i]])
			var at: Vector2 = g.at(w.l, w.s) if g.has_method("at") else Vector2.ZERO
			ls.append({"lane": w.l, "turn": w.l >= g.nl, "over": w.over, "s": w.s, "len": g.lane_len[w.l], "line": p, "dir": [w.dir.x, w.dir.y]})
		out.append({"at": [q.at.x, q.at.y], "y": q.y, "rail": [q.rail.x, q.rail.y], "lanes": ls})
	FileAccess.open(a[1], FileAccess.WRITE).store_string(JSON.stringify(out)); quit()
