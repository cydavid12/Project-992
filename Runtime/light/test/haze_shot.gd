extends SceneTree
## Distance ladder for the air. key=value: out=/dir size=1280x720 q=test fov=50 place=miami shots="name,utc,json weather;name,..."
## Road, bay and posts near; dark and pale towers 0.15 to 14 km away; at night windows and lamps. One start, many shots. With numbers=1 it also prints what is left of the contrast of the towers.
const FAR := [150.0, 400.0, 900.0, 1800.0, 3200.0, 5500.0, 9000.0, 14000.0]
var o := {"out": "/tmp", "size": "1280x720", "q": "test", "fov": "50", "heading": "270", "shots": "noon,2026-12-25T18:00:00,{}", "frames": "10", "grade": "1"}
var rig: P992AppRig
var cam := Camera3D.new()
var lit: Array[ShaderMaterial] = []
func box(at: Vector3, size: Vector3, col: Color, windows := false, rough := 0.7) -> void:
	var m := MeshInstance3D.new(); m.mesh = BoxMesh.new(); m.mesh.size = size; m.position = at + Vector3.UP * size.y * 0.5
	if windows:
		var s := ShaderMaterial.new(); s.shader = win; s.set_shader_parameter("col", Vector3(col.r, col.g, col.b)); s.set_shader_parameter("seed", at.x * 0.013 + at.z * 0.007); m.material_override = s; lit.append(s)
	else:
		var s := StandardMaterial3D.new(); s.albedo_color = col.linear_to_srgb(); s.roughness = rough; m.material_override = s
	root.add_child(m)
var win := Shader.new()
func _init() -> void:
	for a in OS.get_cmdline_user_args(): var kv := a.split("=", true, 1); o[kv[0]] = kv[1]
	var wh: PackedStringArray = o.size.split("x"); root.size = Vector2i(int(wh[0]), int(wh[1]))
	win.code = """shader_type spatial; uniform vec3 col; uniform float seed; uniform float glow = 0.0; varying vec3 w; varying vec3 nn;
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; nn = abs(NORMAL); }
void fragment() { vec2 q = (nn.x > 0.5 ? w.zy : w.xy) / vec2(3.4, 3.6); vec2 c = floor(q), f = fract(q); float px = max(fwidth(q.x), fwidth(q.y));
	float g = nn.y > 0.5 ? 0.0 : mix(step(0.12, f.x) * step(0.25, f.y), 0.66, smoothstep(0.4, 1.2, px)); float r = fract(sin(dot(c + seed, vec2(12.9898, 78.233))) * 43758.5);
	ALBEDO = mix(col, vec3(0.03, 0.04, 0.045), g); ROUGHNESS = mix(0.8, 0.12, g); EMISSION = g * glow * mix(step(0.62, r), 0.38, smoothstep(0.4, 1.2, px)) * mix(vec3(1.0, 0.62, 0.3), vec3(0.8, 0.9, 1.0), step(0.7, fract(r * 7.0))); }"""
	var bay := MeshInstance3D.new(); bay.mesh = PlaneMesh.new(); bay.mesh.size = Vector2(60000, 60000); bay.position.y = -1.6
	var bm := StandardMaterial3D.new(); bm.albedo_color = Color(0.05, 0.12, 0.13); bm.roughness = 0.25; bay.material_override = bm; root.add_child(bay)
	box(Vector3(0, -0.5, -4900), Vector3(22, 0.5, 10000), Color(0.11, 0.108, 0.10), false, 0.9)
	for i in 260: box(Vector3(0, 0.0, -8.0 - i * 12.0), Vector3(0.15, 0.012, 3.0), Color(0.7, 0.7, 0.68))
	for i in 60:
		for s in [-1.0, 1.0]: box(Vector3(s * 12.0, 0.0, -14.0 - i * 45.0), Vector3(0.2, 10.0, 0.2), Color(0.3, 0.3, 0.3))
	for s in [-1.0, 1.0]: box(Vector3(s * 10.8, 0.0, -4900), Vector3(0.4, 0.85, 10000), Color(0.4, 0.39, 0.36))
	box(Vector3(-1.0, 0.1, -7.5), Vector3(1.9, 1.2, 4.4), Color(0.02, 0.02, 0.022), false, 0.3)   # something black and near: haze must not lift it
	for i in FAR.size():
		var d: float = FAR[i]
		for k in 3:   # green walls for trees, a dark tower and a pale one at every distance, side by side
			var side := -1.0 if k == 0 else 1.0
			var x: float = side * (d * (0.10 + 0.055 * i / 2.0) + 16.0)
			box(Vector3(x + (0.0 if k < 2 else d * 0.055), 0, -d), Vector3(maxf(d * 0.045, 9.0), minf(d * 0.12 + 14.0, 260.0), 24.0), Color(0.05, 0.06, 0.07) if k < 2 else Color(0.62, 0.6, 0.55), true)
		for k in 14: box(Vector3((k - 7) * d * 0.09 + (20.0 if k >= 7 else -20.0), 0, -d - 20.0), Vector3(d * 0.08, 7.0 + 3.0 * sin(k * 2.4 + i), 8.0), Color(0.05, 0.085, 0.025))
	cam.position = Vector3(1.5, 2.6, 0); cam.fov = float(o.fov); cam.far = 60000.0; cam.near = 0.15
	var pivot := Node3D.new(); root.add_child(pivot); pivot.add_child(cam); cam.make_current(); cam.rotation_degrees.x = 3.0
	rig = P992AppRig.new(); rig.quality = o.q; root.add_child(rig)
	run.call_deferred()
func run() -> void:
	var turn := deg_to_rad(float(o.heading))
	for n in root.get_children(): if n is Node3D and n != rig: n.transform = Transform3D(Basis(Vector3.UP, -turn), Vector3.ZERO) * n.transform   # the road runs towards `heading`
	rig.lamps.real_lights = 10; root.add_child(rig.lamps)
	var at: Array[Transform3D] = []
	for i in 60: for s in [-1.0, 1.0]: at.append(Transform3D(Basis(Vector3.UP, -turn), Basis(Vector3.UP, -turn) * Vector3(s * 11.0, 10.0, -14.0 - i * 45.0)))
	rig.lamps.add_group("road", at, "led_warm", 10.0)
	for s: String in String(o.shots).split(";"):
		var q := s.split(",", true, 2); var w := {"cloud": 0.2, "rain": 0.0, "snowfall": 0.0, "fog": 0.0, "humidity": 0.41, "wind_x": -3.0, "wind_z": 1.0, "visibility_m": 40000.0}
		var extra = JSON.parse_string(q[2]); if extra: w.merge(extra, true)
		w.fog = clampf((log(30000.0) - log(w.visibility_m)) / (log(30000.0) - log(150.0)), 0.0, 1.0)   # as director.gd
		var t := float(Time.get_unix_time_from_datetime_string(q[1]))
		rig._w = {}; rig._last_utc = -1e9
		for i in int(o.frames):
			rig.update(t, 25.78, -80.15, w, 0.0 if i < 3 else 0.02)
			for m in lit: m.set_shader_parameter("glow", 60.0 * rig.lamp_level / (1.0 if rig.physical else 1.0))
			rig.lamps.update(cam, rig.lamp_level, rig)
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s/%s.png" % [o.out, q[0]])
		print("%s vis %.1f km, alt %.1f, ev %.2f, lamps %.2f, haze %.2e fog %.2e /m %s" % [q[0], rig.vis / 1000.0, rad_to_deg(rig.state.sun_alt), rig.ev, rig.lamp_level, rig.gpu_params[16] if "gpu_params" in rig else 0.0, rig.gpu_params[18] if "gpu_params" in rig else 0.0, rig.gpu.failed])
	quit()
