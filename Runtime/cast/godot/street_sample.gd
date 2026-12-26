extends RefCounted
## A straight street of 320 m without a city, for the crowd's test and close looks: three walk lines on either side, standing places at the walls, benches.
const WALL := 11.6
static func write(dir: String) -> void:
	var walk := PackedFloat32Array(); var count := PackedInt32Array(); var spot := PackedFloat32Array(); var about := PackedFloat32Array(); var seat := PackedFloat32Array(); var turn := PackedFloat32Array(); var r := RandomNumberGenerator.new(); r.seed = 7
	for side: float in [-1.0, 1.0]:
		for off: float in [7.45, 8.35, 9.3]:
			count.append(161)
			for i in 161: walk.append_array([side * off, 0.15, 160.0 - i * 2.0])
		for i in 100: spot.append_array([side * (WALL - 0.6), 0.15, 158.0 - i * 3.2 + r.randf()]); about.append_array([PI * 0.5 * side, 1.0, r.randf()])
		for i in 8: seat.append_array([side * 6.9, 0.15, 150.0 - i * 40.0]); turn.append(PI * 0.5 * side)
	DirAccess.make_dir_recursive_absolute(dir); var all := {"walk_p": walk, "walk_n": count, "spot_p": spot, "spot_a": about, "seat_p": seat, "seat_yaw": turn}; var idx := {}; var data := PackedByteArray()
	for k: String in all: idx[k] = ["i4" if k == "walk_n" else "f4", data.size(), all[k].size()]; data.append_array(all[k].to_byte_array())
	var h := JSON.stringify({"meta": {}, "arrays": idx}).to_utf8_buffer(); var f := FileAccess.open(dir.path_join("cast.p9ca"), FileAccess.WRITE); f.store_buffer("P9CA".to_ascii_buffer()); f.store_32(h.size()); f.store_buffer(h); f.store_buffer(data); f.close()

static func ctx(z: float, eye: Vector3, hour: float, cut := false, rain := 0.0) -> Dictionary: return {"x": 0.0, "z": z, "fwd": Vector2(0, -1), "origin": [0.0, 0.0, 0.0], "eye": eye, "hour": hour, "rain": rain, "cut": cut, "crossings": [], "klass": "ocean", "pavement": {"crowd": 1.45, "groups": 0.62, "seats": 0.7, "bags": 0.5}}
