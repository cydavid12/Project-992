class_name Wipers extends MultiMeshInstance3D
## Wipers of the other cars that work when it rains: two blades each on the nearest windscreens the camera can see, one draw call for all (24 triangles a blade).
## The windscreen is found in the car's own glass once per kind: the panes that look forward and up. The Porsche moves its own (vehicle/car.gd).
const REACH := 38.0; const MOST := 8
var _screens := {}; var _clock := 0.0; var shown := 0

func _init() -> void:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for q: Array in [[Vector3(0.0, 0.0, 0.012), Vector3(0.62, 0.016, 0.012)], [Vector3(0.30, 0.006, -0.002), Vector3(1.0, 0.011, 0.020)]]:          # the arm, and the blade under its tip; one long, x from the pivot
		var b := BoxMesh.new(); b.size = Vector3(q[1].x - q[0].x, q[1].y, q[1].z); st.append_from(b, 0, Transform3D(Basis(), Vector3((q[0].x + q[1].x) * 0.5, q[0].z, 0)))
	var m := StandardMaterial3D.new(); m.albedo_color = Color(0.02, 0.02, 0.022); m.roughness = 0.6; var mesh_ := st.commit(); mesh_.surface_set_material(0, m)
	multimesh = MultiMesh.new(); multimesh.transform_format = MultiMesh.TRANSFORM_3D; multimesh.mesh = mesh_; multimesh.instance_count = MOST * 2; multimesh.visible_instance_count = 0
	cast_shadow = SHADOW_CASTING_SETTING_OFF; gi_mode = GI_MODE_DISABLED; custom_aabb = AABB(Vector3.ONE * -1e5, Vector3.ONE * 2e5); visible = false

## Where the blades stand, 0 lying .. 1 upright: now and then in drizzle, always in rain, fast in a cloudburst.
static func swing(t: float, rain: float) -> float:
	var sweep := lerpf(1.35, 0.8, smoothstep(0.45, 0.9, rain)); var pause := lerpf(4.5, 0.0, smoothstep(0.08, 0.4, rain)); var u := fposmod(t, sweep + pause) / sweep
	return 0.5 - 0.5 * cos(minf(u, 1.0) * TAU)

func follow(main: Node, cam: Camera3D, w: Dictionary, delta: float) -> void:
	var rain := float(w.get("rain", 0.0)); _clock = fposmod(_clock + delta, 7200.0); var others: Variant = main.get("_traffic")
	if rain < 0.04 or not others is Dictionary: if visible: visible = false; shown = 0
	if rain < 0.04 or not others is Dictionary: return
	var e := cam.global_position; var f := -cam.global_basis.z; var near := []
	for c: Node3D in others.values():
		var to := c.global_position - e
		if c.visible and to.length() < REACH and to.dot(f) > 0.0 and (-c.global_basis.z).dot(to) < 0.0: near.append([to.length_squared(), c])       # only a car that shows us its front
	near.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0]); var n := 0
	for q: Array in near:
		if n >= MOST * 2: break
		var s := _screen(q[1])
		if s.is_empty(): continue
		var a := swing(_clock + float(absi(hash(q[1].get_instance_id())) % 700) * 0.01, rain); var long: float = minf(s.high * 0.86, s.half * 1.02)
		for k in 2:                                              # both sweep the same way, as on nearly every car
			var turn := lerpf(0.06, 1.62, a); var x: Vector3 = s.across * cos(turn) + s.up * sin(turn); var y: Vector3 = s.out; var z := x.cross(y)
			var at: Vector3 = s.base + s.across * (-s.half * 0.80 if k == 0 else s.half * 0.04) + s.out * 0.018 + s.up * 0.01
			multimesh.set_instance_transform(n, q[1].global_transform * Transform3D(Basis(x * long, y, z), at)); n += 1
	multimesh.visible_instance_count = n; shown = n; visible = n > 0

func _screen(c: Node3D) -> Dictionary:
	var now: Variant = c.get("_now")
	if not now is Dictionary or (now.get("parts", []) as Array).is_empty(): return {}
	var key: int = now.root.get_instance_id()
	if not _screens.has(key): _screens[key] = find((now.parts[0] as MeshInstance3D).mesh)
	return _screens[key]

## The windscreen of a car mesh (front to -Z): foot in the middle, directions, half width at the foot, height along the glass. Empty when there is none, as on a scooter.
static func find(mesh: Mesh) -> Dictionary:
	var low := Vector3(0, 1e9, 0); var top := Vector3(0, -1e9, 0); var half := 0.0; var out := Vector3.ZERO; var pts := PackedVector3Array()
	for i in mesh.get_surface_count():
		var m := mesh.surface_get_material(i)
		if m == null or not m.resource_name.begins_with("glass"): continue
		var a := mesh.surface_get_arrays(i); var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX] if a[Mesh.ARRAY_INDEX] else PackedInt32Array(range(v.size()))
		for t in range(0, ix.size(), 3):
			var p := v[ix[t]]; var q := v[ix[t + 1]]; var r := v[ix[t + 2]]; var g := (r - p).cross(q - p); var area := g.length()
			if area < 1e-6: continue
			g *= signf(g.y + 1e-9) / area      # whichever way the pane is wound
			if g.z > -0.22 or g.y < 0.12 or minf(p.y, minf(q.y, r.y)) < 0.72: continue            # lamp glass lies lower, side glass looks sideways, a rear window back
			out += g * area; pts.append_array([p, q, r])
	if pts.size() < 3 or out.length() < 0.15: return {}
	out = out.normalized(); out.x = 0.0; out = out.normalized()
	for p in pts: if absf(p.x) < 0.25: low = p if p.y < low.y else low; top = p if p.y > top.y else top
	if low.y > 1e8 or top.y - low.y < 0.2: return {}
	for p in pts: if p.y < lerpf(low.y, top.y, 0.35): half = maxf(half, absf(p.x))
	low.x = 0.0; var up := (Vector3(0, top.y, top.z) - low).normalized(); var across := Vector3.RIGHT; out = up.cross(across) * signf(up.cross(across).dot(out))
	return {"base": low, "up": up, "out": out, "across": across, "half": half, "high": (Vector3(0, top.y, top.z) - low).length()}
