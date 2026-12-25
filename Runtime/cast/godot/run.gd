extends Node
## Tests before the app has its hook: tools/play.sh res://cast/run.tscn 960x624 -- <options of the app>
func _ready() -> void:
	var m: Node = (load("res://main.tscn") as PackedScene).instantiate(); add_child(m)
	if m.get_node_or_null("Cast") == null: var c := Cast.new(); c.main = m; m.add_child(c)
