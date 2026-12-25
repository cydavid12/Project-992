extends Node
## Tests before the app has its hook: tools/play.sh res://cast/run.tscn 960x624 -- <options of the app> [--cast-stats]
var _c: Node
var _n := 0
func _ready() -> void:
	var m: Node = (load("res://main.tscn") as PackedScene).instantiate(); add_child(m); _c = m.get_node_or_null("Cast")
	if _c == null: _c = Cast.new(); _c.main = m; m.add_child(_c)

func _process(_d: float) -> void:
	_n += 1
	if _n % 40 == 5 and _c.main.opt.has("cast-stats"): print("CAST ", _c.stats())
