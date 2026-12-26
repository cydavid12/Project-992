class_name StreetSignals extends RefCounted
## Traffic lights show what the director's drivers obey. Each mast near the car is tied once to the approach road it faces; then its lamp
## value (instance custom data r: 0 red, .25 amber, .5 green) follows four times a second. Group "p992_signals" is filled by the streamer.
const SHOW := [0.0, 0.25, 0.5, 0.5]
var _age := 1.0

## The rows of a mast come from the chip some pictures later (core/rows.gd); until then it shows what the tile was built with. The city's tiles call their furniture f_...
static func announce(tile: Node3D) -> void:
	for n: MultiMeshInstance3D in tile.find_children("st_signal_*", "MultiMeshInstance3D", true, false) + tile.find_children("f_signal_*", "MultiMeshInstance3D", true, false):
		if n.multimesh == null or not n.multimesh.use_custom_data or n.multimesh.instance_count == 0 or String(n.name).contains("signal_ped"): continue
		Rows.ask(n.multimesh, _come.bind(weakref(n)))

static func _come(rows: PackedFloat32Array, who: WeakRef) -> void:
	var n := who.get_ref() as MultiMeshInstance3D
	if n and rows.size() > 0: n.multimesh = Rows.own(n.multimesh, rows); n.add_to_group("p992_signals")

func update(director: Node, origin: PackedFloat64Array, tree: SceneTree, delta: float) -> void:
	_age += delta
	if _age < 0.25 or not director.has_method("signals"): return
	_age = 0.0; var roads: Array = director.signals(260.0)
	if roads.is_empty(): return
	var now := {}
	for r: Dictionary in roads: now[r.edge] = r
	for n: MultiMeshInstance3D in tree.get_nodes_in_group("p992_signals"):
		if not n.is_inside_tree(): continue
		var ties: PackedInt32Array = n.get_meta("ties", PackedInt32Array()); var mm := n.multimesh
		if ties.is_empty(): ties.resize(mm.instance_count); ties.fill(-1)
		for i in mm.instance_count:
			if ties[i] < 0: ties[i] = _facing(n.global_transform * mm.get_instance_transform(i), roads, origin)
			if not now.has(ties[i]): continue
			var c := mm.get_instance_custom_data(i); var v: float = SHOW[clampi(maxi(int(now[ties[i]].through), int(now[ties[i]].left) if int(now[ties[i]].through) < 0 else 0), 0, 3)]
			if not is_equal_approx(c.r, v): c.r = v; mm.set_instance_custom_data(i, c)
		n.set_meta("ties", ties)

## The road whose drivers look at this mast: it shows its -Z side to them, so they drive along its +Z.
func _facing(t: Transform3D, roads: Array, origin: PackedFloat64Array) -> int:
	var best := -1; var near := 45.0; var z := t.basis.z.normalized()
	for r: Dictionary in roads:
		var q: Vector3 = r.at; var d: Vector2 = r.dir; var gap := Vector2(t.origin.x + origin[0] - q.x, t.origin.z + origin[2] - q.z)
		if d.dot(Vector2(z.x, z.z)) < 0.7: continue
		var l := gap.length()
		if l < near: near = l; best = r.edge
	return best
