class_name StreetLights extends RefCounted
## Tells the light rig where the lamp heads of a tile's street furniture are (Runtime/light/API.md, group "p992_lamps").
## Height and reach from Runtime/streets/furniture.json; furniture faces the road with its -Z, the rig wants +Z towards the road.
const HEADS := {   # asset: [height, distances of the heads towards the road, kind]
	"lamp_cobra": [9.55, [2.9], "led"], "lamp_led": [9.0, [2.2], "led"], "lamp_double": [11.1, [2.7, -2.7], "led"], "lamp_black": [8.6, [2.1], "led_warm"],
	"lamp_ny": [9.2, [2.7], "led_warm"], "signal_mast_lamp": [9.4, [2.7], "led"], "lamp_acorn": [3.75, [0.0], "path"], "lamp_lantern": [3.9, [0.0], "path"]}

## Lamps light up when their places have come from the chip, some pictures after the tile (core/rows.gd); posts of one kind and height make one group, as before.
static func announce(tile: Node3D) -> void:
	var mine := tile.find_children("st_*", "MultiMeshInstance3D", true, false).filter(func(n: MultiMeshInstance3D) -> bool: return HEADS.has(_asset(n)) and n.multimesh != null)
	var box := {"left": mine.size(), "by": {}, "tile": weakref(tile)}
	for n: MultiMeshInstance3D in mine: Rows.ask(n.multimesh, _come.bind(Rows.stride(n.multimesh), HEADS[_asset(n)], n.transform, box))

static func _asset(n: Node) -> String: var a := String(n.name).trim_prefix("st_"); return a.left(a.rfind("_"))

static func _come(rows: PackedFloat32Array, stride: int, h: Array, at: Transform3D, box: Dictionary) -> void:
	var key := "%s|%s" % [h[2], h[0]]; var by: Dictionary = box.by; box.left -= 1
	if not by.has(key): var none: Array[Transform3D] = []; by[key] = none
	for i in range(0, rows.size(), stride):
		var t := at * Rows.at(rows, i); var turn := t.basis.orthonormalized() * Basis(Vector3.UP, PI)
		for d: float in h[1]: by[key].append(Transform3D(turn if d >= 0.0 else turn * Basis(Vector3.UP, PI), t * Vector3(0.0, h[0], -d)))
	var tile := (box.tile as WeakRef).get_ref() as Node3D
	if box.left > 0 or tile == null: return
	for kind: String in by:
		var node := Node3D.new(); node.set_meta("lamps", by[kind]); node.set_meta("kind", kind.get_slice("|", 0)); node.set_meta("height", float(kind.get_slice("|", 1))); node.add_to_group("p992_lamps"); tile.add_child(node)
