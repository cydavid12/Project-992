class_name CrashParts extends RefCounted
## Things that lie or stand about at an accident, made here: crumbs, sparks, rubber on the road, a torn-off bumper, cones, light bar, recovery lorry, boxes.

static func _solid(c: Color, rough := 0.7, metal := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = c.linear_to_srgb(); m.roughness = rough; m.metallic = metal; return m

static var _chip: ArrayMesh
static func chip() -> ArrayMesh:
	if _chip: return _chip
	var s := SurfaceTool.new(); s.begin(Mesh.PRIMITIVE_TRIANGLES); s.set_smooth_group(-1); var q := [Vector3(-0.5, -0.1, -0.42), Vector3(0.55, -0.06, -0.3), Vector3(0.1, -0.08, 0.5), Vector3(0.02, 0.22, 0.0)]
	for f: Array in [[0, 1, 2], [0, 3, 1], [1, 3, 2], [2, 3, 0]]: for i: int in f: s.add_vertex(q[i])
	s.generate_normals(); _chip = s.commit(); return _chip

## rows: [[place, velocity, birth, colour, height, size]]
static func bits(rows: Array, sparks := false) -> MultiMeshInstance3D:
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_colors = true; mm.use_custom_data = true
	if sparks: var q := QuadMesh.new(); q.size = Vector2.ONE; mm.mesh = q
	else: mm.mesh = chip()
	mm.instance_count = rows.size(); var k := 0
	for r: Array in rows:
		var b := Basis.from_euler(Vector3(k * 1.7, k * 2.9, k * 0.7)) * Basis.from_scale(Vector3.ONE * float(r[5])) if not sparks else Basis(); mm.set_instance_transform(k, Transform3D(b, r[0])); var v: Vector3 = r[1]; mm.set_instance_custom_data(k, Color(v.x, v.y, v.z, r[2])); var c: Color = r[3]; mm.set_instance_color(k, Color(c.r, c.g, c.b, float(r[4]) * 0.5)); k += 1
	var n := MultiMeshInstance3D.new(); n.multimesh = mm; var m := ShaderMaterial.new(); m.shader = load("res://cast/shaders/crash_spark.gdshader" if sparks else "res://cast/shaders/crash_bits.gdshader"); n.material_override = m; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.custom_aabb = AABB(Vector3(-120, -30, -120), Vector3(240, 60, 240)); n.visibility_range_end = 220.0; return n

## Rubber strips of a course and the puddle under a broken radiator. at: Callable(x, z) -> place relative to the node.
static func marks(plan: CrashPlan, at: Callable) -> MeshInstance3D:
	var s := SurfaceTool.new(); s.begin(Mesh.PRIMITIVE_TRIANGLES); var n := 0; var step := 2
	for i in plan.cars.size():
		var c := plan.cars[i]; var tr := c.track; var W := CrashPlan.WIDTH; var big := c.hw * 0.8
		for wheel in 4:
			var arm := (c.axle if wheel < 2 else -c.axle); var out := big if wheel % 2 else -big; var wide := 0.105 if c.m < 5000.0 else 0.17; var last := Vector3.INF; var lr := Vector3.ZERO; var la := 0.0; var run := 0.0
			for k in range(0, plan.samples(), step):
				var o := k * W; var yaw := tr[o + 2]; var slip := tr[o + 8 if wheel < 2 else o + 9]; var a := clampf((slip - 0.7) / 9.0, 0.0, 1.0); a = sqrt(a) * 0.86
				var x := tr[o] - sin(yaw) * arm + cos(yaw) * out; var z := tr[o + 1] - cos(yaw) * arm - sin(yaw) * out; var p: Vector3 = at.call(x, z) + Vector3(0, 0.012, 0)
				if last != Vector3.INF:
					var d := p - last; var l := d.length()
					if l < 0.02 and k + step < plan.samples(): continue
					var r := Vector3(-d.z, 0, d.x).normalized() * wide if l > 0.02 else lr
					if lr == Vector3.ZERO: lr = r
					if a > 0.02 or la > 0.02:
						var when := (k / CrashPlan.RATE) / 64.0
						for v: Array in [[last - lr, 0.0, run, la], [last + lr, 1.0, run, la], [p + r, 1.0, run + l, a], [last - lr, 0.0, run, la], [p + r, 1.0, run + l, a], [p - r, 0.0, run + l, a]]: s.set_color(Color(when, v[3], 0)); s.set_uv(Vector2(v[1], v[2])); s.set_uv2(Vector2.ZERO); s.add_vertex(v[0]); n += 1
					lr = r; run += l
				last = p; la = a
		for e: Dictionary in c.dents:
			if e.d < 0.17 or e.z > 0.0 or c.m > 5000.0: continue                    # the radiator is in front
			var q := plan.at(i, plan.seconds()); var k := cos(q[2]); var sn := sin(q[2]); var lx := float(e.x) * 0.4; var lz := -c.hl * 0.72; var mid := Vector2(q[0] + lx * k + lz * sn, q[1] - lx * sn + lz * k); var R := 0.55 + float(e.d) * 1.5
			for v: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, -1), Vector2(1, 1), Vector2(-1, 1)]: s.set_color(Color(maxf(plan.rest, 0.0) / 64.0, 0.85, 0)); s.set_uv(v * 1.35); s.set_uv2(Vector2(1, 0)); s.add_vertex(at.call(mid.x + v.x * R * 1.35, mid.y + v.y * R * 1.35) + Vector3(0, 0.014, 0)); n += 1
			break
	var m := MeshInstance3D.new()
	if n > 0: s.generate_normals(); m.mesh = s.commit()
	var mat := ShaderMaterial.new(); mat.shader = load("res://cast/shaders/crash_mark.gdshader"); m.material_override = mat; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; m.visibility_range_end = 260.0; return m

## A bumper cover: a thin bent shell in the car's paint, black inside.
static func bumper(paint: Color, wide := 1.72) -> MeshInstance3D:
	var s := SurfaceTool.new(); s.begin(Mesh.PRIMITIVE_TRIANGLES); var prof := [Vector2(0.02, 0.0), Vector2(-0.05, 0.06), Vector2(-0.09, 0.16), Vector2(-0.085, 0.27), Vector2(-0.02, 0.36), Vector2(0.05, 0.40)]; var n := 14; var pts := []
	for i in n + 1:
		var u := i / float(n) * 2.0 - 1.0; var x := wide * 0.5 * u; var back := pow(absf(u), 5.0) * 0.42 + (0.05 * sin(u * 7.0)); var row := []
		for q: Vector2 in prof: row.append(Vector3(x * (1.0 - 0.02 * absf(q.x)), q.y * (1.0 - 0.25 * pow(absf(u), 4.0)) + 0.03 * sin(u * 3.0 + 1.0), q.x + back))
		pts.append(row)
	for i in n:
		for j in prof.size() - 1: for q: Vector3 in [pts[i][j], pts[i + 1][j + 1], pts[i + 1][j], pts[i][j], pts[i][j + 1], pts[i + 1][j + 1]]: s.add_vertex(q)
	s.index(); s.generate_normals(); var mesh := s.commit(); var m := MeshInstance3D.new(); m.mesh = mesh; var a := _solid(paint, 0.32); a.clearcoat_enabled = true; a.clearcoat = 0.8; a.cull_mode = BaseMaterial3D.CULL_BACK; m.material_override = a
	var inner := MeshInstance3D.new(); inner.mesh = mesh; var b := _solid(Color(0.012, 0.012, 0.013), 0.8); b.cull_mode = BaseMaterial3D.CULL_FRONT; inner.material_override = b; inner.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.add_child(inner); return m

static func _lathe(prof: Array, seg := 14) -> ArrayMesh:       # [radius, height] from below
	var s := SurfaceTool.new(); s.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in seg:
		var a := TAU * i / seg; var b := TAU * (i + 1) / seg
		for j in prof.size() - 1:
			var p: Array = prof[j]; var q: Array = prof[j + 1]; var A := Vector3(cos(a) * p[0], p[1], sin(a) * p[0]); var B := Vector3(cos(b) * p[0], p[1], sin(b) * p[0]); var C := Vector3(cos(b) * q[0], q[1], sin(b) * q[0]); var D := Vector3(cos(a) * q[0], q[1], sin(a) * q[0])
			for v: Vector3 in [A, C, B, A, D, C]: s.add_vertex(v)
	s.index(); s.generate_normals(); return s.commit()

## Traffic cones 0.71 m high with two white collars; one draw call for all of them and one for their feet.
static func cones(places: PackedVector3Array) -> Node3D:
	var n := Node3D.new(); var sh := ShaderMaterial.new(); sh.shader = Shader.new(); sh.shader.code = "shader_type spatial; varying float y; void vertex() { y = VERTEX.y; } void fragment() { float w = step(0.38, y) * step(y, 0.53) + step(0.58, y) * step(y, 0.68); ALBEDO = mix(vec3(0.62, 0.085, 0.008), vec3(0.62), w) * (0.75 + 0.25 * smoothstep(0.0, 0.3, y)); ROUGHNESS = mix(0.55, 0.35, w); }"
	var box := BoxMesh.new(); box.size = Vector3(0.37, 0.035, 0.37)
	for q: Array in [[_lathe([[0.135, 0.03], [0.122, 0.06], [0.03, 0.70], [0.022, 0.71], [0.0, 0.71]]), sh], [box, _solid(Color(0.012, 0.012, 0.012), 0.85)]]:
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = q[0]; mm.instance_count = places.size()
		for i in places.size(): mm.set_instance_transform(i, Transform3D(Basis.from_euler(Vector3(0, i * 1.3, 0)), places[i] + Vector3(0, 0.018 if q[0] is BoxMesh else 0.0, 0)))
		var m := MultiMeshInstance3D.new(); m.multimesh = mm; m.material_override = q[1]; m.visibility_range_end = 260.0; n.add_child(m)
	return n

## Light bar 1.12 m wide with a lamp that throws its colour on the road. Returns the bar; run() moves it.
static func bar(amber: bool) -> MeshInstance3D:
	var m := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = Vector3(1.12, 0.10, 0.28); m.mesh = b; var s := ShaderMaterial.new(); s.shader = load("res://cast/shaders/crash_bar.gdshader"); s.set_shader_parameter("amber", 1.0 if amber else 0.0); m.material_override = s; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var l := OmniLight3D.new(); l.name = "Lamp"; l.omni_range = 24.0; l.light_specular = 0.5; l.position.y = 0.35; l.visible = false; m.add_child(l); m.set_meta("amber", amber); return m

static func flash(m: MeshInstance3D, now: float, night: float, far: float) -> void:
	(m.material_override as ShaderMaterial).set_shader_parameter("now", now); (m.material_override as ShaderMaterial).set_shader_parameter("gain", lerpf(5200.0, 700.0, night)); var l: OmniLight3D = m.get_node("Lamp"); var a := fposmod(now * 2.3, 0.5); var on := a < 0.10 or a > 0.16 and a < 0.26; var red := fposmod(now * 2.3, 1.0) < 0.5
	l.visible = night > 0.15 and on and far < 110.0; l.light_color = Color(1.0, 0.45, 0.05) if m.get_meta("amber") else Color(1.0, 0.06, 0.04) if red else Color(0.08, 0.22, 1.0); l.light_intensity_lumens = 9000.0

## A recovery lorry from the box lorry of the traffic: the box is taken off, a steel deck with a headboard, rails and wheel stops takes its place. The deck is a child "Deck" that tilts about its rear end.
static func strip(mesh: Mesh, behind: float, above: float) -> Mesh:
	var key := "flat_%d_%d" % [int(behind * 100.0), int(above * 100.0)]
	if mesh.has_meta(key): return mesh.get_meta(key)
	var out := ArrayMesh.new()
	for i in mesh.get_surface_count():
		var a := mesh.surface_get_arrays(i); var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]; var keep := PackedInt32Array()
		for t in range(0, ix.size(), 3):
			var m := (v[ix[t]] + v[ix[t + 1]] + v[ix[t + 2]]) / 3.0; var top := maxf(v[ix[t]].y, maxf(v[ix[t + 1]].y, v[ix[t + 2]].y))
			if not (m.z > behind and top > above): keep.append(ix[t]); keep.append(ix[t + 1]); keep.append(ix[t + 2])
		if keep.is_empty(): continue
		a[Mesh.ARRAY_INDEX] = keep; out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, mesh.surface_get_format(i) & (Mesh.ARRAY_FLAG_USE_8_BONE_WEIGHTS - 1)); out.surface_set_material(out.get_surface_count() - 1, mesh.surface_get_material(i))
	mesh.set_meta(key, out); return out

static func deck(long: float, wide: float) -> Node3D:
	var n := Node3D.new(); n.name = "Deck"; var s := SurfaceTool.new(); s.begin(Mesh.PRIMITIVE_TRIANGLES); var box := func(at: Vector3, size: Vector3) -> void: var b := BoxMesh.new(); b.size = size; s.append_from(b, 0, Transform3D(Basis(), at))
	box.call(Vector3(0, -0.05, -long * 0.5), Vector3(wide, 0.09, long))
	for x: float in [-1.0, 1.0]:
		box.call(Vector3(x * (wide * 0.5 + 0.03), -0.02, -long * 0.5), Vector3(0.07, 0.17, long)); box.call(Vector3(x * wide * 0.44, 0.45, -long + 0.05), Vector3(0.07, 0.95, 0.07))
		for k in 5: box.call(Vector3(x * (wide * 0.5 + 0.075), -0.03, -long * (0.12 + k * 0.19)), Vector3(0.03, 0.09, 0.28))
	for y: float in [0.25, 0.55, 0.9]: box.call(Vector3(0, y, -long + 0.05), Vector3(wide * 0.88, 0.06, 0.05))
	box.call(Vector3(0, 0.13, -long + 0.32), Vector3(0.55, 0.24, 0.3)); box.call(Vector3(0, -0.14, -0.10), Vector3(wide * 0.95, 0.12, 0.10)); var m := MeshInstance3D.new(); m.mesh = s.commit(); m.material_override = _solid(Color(0.13, 0.135, 0.14), 0.5, 0.75); n.add_child(m)
	var lines := SurfaceTool.new(); lines.begin(Mesh.PRIMITIVE_TRIANGLES)
	for x: float in [-0.62, 0.62]: var b := BoxMesh.new(); b.size = Vector3(0.45, 0.012, long * 0.96); lines.append_from(b, 0, Transform3D(Basis(), Vector3(x, 0.0, -long * 0.5)))
	var w := MeshInstance3D.new(); w.mesh = lines.commit(); w.material_override = _solid(Color(0.055, 0.055, 0.06), 0.85, 0.3); n.add_child(w); return n

## Cartons off a lorry. place(i, t) is worked out, not simulated: thrown with the lorry's speed, one bounce, tumbling by quarter turns, sliding to rest.
class Boxes extends MultiMeshInstance3D:
	var rows := []; var done := false
	func _init(n: int, seed_: int, v: float) -> void:
		var r := RandomNumberGenerator.new(); r.seed = seed_; multimesh = MultiMesh.new(); multimesh.transform_format = MultiMesh.TRANSFORM_3D; multimesh.use_colors = true; var b := BoxMesh.new(); b.size = Vector3.ONE; multimesh.mesh = b; multimesh.instance_count = n; var s := ShaderMaterial.new(); s.shader = Shader.new()
		s.shader.code = "shader_type spatial; varying vec3 p; varying vec3 c; varying vec3 q; float h(vec2 a) { return fract(sin(dot(a, vec2(12.99, 78.23))) * 43758.5); } void vertex() { p = VERTEX; q = NORMAL; c = COLOR.rgb; } void fragment() { vec2 u = abs(q.y) > 0.5 ? p.xz : abs(q.x) > 0.5 ? p.zy : p.xy; float e = max(abs(u.x), abs(u.y)); float tape = step(abs(u.x), 0.055) * step(0.5, abs(q.y)) + step(abs(u.x), 0.055) * step(0.36, u.y) * step(abs(q.y), 0.5); vec3 a = c * (0.9 + 0.12 * h(floor(u * vec2(3.0, 90.0)))) * (1.0 - 0.35 * smoothstep(0.44, 0.5, e)); float label = step(abs(u.x - 0.2), 0.16) * step(abs(u.y + 0.1), 0.11) * step(0.5, abs(q.z)); a = mix(a, vec3(0.42, 0.33, 0.19), tape * 0.6); a = mix(a, vec3(0.6), label); ALBEDO = a; ROUGHNESS = 0.88; }"
		material_override = s; custom_aabb = AABB(Vector3(-60, -10, -120), Vector3(120, 30, 240))
		for i in n:
			var size := Vector3(r.randf_range(0.38, 0.62), r.randf_range(0.30, 0.52), r.randf_range(0.42, 0.70)); var after := i * 0.075 + r.randf() * 0.06; rows.append({"size": size, "t": after, "h": r.randf_range(0.95, 2.1), "v": Vector3(r.randf_range(-0.9, 0.9), r.randf_range(-0.2, 1.0), -v * r.randf_range(0.80, 0.97)), "x": r.randf_range(-0.75, 0.75), "yaw": r.randf_range(-0.5, 0.5), "turns": r.randi_range(1, 5), "spin": r.randf_range(-1.6, 1.6)}); var k := r.randf_range(0.8, 1.1); multimesh.set_instance_color(i, Color(0.36 * k, 0.235 * k, 0.125 * k)); multimesh.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * 0.0001), Vector3(0, -20, 0)))
	## at: Callable(x, z) -> place relative to this node. x0, z0: tail of the lorry when the load goes; it moves on with v.
	func run(t: float, x0: float, z0: float, v: float, at: Callable, turn: float) -> void:
		if done: return
		var all := true
		for i in rows.size():
			var q: Dictionary = rows[i]; var u: float = t - q.t
			if u < 0.0: all = false; continue
			var vel: Vector3 = q.v; var rest_h: float = (q.size.y if q.turns % 2 == 0 else q.size.z) * 0.5; var h0: float = q.h; var g := 9.81; var t1 := (vel.y + sqrt(vel.y * vel.y + 2.0 * g * maxf(h0 - rest_h, 0.0))) / g; var v1 := g * t1 - vel.y; var t2 := 0.5 * v1 / g; var y := h0 + vel.y * u - 0.5 * g * u * u if u < t1 else rest_h + maxf(0.0, 0.25 * v1 * (u - t1) - 0.5 * g * (u - t1) * (u - t1)); var b := maxf(u - t1, 0.0); var stop := 0.8 / 5.2; var fly := minf(u, t1); var k := minf(b, absf(vel.z) * stop); var kx := minf(b, absf(vel.x) * stop); var go := fly * absf(vel.z) + 0.8 * absf(vel.z) * k - 2.6 * k * k; var goal := t1 * absf(vel.z) + 0.8 * absf(vel.z) * absf(vel.z) * stop - 2.6 * pow(absf(vel.z) * stop, 2.0)
			var x: float = x0 + q.x + signf(vel.x) * (fly * absf(vel.x) + 0.8 * absf(vel.x) * kx - 2.6 * kx * kx); var part := clampf(go / maxf(goal, 0.01), 0.0, 1.0); var z: float = z0 - v * float(q.t) - go; var tum: float = -part * PI * 0.5 * q.turns; var lift := 0.0 if u < t1 else absf(sin(tum * 2.0)) * 0.12 * (1.0 - part)
			var p: Vector3 = at.call(x, z); multimesh.set_instance_transform(i, Transform3D(Basis(Vector3.UP, turn + q.yaw + q.spin * part) * Basis(Vector3.RIGHT, tum) * Basis.from_scale(q.size), p + Vector3(0, y + lift, 0)))
			if part < 1.0 or u < t1 + t2: all = false
		done = all
