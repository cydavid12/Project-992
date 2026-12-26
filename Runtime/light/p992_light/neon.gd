class_name P992Neon
extends Node3D
## The coloured light of hotel fronts on what stands before them: pavement, road, people and the paint of cars. The fronts themselves glow by their own shader
## (facades, instance value "flood"), which lights nothing else. Here the few fronts nearest to the car each get one lamp without a shadow over their pavement.
## Cost: at most `most` lamps, each pixel within REACH of one pays for it. Off: most = 0.
const REACH := 13.0
const CANDELA := 170.0               # a front with a few metres of tube and its floods, seen from the street
var most := 3
var far := 46.0                      # metres from the car: fades in from here, full at 0.6 of it
var _fronts: Array = []              # [building node, place of its lamp in the node's space, colour, strength]
var _pool: Array[OmniLight3D] = []

## Finds the fronts of a tile that has just arrived.
func adopt(tile: Node) -> void:
	for n: Node in tile.find_children("fx_*", "Node3D", true, false):
		var b := n.get_node_or_null("b") as MeshInstance3D
		if b == null or b.mesh == null: continue
		var f: Variant = b.get_instance_shader_parameter("flood"); var g: Variant = b.get_instance_shader_parameter("flood_geo")
		if not f is Vector4 or f.w < 0.05: continue
		var top := maxf(maxf(f.x, f.y), maxf(f.z, 0.01)); var box := b.mesh.get_aabb()
		_fronts.append([b, Vector3(box.get_center().x, maxf(g.x if g is Vector4 else 3.6, 3.4) + 0.8, maxf(box.end.z, box.position.z + 4.0)), Color(f.x / top, f.y / top, f.z / top).linear_to_srgb(), minf(f.w, 1.2)])

func update(car: Vector3, level: float, rig: P992Light) -> void:
	var near := []
	if level > 0.02 and most > 0:
		_fronts = _fronts.filter(func(q: Array) -> bool: return is_instance_valid(q[0]))
		for q: Array in _fronts:
			var b: Node3D = q[0]
			if not b.is_visible_in_tree(): continue
			var p := b.global_transform * (q[1] as Vector3); var d := p.distance_to(car)
			if d < far and not near.any(func(o: Array) -> bool: return o[1].distance_squared_to(p) < 4.0): near.append([d, p, q])      # the same front again at another level of detail
		near.sort_custom(func(x: Array, y: Array) -> bool: return x[0] < y[0])
	while _pool.size() < mini(most, near.size()):
		var l := OmniLight3D.new(); l.omni_range = REACH; l.omni_attenuation = 2.0; l.light_specular = 0.6; l.shadow_enabled = false; l.light_volumetric_fog_energy = 0.0; add_child(l); _pool.append(l)
	var end := minf(far, near[most][0]) if near.size() > most else far      # the first front without a lamp: the others are dark by there, so none jumps
	for i in _pool.size():
		var l := _pool[i]; l.visible = i < mini(most, near.size())
		if not l.visible: continue
		l.global_position = near[i][1]; l.light_color = near[i][2][2]
		rig.set_candela(l, CANDELA * near[i][2][3] * level * smoothstep(end, end * 0.6, near[i][0]))
