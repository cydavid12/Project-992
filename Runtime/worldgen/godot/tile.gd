extends Node3D
## Root of a tile: hands its plants to the one NatureField of the scene while it is in the tree. Does nothing when rt/nature is not plugged in.
@export var corner: Array = [0.0, 0.0, 0.0]
@export var plants: Dictionary = {}
@export var level := 0 # which lod this tile was packed as; the far materials are already on the meshes
static var field: Node3D
var _key := ""
func _enter_tree() -> void:
	set_meta("wg_level", level) # readable even when this tile has no plants
	set_process(true)
	if plants.is_empty() or not ResourceLoader.exists("res://nature_assets/species.json") and not FileAccess.file_exists("res://nature_assets/species.json"): return
	if not is_instance_valid(field):
		field = (load("res://nature/scripts/nature_field.gd") as GDScript).new(); field.name = "NatureField"; get_tree().root.add_child.call_deferred(field)
	_key = "%s_%d" % [corner, get_instance_id()]
	field.tiles[_key] = {"c": corner, "p": plants}; field.set("_pos", Vector3.INF); set_process(true)
func _exit_tree() -> void:
	if _key != "" and is_instance_valid(field): field.remove_tile(_key)
## The first plant tile of the frame moves the field. The scene's origin is what the streamer took off this tile's position.
static var _frame := -1
func _process(_d: float) -> void:
	if _frame == Engine.get_process_frames(): return
	_frame = Engine.get_process_frames(); var c := get_viewport().get_camera_3d()
	if c == null: return
	if is_instance_valid(field) and field.is_inside_tree(): field.follow(c, Vector3(corner[0], corner[1], corner[2]) - global_position)
