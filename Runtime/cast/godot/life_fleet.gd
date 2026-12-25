extends Node3D
## Draws up to SLOTS small creatures and craft in three draws (flying and swimming, standing on the street with a shadow, soft). put() each frame, then flush(). shaders/life_slots.gdshaderinc reads the list.
const SLOTS := 84
const LifeMesh = preload("res://cast/life_mesh.gd")
static var _cache := {}                 # models are made once
var _now := PackedVector4Array(); var _mats: Array[ShaderMaterial] = []; var _nodes: Array[MeshInstance3D] = []; var _odd := false; var tris := {}

## crew: [[kind, number of the model, "air" or "street"], ...], one entry per slot
func _init(crew: Array) -> void:
	assert(crew.size() <= SLOTS); _now.resize(SLOTS * 10); var hard := {"air": [], "street": []}; var soft := []
	for i in crew.size():
		var key := "%s/%d" % [crew[i][0], int(crew[i][1])]
		if not _cache.has(key): _cache[key] = [LifeMesh.make(crew[i][0], crew[i][1]), LifeMesh.soft(crew[i][0])]
		var q: Array = _cache[key]; tris[i] = q[0].tris() + q[1].tris()
		if q[0].tris() > 0: hard[crew[i][2]].append([i, q[0]])
		if q[1].tris() > 0: soft.append([i, q[1]])
	var body := load("res://cast/shaders/life.gdshader"); var mist := load("res://cast/shaders/life_soft.gdshader")
	for e: Array in [["air", hard.air, body], ["street", hard.street, body], ["soft", soft, mist]]:
		var n := MeshInstance3D.new(); n.name = e[0]; n.mesh = LifeMesh.fleet(e[1]); var m := ShaderMaterial.new(); m.shader = e[2]; n.material_override = m; n.custom_aabb = AABB(Vector3.ONE * -20000.0, Vector3.ONE * 40000.0); n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if e[0] == "street" else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.visible = false; add_child(n); _nodes.append(n); _mats.append(m)

func total() -> int:
	var n := 0
	for t: int in tris.values(): n += t
	return n

## moving: the four numbers of its parts; look: (tint, lights, clock, spare). fresh: it was not there before, so it has no past to blur from.
func put(i: int, at: Transform3D, moving := Vector4.ZERO, look := Vector4.ZERO, fresh := false) -> void:
	var b := at.basis; var o := at.origin; var l := [Vector4(b.x.x, b.y.x, b.z.x, o.x), Vector4(b.x.y, b.y.y, b.z.y, o.y), Vector4(b.x.z, b.y.z, b.z.z, o.z), moving, look]
	var here := (420 if not _odd else 0) + i * 5; var there := (0 if not _odd else 420) + i * 5            # flush() turns _odd round: this frame's list is the one that is shown next
	for k in 5:
		_now[here + k] = l[k]
		if fresh: _now[there + k] = l[k]

func drop(i: int) -> void:
	for k in 5: _now[i * 5 + k] = Vector4.ZERO; _now[420 + i * 5 + k] = Vector4.ZERO

func flush(which: Array) -> void:           # which: slots in use
	_odd = not _odd
	for m in _mats: m.set_shader_parameter("slots", _now)
	for k in 3: _nodes[k].position.x = 1000.0 if _odd else 0.0; _nodes[k].visible = not which.is_empty() and _nodes[k].mesh != null
