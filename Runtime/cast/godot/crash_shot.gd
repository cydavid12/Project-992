extends Node3D
## Test road for accidents, no city: a straight causeway of our own, traffic that keeps its lanes, the Porsche's place as camera. Also runs without a picture as the test of the staging.
## Tools/draw --path Runtime/app --resolution 1920x1080 res://cast/crash_shot.tscn -- --event=junction_bump --at=2.0,6.0 --hour=day|dusk|night|rain --out=/abs/name [--zoom=2] [--seed=3] [--cam=x,y,z,tx,ty,tz relative to the wreck] [--stop=30]
## godot --headless --path Runtime/app res://cast/crash_shot.tscn -- --test
const LANES := [[0.0, 1.0], [3.6, 1.0], [-4.6, -1.0], [-8.2, -1.0]]      # sideways, direction (1: our way)
var opt := {}
var road := Road.new(); var ev: CastEvents; var cam: Camera3D; var ego := 0.0; var speed := 19.0; var now := 0.0; var nodes := {}; var night := 0.0; var wet := 0.0; var bad := 0

## Stands in for the road graph and the director.
class Core extends RefCounted:
	var graph: Object; var solids: Object = null
	func _init(g: Object) -> void: graph = g
class Road extends Node:
	var edge_lane0 := PackedInt32Array([0, 1, 2, 3]); var edge_lanes := PackedInt32Array([1, 1, 1, 1]); var lane_len := PackedFloat32Array([6000, 6000, 6000, 6000]); var lane_speed := PackedFloat32Array([20, 20, 20, 20]); var urban := false; var left := false
	var cars: Array = []; var told: Array = []; var me := 0.0; var core := Core.new(self); var taken := 0
	func edges_near(_x: float, _z: float, _r: float) -> Array: return [0, 1, 2, 3]
	func pos(l: int, s: float) -> Vector3: return Vector3(LANES[l][0], 0.0, -s if LANES[l][1] > 0.0 else s - 6000.0)
	func dir(l: int, _s: float) -> Vector2: return Vector2(0, -LANES[l][1])
	func route_ahead(m: float, step: float) -> PackedFloat64Array:
		var o := PackedFloat64Array(); for i in int(m / step): o.append_array([0.0, 0.0, -me - (i + 1) * step])
		return o
	func events() -> Array: return []
	func guests(l: Array) -> void: told = l
	func take(id: int) -> bool:
		for q: Dictionary in cars: if q.id == id: cars.erase(q); taken += 1; return true
		return false
	func fill(n: int, seed_: int, kinds: Array) -> void:
		var r := RandomNumberGenerator.new(); r.seed = seed_
		for i in n: var l := 1 + r.randi() % 3; var z := -40.0 - i * 21.0; cars.append({"id": 100 + i * 7, "seed": 3 + i, "kind": kinds[r.randi() % kinds.size()], "lane": l, "x": LANES[l][0], "y": 0.0, "z": z, "yaw": 0.0 if LANES[l][1] > 0.0 else PI, "speed": 14.0 + l + r.randf() * 0.8, "pitch": 0.0, "roll": 0.0})
	func step(dt: float) -> void:                                 # everybody keeps a gap to the next in the lane, and to what the cast has told
		for q: Dictionary in cars:
			var s: float = LANES[q.lane][1]; var gap := 1e9; var v := 0.0
			for o: Dictionary in cars + told:
				if o.id is int and o.id == q.id or absf(o.x - q.x) > 2.3: continue
				var d: float = (q.z - o.z) * s - 5.0
				if d > -3.0 and d < gap: gap = d; v = 0.0 if o.get("hazard", false) else o.speed
			var star: float = 3.0 + q.speed * 1.0 + q.speed * (q.speed - v) / 3.5; var a: float = 1.4 * (1.0 - pow(q.speed / (14.0 + q.lane), 4.0) - pow(maxf(star, 0.0) / maxf(gap, 0.4), 2.0)); q.brake = 1.0 if a < -0.6 or q.speed < 0.1 else 0.0; q.speed = clampf(q.speed + maxf(a, -8.0) * dt, 0.0, 30.0); q.z -= s * q.speed * dt

func _ready() -> void:
	for a in OS.get_cmdline_user_args(): opt[a.trim_prefix("--").get_slice("=", 0)] = a.get_slice("=", 1)
	if opt.has("test"): _test(); return
	var hour: String = opt.get("hour", "day"); night = 1.0 if hour == "night" else 0.35 if hour == "dusk" else 0.0; wet = 0.9 if hour == "rain" else 0.0; _stage(hour); _world(int(opt.get("seed", "3")), opt.get("event", "junction_bump"))
	_shoot()

func _world(sd: int, id: String) -> void:
	for n: Node in nodes.values(): n.free()
	nodes = {}; if is_instance_valid(road): road.free()
	road = Road.new(); ego = 0.0; now = 1.0e6; road.fill(26, sd, ["sedan", "suv"]); if ev: ev.free()
	ev = CastEvents.new(); add_child(ev); ev.at_m = -3.0; _tick(1.0 / 30.0); ev._offer({"id": id, "t0": now, "t1": now + 30.0, "distance": 100.0, "bearing": 0.0, "side": 1, "seed": sd, "tags": ["crash"]})

func _scene() -> CastCrash:
	for s: Dictionary in ev._on.values(): if s.do == "wreck": return s.scene
	return null

func _tick(dt: float) -> void:
	now += dt; var sc := _scene(); var want := speed
	if opt.has("stop") and sc and sc.state == "play" and sc.t > 0.5: want = 0.0 if _far(sc) < float(opt.stop) + speed * speed / 7.0 else speed
	_v = move_toward(_v, want, 3.5 * dt); ego += _v * dt; road.me = ego; road.step(dt)
	var c := {"slug": "test", "x": 0.0, "y": 0.0, "z": -ego, "yaw": 0.0, "speed": _v, "fwd": Vector2(0, -1), "origin": [0.0, 0.0, -ego], "night": night, "wetness": wet, "rain": 0.6 if wet > 0.5 else 0.0, "now": now, "wind": Vector2(1.5, 0.8), "graph": road, "reacts": true, "director": road, "traffic": road.cars, "hour": 12.0, "sea": -3.0, "left_hand": false, "cut": false}
	ev.step(dt, c, road, road.cars)
	if opt.has("test"): return
	var seen := {}
	for q: Dictionary in road.cars:
		if q.z + ego < -420.0 or q.z + ego > 12.0: continue
		seen[q.id] = true
		if not nodes.has(q.id): var n: TrafficCar = (load("res://vehicle/traffic/%s.tscn" % q.kind) as PackedScene).instantiate(); add_child(n); nodes[q.id] = n
		var n: TrafficCar = nodes[q.id]; n.position = Vector3(q.x, 0, q.z + ego); n.rotation.y = q.yaw; n.drive({"id": q.id, "seed": q.seed, "speed": q.speed, "brake": q.get("brake", 0.0), "night": night, "wetness": wet}, dt)
	for id: int in nodes.keys(): if not seen.has(id): nodes[id].queue_free(); nodes.erase(id)
var _v := 19.0
func _far(sc: CastCrash) -> float: return -(sc.position.z)

func _exit_tree() -> void: if is_instance_valid(road): road.free()

func _shoot() -> void:
	RenderingServer.render_loop_enabled = false; var times := String(opt.get("at", "2,6")).split(","); var sc: CastCrash = null; var guard := 0
	for q in times:
		var at := float(q)
		while guard < 30 * 200:
			sc = _scene()
			if sc and sc.state == "play" and (sc.t - (sc.plan.first if not sc.after else sc.plan.seconds() + 40.0) >= at - 0.2) and (not sc.after or _far(sc) < float(opt.get("near", "60"))): break
			_tick(1.0 / 30.0); guard += 1
			if guard % 30 == 0: await get_tree().process_frame
			if guard > 30 * 190: print("CRASH shot waits: ", sc.why if sc else "no scene")
		if sc == null or sc.state != "play": print("CRASH shot: nothing played: ", ev.missed); break
		RenderingServer.render_loop_enabled = true
		for i in 6: _tick(1.0 / 30.0); _follow(sc); await RenderingServer.frame_post_draw
		var f := "%s_%s.png" % [opt.get("out", "/tmp/crash"), q]; get_viewport().get_texture().get_image().save_png(f)
		if opt.has("both"):                                   # and the same moment from the wallpaper's own place
			cam.position = Vector3(0, 1.85, 6.4); cam.rotation = Vector3(-0.035, 0, 0); cam.fov = 30.0 if _far(sc) > 60.0 else 54.0
			for i in 2: await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png(f.replace(".png", "_from_us.png")); cam.fov = 54.0
		RenderingServer.render_loop_enabled = false
		print("CRASH shot ", f, " story ", sc.plan.story, " t ", snappedf(sc.t, 0.01), " first ", snappedf(sc.plan.first, 0.01), " rest ", snappedf(sc.plan.rest, 0.01), " ahead ", snappedf(_far(sc), 0.1), " m, guests ", road.told.size(), " taken ", road.taken, " triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), " draws ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME))
	get_tree().quit()
## Beside the first car, or where the chase camera is.
func _follow(sc: CastCrash) -> void:
	if not opt.has("cam"): return
	var v := PackedFloat32Array(Array(String(opt.cam).split(",")).map(func(x: String) -> float: return float(x))); var o := sc.position + sc.cars[0].position; cam.look_at_from_position(o + Vector3(v[0], v[1], v[2]), o + Vector3(v[3], v[4], v[5]))

func _stage(hour: String) -> void:
	var env := Environment.new(); var sky := Sky.new(); var sm := PhysicalSkyMaterial.new(); sky.sky_material = sm; sky.process_mode = Sky.PROCESS_MODE_QUALITY; env.background_mode = Environment.BG_SKY; env.sky = sky; env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY; env.tonemap_mode = Environment.TONE_MAPPER_AGX; env.ssao_enabled = true; env.ssao_radius = 0.7; env.ssao_intensity = 1.6; env.fog_enabled = true; env.fog_density = 0.0009; env.fog_light_color = Color(0.72, 0.78, 0.85); env.glow_enabled = true; env.glow_intensity = 0.4; env.glow_hdr_threshold = 1.3; env.ssr_enabled = hour == "rain"
	var lux: float = {"day": 90000.0, "dusk": 9000.0, "night": 0.3, "rain": 9000.0}[hour]; var ca := CameraAttributesPhysical.new(); ca.exposure_aperture = {"day": 13.0, "dusk": 5.0, "night": 1.8, "rain": 5.0}[hour]; ca.exposure_shutter_speed = 60.0; ca.exposure_sensitivity = {"day": 90.0, "dusk": 100.0, "night": 900.0, "rain": 130.0}[hour]; ca.frustum_far = 3000.0; env.background_intensity = {"day": 9000.0, "dusk": 1500.0, "night": 0.6, "rain": 2600.0}[hour]; env.fog_light_energy = env.background_intensity * 0.6
	if hour == "night" or hour == "rain": var plain := ProceduralSkyMaterial.new(); var c := Color(0.55, 0.58, 0.62) if hour == "rain" else Color(0.25, 0.28, 0.4); plain.sky_top_color = c; plain.sky_horizon_color = c.lightened(0.1); plain.ground_horizon_color = c; plain.ground_bottom_color = c * 0.3; sky.sky_material = plain
	var w := WorldEnvironment.new(); w.environment = env; w.camera_attributes = ca; add_child(w); var sun := DirectionalLight3D.new(); sun.light_intensity_lux = lux * (0.03 if hour == "rain" else 1.0); sun.light_temperature = 5400.0 if hour != "dusk" else 3400.0; sun.shadow_enabled = true; sun.light_angular_distance = 0.53; sun.directional_shadow_max_distance = 180.0; var el := deg_to_rad(42.0 if hour != "dusk" else 11.0); add_child(sun); sun.look_at_from_position(Vector3.ZERO, -Vector3(-0.75 * cos(el), sin(el), 0.65 * cos(el)))
	var slab := func(at: Vector3, size: Vector3, m: Material) -> void: var n := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = size; n.mesh = b; n.material_override = m; n.position = at; add_child(n)
	var tar := ShaderMaterial.new(); tar.shader = Shader.new(); tar.shader.code = "shader_type spatial; uniform float wet = 0.0; varying vec3 p; float h(vec2 q) { vec3 a = fract(q.xyx * 0.1031); a += dot(a, a.yzx + 33.33); return fract((a.x + a.y) * a.z); } float n(vec2 q) { vec2 i = floor(q), f = fract(q); f = f * f * (3.0 - 2.0 * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); } void vertex() { p = VERTEX; } void fragment() { float far = length(VERTEX); float a = 0.125 + 0.035 * (n(p.xz * vec2(1.3, 0.12)) - 0.5) + 0.05 * (n(p.xz * 90.0) - 0.5) * smoothstep(40.0, 5.0, far) + 0.02 * (n(p.xz * 0.35) - 0.5); vec3 c = vec3(a, a * 0.985, a * 0.96); float line = 0.0; for (int i = 0; i < 5; i++) { float x = float[](-10.1, -6.4, -2.75, 1.8, 5.5)[i]; float d = smoothstep(0.075, 0.06, abs(p.x - x)); if (i == 1 || i == 3) d *= step(fract(p.z / 12.0), 0.26); line = max(line, d); } c = mix(c, vec3(0.55), line * (0.6 + 0.4 * n(p.xz * 14.0))); float pud = smoothstep(0.35, 0.65, n(p.xz * vec2(0.8, 0.17))); ALBEDO = c * mix(1.0, 0.45, wet); ROUGHNESS = mix(0.88, mix(0.32, 0.06, pud), wet); SPECULAR = 0.5; }"; tar.set_shader_parameter("wet", wet)
	var grey := StandardMaterial3D.new(); grey.albedo_color = Color(0.62, 0.60, 0.56); grey.roughness = 0.85; var green := StandardMaterial3D.new(); green.albedo_color = Color(0.20, 0.24, 0.12); green.roughness = 0.95; var sea := StandardMaterial3D.new(); sea.albedo_color = Color(0.05, 0.16, 0.19); sea.roughness = 0.12
	slab.call(Vector3(-2.3, -0.1, -380), Vector3(18.0, 0.2, 900), tar); slab.call(Vector3(-11.6, 0.42, -380), Vector3(0.35, 0.84, 900), grey); slab.call(Vector3(7.0, 0.42, -380), Vector3(0.35, 0.84, 900), grey); slab.call(Vector3(0, -2.2, -380), Vector3(2400, 0.2, 2400), sea); slab.call(Vector3(-150, 1.4, -480), Vector3(90, 7, 500), green)
	if hour == "night": for i in 9: var l := SpotLight3D.new(); l.position = Vector3(-10.6 if i % 2 else 6.0, 9.0, -8.0 - i * 18.0); l.rotation.x = -PI / 2; l.spot_range = 22.0; l.spot_angle = 66.0; l.light_temperature = 3600.0; l.light_intensity_lumens = 14000.0; add_child(l)
	cam = Camera3D.new(); cam.fov = 54.0; cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.far = 3000.0; cam.position = Vector3(0, 1.85, 6.4); cam.rotation.x = -0.035; add_child(cam); cam.current = true; cam.fov = rad_to_deg(2.0 * atan(tan(deg_to_rad(27.0)) / float(opt.get("zoom", "1")))); get_viewport().msaa_3d = Viewport.MSAA_4X

# ---------------------------------------------------------------- without a picture
func ok(c: bool, what: String) -> void:
	if not c: bad += 1; print("FAIL ", what)
func _test() -> void:
	for id: String in ["junction_bump", "supercar_spin", "load_shed", "recovery_truck"]:
		_v = speed; _world(5, id); var sc := _scene(); ok(sc != null, id + " opens"); var began := -1.0; var last := {}; var jump := 0.0; var gap := 1e9; var before := {}; var over := false; var closest := 1e9
		for i in 30 * 150:
			for q: Dictionary in road.cars: before[q.id] = Vector3(q.x, 0, q.z)
			_tick(1.0 / 30.0)
			if i % 6 == 0: await get_tree().process_frame
			sc = _scene()
			if sc == null: over = true; break
			if sc.state != "play": continue
			if began < 0.0: began = i / 30.0
			for k in sc.plan.cars.size():
				var n := sc.cars[k]; var p := sc.position + n.position + Vector3(0, 0, -ego); var car := sc.plan.cars[k]; var side := absf(p.x) - absf(sin(n.rotation.y)) * car.hl - absf(cos(n.rotation.y)) * car.hw; gap = minf(gap, side)
				if last.has(car.id): jump = maxf(jump, (last[car.id] as Vector3).distance_to(p) - 1.05)
				elif before.has(car.id): jump = maxf(jump, (before[car.id] as Vector3).distance_to(p) - 1.05)
				last[car.id] = p
			closest = minf(closest, absf(_far(sc)))
		print("STAGE ", id, " began ", snappedf(began, 0.1), " s, taken ", road.taken, ", free beside our middle ", snappedf(gap, 0.01), " m, largest leap ", snappedf(jump, 0.01), " m, passed at ", snappedf(closest, 0.1), " m, over ", over, " missed ", ev.missed)
		ok(began >= 0.0, id + " plays"); ok(gap > 1.9, id + " leaves our lane free"); ok(jump < 0.25, id + " takes the cars over without a leap"); ok(over, id + " ends behind us")
	print("P992 crash staging: ", bad, " failed"); get_tree().quit(1 if bad else 0)
