extends SceneTree
## Pictures and numbers from the real-time ocean without the app: godot --path Runtime/app -s res://ocean/check.gd -- out=/abs/dir bed=/abs/bed.f32 look=atlantic cam=x,y,z at=x,y,z wind=6,-2 swell=2.1,11.5,2.9,.2 depth=8 seconds=40 shots=30,31 step=.0333 boat=1
var o: Dictionary = {"out": "/tmp", "bed": "", "look": "atlantic", "cam": "0,8,0", "at": "0,0,-60", "wind": "8,0", "swell": "0,10,0,.2", "depth": "8", "fetch": "300000", "seconds": "3", "shots": "3", "step": ".0333", "boat": "0", "far": "", "rain": "0", "fov": "50", "utc": "2026-06-21T16:00:00", "lat": "25.78", "lon": "-80.13", "cloud": ".3", "fog": "0", "fast": "0", "name": "s"}
var ocean: Ocean992; var cam := Camera3D.new(); var t := 0.0; var n := 0; var shots: Array = []; var log_h := []; var boat: MeshInstance3D; var busy := false; var rig := SkyRig.new(); var line := []
## views=/abs/list.json: several pictures in one start, each {"name", and any of cam, at, fov, wind, rain, cloud, utc, far, step, frames}; what a view leaves out keeps the start's value.
var views: Array = []; var view_i := -1; var left := 0; var plain := {}
func _next_view() -> bool:
	view_i += 1; if view_i >= views.size(): return false
	o = plain.duplicate(); o.merge(views[view_i], true); var c := v("cam"); var a := v("at"); cam.look_at_from_position(Vector3(c[0], c[1], c[2]), Vector3(a[0], a[1], a[2])); cam.fov = float(o.fov); ocean._spec_wind = Vector2(1e9, 0); left = int(o.get("frames", "14")); return true
func v(k: String) -> PackedFloat64Array: return PackedFloat64Array(Array(o[k].split(",")).map(func(q: String) -> float: return float(q)))
func _initialize() -> void:
	for a in OS.get_cmdline_user_args(): var p := a.split("=", true, 1); if p.size() == 2: o[p[0]] = p[1]
	if o.get("size", "") != "": var wh := String(o.size).split("x"); root.size = Vector2i(int(wh[0]), int(wh[1])); DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	shots = Array(v("shots")); root.add_child(rig); rig.env.ssr_enabled = o.fast == "0"; var c := v("cam"); root.add_child(cam); cam.position = Vector3(c[0], c[1], c[2]); var a := v("at"); cam.look_at_from_position(cam.position, Vector3(a[0], a[1], a[2])); cam.fov = float(o.fov); cam.far = 40000; cam.near = .3
	ocean = (load("res://ocean/ocean.tscn") as PackedScene).instantiate(); root.add_child(ocean); var w := v("swell"); ocean.configure({"look": o.look, "depth": float(o.depth), "fetch": float(o.fetch), "swell": Vector4(w[0], w[1], w[2], w[3])})
	if o.get("place", "") != "": ocean.place = o.place; ocean.configure(Ocean992.PLACES[o.place]); ocean.load_bed(o.bed); _land(ocean.bed_tex.get_image(), ocean.bed_rect)
	elif o.bed != "":
		var f := FileAccess.open(o.bed, FileAccess.READ); var d := f.get_buffer(f.get_length()); var h := d.slice(0, 24).to_float32_array(); var im := Image.create_from_data(int(h[0]), int(h[1]), false, Image.FORMAT_RF, d.slice(24)); ocean.set_bed(im, Rect2(h[2], h[3], h[4], h[5])); _land(im, Rect2(h[2], h[3], h[4], h[5]))
	if o.boat != "0": boat = MeshInstance3D.new(); var b := BoxMesh.new(); b.size = Vector3(2.8, 1.4, 9); boat.mesh = b; root.add_child(boat)
	if o.get("views", "") != "": views = JSON.parse_string(FileAccess.get_file_as_string(o.views)); plain = o.duplicate(); shots = []; o.fast = "0"; _next_view()
	if o.get("props", "0") == "1": _props()
	if o.get("props", "0") == "bay": _bay_props()
	if o.get("props", "0") == "city": var far: Node = (load("res://skyline/skyline.gd") as GDScript).new(); root.add_child(far); far.setup(null)      # the real skyline round the real depth map
func _box(sz: Vector3, at: Vector3, col: Color, rough: float, emit := Color(0, 0, 0)) -> void:
	var n := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = sz; n.mesh = b; n.position = at; var m := StandardMaterial3D.new(); m.albedo_color = col; m.roughness = rough
	if emit.r + emit.g + emit.b > 0.0: m.emission_enabled = true; m.emission = emit; m.emission_energy_multiplier = 6.0
	n.material_override = m; root.add_child(n)
func _props() -> void:                                                     # a plain deck and a tower, so the bay has something real to mirror
	_box(Vector3(78, 1.15, 11), Vector3(92, 6.4, 74), Color(.42, .42, .40), .78)
	_box(Vector3(16, 42, 14), Vector3(155, 21, 155), Color(.16, .18, .20), .22)
	_box(Vector3(1.4, 30, 1.4), Vector3(155, 24, 148.2), Color(.9, .86, .7), .35, Color(1, .9, .65))
## What stands round the made-up bay of bed_test.py: a causeway rail, islands with houses, cranes' sheds and a skyline 2.5 km away. Boxes on purpose: only what the water mirrors is judged here.
func _bay_props() -> void:
	var sh := Shader.new(); sh.code = "shader_type spatial; global uniform float p992_night; uniform vec3 wall; varying vec3 q; varying vec3 m; float h(vec2 p) { return fract(sin(dot(p, vec2(12.9, 78.2))) * 43758.5); }
void vertex() { q = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; m = NORMAL; }
void fragment() { vec2 c = vec2(abs(m.x) > .5 ? q.z : q.x, q.y) / vec2(4.0, 3.6); vec2 f = fract(c); float px = fwidth(c.x) + fwidth(c.y), w = step(abs(m.y), .5) * mix(step(.18, f.x) * step(f.x, .86) * step(.25, f.y) * step(f.y, .9), .45, clamp(px, 0.0, 1.0)); float on = step(.62, h(floor(c)));
ALBEDO = mix(wall, vec3(.03, .05, .06), w); ROUGHNESS = mix(.8, .15, w); EMISSION = w * mix(on, .38, clamp(px - .5, 0.0, 1.0)) * mix(vec3(1.0, .72, .42), vec3(.8, .9, 1.0), step(.7, h(floor(c) + 9.0))) * p992_night * 9.0; }"
	var r := RandomNumberGenerator.new(); r.seed = 7
	var put := func(sz: Vector3, at: Vector3) -> void:
		var n := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = sz; n.mesh = b; n.position = at + Vector3(0, sz.y * .5, 0); var mt := ShaderMaterial.new(); mt.shader = sh; var g := r.randf_range(.45, .8); mt.set_shader_parameter("wall", Vector3(g, g * .97, g * .9)); n.material_override = mt; root.add_child(n)
	for i in 70: var z := r.randf_range(-1300.0, 900.0); var tall := 40.0 + 210.0 * pow(r.randf(), 1.6) * exp(-pow((z - 150.0) / 420.0, 2.0)); put.call(Vector3(r.randf_range(24, 46), tall, r.randf_range(24, 50)), Vector3(r.randf_range(-2850, -2560), 2, z))
	for k in [[-250, 420, 1480, 120, 26, 14.0], [-100, -330, 240, 50, 9, 9.0], [560, -330, 250, 50, 9, 9.0], [-900, -360, 260, 50, 9, 9.0]]:
		for i in k[4]: put.call(Vector3(r.randf_range(14, 30), r.randf_range(.6, 1.3) * k[5], r.randf_range(12, 26)), Vector3(k[0] + r.randf_range(-1, 1) * k[2], 1.6, k[1] + r.randf_range(-1, 1) * k[3]))
	put.call(Vector3(106, 1.6, 34), Vector3(-420, 3.4, 0))
func _land(im: Image, r: Rect2) -> void:                                # the bare bed as a mesh, only so that the coast can be seen
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); var w := im.get_width(); var h := im.get_height(); var q := r.size.x / w
	var x0 := clampi(int((cam.position.x - r.position.x) / q) - 400, 0, w); var y0 := clampi(int((cam.position.z - r.position.y) / q) - 400, 0, h); im = im.get_region(Rect2i(x0, y0, mini(800, w - x0), mini(800, h - y0))); r.position += Vector2(x0, y0) * q; w = im.get_width(); h = im.get_height()
	for j in h: for i in w: st.set_uv(Vector2(i, j)); st.add_vertex(Vector3(r.position.x + (i + .5) * q, im.get_pixel(i, j).r - .06, r.position.y + (j + .5) * q))
	for j in h - 1: for i in w - 1:
		var a := j * w + i
		if maxf(im.get_pixel(i, j).r, im.get_pixel(i + 1, j + 1).r) > -1.0: for k in [a, a + 1, a + w, a + 1, a + w + 1, a + w]: st.add_index(k)
	st.generate_normals(); var g := MeshInstance3D.new(); g.mesh = st.commit(); var m := StandardMaterial3D.new(); var c: Vector3 = Ocean992.LOOKS[o.look].sand; m.albedo_color = Color(c.x, c.y, c.z).linear_to_srgb(); m.roughness = .9; m.cull_mode = BaseMaterial3D.CULL_DISABLED; g.material_override = m; root.add_child(g)
func _process(_d: float) -> bool:
	if busy: return false
	var dt := float(o.step)
	if left > 0:
		left -= 1; RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), left > 8)
		if left == 0: shots = [0.0]
	elif not views.is_empty() and shots.is_empty() and not _next_view(): return true
	if o.fast == "1" and shots.size() and t < float(shots[0]) - 1.0: dt = .099
	t += dt; n += 1; var c := cam.position; var w := v("wind")
	if boat: var a := t * .24; var p := Vector2(c.x, c.z) + Vector2(-cam.global_basis.z.x, -cam.global_basis.z.z).normalized() * 45.0 + Vector2(cos(a), sin(a)) * 25.0; var y := -a - PI; var po := ocean.float_pose(p.x, p.y, y, 9, 2.8); boat.position = Vector3(p.x, po.y + .3, p.y); boat.rotation = Vector3(po.pitch, y, -po.roll); ocean.boats = [{"x": p.x, "z": p.y, "yaw": y, "speed": 6.0, "length": 9.0, "beam": 2.8, "draught": .5}]
	if o.far != "": var b := v("far"); var f := Vector2(-sin(b[2]), -cos(b[2])) * b[3] * ((t - float(shots[0] if shots.size() else t)) if views.is_empty() else 0.0); ocean.boats = [{"x": b[0] + f.x, "z": b[1] + f.y, "yaw": b[2], "speed": b[3], "length": 9.0, "beam": 2.8, "draught": .5}]      # far=x,z,yaw,speed at the first picture
	RenderingServer.global_shader_parameter_set("p992_rain", float(o.rain))
	rig.update(float(Time.get_unix_time_from_datetime_string(o.utc)) + t, float(o.lat), float(o.lon), {"cloud": float(o.cloud), "rain": float(o.rain), "fog": float(o.fog), "humidity": .6, "wetness": 0.0, "snow": 0.0, "snowfall": 0.0, "wind_x": w[0], "wind_z": w[1], "city_glow": 0.0}, dt)
	ocean.set_state({"time": t, "level": 0.0, "wind": Vector2(w[0], w[1]), "camera": c, "sun_dir": rig.sun_dir, "origin_x": 0.0, "origin_y": 0.0, "origin_z": 0.0}); log_h.append(ocean.height_at(c.x - cam.global_basis.z.x * 60, c.z - cam.global_basis.z.z * 60))
	if o.get("modes", "0") == "1" and t > 2.0 and line.size() < 6 and ocean._gpu.cpu.size() > 0 and (line.is_empty() or line[-1] != ocean._gpu.cpu_t[0]):
		line.append(ocean._gpu.cpu_t[0])
		for q in 2: var f := FileAccess.open("%s/%s_modes_%d_%d.f16" % [o.out, o.name, q, line.size()], FileAccess.WRITE); f.store_float(ocean._gpu.cpu_t[q]); f.store_buffer(ocean._gpu.cpu[q].get_data())
	if o.fast == "1": RenderingServer.viewport_set_disable_3d(root.get_viewport_rid(), shots.is_empty() or t < float(shots[0]) - 3.5 * dt)          # physics only until a picture is near
	if not views.is_empty():
		if left == 0 and shots.size(): shots.clear(); _shot(t)
		return false
	if shots.size() and t >= float(shots[0]): _shot(float(shots.pop_front()))
	if t >= float(o.seconds) and shots.is_empty() and not busy:
		_stats()
		print("DONE frames ", n, " heights min %.2f max %.2f" % [log_h.min(), log_h.max()]); return true
	return false
func _shot(s: float) -> void:
	busy = true; await RenderingServer.frame_post_draw; root.get_texture().get_image().save_png("%s/%s_%06d.png" % [o.out, o.name, roundi(s * 1000)] if views.is_empty() else "%s/%s%s.png" % [o.out, o.get("tag", ""), o.name]); print("SHOT ", s, " ", o.name, " nearest water ", ocean.get("near_wet"), " patches ", ocean._gpu.get("layers_seen"), " mirrors ", ocean.get("mirror_n"), " blocks ", ocean.get("_blocks").filter(func(b: Array) -> bool: return b[0].visible).size() if ocean.get("_blocks") else 0, " draws ", RenderingServer.viewport_get_render_info(root.get_viewport_rid(), RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME)); busy = false
func _sd(im: Image, ch: int, every := 3) -> String:
	if im == null: return "none"
	var a := 0.0; var b := 0.0; var k := 0; var top := -1e9
	for j in range(0, im.get_height(), every): for i in range(0, im.get_width(), every): var q: float = im.get_pixel(i, j)[ch]; a += q; b += q * q; k += 1; top = maxf(top, q)
	return "mean %.3f sd %.4f max %.3f" % [a / k, sqrt(maxf(b / k - a * a / k / k, 0.0)), top]
func _stats() -> void:
	var g := ocean._gpu; print("long waves: ", _sd(g.cpu[0], 1), " | mid: ", _sd(g.cpu[1], 1), " fold ", _sd(g.cpu[1], 3), " | shore depth: ", _sd(g.cpu[2], 0), " flow ", _sd(g.cpu[2], 1), " breaking ", _sd(g.cpu[2], 3), " corner ", g.cpu_corner)
