extends Node
## Tests before the app has its hook: tools/play.sh res://cast/run.tscn 960x624 -- <options of the app> [--cast-stats]
var _c: Node
var _n := 0
func _ready() -> void:
	var m: Node = (load("res://main.tscn") as PackedScene).instantiate(); add_child(m); _c = m.get_node_or_null("Cast")
	if _c == null: _c = Cast.new(); _c.main = m; m.add_child(_c)

## --reel=<id>[:distance[:bearing[:side]]]@<seconds>,... plays one event after the other and puts a picture of each into --shot (give --frames=9999)
func _reel(list: PackedStringArray) -> void:
	_from()
	for i in 12: await RenderingServer.frame_post_draw
	var shots: Array[Image] = []; var m: Node = _c.main
	for q in list:
		var v := q.get_slice("@", 0).split(":"); var ev: CastEvents = _c.events; _c.forced = [{"id": v[0], "t0": _c.ctx.now, "t1": _c.ctx.now + 60.0, "distance": float(v[1]) if v.size() > 1 else 90.0, "bearing": float(v[2]) if v.size() > 2 else 0.0, "side": int(v[3]) if v.size() > 3 else 1, "seed": 5, "tags": []}]
		var tries := 0
		while not ev._on.keys().any(func(k: String) -> bool: return k.begins_with(v[0] + "@")) and tries < 60 and not ev.missed.has(v[0]): tries += 1; await RenderingServer.frame_post_draw
		var t0: float = m.elapsed
		while m.elapsed - t0 < float(q.get_slice("@", 1)): await RenderingServer.frame_post_draw
		m.fixed_step = 0.02
		for i in 5: await RenderingServer.frame_post_draw
		m.fixed_step = m.opt.num("step", 0.2); shots.append(get_viewport().get_texture().get_image()); print("CAST reel ", v[0], " ", "missed " + str(ev.missed[v[0]]) if ev.missed.has(v[0]) else "played", " tries ", tries)
		_c.forced = [{"id": "none", "t0": 0.0}]
		for k: String in ev._on.keys(): ev._end(k)
	var w := shots[0].get_width(); var h := shots[0].get_height(); var all := Image.create_empty(w * 3, h * ceili(shots.size() / 3.0), false, shots[0].get_format())
	for i in shots.size(): all.blit_rect(shots[i], Rect2i(0, 0, w, h), Vector2i(i % 3 * w, i / 3 * h))
	all.save_png(m.opt.text("shot")); get_tree().quit()

## --from=<metres>: start there on the set path
func _from() -> void:
	var m: Node = _c.main
	if not m.opt.has("from"): return
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://director/paths/%s.json" % m.slug)); var at: float = m.opt.num("from"); var i := 0
	while i + 1 < d.edges.size() and float(d.edge_from_m[i + 1]) <= at: i += 1
	var st: Dictionary = m.director.save_state(); st.edge = int(d.edges[i]); st.s = maxf(at - float(d.edge_from_m[i]), 8.0); m.director.load_state(st); m.resume_after_gap(); print("CAST from ", at, " edge ", st.edge)

## --headless --trial=<id>[:seconds]: 30 steps a second as fast as it goes. Prints the smallest gap between the Porsche's box and every hazard, its hardest braking and lowest speed.
func _trial(id: String, seconds: float) -> void:
	var m: Node = _c.main; for n in m.get_children(): if n.has_method("_shot"): n.free(); break
	_from()
	m.set_process(false); _c.set_process(false); var ev: CastEvents = _c.events; var gap := 1e9; var brake := 0.0; var slow := 99.0; var last := -1.0; var began := -1.0; var seen := 0; var warm := 0; var note := ""; var bnote := ""
	while warm < 900 and float(_c.ctx.get("speed", 0.0)) < 7.0 or warm < 60: m._frame(1.0 / 30.0, false); _c._process(0.0); warm += 1
	_c.why = m.opt.has("why"); var ids := id.split("+"); for i in ids.size(): _c.forced.append({"id": ids[i], "t0": _c.ctx.now, "t1": _c.ctx.now + 40.0, "distance": 110.0, "bearing": 0.0, "side": 1, "seed": 5, "tags": []})
	for f in int(seconds * 30.0):
		m._frame(1.0 / 30.0, false); _c._process(0.0); var v: float = _c.ctx.speed
		if began < 0.0 and ev.played.size() > 0: began = f / 30.0
		var hz := false
		for g: Dictionary in ev.guests:
			if not g.hazard: continue
			hz = true; var d := Vector2(g.x - _c.ctx.x, g.z - _c.ctx.z); var fw: Vector2 = _c.ctx.fwd; var a := absf(d.dot(fw)); var b := absf(d.dot(fw.orthogonal())); var rel_: float = absf(cos(float(g.yaw) - float(_c.ctx.yaw))); var hl: float = (g.length * rel_ + g.width * (1.0 - rel_)) * 0.5 + 2.29; var hw: float = (g.width * rel_ + g.length * (1.0 - rel_)) * 0.5 + 0.95
			var q := Vector2(maxf(a - hl, 0.0), maxf(b - hw, 0.0)).length() if a > hl or b > hw else -minf(hl - a, hw - b)
			if q < gap: gap = q; note = "%s at %.1f ahead %.1f aside, box %.1f x %.1f, ours %.1f m/s" % [g.id, d.dot(fw), d.dot(fw.orthogonal()), g.length, g.width, v]
		if hz and last >= 0.0:
			if (last - v) * 30.0 > brake: brake = (last - v) * 30.0; bnote = "%.1f m/s, path %d, %s %.0f ahead %.1f aside" % [v, int(ev.at_m), ev.guests[0].id, Vector2(ev.guests[0].x - _c.ctx.x, ev.guests[0].z - _c.ctx.z).dot(_c.ctx.fwd), Vector2(ev.guests[0].x - _c.ctx.x, ev.guests[0].z - _c.ctx.z).dot(_c.ctx.fwd.orthogonal())]
		if hz: slow = minf(slow, v); seen += 1
		if m.opt.has("trace") and f % 12 == 0 and not ev.guests.is_empty():
			var g: Dictionary = ev.guests[0]; var d := Vector2(g.x - _c.ctx.x, g.z - _c.ctx.z); var near_: Array = _c.ctx.traffic.filter(func(t: Dictionary) -> bool: return Vector2(t.x - _c.ctx.x, t.z - _c.ctx.z).length() < 18.0)
			print("CAST trace ", snappedf(f / 30.0, 0.1), " path ", ev.at_m, " ", g.id, " hz ", g.hazard, " ahead ", snappedf(d.dot(_c.ctx.fwd), 0.1), " aside ", snappedf(d.dot(_c.ctx.fwd.orthogonal()), 0.1), " yaw ", snappedf(wrapf(g.yaw - _c.ctx.yaw, -PI, PI), 0.01), " v ", snappedf(v, 0.1), " lat ", snappedf(ev._line[int(ev.at_m / 5.0)].distance_to(Vector2(_c.ctx.x, _c.ctx.z)), 0.1), " near ", near_.size())
		last = v
		if began >= 0.0 and ev._on.is_empty(): break
		if m.opt.has("whyall") and f % 150 == 0: var at := ev.straight(100.0, 62.0); print("CAST trial why t ", f / 30, " path ", ev.at_m, " v ", snappedf(v, 0.1), " straight ", at, " on ", snappedf(ev.oncoming(at + 10.0), 0.1) if at > 0.0 else 0.0, " beside ", snappedf(ev.beside(at + 10.0), 0.1) if at > 0.0 else 0.0, " pts ", ev._ahead.size(), " clear ", ev._clear(at - 45.0, at + 70.0, ev.oncoming(at + 10.0), _c.ctx.traffic) if at > 0.0 else false)
		if f % 60 == 0: await get_tree().process_frame
	print("CAST trial ", id, " began ", began, " s, hazard steps ", seen, ", smallest gap ", snappedf(gap, 0.01), " m (", note, "), hardest braking ", snappedf(brake, 0.1), " m/s2 (", bnote, "), slowest ", snappedf(slow, 0.1), " m/s, missed ", ev.missed); get_tree().quit()

func _process(_d: float) -> void:
	_n += 1
	if _n == 3 and _c.main.opt.has("scan"):
		_c.set_process(false); var d: Dictionary = _c.events.scan(_c.main.slug); var f := FileAccess.open(_c.main.opt.text("scan"), FileAccess.WRITE); f.store_string(JSON.stringify(d)); f.close(); var sum := {}
		for k: String in d.stretches: var a := 0.0; for q: Array in d.stretches[k]: a += q[1] - q[0]; sum[k] = [d.stretches[k].size(), a]
		print("CAST scan ", d.place, " ", d.length_m, " m ", sum); get_tree().quit(); return
	if _n == 3 and _c.main.opt.has("trial"): var q: String = _c.main.opt.text("trial"); _trial(q.get_slice(":", 0), float(q.get_slice(":", 1)) if ":" in q else 240.0)
	if _n == 3 and _c.main.opt.has("reel"): _reel(_c.main.opt.text("reel").split(","))
	if _n == 2 and _c.main.opt.has("event"):                      # --event=<id>[:distance[:bearing[:side]]] plays it now
		for q: String in (CastEvents.SCENES.keys() if _c.main.opt.text("event") == "all" else Array(_c.main.opt.text("event").split(","))): var v := q.split(":"); _c.forced.append({"id": v[0], "t0": _c.ctx.now, "t1": _c.ctx.now + 40.0, "distance": float(v[1]) if v.size() > 1 else 90.0, "bearing": float(v[2]) if v.size() > 2 else 0.0, "side": int(v[3]) if v.size() > 3 else 1, "seed": 5, "tags": []})
	if _c.main.opt.has("event") and _n % 60 == 0 and _c.main.opt.text("event") == "all": print("CAST playing ", _c.events._on.keys().size(), " played ", _c.events.played.size(), " of ", CastEvents.SCENES.size(), " missed ", _c.events.missed)
	if _n % 40 == 5 and _c.main.opt.has("cast-stats"): print("CAST ", _c.stats(), " played ", _c.events.played, " missed ", _c.events.missed, " movers ", _c.movers._on.size())
