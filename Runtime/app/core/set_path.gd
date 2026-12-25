class_name SetPath extends RefCounted
## The set drive of a place as a ruler: kilometres, street names and the nearest point of it. `core` is the director's World (graph, path, ambient).
const REACH := 200.0          # --at farther than this from the drive is refused
var graph: Object
var edges := PackedInt32Array()
var turns: Array = []
var from := PackedFloat64Array()      # metres at which each road of the drive begins; the turn after it is part of the drive too
var length := 0.0
var streets: Array = []

static func of(core: Object) -> SetPath:
	if core == null or core.graph == null or core.path.is_empty(): return null
	var p := SetPath.new(); p.graph = core.graph; p.edges = core.path
	for i in p.edges.size(): p.turns.append(core.plan.get(Vector2i(p.edges[i], p.edges[(i + 1) % p.edges.size()]), -1))
	for d: Dictionary in core.ambient.drives.values():
		if PackedInt32Array(d.edges) == p.edges: p.streets = d.get("stretches", [])
	p._measure(); return p

## Roads and turns end to end, then stretched to the figures of the path file, whose maker measured along the drawn line.
func _measure() -> void:
	length = 0.0; from.clear()
	for i in edges.size(): from.append(length); length += graph.lane_len[lane(i)] + (graph.lane_len[graph.nl + turns[i]] if turns[i] >= 0 else 0.0)
	var mine := from.duplicate(); var whole := length
	for k in streets.size():
		var a := int(streets[k].first); var b := int(streets[k + 1].first) if k + 1 < streets.size() else edges.size(); var m0 := mine[a]; var m1 := mine[b] if b < edges.size() else whole
		for i in range(a, b): from[i] = float(streets[k].from_m) + (mine[i] - m0) * (float(streets[k].to_m) - float(streets[k].from_m)) / maxf(m1 - m0, 1.0)
	if not streets.is_empty(): length = float(streets[-1].to_m)

func lane(i: int) -> int: return graph.edge_lane0[edges[i]] + graph.edge_lanes[edges[i]] / 2

func _spot(i: int, s: float, off: float) -> Dictionary:
	var p: Vector3 = graph.pos(lane(i), s); return {"i": i, "edge": edges[i], "s": s, "x": p.x, "y": p.y, "z": p.z, "km": (from[i] + s) / 1000.0, "off": off}

## Point `km` along the drive. Inside a turn, or on a road too short to start on: the nearest place where the car can start.
func at_km(km: float) -> Dictionary:
	if length <= 0.0 or km < 0.0 or km * 1000.0 > length: return {}
	var best := {}; var gap := INF
	for i in edges.size():
		var l: float = graph.lane_len[lane(i)]
		if l < 14.0: continue
		var s := clampf(km * 1000.0 - from[i], 6.0, l - 6.0); var d := absf(from[i] + s - km * 1000.0)
		if d < gap: gap = d; best = _spot(i, s, d)
	return best

## Nearest place of the drive to a point, or {} when it is farther than `reach`.
func nearest(x: float, z: float, reach := REACH) -> Dictionary:
	var best := {}; var gap := reach
	for i in edges.size():
		var k := lane(i); var l: float = graph.lane_len[k]
		if l < 14.0: continue
		var n := maxi(int((l - 12.0) / 4.0), 1)
		for q in n + 1:
			var s := 6.0 + (l - 12.0) * q / n; var p: Vector3 = graph.pos(k, s); var d := Vector2(p.x - x, p.z - z).length()
			if d < gap: gap = d; best = _spot(i, s, d)
	return best

func street(km: float) -> String:
	var out := ""
	for q: Dictionary in streets: if float(q.from_m) <= km * 1000.0: out = String(q.street)
	return out

## Height of the car above the drawn road, metres: the nearest surface straight above or below it. NAN when nothing is drawn there.
static func gap(tile: Node3D, at: Vector3) -> float:
	var best := NAN
	for m: MeshInstance3D in tile.find_children("*", "MeshInstance3D", true, false):
		if not (String(m.name).begins_with("ground") or String(m.name).begins_with("bridge")) or m.mesh == null: continue
		var inv := m.global_transform.affine_inverse() if m.is_inside_tree() else m.transform.affine_inverse(); var t := m.mesh.generate_triangle_mesh()
		if t == null: continue
		var eye := inv * (at + Vector3.UP * 60.0)
		for k in 24:
			var hit := t.intersect_ray(eye, Vector3.DOWN)
			if hit.is_empty() or at.y - (m.global_transform * (hit.position as Vector3)).y > 60.0: break
			var d: float = at.y - (inv.affine_inverse() * (hit.position as Vector3)).y
			if is_nan(best) or absf(d) < absf(best): best = d
			eye = hit.position + Vector3.DOWN * 0.02
	return best
