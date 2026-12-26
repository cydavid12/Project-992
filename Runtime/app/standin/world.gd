class_name StandinWorld extends RefCounted
## STAND-IN for Runtime/worldgen: an endless plain causeway, built in memory on worker threads. Not finished content.
var info := {"slug": "standin"}
var tile_size := 256.0
var _jobs := {}
var _mats := {}
const LODS := [{"max_distance": 500.0, "bytes": 400000}, {"max_distance": 2500.0, "bytes": 60000}]

func _init() -> void:
	for kv: Array in [["road", Color(0.055, 0.055, 0.058), 0.82], ["paint", Color(0.62, 0.61, 0.56), 0.6], ["ground", Color(0.20, 0.19, 0.13), 0.95], ["kerb", Color(0.38, 0.37, 0.35), 0.85], ["wall", Color(0.6, 0.56, 0.5), 0.8]]:
		var m := StandardMaterial3D.new(); m.albedo_color = (kv[1] as Color).linear_to_srgb(); m.roughness = kv[2]; _mats[kv[0]] = m

static func centre(z: float) -> float: return 60.0 * sin(z / 420.0) + 22.0 * sin(z / 171.0)
static func height(z: float) -> float: return 3.0 + 2.5 * sin(z / 310.0)
static func slope(z: float) -> float: return 60.0 / 420.0 * cos(z / 420.0) + 22.0 / 171.0 * cos(z / 171.0)

func wanted(x: float, z: float, r: float) -> Array[Vector2i]:
	var out: Array[Vector2i] = []
	for j in range(floori((z - r) / tile_size), floori((z + r) / tile_size) + 1):
		for i in range(maxi(-1, floori((x - r) / tile_size)), mini(1, floori((x + r) / tile_size)) + 1): out.append(Vector2i(i, j))
	return out

func lods(_t: Vector2i) -> Array: return LODS

func begin(t: Vector2i, lod: int) -> bool:
	var box := []
	_jobs[t] = [WorkerThreadPool.add_task(func() -> void: box.append(_build(t, lod))), box]; return true
func poll(t: Vector2i, _lod: int) -> int: return 1 if WorkerThreadPool.is_task_completed(_jobs[t][0]) else 0
func take(t: Vector2i, _lod: int) -> Node3D:
	WorkerThreadPool.wait_for_task_completion(_jobs[t][0]); var n: Node3D = _jobs[t][1][0]; _jobs.erase(t); return n

func forget(t: Vector2i, lod: int) -> void: if _jobs.has(t): take(t, lod).free()      # as WorldSource: the place changes while this tile is still being made

func _strip(st: SurfaceTool, z0: float, z1: float, n: int, a: float, b: float, lift: float, clip: Vector2) -> void:
	for i in n:
		var p := lerpf(z0, z1, float(i) / n); var q := lerpf(z0, z1, float(i + 1) / n)
		if centre((p + q) * 0.5) < clip.x or centre((p + q) * 0.5) >= clip.y: continue
		var v := [Vector3(centre(p) + a, height(p) + lift, p), Vector3(centre(p) + b, height(p) + lift, p), Vector3(centre(q) + b, height(q) + lift, q), Vector3(centre(q) + a, height(q) + lift, q)]
		for k: int in [0, 1, 2, 0, 2, 3]:
			st.set_normal(Vector3.UP); st.set_uv(Vector2(v[k].x - clip.x, v[k].z - z0)); st.add_vertex(v[k] - Vector3(clip.x, 0.0, z0))

func _build(t: Vector2i, lod: int) -> Node3D:
	var root := Node3D.new(); root.name = "tile_%d_%d" % [t.x, t.y]
	var z0 := t.y * tile_size; var z1 := z0 + tile_size; var n := 32 if lod == 0 else 8
	var clip := Vector2(t.x * tile_size, (t.x + 1) * tile_size)
	var parts := [["ground", -30.0, 240.0, -0.12], ["road", -7.6, 7.6, 0.0], ["kerb", 7.6, 9.8, 0.12], ["kerb", -8.4, -7.6, 0.3]]
	if lod == 0: parts += [["paint", -7.15, -7.0, 0.012], ["paint", 7.0, 7.15, 0.012], ["paint", -0.22, -0.08, 0.012], ["paint", 0.08, 0.22, 0.012]]
	for p: Array in parts:
		var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); _strip(st, z0, z1, n, p[1], p[2], p[3], clip); st.set_material(_mats[p[0]])
		var mesh := st.commit()
		if mesh.get_surface_count() == 0: continue
		var m := MeshInstance3D.new(); m.mesh = mesh; root.add_child(m)
	var rng := RandomNumberGenerator.new(); rng.seed = hash(t)
	for k in 7:
		var z := z0 + (k + 0.5) * tile_size / 7.0; var x := centre(z) + 34.0 + rng.randf() * 30.0
		if x < clip.x or x >= clip.y: continue
		var b := BoxMesh.new(); b.size = Vector3(18 + rng.randf() * 10, 8 + rng.randf() * rng.randf() * 60, 16 + rng.randf() * 12); b.material = _mats.wall
		var m := MeshInstance3D.new(); m.mesh = b; m.position = Vector3(x - clip.x, height(z) + b.size.y * 0.5 - 0.2, z - z0); root.add_child(m)
	return root
