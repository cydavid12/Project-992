extends SceneTree
## air_shot.gd out.png low|noon|night|off 0|1
## Lane paint, a car-sized box, and (low sun) trees across the sun. Clouds stay off so a software frame stays short.
func _init() -> void:
	var a := OS.get_cmdline_user_args()
	var kind := a[1]
	var fx := a[2] == "1"
	var wh := (OS.get_environment("AIR_SIZE") if OS.has_environment("AIR_SIZE") else "1280x720").split("x")
	root.size = Vector2i(int(wh[0]), int(wh[1]))
	root.use_taa = OS.get_environment("AIR_TAA") != "0"
	root.use_debanding = false
	root.msaa_3d = Viewport.MSAA_DISABLED
	var cam := Camera3D.new()
	cam.fov = 50.0
	cam.far = 8000.0
	cam.position = Vector3(0, 1.7, 8)
	root.add_child(cam)
	cam.make_current()
	var rig := P992Light.new()
	rig.quality = "medium"
	rig.manual = true
	rig.air_fx = fx
	rig.set_place("miami")
	rig.set_weather("haze" if kind == "low" or kind == "off" else "clear", 0.0)
	if kind == "low" or kind == "off":
		rig.weather.dust = 0.35
		rig._to.dust = 0.35
	rig.weather.cover = 0.0; rig.weather.ci_cover = 0.0; rig._to.cover = 0.0; rig._to.ci_cover = 0.0   # no cloud march in this still
	rig.set_time({"year": 2026, "month": 12, "day": 25}, {"low": 16.8, "noon": 13.0, "night": 21.0, "off": 16.8}[kind])
	root.add_child(rig)
	await process_frame   # _ready fills the almanac; it does not run inside this _init
	root.size = Vector2i(int(wh[0]), int(wh[1]))   # the project window size overwrites an assignment made before the first frame
	rig.step(0.0)         # the sky is attached on the second update
	rig.env.ssr_enabled = false
	rig.env.ssao_enabled = false
	rig.env.ssil_enabled = false
	rig.sun.shadow_enabled = false
	rig.moon.shadow_enabled = false
	rig.sun_for_probes.shadow_enabled = false
	rig.finish.set_shader_parameter("grain", 0.0)
	var sd: Vector3 = rig.state["sun_dir"]
	var flat := Vector3(sd.x, 0.0, sd.z)
	if flat.length_squared() < 0.01: flat = Vector3(0, 0, -1)
	flat = flat.normalized()
	var right := flat.cross(Vector3.UP).normalized()
	cam.look_at(cam.position + flat, Vector3.UP)
	cam.rotation.x = deg_to_rad(-18.0 if kind == "off" else 3.0)   # off: the sun sits just above the frame
	_ground(cam.position, flat)
	_box(cam.position + flat * 7.0 + Vector3(0, 0.65, 0), Vector3(1.85, 1.3, 4.5), Color(0.02, 0.02, 0.025))
	if kind == "low" or kind == "off": _blockers(cam.position, flat, right, sd.y)
	if kind == "exh": _exhaust(rig, cam.position, flat)
	var n := int(OS.get_environment("AIR_FRAMES") if OS.has_environment("AIR_FRAMES") else "8")
	var hold := OS.get_environment("AIR_TIME") if OS.has_environment("AIR_TIME") else ""
	for i in n:
		if hold != "": rig.lens.fx_time = float(hold)   # pin the haze phase so two stills can show the drift
		await process_frame
		rig.finish.set_shader_parameter("grain", 0.0)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(a[0])
	print("AIR kind=%s fx=%s alt=%.2f gain=%.3f n=%d haze=%.3f exh=%.3f sun=%s temp=%.1f size=%s" % [kind, int(fx), rad_to_deg(rig.state.sun_alt), rig.lens.shaft_gain, rig.lens.shaft_samples, rig.lens.haze_road, rig.lens.haze_exh, rig.lens.sun_uv, rig._temp_c(), root.size])
	quit()

func _box(at: Vector3, size: Vector3, col: Color) -> void:
	var m := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = size; m.mesh = b; m.position = at
	var s := StandardMaterial3D.new(); s.albedo_color = col.linear_to_srgb(); s.roughness = 0.86; m.material_override = s
	root.add_child(m)

func _ground(origin: Vector3, flat: Vector3) -> void:
	var sh := Shader.new()
	sh.code = "shader_type spatial;\nuniform vec3 origin;\nuniform vec3 axis;\nvoid fragment() {\n\tvec3 w = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz - origin;\n\tfloat ahead = dot(w, axis);\n\tfloat side = w.x * axis.z - w.z * axis.x;\n\tfloat line = 1.0 - smoothstep(0.06, 0.11, abs(abs(side) - 1.75));\n\tfloat dash = step(fract(ahead / 9.0), 0.4);\n\tfloat joint = 1.0 - smoothstep(0.02, 0.06, abs(fract(ahead / 12.0) - 0.5));\n\tvec3 alb = mix(vec3(0.04), vec3(0.78), line * dash);\n\talb = mix(alb, vec3(0.16), joint * (1.0 - line * dash));\n\tALBEDO = alb;\n\tROUGHNESS = 0.92;\n}\n"
	var mat := ShaderMaterial.new(); mat.shader = sh
	mat.set_shader_parameter("origin", origin); mat.set_shader_parameter("axis", flat)
	var mi := MeshInstance3D.new(); var pl := PlaneMesh.new(); pl.size = Vector2(8000, 8000); mi.mesh = pl; mi.material_override = mat
	root.add_child(mi)

## Crowns and one roof edge cross the sun, with sky between them. A solid wall puts every sample on geometry and the rays stay black.
func _blockers(origin: Vector3, flat: Vector3, right: Vector3, sun_y: float) -> void:
	var elev := tan(asin(clampf(sun_y, 0.04, 0.45)))
	for s in [[-6.5, 36.0, 1.5], [-2.2, 50.0, 1.6], [2.0, 32.0, 1.4], [6.0, 44.0, 1.55], [0.3, 68.0, 1.25]]:
		var dist := float(s[1])
		var h := 1.7 + dist * elev
		var p: Vector3 = origin + flat * dist + right * float(s[0])
		_box(p + Vector3(0, h * 0.42, 0), Vector3(0.4, h * 0.84, 0.4), Color(0.11, 0.10, 0.08))
		_box(p + Vector3(0, h, 0), Vector3(s[2] * 1.7, s[2] * 1.05, s[2] * 1.7), Color(0.07, 0.16, 0.08))
	var hd := 38.0
	var top := 1.7 + hd * elev
	var house := origin + flat * hd + right * -9.5
	_box(house + Vector3(0, top * 0.46, 0), Vector3(6.0, top * 0.92, 5.0), Color(0.45, 0.42, 0.38))

## A column the chase camera can look through onto the far road, beside the car. Not part of the handoff stills.
func _exhaust(rig: P992Light, origin: Vector3, flat: Vector3) -> void:
	rig.lens.idle = 1.0
	rig.lens.plume_on = true
	var tip := origin + flat * 22.0 + Vector3(0, 0.4, 0)
	rig.lens.plume_a = tip
	rig.lens.plume_b = tip + Vector3(0, 2.2, 0) + flat * 1.2
