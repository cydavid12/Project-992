extends Node
## Tests before the app has its hook: tools/play.sh res://cast/run.tscn 960x624 -- <options of the app> [--cast-stats]
var _c: Node
var _n := 0
func _ready() -> void:
	var m: Node = (load("res://main.tscn") as PackedScene).instantiate(); add_child(m); _c = m.get_node_or_null("Cast")
	if _c == null: _c = Cast.new(); _c.main = m; m.add_child(_c)

func _process(_d: float) -> void:
	_n += 1
	if _n == 2 and _c.main.opt.has("event"):                      # --event=<id>[:distance[:bearing[:side]]] plays it now
		for q: String in (CastEvents.SCENES.keys() if _c.main.opt.text("event") == "all" else Array(_c.main.opt.text("event").split(","))): var v := q.split(":"); _c.forced.append({"id": v[0], "t0": _c.ctx.now, "t1": _c.ctx.now + 40.0, "distance": float(v[1]) if v.size() > 1 else 90.0, "bearing": float(v[2]) if v.size() > 2 else 0.0, "side": int(v[3]) if v.size() > 3 else 1, "seed": 5, "tags": []})
	if _c.main.opt.has("event") and _n % 60 == 0 and _c.main.opt.text("event") == "all": print("CAST playing ", _c.events._on.keys().size(), " played ", _c.events.played.size(), " of ", CastEvents.SCENES.size(), " missed ", _c.events.missed)
	if _n % 40 == 5 and _c.main.opt.has("cast-stats"): print("CAST ", _c.stats(), " played ", _c.events.played, " missed ", _c.events.missed, " movers ", _c.movers._on.size())
