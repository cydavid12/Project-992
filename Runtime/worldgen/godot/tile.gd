extends Node3D
## Root of a tile: hands its plants to the one NatureField of the scene while it is in the tree. Does nothing when rt/nature is not plugged in.
@export var corner: Array = [0.0, 0.0, 0.0]
@export var plants: Dictionary = {}
static var field: Node3D
static var lamps: Node3D           # P992StreetLamps of rt/light
static var rig: Node               # P992Light: knows how far the lamps are up
const HEAD := {"lamp_led": [Vector3(0, 8.85, -2.2), "led"], "lamp_cobra": [Vector3(0, 9.6, -2.9), "led"], "lamp_acorn": [Vector3(0, 3.9, 0), "path"], "lamp_lantern": [Vector3(0, 4.0, 0), "path"]}
var _lit := Vector3.INF
var _key := ""
func _enter_tree() -> void:
	set_process(true)
	if plants.is_empty() or not ResourceLoader.exists("res://nature_assets/species.json") and not FileAccess.file_exists("res://nature_assets/species.json"): return
	if not is_instance_valid(field):
		field = (load("res://nature/scripts/nature_field.gd") as GDScript).new(); field.name = "NatureField"; get_tree().root.add_child.call_deferred(field)
	_key = "%s_%d" % [corner, get_instance_id()]
	field.tiles[_key] = {"c": corner, "p": plants}; field.set("_pos", Vector3.INF); set_process(true)
func _exit_tree() -> void:
	if is_instance_valid(lamps):
		for k: String in ["led", "path"]: lamps.remove_group("%s_%d" % [k, get_instance_id()])
	if _key != "" and is_instance_valid(field): field.remove_tile(_key)
## The first plant tile of the frame moves the field. The scene's origin is what the streamer took off this tile's position.
static var _frame := -1
func _process(_d: float) -> void:
	if _lit != global_position: _lit = global_position; _lamps()
	if _frame == Engine.get_process_frames(): return
	_frame = Engine.get_process_frames(); var c := get_viewport().get_camera_3d()
	if c == null: return
	if is_instance_valid(field) and field.is_inside_tree(): field.follow(c, Vector3(corner[0], corner[1], corner[2]) - global_position)
	if is_instance_valid(lamps) and lamps.is_inside_tree():
		if not is_instance_valid(rig):
			for n in get_tree().root.find_children("*", "", true, false): if n.get("lamp_level") != null: rig = n; break
		if rig: lamps.update(c, rig.lamp_level)
## Gives the lamp heads of this tile to rt/light. Called again when the scene's origin moves.
func _lamps() -> void:
	if not ResourceLoader.exists("res://light/street_lamps.gd"): return
	if not is_instance_valid(lamps):
		lamps = (load("res://light/street_lamps.gd") as GDScript).new(); lamps.name = "StreetLamps"; lamps.top_level = true; get_tree().root.add_child.call_deferred(lamps)
	var by := {}
	for n in get_children():
		if not n is MultiMeshInstance3D or not HEAD.has(String(n.name)): continue
		var h: Array = HEAD[String(n.name)]; var mm: MultiMesh = n.multimesh
		if not by.has(h[1]): by[h[1]] = [] as Array[Transform3D]
		for i in mm.instance_count: by[h[1]].append(global_transform * mm.get_instance_transform(i) * Transform3D(Basis(Vector3.UP, PI), h[0]))
	for k: String in by: lamps.add_group("%s_%d" % [k, get_instance_id()], by[k], k)
