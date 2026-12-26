extends SceneTree
## Do reflections follow the houses that pass? A street of painted blocks, a smooth car, shop glass and a wet road; the camera behind the car.
## args: key=value  out=PREFIX hour=16 wet=0..1 size=800x450 steps=60 by=0.45 (metres a frame) save=10 (every n-th picture)
## modes=direct,spread   direct: six faces in one frame, chain only (as before); chain: one face a frame and measured walls, no probe for the car; spread: that and the car's own; +truth: a probe taken exactly where the car stands, for the saved pictures only
## stills=ssr            instead: one place, the road's screen reflections with the engine's fades and with ours
## Then mirror_drive.py PREFIX.
var a := {"hour": "16", "wet": "0", "size": "800x450", "steps": "60", "by": "0.45", "save": "10", "modes": "direct,spread,truth", "stills": "", "out": "/tmp/mirror", "from": "0"}
const WALL := "shader_type spatial; uniform vec3 paint; uniform vec3 trim; uniform float lamp = 0.0; varying vec3 w; varying vec3 n;
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; n = NORMAL; }
void fragment() { float along = abs(n.x) > 0.5 ? w.z : w.x; vec2 q = vec2(fract(along / 3.4), fract(w.y / 3.3)); float hole = step(0.22, q.x) * step(q.x, 0.78) * step(0.28, q.y) * step(q.y, 0.82) * step(abs(n.y), 0.5);
	vec2 id = floor(vec2(along / 3.4, w.y / 3.3)); float on = step(0.6, fract(sin(dot(id, vec2(12.99, 78.23))) * 43758.5)); float band = step(0.93, q.y);
	ALBEDO = mix(mix(paint, trim, band), vec3(0.03), hole); ROUGHNESS = mix(0.85, 0.05, hole); EMISSION = vec3(1.0, 0.72, 0.42) * hole * on * lamp * 60.0; }"
const SIGN := "shader_type spatial; uniform vec3 paint; uniform float nits = 500.0; void fragment() { ALBEDO = vec3(0.0); EMISSION = paint * nits * step(0.2, fract(UV.x * 5.0)); }"
const ROAD := "shader_type spatial; uniform float wet = 0.0; uniform sampler2D noise : repeat_enable, filter_linear_mipmap; varying vec3 w; void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() { float g = texture(noise, w.xz * 0.9).r, big = texture(noise, w.xz * 0.05).r; float film = wet * smoothstep(0.35, 0.65, big); float mark = step(abs(w.x + 1.6), 0.06) * step(fract(w.z / 12.0), 0.3);
	ALBEDO = mix(vec3(0.075 + 0.05 * g) * mix(1.0, 0.5, wet), vec3(0.7), mark); ROUGHNESS = mix(0.92, mix(0.32, 0.06, film), wet); vec3 t = vec3(texture(noise, w.xz * 2.1).r - 0.5, 0.0, texture(noise, w.zx * 2.1).r - 0.5) * 0.12 * (1.0 - 0.9 * film);
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(vec3(0.0, 1.0, 0.0) + t), 0.0)).xyz); }"
var rig: P992Light
var car: Node3D
var cam := Camera3D.new()

func _paint(code: String, set_: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new(); var s := Shader.new(); s.code = code; m.shader = s
	for k in set_: m.set_shader_parameter(k, set_[k])
	return m

func _put(mesh: Mesh, m: Material, at: Vector3, parent: Node = root) -> MeshInstance3D:
	var n := MeshInstance3D.new(); n.mesh = mesh; n.material_override = m; n.position = at; parent.add_child(n); return n

func _cube(s: Vector3) -> BoxMesh: var b := BoxMesh.new(); b.size = s; return b

func _street() -> void:
	var r := RandomNumberGenerator.new(); r.seed = 7; var lamp := rig.lamp_level
	var no := NoiseTexture2D.new(); no.seamless = true; no.width = 256; no.height = 256; no.noise = FastNoiseLite.new(); no.noise.frequency = 0.03; no.generate_mipmaps = true
	var pl := PlaneMesh.new(); pl.size = Vector2(500, 900); _put(pl, _paint(ROAD, {"wet": float(a.wet), "noise": no}), Vector3.ZERO)
	var paints := [Vector3(0.82, 0.45, 0.36), Vector3(0.80, 0.76, 0.62), Vector3(0.28, 0.52, 0.55), Vector3(0.85, 0.84, 0.80), Vector3(0.75, 0.55, 0.20), Vector3(0.50, 0.25, 0.28)]
	for side in [-1.0, 1.0]:
		_put(_cube(Vector3(3.4, 0.15, 700)), _paint("shader_type spatial; void fragment() { ALBEDO = vec3(0.38, 0.36, 0.33); ROUGHNESS = 0.8; }", {}), Vector3(side * (9.0 if side < 0 else 11.0), 0.075, -150))
		var x := 11.0 if side < 0 else 13.0; var z := 60.0; var i := 0
		while z > -330.0:
			var w := r.randf_range(9, 19); var h := r.randf_range(7, 24)
			_put(_cube(Vector3(16, h, w - 0.4)), _paint(WALL, {"paint": paints[(i * 5 + (2 if side > 0 else 0)) % 6], "trim": paints[(i + 3) % 6] * 0.6, "lamp": lamp}), Vector3(side * (x + 8.0), h / 2, z - w / 2))
			if i % 2 == 0: _put(_cube(Vector3(0.12, 1.0, w * 0.6)), _paint(SIGN, {"paint": [Vector3(1, 0.12, 0.3), Vector3(0.1, 0.7, 1), Vector3(1, 0.5, 0.08)][i % 3], "nits": lerpf(60.0, 500.0, lamp)}), Vector3(side * (x - 0.1), 3.6, z - w / 2))
			else:      # shop glass, a little in front of the wall
				var g := StandardMaterial3D.new(); g.albedo_color = Color(0.02, 0.022, 0.024); g.roughness = 0.03; g.metallic_specular = 0.6; _put(_cube(Vector3(0.1, 2.7, w * 0.8)), g, Vector3(side * (x - 0.06), 1.7, z - w / 2))
			z -= w + (9.0 if i % 5 == 4 else 0.0); i += 1
	car = Node3D.new(); root.add_child(car)
	var p := StandardMaterial3D.new(); p.albedo_color = Color(0.72, 0.75, 0.78); p.metallic = 0.9; p.roughness = 0.12
	var q := StandardMaterial3D.new(); q.albedo_color = Color(0.03, 0.03, 0.035); q.roughness = 0.04
	var s := SphereMesh.new(); s.radius = 0.5; s.height = 1.0; s.radial_segments = 96; s.rings = 48
	var b := _put(s, p, Vector3(0, 0.62, 0), car); b.scale = Vector3(1.95, 1.05, 4.6); b.layers = 2
	var c := _put(s, q, Vector3(0, 1.02, 0.1), car); c.scale = Vector3(1.4, 0.75, 2.3); c.layers = 2
	for side in [-1.0, 1.0]: var d := _put(_cube(Vector3(0.05, 0.55, 2.2)), p, Vector3(side * 0.98, 0.62, 0), car); d.layers = 2      # a flat flank

func _init() -> void:
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	var sz: PackedStringArray = a.size.split("x"); root.size = Vector2i(int(sz[0]), int(sz[1]))
	rig = P992Light.new(); rig.quality = "test"; rig.set_place("miami"); rig.set_weather("rain" if float(a.wet) > 0.5 else "clear", 0.0); rig.set_time({"year": 2026, "month": 12, "day": 25}, float(a.hour)); rig.manual = true
	cam.fov = 50; cam.near = 0.1; cam.far = 4000; root.add_child(cam); cam.make_current(); root.add_child(rig)
	await process_frame; await process_frame
	RenderingServer.environment_set_ssr_half_size(true); rig.env.ssr_enabled = float(a.wet) > 0.0; rig.env.ssr_max_steps = 48; rig.env.glow_enabled = false; rig.lens.shutter = 0.0; rig.finish.set_shader_parameter("grain", 0.0)
	_street()
	var way := func(z: float) -> PackedVector3Array:
		var o := PackedVector3Array()
		for i in range(1, 27): o.append(Vector3(0, 0, z - 10.0 * i))
		return o
	var by := float(a.by); var n := int(a.steps); var times := {}
	for mode: String in a.modes.split(","):
		if mode == "truth": await _truth(n, by); continue
		var pr := P992StreetProbes.new(); pr.spread = mode != "direct"; pr.ahead = 3; pr.mirror = false; pr.car_step = 0.0 if mode == "chain" else 12.0; rig.add_child(pr)
		var i := 0
		while not pr.settled() and i < 200: _stand(0.0, 0.0); pr.update(car.position, way.call(car.position.z), 0.1); await process_frame; i += 1
		print("%s settled after %d frames" % [mode, i])
		if a.stills == "ssr":
			for f in [[0.15, 2.0, "engine"], [rig.env.ssr_fade_in, rig.env.ssr_fade_out, "ours"]]:
				rig.env.ssr_fade_in = f[0]; rig.env.ssr_fade_out = f[1]
				for k in 6: await process_frame
				await RenderingServer.frame_post_draw; root.get_texture().get_image().save_png("%s_ssr_%s.png" % [a.out, f[2]])
			quit(); return
		var ms := PackedFloat32Array(); var t := Time.get_ticks_usec()
		for k in n:
			_stand(k * by, 0.0); pr.update(car.position, way.call(car.position.z), 1.0 / 30.0)
			await RenderingServer.frame_post_draw
			var now := Time.get_ticks_usec(); ms.append((now - t) / 1000.0); t = now
			root.get_texture().get_image().save_png("%s_%s_%03d.png" % [a.out, mode, k]); t = Time.get_ticks_usec()
		var o := Array(ms); o.sort(); print("%s: %d frames, middle %.0f ms, slowest %.0f ms (processor renderer: only the ratio says something)" % [mode, n, o[n / 2], o[-1]])
		if pr._eye: print("houses measured, left right ahead behind above: ", pr._eye._eyes.slice(0, 5).map(func(e: P992ProbeDepth) -> float: return snappedf(e.wall, 0.1)))
		pr.queue_free(); await process_frame
	quit()

func _stand(m: float, _t: float) -> void:
	car.position = Vector3(0, 0, -m); cam.look_at_from_position(car.position + Vector3(-3.4, 1.9, 5.2), car.position + Vector3(0.4, 0.8, -1.0))

func _truth(n: int, by: float) -> void:
	for k in range(0, n, int(a.save)):
		_stand(k * by, 0.0)
		var r := ReflectionProbe.new(); r.size = Vector3(200, 200, 400); r.position = car.position + Vector3.UP * 0.8; r.max_distance = 300.0; r.enable_shadows = true; r.cull_mask = 0xFFFFF & ~2 & ~P992Light.LAYER_EYE; rig.add_child(r)
		for i in 13: await process_frame
		await RenderingServer.frame_post_draw; root.get_texture().get_image().save_png("%s_truth_%03d.png" % [a.out, k]); r.queue_free()
