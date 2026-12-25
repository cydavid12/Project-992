extends SceneTree
## Tools/draw --path Runtime/beach/test -s shot.gd -- <world of make_world.py> <out folder> name:s:hour[:side[:fov[:weather]]] ...
## s: metres along Ocean Drive (the path's own metres; negative: 15th Street before it). side: camera moved seaward by so many metres (0: the chase camera). BARE=1 leaves the beach out.
var info: Dictionary; var beach: Node3D
func _init() -> void:
	var a := OS.get_cmdline_user_args(); info = JSON.parse_string(FileAccess.get_file_as_string(a[0] + "/scene.json")); root.size = Vector2i(1920, 1080); root.msaa_3d = Viewport.MSAA_4X
	beach = (load("res://beach/beach.gd") as GDScript).new(); root.add_child(beach); print("setup ", beach.setup(a[0]))
	var rig := P992Light.new(); rig.quality = "test"; root.add_child(rig); _ground(); _trees(); _street()
	var cam := Camera3D.new(); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.near = 0.15; cam.far = 12000.0; root.add_child(cam); cam.make_current(); await process_frame
	var tiles := {}; for i in range(11, 15): for j in range(-6, 2): tiles[Vector2i(i, j)] = true
	for job in a.slice(2):
		var q := job.split(":"); var s := float(q[1]); var hour := float(q[2]); var side := float(q[3]) if q.size() > 3 else 0.0; cam.fov = float(q[4]) if q.size() > 4 else 54.0; var w := q[5] if q.size() > 5 else "clear"
		var L: Array = info.line; var i := clampi(int(s / 5.0) + 25, 3, L.size() - 4); var p := Vector3(L[i][0], L[i][1], L[i][2]); var f := (Vector3(L[i + 2][0], 0, L[i + 2][2]) - Vector3(L[i - 2][0], 0, L[i - 2][2])).normalized(); var r := Vector3(1, 0, 0) * side
		var eye := p - f * 6.6 + Vector3(0, 1.75, 0) + r
		if side != 0.0: eye.y = beach.ground(eye.x, eye.z) + 1.75
		var at := p + f * 3.0 + Vector3(0, 0.95, 0) + r
		if q.size() > 6: at = eye + Vector3(cos(deg_to_rad(float(q[6]))), -0.02, sin(deg_to_rad(float(q[6])))) * 10.0       # look: degrees from east, clockwise seen from above
		elif side != 0.0: at.y = eye.y - 0.8
		cam.look_at_from_position(eye, at)
		var rain := 0.8 if "rain" in w else 0.0; RenderingServer.global_shader_parameter_set("p992_wetness", 0.9 if rain > 0.0 else 0.0); RenderingServer.global_shader_parameter_set("p992_wind", Vector2(-4.5, 1.5)); RenderingServer.global_shader_parameter_set("p992_time", 3.0)
		rig.set_time({"year": 2026, "month": 12, "day": 25}, hour); rig.set_weather(w, 0.0); rig.snap(); beach.visible = not OS.has_environment("BARE")
		beach.follow(PackedFloat64Array([0, 0, 0]), tiles, {"hour": hour, "rain": rain, "wind": 4.7}, true)
		for k in 10: await process_frame
		await RenderingServer.frame_post_draw; root.get_texture().get_image().save_png("%s/%s.png" % [a[1], q[0]]); print("%s eye %s, beach meshes shown %d, prove '%s', triangles in picture %d" % [q[0], eye, beach.shown, beach.prove(), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])
	quit()

func _mat(c: Color, rough := 0.9) -> StandardMaterial3D: var m := StandardMaterial3D.new(); m.albedo_color = c.linear_to_srgb(); m.roughness = rough; m.metallic_specular = 0.3; return m
func _ground() -> void:                      # lawn, sand, paths as plain colours with a little noise: worldgen and nature draw the real ones
	var m := ShaderMaterial.new(); m.shader = Shader.new(); m.shader.code = "shader_type spatial; varying vec3 w; varying vec4 c; float h(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);} float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+1.),f.x),f.y);} void vertex(){w=VERTEX;c=COLOR;} void fragment(){float a=n(w.xz*.23)*.5+n(w.xz*1.7)*.3+n(w.xz*7.)*.2;ALBEDO=c.rgb*(.65+.7*a);ROUGHNESS=.95;SPECULAR=.2;}"
	var E: Array = info.edge
	for n in 28:
		var i := 11 + n % 4; var j := -5 + n / 4; var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
		for o in 129 * 129:
			var u := o % 129; var v := o / 129; var x := i * 256.0 + u * 2.0; var z := j * 256.0 + v * 2.0; var e: float = E[clampi(int((z + 1290.0) / 2.0), 0, E.size() - 1)][1]; var d := x - e; var walk := 99.0
			for k: float in info.walks: walk = minf(walk, absf(z - k))
			var c := Color(0.46, 0.40, 0.30) if d > 0.0 else Color(0.40, 0.33, 0.27) if d > -6.0 or walk < 2.5 and d > -90.0 else Color(0.085, 0.13, 0.035)
			var y: float = beach.ground(x, z)
			if y < 0.5 and d > 0.0: c *= 0.6
			st.set_color(c); st.add_vertex(Vector3(x, y, z))
		for k in 128 * 128:
			var o := k / 128 * 129 + k % 128
			for q: int in [o, o + 1, o + 130, o, o + 130, o + 129]: st.add_index(q)
		st.generate_normals(); var g := MeshInstance3D.new(); g.mesh = st.commit(); g.material_override = m; root.add_child(g)
	var sea := MeshInstance3D.new(); sea.mesh = PlaneMesh.new(); sea.mesh.size = Vector2(16000, 16000); sea.position = Vector3(11000, 0, 0); var sm := _mat(Color(0.015, 0.12, 0.14), 0.12); sm.metallic_specular = 0.5; sea.material_override = sm; root.add_child(sea)
func _street() -> void:
	for k in 2:
		var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); var L: Array = info.line
		for i in range(1, L.size() - 1):
			var t := Vector3(float(L[i + 1][0]) - float(L[i - 1][0]), 0, float(L[i + 1][2]) - float(L[i - 1][2])).normalized(); var s := Vector3(-t.z, 0, t.x); var w: Array = [[-7.0, 7.0], [-11.5, -7.0]][k]
			for q: float in w: st.add_vertex(Vector3(L[i][0], float(L[i][1]) + [0.10, 0.22][k], L[i][2]) + s * q)
			var o := (i - 1) * 2
			if i > 1: for q: int in [o - 2, o, o + 1, o - 2, o + 1, o - 1]: st.add_index(q)
		st.generate_normals(); var g := MeshInstance3D.new(); g.mesh = st.commit(); var m := _mat([Color(0.10, 0.10, 0.10), Color(0.42, 0.33, 0.29)][k]); m.cull_mode = BaseMaterial3D.CULL_DISABLED; g.material_override = m; root.add_child(g)
func _trees() -> void:                      # stand-ins that hide what trees hide: bent trunks with drooping fronds, round crowns
	var g := RandomNumberGenerator.new(); g.seed = 5; var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for r: Array in info.trees:
		if float(r[3]) < 3.0: continue
		var y: float = beach.ground(r[0], r[1]); if is_nan(y): continue
		var top := Vector3(r[0], y + float(r[2]) - 1.0, r[1]); var foot := Vector3(float(r[0]) + g.randf_range(-1, 1), y, float(r[1]) + g.randf_range(-1, 1)); var R := float(r[3]) * 0.5
		for i in 6:
			var a := i * TAU / 6.0; var b := a + TAU / 6.0; var w := 0.16 if r[4] else 0.25; var c := Color(0.24, 0.20, 0.15)
			for p: Vector3 in [foot + Vector3(cos(a), 0, sin(a)) * w, foot + Vector3(cos(b), 0, sin(b)) * w, top + Vector3(cos(b), 0, sin(b)) * w * 0.7, foot + Vector3(cos(a), 0, sin(a)) * w, top + Vector3(cos(b), 0, sin(b)) * w * 0.7, top + Vector3(cos(a), 0, sin(a)) * w * 0.7]: st.set_color(c); st.add_vertex(p)
		for i in (22 if r[4] else 420):
			var a := g.randf() * TAU; var c := Color(0.05, 0.10, 0.02).lerp(Color(0.12, 0.17, 0.04), g.randf())
			if r[4]:
				var u := Vector3(cos(a), 0, sin(a)); var lift := g.randf_range(-0.5, 0.8); var last := top
				for k in range(1, 7):
					var t := k / 6.0; var p := top + u * R * 1.15 * t + Vector3.UP * (lift * R * t - R * 1.0 * t * t)
					for h in 10:
						var m := last.lerp(p, (h / 2) / 5.0); var sg := 1.0 if h % 2 else -1.0; var tip := m + Vector3(-u.z * sg, -0.45, u.x * sg) * 0.55 * sin(PI * minf(t + 0.1, 0.95)) + u * 0.25
						for v: Vector3 in [m, m + u * 0.09, tip]: st.set_color(c); st.add_vertex(v)
					last = p
			else:
				var b := acos(g.randf_range(-0.6, 1.0)); var p := top + Vector3(0, -R * 0.6, 0) + Vector3(sin(b) * cos(a), cos(b) * 0.7, sin(b) * sin(a)) * R * g.randf_range(0.6, 1.0)
				for k in 3: st.set_color(c); st.add_vertex(p + Vector3(g.randf_range(-1, 1), g.randf_range(-1, 1), g.randf_range(-1, 1)) * 0.45)
	st.generate_normals(); var n := MeshInstance3D.new(); n.mesh = st.commit(); var m := _mat(Color.WHITE); m.vertex_color_use_as_albedo = true; m.cull_mode = BaseMaterial3D.CULL_DISABLED; n.material_override = m; root.add_child(n)
