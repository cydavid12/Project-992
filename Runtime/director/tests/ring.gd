extends RefCounted
## A road graph for tests on a machine without the built city: the real drive of paths/<place>.json (its line, heights, blocks, lanes, styles) as a closed ring.
## No side streets, no crossing traffic, no people; the lamps have a made-up cycle. It proves laps, seam, clock, weather and memory, never how traffic behaves.
const SPEED := {"cruise": 13.4, "city": 13.4, "flow": 15.6, "pull": 20.1}
const GAP := 6.0


static func make(paths: String, dir: String, place := "miami", lamps := true) -> void:
	var j: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(paths.path_join(place + ".json")))
	var L: Array = j.line
	var ne: int = j.edges.size()
	var whole: float = j.length_m
	var A := {}
	for k in ["px", "py", "pz", "pk", "pv", "lane_len", "lane_speed", "lane_width", "edge_len", "edge_speed", "wide_b", "foe_a", "foe_b", "sib_d", "tls_offset", "phase_dur", "cell_time", "flow_time", "xing_x", "xing_y", "xing_z", "xing_s"]:
		A[k] = PackedFloat32Array()
	for k in ["lane_p0", "lane_pn", "lane_edge", "lane_idx", "lane_conn0", "edge_lane0", "edge_lanes", "edge_class", "edge_flags", "edge_name", "edge_way_hi", "edge_way_lo", "edge_cell", "edge_j", "conn_from", "conn_to", "conn_dir", "conn_tls", "conn_link", "conn_state", "conn_jump",
			"conn_foe0", "foe", "wide0", "wide", "foe_yield", "sib0", "sib", "tls_state0", "tls_phase0", "tls_phases", "tls_links", "eadj0", "eadj", "eadj_turn", "flow_goal", "xing0", "xing_lane"]:
		A[k] = PackedInt32Array()
	A.tls_states = PackedByteArray([3, 1, 0])                  # one lane group: green, yellow, red
	A.phase_dur = PackedFloat32Array([50.0, 4.0, 36.0])
	var at := func(m: float) -> Array:                          # point and direction on the drive
		var x := fposmod(m, whole) / float(j.step_m)
		var i := int(x) % L.size()
		var a := Vector3(L[i][0], L[i][1], L[i][2])
		var n: Array = L[(i + 1) % L.size()]
		var b := Vector3(n[0], n[1], n[2])
		if i == L.size() - 1:
			x = float(i) + (fposmod(m, whole) - i * float(j.step_m)) / maxf(a.distance_to(b), 0.1)
		return [a.lerp(b, clampf(x - i, 0.0, 1.0)), Vector2(b.x - a.x, b.z - a.z).normalized()]
	var style := []
	for i in ne:
		var s := "city"
		for q in j.stretches:
			if int(q.first) <= i:
				s = q.style
		style.append(s)
	var strip := func(from: float, to: float, side0: float, side1: float, fast: float) -> float:
		var n := maxi(int(ceilf((to - from) / 5.0)) + 1, 3)
		var p0: int = A.px.size()
		var pts := []
		for k in n:
			var u := float(k) / (n - 1)
			var q: Array = at.call(lerpf(from, to, u))
			var h0: Vector2 = (at.call(lerpf(from, to, u) - 2.5) as Array)[1]
			var h: Vector2 = (h0 + q[1]).normalized()
			var side := lerpf(side0, side1, smoothstep(0.0, 1.0, u))
			pts.append(q[0] + Vector3(-h.y, 0.0, h.x) * side)
		var len_ := 0.0
		for k in n:
			var p: Vector3 = pts[k]
			A.px.append(p.x); A.py.append(p.y); A.pz.append(p.z)
			if k > 0: len_ += Vector2(p.x - pts[k - 1].x, p.z - pts[k - 1].z).length()
			var bend := 0.0
			if k > 0 and k < n - 1:
				var a2 := Vector2(p.x - pts[k - 1].x, p.z - pts[k - 1].z)
				var b2 := Vector2(pts[k + 1].x - p.x, pts[k + 1].z - p.z)
				bend = absf(a2.angle_to(b2)) / maxf((a2.length() + b2.length()) * 0.5, 0.5)
			A.pk.append(bend)
			A.pv.append(minf(fast * 1.8, sqrt(2.4 / maxf(bend, 0.0005))))
		A.lane_p0.append(p0); A.lane_pn.append(n); A.lane_len.append(len_)
		return len_
	var lanes := []
	var l0 := 0
	for i in ne:
		lanes.append(int(j.lane_room[i].size()))
	for i in ne:
		var from: float = j.edge_from_m[i]
		var to: float = j.edge_from_m[i + 1] if i + 1 < ne else whole
		var v: float = SPEED[style[i]]
		A.edge_lane0.append(l0); A.edge_lanes.append(lanes[i])
		for k in lanes[i]:
			var off: float = (lanes[i] / 2 - k) * 3.3
			var got: float = strip.call(from + GAP * 0.5, to - GAP * 0.5, off, off, v)
			A.lane_edge.append(i); A.lane_idx.append(k); A.lane_speed.append(v); A.lane_width.append(3.3)
			if k == 0: A.edge_len.append(got)
		l0 += lanes[i]
		A.edge_speed.append(v); A.edge_class.append(4); A.edge_name.append(0); A.edge_way_hi.append(0); A.edge_way_lo.append(int(j.osm_ways[i]) & 0xffffff); A.edge_cell.append(0); A.edge_j.append(i)
	var turns := []
	var lamp_n := 0
	var every := maxi(int(ne / maxf(float(j.signals), 1.0)), 1)
	for i in ne:
		var n := (i + 1) % ne
		var lit: bool = lamps and i % every == 0 and style[i] != "pull"
		A.edge_flags.append(2048 if lit else 0)
		for k in lanes[i]:
			A.lane_conn0.append(A.conn_from.size())
			var t: int = k - lanes[i] / 2 + lanes[n] / 2
			if t < 0 or t >= lanes[n]:
				continue
			if k == lanes[i] / 2:
				turns.append(A.conn_from.size())
			var a: int = A.edge_lane0[i] + k
			A.conn_from.append(a); A.conn_to.append(A.edge_lane0[n] + t); A.conn_dir.append(0)
			A.conn_tls.append(lamp_n if lit else -1)
			for z in ["conn_link", "conn_state", "conn_jump", "conn_foe0", "wide0", "sib0"]:
				A[z].append(0)
		if lit:
			A.tls_state0.append(0); A.tls_phase0.append(0); A.tls_phases.append(3); A.tls_links.append(1); A.tls_offset.append(float((i * 37) % 90))
			lamp_n += 1
		A.eadj0.append(i); A.eadj.append(n); A.eadj_turn.append(0)
	A.lane_conn0.append(A.conn_from.size()); A.eadj0.append(ne)
	for z in ["conn_foe0", "wide0", "sib0", "xing0"]:
		A[z].append(0)
	var nl: int = l0
	for c in A.conn_from.size():                                # the turns, drawn from lane end to lane start
		var i: int = A.lane_edge[A.conn_from[c]]
		var to: float = j.edge_from_m[i + 1] if i + 1 < ne else whole
		strip.call(to - GAP * 0.5, to + GAP * 0.5, (lanes[i] / 2 - A.lane_idx[A.conn_from[c]]) * 3.3, (lanes[(i + 1) % ne] / 2 - A.lane_idx[A.conn_to[c]]) * 3.3, SPEED[style[i]])
		A.lane_speed.append(SPEED[style[i]]); A.lane_width.append(3.3)
	for g in range(0, ne, maxi(ne / 8, 1)):                      # where the others are going
		A.flow_goal.append(g)
		var t := PackedFloat32Array()
		t.resize(ne)
		var sum := 0.0
		for q in range(1, ne):
			var e := posmod(g - q, ne)
			sum += A.edge_len[(e + 1) % ne] / A.edge_speed[(e + 1) % ne]
			t[e] = sum
		A.flow_time.append_array(t)
	A.cell_time.append(0.0)
	var body := PackedByteArray()
	var lay := []
	for k in A:
		var v: Variant = A[k]
		lay.append([k, "f" if v is PackedFloat32Array else "i" if v is PackedInt32Array else "b", v.size(), body.size()])
		body.append_array(v if v is PackedByteArray else v.to_byte_array())
		while body.size() % 4: body.append(0)
	var flags := {"bridge": 1, "tunnel": 2, "waterfront": 16, "downtown": 64}
	var meta := {"place": place, "left": false, "urban": 1, "cycle": 90.0, "names": ["test ring"], "destinations": [], "categories": [], "flags": flags, "cells": 1, "lanes": nl, "edges": ne, "layout": lay, "network": {"md5": ""}}
	var head := JSON.stringify(meta).to_utf8_buffer()
	DirAccess.make_dir_recursive_absolute(dir)
	var out := dir.path_join(place + ".p9g")
	var f := FileAccess.open(out, FileAccess.WRITE)
	f.store_buffer("P9DG".to_ascii_buffer()); f.store_32(1); f.store_32(head.size()); f.store_buffer(head); f.store_buffer(body)
	f.close()
	var d := j.duplicate()
	d.edges = range(ne); d.turns = turns; d.signal_offsets = {}; d.branches = []
	d.graph = {"edges": ne, "lanes": nl, "md5": FileAccess.get_md5(out), "network_md5": ""}
	f = FileAccess.open(dir.path_join(place + ".ambient.json"), FileAccess.WRITE)
	f.store_string(JSON.stringify({"rails": [], "boats": [], "approaches": [], "drives": {"": d}}))
	f.close()
