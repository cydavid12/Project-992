class_name StreetLights extends RefCounted
## Tells the light rig where the lamp heads of a tile's street furniture are (Runtime/light/API.md, group "p992_lamps").
## Height and reach from Runtime/streets/furniture.json; furniture faces the road with its -Z, the rig wants +Z towards the road.
const HEADS := {   # asset: [height, distances of the heads towards the road, kind]
	"lamp_cobra": [9.55, [2.9], "led"], "lamp_led": [9.0, [2.2], "led"], "lamp_double": [11.1, [2.7, -2.7], "led"], "lamp_black": [8.6, [2.1], "led_warm"],
	"lamp_ny": [9.2, [2.7], "led_warm"], "signal_mast_lamp": [9.4, [2.7], "led"], "lamp_acorn": [3.75, [0.0], "path"], "lamp_lantern": [3.9, [0.0], "path"]}

static func announce(tile: Node3D) -> int:
	var by := {}
	for n: Node in tile.find_children("st_*", "MultiMeshInstance3D", true, false):
		var asset := String(n.name).trim_prefix("st_"); asset = asset.left(asset.rfind("_"))
		if not HEADS.has(asset): continue
		var h: Array = HEADS[asset]; var mm: MultiMesh = (n as MultiMeshInstance3D).multimesh; var at: Transform3D = (n as Node3D).transform
		var key := "%s|%s" % [h[2], h[0]]
		if not by.has(key): var none: Array[Transform3D] = []; by[key] = none
		for i in mm.instance_count:
			var t := at * mm.get_instance_transform(i); var turn := t.basis.orthonormalized() * Basis(Vector3.UP, PI)
			for d: float in h[1]: by[key].append(Transform3D(turn if d >= 0.0 else turn * Basis(Vector3.UP, PI), t * Vector3(0.0, h[0], -d)))
	var count := 0
	for kind: String in by:
		var node := Node3D.new(); node.set_meta("lamps", by[kind]); node.set_meta("kind", kind.get_slice("|", 0)); node.set_meta("height", float(kind.get_slice("|", 1))); node.add_to_group("p992_lamps"); tile.add_child(node); count += by[kind].size()
	return count
