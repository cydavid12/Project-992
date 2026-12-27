class_name Fall extends Node3D
## Rain, snow, their splashes, the spray of every moving car and mist low over the road: gathers once a frame what core/fall_effect.gd draws.
## `quality` 0..1 scales the numbers. `on = false` (or --no-fall) switches all of it off.
const WRAP := 3072.0                  # a multiple of every box in the shader
const NEAR := 5200; const FAR := 8800; const SPLASH := 3900; const SWATHE := 420; const PER_CAR := 60; const CARS := 8; const LAMPS := 16
var quality := 1.0
var on := true
var umbrellas := 0.0                  # share of the people with an umbrella who have it open now: hook for the cast (see umbrella_up)
var numbers := {}                     # what was drawn last, for tests and the profile
var effect: FallEffect
var _drift := Vector2.ZERO; var _clock := 0.0; var _waft := 0.0
var _was := {}                        # car -> [place, speed], to see how fast it moves
var _veil := Vector4(0.0, 0.3, 0.0, 1.0)
var _first := 3                       # pictures at the start in which the pass runs for nothing
var _far := 0.0                       # how much the showers kilometres away show now
## Where showers stand when the sky is broken: over the ocean, the bay and the Everglades; metres east and south of Miami's origin, half width. Outside every street of the drive.
const SHOWERS := [[9500.0, -1800.0, 1300.0], [8200.0, 6200.0, 900.0], [1200.0, 8800.0, 1500.0], [-11000.0, 2500.0, 1700.0]]

func follow(cam: Camera3D, cam_world: Vector3, cam_velocity: Vector3, w: Dictionary, light: Color, delta: float) -> void:
	var rain := clampf(w.get("rain", 0.0), 0.0, 1.0); var snow := clampf(w.get("snowfall", 0.0), 0.0, 1.0); var wet := clampf(w.get("wetness", 0.0), 0.0, 1.0); var amount := maxf(rain, snow)
	if main_car() and main_car().has_meta("spray_elsewhere") and not on: main_car().remove_meta("spray_elsewhere")
	light = air_light(light, get_parent().rig) + _flash(); umbrellas = move_toward(umbrellas, smoothstep(0.08, 0.35, rain), delta / (25.0 if rain > 0.08 else 70.0)) if delta > 0.0 else smoothstep(0.08, 0.35, rain)
	_clock = fposmod(_clock + delta, 600.0); var main := get_parent(); var air := Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)); var gust := gust_at(_clock, float(w.get("gust", air.length() * 1.6)) / maxf(air.length(), 0.5)); air *= gust
	_drift += air * delta; _drift = Vector2(fposmod(_drift.x, WRAP), fposmod(_drift.y, WRAP)); _waft = fposmod(_waft + delta * 0.12, 4096.0)
	var cars := _cars(main, cam, w, delta) if wet > 0.12 or rain > 0.05 else []; _mist(w, delta)
	var early := _first > 0; if early and delta > 0.0 and (effect != null and effect.runs > 0 or DisplayServer.get_name() == "headless"): _first -= 1      # counted from the first time it was really drawn: pictures may be held back while the city loads
	var some := early or on and (amount > 0.02 or _veil.x > 0.0008 or _far > 0.004 or _far_aim(w) > 0.004 or cars.any(func(c: Array) -> bool: return c[11] > 0.02))
	if effect == null:
		if not some or not is_instance_valid(main) or main.get("rig") == null: return
		effect = FallEffect.new()
	var comp: Compositor = main.rig.world_env.compositor if main.get("rig") and main.rig.get("world_env") else null
	if comp and not effect in comp.compositor_effects:                      # right behind the shutter blur
		var list := comp.compositor_effects; var at := list.find(main.rig.get("lens")); list.insert(at + 1 if at >= 0 else list.size(), effect); comp.compositor_effects = list
	effect.enabled = some
	if not some: effect.draws = []; numbers = {}; return
	var k := clampf(quality, 0.0, 1.0); var plan := []; var begin := smoothstep(0.02, 0.16, amount)      # the first drops come one by one
	var showers := _showers(main, cam_world, w, delta); if _far > 0.004: plan.append([6, SHOWERS.size()])
	if _veil.x > 0.0008: plan.append([4, 1])
	var throwing := cars.filter(func(c: Array) -> bool: return c[11] > 0.02).size()
	if throwing > 0: plan.append([3, int(PER_CAR * maxf(k, 0.5)) * cars.size()])
	if rain > 0.02 and snow < 0.02: plan.append([2, int(SPLASH * k * rain)])
	var rims := _drips(main, cam_world, f_of(cam), rain, wet, delta); if _dripping > 0: plan.append([7, 40 * _dripping])
	if rain > 0.12 and snow < 0.02: plan.append([5, int(SWATHE * k * smoothstep(0.1, 0.8, rain))])
	if amount > 0.02: plan.append([1, int(FAR * k * begin * pow(amount, 0.8))]); plan.append([0, int(NEAR * k * begin * pow(amount, 0.6))])
	plan = plan.filter(func(q: Array) -> bool: return q[1] > 0)
	if early and plan.is_empty(): plan = [[6, 1]]      # nothing to see: the program is built behind the still picture of the start, not when the first drop falls
	var rig: Node = main.rig; var lens: Object = rig.get("lens"); var car: Node3D = main.car; var n := car.global_basis.y.normalized(); var e := cam.global_position; var f := -cam.global_basis.z; f.y = 0.0; f = f.normalized()
	var bal: Vector3 = lens.balance if lens else Vector3.ONE; var lamps := _lamps(main, e, f)
	var d := PackedFloat32Array([0.0, 0.0, 0.010, 0.0,
		fposmod(cam_world.x, WRAP), fposmod(cam_world.y, WRAP), fposmod(cam_world.z, WRAP), _clock, _drift.x, _drift.y, 0.0, 1.0 if snow > rain else 0.0, air.x, 0.0, air.y, amount, cam_velocity.x, cam_velocity.y, cam_velocity.z, wet, f.x, 0.0, f.z, gust,
		n.x, n.y, n.z, -n.dot(car.global_position - e), light.r, light.g, light.b, float(lens.film) if lens else 0.0, bal.x, bal.y, bal.z, float(lens.film_stops) if lens else 0.0, _veil.x, _veil.y, _waft, _veil.w, lamps.size(), cars.size(), float(lens.colour) if lens else 1.0, 0.0])
	for i in LAMPS: d.append_array(lamps[i] if i < lamps.size() else [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
	for i in 12: d.append_array(cars[i] if i < cars.size() else [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
	d.append_array(showers); d.append_array(rims); effect.data = d; effect.draws = plan; numbers = {"draws": plan, "lamps": lamps.size(), "cars": cars.size(), "throwing": throwing, "gust": gust}

## What a drop shows of its surroundings. By day the open sky. At night the sky over a city is far darker than the lit street the exposure is made for, and what little there is has the colour of
## the lamps: with the camera's white balance on top the rain came out blue. The lamps light it one by one (shader).
static func air_light(c: Color, rig: Object) -> Color:
	var night: float = clampf(float(rig.get("night")), 0.0, 1.0) if rig and rig.get("night") != null else 0.0; if night <= 0.0: return c
	var bal: Vector3 = rig.lens.balance if rig.get("lens") else Vector3.ONE; var g := c.get_luminance(); var warm := Vector3(g / maxf(bal.x, 0.1), g / maxf(bal.y, 0.1), g / maxf(bal.z, 0.1)); return c.lerp(Color(warm.x, warm.y, warm.z) * 0.30, night)
func main_car() -> Node: var m := get_parent(); return m.car if m and m.get("car") is Node else null
## A stroke of lightning lights every drop for its moment. The sky's own show (cast/heavens.gd, group "heavens") says how bright it is now; without it nothing flashes. Thunder is its hook too.
func _flash() -> Color:
	var sky := get_tree().get_first_node_in_group("heavens") if is_inside_tree() else null; if sky == null: return Color(0, 0, 0)
	var storm: Variant = sky.get("storm"); var lit: Variant = storm.get("now_lit") if storm is Object else sky.get("now_lit"); var e := clampf(float(lit), 0.0, 3.0) if lit != null else 0.0
	return Color(0.16, 0.18, 0.21) * e

## Showers far off: under a broken sky of the warm months and before and after rain here. Thick air hides them, and so does the rain in front of the eye.
static func _far_aim(w: Dictionary) -> float:
	var cloud: float = w.get("cloud", 0.0); var rain: float = w.get("rain", 0.0); var fog: float = w.get("fog", 0.0); var warm := smoothstep(17.0, 26.0, float(w.get("temperature", 24.0)))
	return 0.62 * smoothstep(0.32, 0.6, cloud) * lerpf(0.35, 1.0, warm) * (1.0 - smoothstep(0.25, 0.7, rain)) * (1.0 - smoothstep(0.30, 0.42, fog))
func _showers(main: Node, at: Vector3, w: Dictionary, delta: float) -> PackedFloat32Array:
	var aim := _far_aim(w) if main.get("slug") in ["miami", null] else 0.0; _far = aim if delta <= 0.0 else move_toward(_far, aim, delta * 0.004); var out := PackedFloat32Array(); var t: float = main.civil_unix() if main.has_method("civil_unix") else 0.0; var blow := Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0))
	for i in SHOWERS.size():
		var q: Array = SHOWERS[i]; var u := fposmod(t / (2100.0 + 260.0 * i) + 0.31 * i, 1.0); var live := smoothstep(0.0, 0.22, u) * smoothstep(1.0, 0.70, u)      # grows, wanders with the wind for half an hour, rains out
		var p := Vector2(q[0], q[1]) + blow * (u - 0.5) * 420.0
		out.append_array([p.x - at.x, -at.y, p.y - at.z, float(q[2]) * lerpf(0.6, 1.1, u), blow.length() * 38.0 * signf(blow.x + 0.01), 950.0, _far * live, 13.7 * i + floorf(t / (2100.0 + 260.0 * i) + 0.31 * i) * 3.1])
	return out

static func f_of(cam: Camera3D) -> Vector3: var f := -cam.global_basis.z; f.y = 0.0; return f.normalized()
## Rims of awnings and umbrellas near the camera (tools/drips.gd found them once for the whole city). They go on dripping for some minutes after the rain. [end, length, direction, how fast] times 12
const RIMS := 12
var _rims := {}; var _rims_of := ""; var _near := []; var _dripping := 0; var _look := 0.0; var _drip := 0.0
func open_rims(dir: String) -> void:
	_rims = {}; _rims_of = dir; _near = []; var f := FileAccess.open(dir.path_join("drips.bin"), FileAccess.READ) if dir != "" else null
	if f == null or f.get_32() != 0x31445039: return
	var n := f.get_32(); var all := f.get_buffer(n * 24).to_float32_array()
	for i in all.size() / 6: _rims.get_or_add(Vector2i(floori(all[i * 6] / 32.0), floori(all[i * 6 + 2] / 32.0)), PackedFloat32Array()).append_array(all.slice(i * 6, i * 6 + 6))
func _drips(main: Node, at: Vector3, f: Vector3, rain: float, wet: float, delta: float) -> PackedFloat32Array:
	var out := PackedFloat32Array(); out.resize(RIMS * 8); _dripping = 0; var aim := smoothstep(0.05, 0.6, rain); _drip = aim if delta <= 0.0 else move_toward(_drip, aim, delta / (20.0 if aim > _drip else 240.0))
	var src: Object = main.tiles.source if main.get("tiles") else null; var dir: String = src.dir if src is WorldSource else ""
	if dir != _rims_of: open_rims(dir)
	if _rims.is_empty() or _drip < 0.02 or wet < 0.02: return out
	_look -= delta
	if _look <= 0.0 or delta <= 0.0:
		_look = 0.25; _near = []; var c := Vector2i(floori(at.x / 32.0), floori(at.z / 32.0))
		for x in range(c.x - 1, c.x + 2): for z in range(c.y - 1, c.y + 2):
			var e: PackedFloat32Array = _rims.get(Vector2i(x, z), PackedFloat32Array())
			for i in e.size() / 6:
				var a := Vector3(e[i * 6], e[i * 6 + 1], e[i * 6 + 2]); var b := Vector3(e[i * 6 + 3], e[i * 6 + 4], e[i * 6 + 5]); var to := (a + b) * 0.5 - at; var far := to.length()
				if far < 28.0 and to.dot(f) > 0.5: _near.append([far, a, b])
		_near.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0]); _near = _near.slice(0, RIMS)
	for i in _near.size():
		var a: Vector3 = _near[i][1] - at; var b: Vector3 = _near[i][2] - at; var l := a.distance_to(b); var d := (b - a) / l
		for k in 8: out[i * 8 + k] = [a.x, a.y, a.z, l, d.x, d.y, d.z, _drip][k]
	_dripping = _near.size(); return out

## Gusts: share of the mean wind that blows now. Swells of 7 to 40 seconds, never below a third.
static func gust_at(t: float, ratio: float) -> float:
	var s := 0.5 + 0.25 * sin(t * 0.157) + 0.16 * sin(t * 0.41 + 1.3) + 0.09 * sin(t * 0.89 + 4.0); return maxf(lerpf(2.0 - clampf(ratio, 1.0, 2.2), clampf(ratio, 1.0, 2.2), s), 0.33)

## Hook for people: true while the person with this number holds the umbrella up. Not everybody opens or shuts it in the same moment.
static func umbrella_up(share: float, key: int) -> bool: return share > 0.0 and float(absi(hash(key)) % 97) / 97.0 < share

## Mist over the road: banks on calm murky mornings, steam when the sun comes out on a wet road, water bouncing in a cloudburst. [per metre, height, -, metres a lump]
func _mist(w: Dictionary, delta: float) -> void:
	var rain: float = w.get("rain", 0.0); var fog: float = w.get("fog", 0.0); var wet: float = w.get("wetness", 0.0); var blow := Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)).length(); var up: Variant = get_parent().rig.get("sun_dir") if get_parent() and get_parent().get("rig") else null; var sun: float = clampf(up.y * 3.0, 0.0, 1.0) * (1.0 - float(w.get("cloud", 0.5))) if up is Vector3 else 0.0
	var aim := Vector4(0.0, _veil.y, 0.0, _veil.w)
	if rain > 0.5: aim = Vector4(0.16 * (rain - 0.5), 0.35, 0.0, 0.9)
	elif rain < 0.05 and fog <= 0.35 and up is Vector3 and up.y > -0.12 and up.y < 0.34 and _morning(): aim = Vector4(0.010 * smoothstep(-0.12, 0.0, up.y) * smoothstep(0.34, 0.16, up.y) * smoothstep(5.0, 1.5, blow) * smoothstep(0.3, 0.6, float(w.get("humidity", 0.5))), 1.7, 0.0, 14.0)      # the night's damp over lawns and water till the sun is up
	elif rain < 0.05 and fog > 0.35: aim = Vector4(0.030 * smoothstep(0.35, 0.7, fog) * smoothstep(7.0, 2.0, blow), 2.4, 0.0, 9.0)
	elif rain < 0.05 and wet > 0.08: aim = Vector4(0.045 * smoothstep(0.25, 0.7, sun) * smoothstep(0.08, 0.4, wet) * smoothstep(8.0, 3.0, blow), 0.8, 0.0, 1.3)
	if _veil.x < 0.0009 or delta <= 0.0: _veil.y = aim.y; _veil.w = aim.w             # its shape changes only while nothing is seen
	elif aim.y != _veil.y: aim.x = 0.0
	_veil.x = aim.x if delta <= 0.0 else move_toward(_veil.x, aim.x, delta * 0.004)

func _morning() -> bool: var m := get_parent(); return m.has_method("civil_unix") and fposmod(m.civil_unix(), 86400.0) < 43200.0

## The nearest cars that move: [x y z height, forward speed, velocity power, half width, rear axle, length, tail lamps]. The Porsche is always first.
func _cars(main: Node, cam: Camera3D, w: Dictionary, delta: float) -> Array:
	var e := cam.global_position; var out := []; var seen := {}; var kp: float = main.rig.kcd_to_picture() / 1000.0 if main.rig.has_method("kcd_to_picture") else 0.001; var night: float = main.rig.get("night") if main.rig.get("night") != null else 0.0
	var all: Array = [main.car]; var others: Variant = main.get("_traffic"); if others is Dictionary: all.append_array(others.values())
	var film := smoothstep(0.12, 0.7, float(w.get("wetness", 0.0))) * lerpf(0.45, 1.0, clampf(float(w.get("rain", 0.0)) * 1.3, 0.0, 1.0))
	for i in all.size():
		var c: Node3D = all[i]; if not is_instance_valid(c) or not c.is_inside_tree() or not c.visible: continue
		var p := c.global_position; var far := p.distance_to(e); var id := c.get_instance_id(); var v := Vector3.ZERO
		if _was.has(id): v = _was[id][1]; if delta > 0.0: var m: Vector3 = (p - _was[id][0]) / delta; if m.length() < 70.0: v = v.lerp(m, 0.5)      # a jump (new origin, new car) is no speed
		seen[id] = [p, v]
		if i > 0 and (far > 75.0 or (p - e).dot(-cam.global_basis.z) < -6.0): continue
		var box := _box(c); var speed := v.length(); var f := -c.global_basis.z; var tail := 0.0; var ch: Variant = c.get("channels")
		if ch is Dictionary: tail = 9.0 * float(ch.get("running", 0.0)) * night + 70.0 * float(ch.get("brake", 0.0))
		elif c.get("_sent") is Dictionary: var l: Vector4 = c._sent.get("lamps_a", Vector4.ZERO); tail = 8.0 * l.z + 60.0 * l.w
		else: tail = 8.0 * night
		out.append([p.x - e.x, p.y - e.y, p.z - e.z, box.size.y, f.x, f.y, f.z, speed, v.x, v.y, v.z, 0.0, box.size.x * 0.5, box.size.z * 0.29, box.size.z, tail * kp * 1.0])
		var o: Array = out[-1]; o[11] = film * smoothstep(3.0, 20.0, speed) * (1.0 if box.size.y < 1.9 else 1.5)      # lorries and buses throw far more
		o.append(far if i > 0 else -1.0)
	_was = seen; out.sort_custom(func(a: Array, b: Array) -> bool: return a[16] < b[16]); out = out.slice(0, CARS)
	for o: Array in out: o.resize(16)
	if on and not main.car.has_meta("spray_elsewhere"): main.car.set_meta("spray_elsewhere", true)      # car.gd then leaves its own water puffs out
	return out

var _boxes := {}
func _box(c: Node3D) -> AABB:
	var key: Variant = c.get_instance_id(); var now: Variant = c.get("_now"); if now is Dictionary and now.has("root"): key = now.root.get_instance_id()
	if _boxes.has(key): return _boxes[key]
	var b := AABB(Vector3(-0.92, 0, -2.3), Vector3(1.84, 1.35 if c == get_parent().car else 1.55, 4.6))
	if now is Dictionary and not (now.get("parts", []) as Array).is_empty(): b = (now.parts[0] as MeshInstance3D).mesh.get_aabb()
	_boxes[key] = b; return b

## Street lamps, our own beams and the head lamps that come towards us, as [place cosine, picture units, axis shape]. Nearest first.
func _lamps(main: Node, e: Vector3, f: Vector3) -> Array:
	var out := []; var kp: float = main.rig.kcd_to_picture() / 1000.0 if main.rig.has_method("kcd_to_picture") else 0.001; var pool: Variant = main.rig.get("lamps"); var physical: bool = main.rig.get("physical") if main.rig.get("physical") != null else true
	var beams := []; var ch: Variant = main.car.get("channels"); var night: float = main.rig.get("night") if main.rig.get("night") != null else 0.0
	var head: float = float(ch.get("head", 0.0)) if ch is Dictionary else clampf(night * 2.0, 0.0, 1.0)
	if head > 0.01: beams.append([main.car, 1.0, head])
	var others: Variant = main.get("_traffic")
	if head > 0.01 and others is Dictionary:
		var near := []
		for c: Node3D in others.values(): if c.visible and (c.global_position - e).dot(f) > 2.0 and c.global_basis.z.dot(f) > 0.4 and c.global_position.distance_to(e) < 60.0: near.append(c)
		near.sort_custom(func(a: Node3D, b: Node3D) -> bool: return a.global_position.distance_squared_to(e) < b.global_position.distance_squared_to(e))
		for c: Node3D in near.slice(0, 3): beams.append([c, 0.8, head])
		var after: Node3D = null      # the nearest car that follows: its beams light our spray from behind the camera
		for c: Node3D in others.values(): if c.visible and (c.global_position - e).dot(f) < 0.0 and c.global_basis.z.dot(f) < -0.7 and c.global_position.distance_to(e) < 40.0 and (after == null or c.global_position.distance_squared_to(e) < after.global_position.distance_squared_to(e)): after = c
		if after: beams.append([after, 0.8, head])
	for b: Array in beams: var c: Node3D = b[0]; var a := c.global_position - c.global_basis.z * 2.2 + Vector3.UP * 0.66 - e; var d := (-c.global_basis.z + Vector3.DOWN * 0.03).normalized(); var cd := 22000.0 * kp * float(b[1]) * float(b[2]); out.append([a.x, a.y, a.z, 0.88, cd, cd * 0.97, cd * 0.92, 0.0, d.x, d.y, d.z, -1.0])
	if pool == null or pool.get("_pool") == null: return out
	var list := []
	for l: SpotLight3D in pool._pool:
		if not l.visible: continue
		var p := l.global_position - e; var far := p.length(); if far > 45.0 or p.dot(f) < -10.0: continue
		list.append([far, l, p])
	list.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	for q: Array in list.slice(0, LAMPS - out.size()):
		var l: SpotLight3D = q[1]; var p: Vector3 = q[2]; var g := (l.light_intensity_lumens / PI * kp if physical else l.light_energy * PI) * smoothstep(45.0, 34.0, q[0]); var c := l.light_color.srgb_to_linear() * g; var d := -l.global_basis.z
		out.append([p.x, p.y, p.z, cos(deg_to_rad(l.spot_angle)), c.r, c.g, c.b, 0.0, d.x, d.y, d.z, 1.0 / maxf(l.spot_angle_attenuation, 0.05)])
	return out
