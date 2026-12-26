extends Node
## Why the Porsche smeared now and then while driving: Godot forgets how a thing moved when ANY 3D node is freed (queue_free) in the same frame. The free, at the end
## of the scene's frame, makes the renderer take in all new positions early, still under the old frame's number; when it then draws, it takes them for old, sets
## "where it was" to "where it is" and leaves the thing out of the motion pass. For blur and upscaler the car then stood still in the world, that is, it raced past
## the camera, and was smeared and doubled. The streamed city frees something every few frames (tiles, plants, people), the more the faster we drive.
## The cure, only in such frames: just before drawing put the Porsche and the traffic back where they were, let the renderer take that in, then set them where they are.
## Then the numbers are right again. (Engine: RendererSceneCull::free, GeometryInstanceForwardClustered::set_transform and _fill_render_list, 4.8.)
const REACH := 90.0            # metres from the camera; farther cars move less than a pixel
const JUMP := 8.0              # a car that was put elsewhere has no path to blur along
var on := true
var main: Node3D
var mended := 0                # frames mended, for tests and reports
var _freed := false
var _now := {}                 # car -> [node, transform]
var _was := {}
var _parts := {}               # the Porsche's meshes: body, wheels and wing move on their own
var _parts_was := {}
var _ours: Array[Node] = []

func _ready() -> void:
	process_priority = 1000
	get_tree().node_removed.connect(func(n: Node) -> void: if n is VisualInstance3D: _freed = true)
	RenderingServer.frame_pre_draw.connect(_mend)

func _process(_d: float) -> void:
	_freed = false          # what was freed until here did no harm: the new positions had not been sent yet
	_was = _now; _now = {}; _parts_was = _parts; _parts = {}
	var car: Node3D = main.car
	if car == null: return
	if _ours.is_empty() or not is_instance_valid(_ours[0]): _ours = car.find_children("*", "MeshInstance3D", true, false)
	for m: MeshInstance3D in _ours: if m.is_visible_in_tree(): _parts[m] = m.global_transform
	for c: Node3D in main._traffic.values(): if c.position.distance_squared_to(car.position) < REACH * REACH: _now[c] = c.global_transform

func _mend() -> void:
	if not _freed or not on: return
	_freed = false; mended += 1
	var rs := RenderingServer; var rid: Array[RID] = []; var old: Array[Transform3D] = []; var new: Array[Transform3D] = []
	for m: Variant in _parts:
		if is_instance_valid(m) and _parts_was.has(m) and _parts[m].origin.distance_squared_to(_parts_was[m].origin) < JUMP * JUMP: rid.append(m.get_instance()); old.append(_parts_was[m]); new.append(_parts[m])
	for c: Variant in _now:
		if not is_instance_valid(c) or not _was.has(c) or _now[c].origin.distance_squared_to(_was[c].origin) > JUMP * JUMP: continue
		var back: Transform3D = _was[c] * (_now[c] as Transform3D).affine_inverse()
		for m: MeshInstance3D in _meshes(c): if m.is_visible_in_tree(): rid.append(m.get_instance()); new.append(m.global_transform); old.append(back * m.global_transform)
	for i in rid.size(): rs.instance_set_transform(rid[i], old[i])
	rs.free_rid(rs.instance_create())          # freeing any instance is what makes the renderer take the positions in
	for i in rid.size(): rs.instance_set_transform(rid[i], new[i])

func _meshes(c: Node3D) -> Array:
	if not c.has_meta("p992_meshes"): c.set_meta("p992_meshes", c.find_children("*", "MeshInstance3D", true, false))
	return c.get_meta("p992_meshes")
