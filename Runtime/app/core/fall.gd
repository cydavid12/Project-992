class_name Fall extends Node3D
## Rain, snow, their splashes, the spray of every moving car and mist low over the road: gathers once a frame what core/fall_effect.gd draws.
## `quality` 0..1 scales the numbers. `on = false` (or --no-fall) switches all of it off.
const WRAP := 3072.0                  # a multiple of every box in the shader
const NEAR := 2600; const FAR := 5200; const SPLASH := 5200; const PER_CAR := 80; const CARS := 8; const LAMPS := 16
var quality := 1.0
var on := true
var umbrellas := 0.0                  # share of the people with an umbrella who have it open now: hook for the cast (see umbrella_up)
var numbers := {}                     # what was drawn last, for tests and the profile
var effect: FallEffect
var _drift := Vector2.ZERO; var _clock := 0.0; var _waft := 0.0
var _was := {}                        # car -> [place, speed], to see how fast it moves
var _veil := Vector4(0.0, 0.3, 0.0, 1.0)

func follow(cam: Camera3D, cam_world: Vector3, cam_velocity: Vector3, w: Dictionary, light: Color, delta: float) -> void:
	var rain := clampf(w.get("rain", 0.0), 0.0, 1.0); var snow := clampf(w.get("snowfall", 0.0), 0.0, 1.0); var wet := clampf(w.get("wetness", 0.0), 0.0, 1.0); var amount := maxf(rain, snow)
	umbrellas = move_toward(umbrellas, smoothstep(0.08, 0.35, rain), delta / (25.0 if rain > 0.08 else 70.0)) if delta > 0.0 else smoothstep(0.08, 0.35, rain)
	_clock = fposmod(_clock + delta, 600.0); var main := get_parent(); var air := Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)); var gust := gust_at(_clock, float(w.get("gust", air.length() * 1.6)) / maxf(air.length(), 0.5)); air *= gust
	_drift += air * delta; _drift = Vector2(fposmod(_drift.x, WRAP), fposmod(_drift.y, WRAP)); _waft = fposmod(_waft + delta * 0.12, 4096.0)
	var cars := _cars(main, cam, w, delta) if wet > 0.12 or rain > 0.05 else []; _mist(w, delta)
	var some := on and (amount > 0.02 or _veil.x > 0.0008 or cars.any(func(c: Array) -> bool: return c[11] > 0.02))
	if effect == null:
		if not some or not is_instance_valid(main) or main.get("rig") == null: return
		effect = FallEffect.new()
	var comp: Compositor = main.rig.world_env.compositor if main.get("rig") and main.rig.get("world_env") else null
	if comp and not effect in comp.compositor_effects:                      # right behind the shutter blur
		var list := comp.compositor_effects; var at := list.find(main.rig.get("lens")); list.insert(at + 1 if at >= 0 else list.size(), effect); comp.compositor_effects = list
	effect.enabled = some
	if not some: effect.draws = []; numbers = {}; return
	var k := clampf(quality, 0.0, 1.0); var plan := []
	if _veil.x > 0.0008: plan.append([4, 1])
	var throwing := cars.filter(func(c: Array) -> bool: return c[11] > 0.02).size()
	if throwing > 0: plan.append([3, int(PER_CAR * maxf(k, 0.5)) * cars.size()])
	if rain > 0.02 and snow < 0.02: plan.append([2, int(SPLASH * k * rain)])
	if amount > 0.02: plan.append([1, int(FAR * k * amount)]); plan.append([0, int(NEAR * k * pow(amount, 0.8))])
	plan = plan.filter(func(q: Array) -> bool: return q[1] > 0)
	var rig: Node = main.rig; var lens: Object = rig.get("lens"); var car: Node3D = main.car; var n := car.global_basis.y.normalized(); var e := cam.global_position; var f := -cam.global_basis.z; f.y = 0.0; f = f.normalized()
	var bal: Vector3 = lens.balance if lens else Vector3.ONE; var lamps := _lamps(main, e, f)
	var d := PackedFloat32Array([0.0, 0.0, (float(lens.shutter) if lens else 0.5) / 30.0, 0.0,
		fposmod(cam_world.x, WRAP), fposmod(cam_world.y, WRAP), fposmod(cam_world.z, WRAP), _clock, _drift.x, _drift.y, 0.0, 1.0 if snow > rain else 0.0, air.x, 0.0, air.y, amount, cam_velocity.x, cam_velocity.y, cam_velocity.z, wet, f.x, 0.0, f.z, gust,
		n.x, n.y, n.z, -n.dot(car.global_position - e), light.r, light.g, light.b, float(lens.film) if lens else 0.0, bal.x, bal.y, bal.z, float(lens.film_stops) if lens else 0.0, _veil.x, _veil.y, _waft, _veil.w, lamps.size(), cars.size(), float(lens.colour) if lens else 1.0, 0.0])
	for i in LAMPS: d.append_array(lamps[i] if i < lamps.size() else [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
	for i in 12: d.append_array(cars[i] if i < cars.size() else [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
	effect.data = d; effect.draws = plan; numbers = {"draws": plan, "lamps": lamps.size(), "cars": cars.size(), "gust": gust}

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
	elif rain < 0.05 and fog > 0.35: aim = Vector4(0.030 * smoothstep(0.35, 0.7, fog) * smoothstep(7.0, 2.0, blow), 2.4, 0.0, 9.0)
	elif rain < 0.05 and wet > 0.08: aim = Vector4(0.045 * smoothstep(0.25, 0.7, sun) * smoothstep(0.08, 0.4, wet) * smoothstep(8.0, 3.0, blow), 0.8, 0.0, 1.3)
	if _veil.x < 0.0009 or delta <= 0.0: _veil.y = aim.y; _veil.w = aim.w             # its shape changes only while nothing is seen
	elif aim.y != _veil.y: aim.x = 0.0
	_veil.x = aim.x if delta <= 0.0 else move_toward(_veil.x, aim.x, delta * 0.004)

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
