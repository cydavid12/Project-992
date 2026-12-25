extends Node
## Tests before the app has its hook: tools/play.sh res://cast/run.tscn 960x624 -- <options of the app> [--cast-stats]
var _c: Node
var _n := 0
func _ready() -> void:
	var m: Node = (load("res://main.tscn") as PackedScene).instantiate(); add_child(m); _c = m.get_node_or_null("Cast")
	if _c == null: _c = Cast.new(); _c.main = m; m.add_child(_c)

## --reel=<id>[:distance[:bearing[:side]]]@<seconds>,... plays one event after the other and puts a picture of each into --shot (give --frames=9999)
func _reel(list: PackedStringArray) -> void:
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

func _process(_d: float) -> void:
	_n += 1
	if _n == 3 and _c.main.opt.has("reel"): _reel(_c.main.opt.text("reel").split(","))
	if _n == 2 and _c.main.opt.has("event"):                      # --event=<id>[:distance[:bearing[:side]]] plays it now
		for q: String in (CastEvents.SCENES.keys() if _c.main.opt.text("event") == "all" else Array(_c.main.opt.text("event").split(","))): var v := q.split(":"); _c.forced.append({"id": v[0], "t0": _c.ctx.now, "t1": _c.ctx.now + 40.0, "distance": float(v[1]) if v.size() > 1 else 90.0, "bearing": float(v[2]) if v.size() > 2 else 0.0, "side": int(v[3]) if v.size() > 3 else 1, "seed": 5, "tags": []})
	if _c.main.opt.has("event") and _n % 60 == 0 and _c.main.opt.text("event") == "all": print("CAST playing ", _c.events._on.keys().size(), " played ", _c.events.played.size(), " of ", CastEvents.SCENES.size(), " missed ", _c.events.missed)
	if _n % 40 == 5 and _c.main.opt.has("cast-stats"): print("CAST ", _c.stats(), " played ", _c.events.played, " missed ", _c.events.missed, " movers ", _c.movers._on.size())
