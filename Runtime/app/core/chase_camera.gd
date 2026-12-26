class_name ChaseCamera extends Camera3D
## Low rear three-quarter tracking shot (ART.md): steady, no shake, the car always in the middle. Frame-rate independent; the same drive gives the same picture. Position is relative to the car, so moving the
## origin never shakes it.
var distance := 7.2      # with these three the car takes about a third of the picture's width, road and traffic the rest
var height := 1.6
var side := -1.7         # metres to the left, the traffic side: its flank shows, no crown or lamp post comes between, and a car in the next lane passes 0.8 m beside the camera
var _yaw := 0.0
var _pull := 0.0
var _fresh := true
## Calm room: a van or SUV at the left kerb or in the next lane would meet the eye (1.7 m left is 0.75 m beside the Porsche's flank). The eye glides towards the middle long before, stays there while the row
## lasts and goes back slowly. Only sideways, never faster than about 0.6 m/s, and the Porsche stays in the middle of the picture. Off: make_room := false
const TALL := {"suv": 1.68, "suv_large": 1.86, "offroad": 2.12, "taxi_suv": 1.68, "taxi_black": 1.75, "van": 2.52, "delivery_van": 2.52, "box_truck": 3.4, "city_bus": 3.05, "coach": 3.62, "ski_bus": 3.62, "kei": 1.78, "kei_van": 1.78, "snowplough": 2.8,
	"scooter_box": 1.75, "motorcycle": 1.72}      # roofs above the lower edge of the lens, metres as built; lower cars pass under it
const AIR := 0.45             # metres kept between the eye and their flank
const NARROW := -0.2         # never nearer to the middle than this
var make_room := true
var _at := -1.7
var _slide := 0.0
var _want := -1.7
var _held := 0.0
var _kerb: Array = []         # [x, y, z, yaw, length, width] of tall parked cars, world metres
var _next := -1e9

func _init() -> void:
	keep_aspect = Camera3D.KEEP_WIDTH; fov = 54.0; near = 0.15; far = 12000.0

func cut() -> void: _fresh = true

## Asks the app for what stands or drives beside the car; before follow().
func look_round(app: Node3D, delta: float) -> void:
	if not make_room: return
	var o: PackedFloat64Array = app.origin; var car: Transform3D = app.car.transform; var sizes: Dictionary = app.director.core.sim.KINDS if app.director.get("core") else {}
	if app.elapsed - _next > 0.25 or app.elapsed < _next:
		_next = app.elapsed; _kerb.clear()
		if app.director.has_method("parked"):
			for q: Dictionary in app.director.parked(45.0): if TALL.has(q.kind): var k: Array = sizes.get(q.kind, [4.7, 1.9]); _kerb.append([q.x, q.y, q.z, q.yaw, k[0], k[1]])
		var cast: Node = app.get_node_or_null("Cast")
		if cast and cast.get("parked"):
			for n: Node3D in cast.parked._on.values(): if TALL.has(n.get_meta("kind", "")): var k: Array = sizes.get(n.get_meta("kind"), [4.7, 1.9]); _kerb.append([n.position.x + o[0], n.position.y + o[1], n.position.z + o[2], n.rotation.y, k[0], k[1]])
	var free := side; var late := Transform3D(Basis(Vector3.UP, _yaw), car.origin)      # in a corner the eye still trails along the old street
	for q: Array in _kerb: var at := Vector3(q[0] - o[0], q[1] - o[1], q[2] - o[2]); free = maxf(free, maxf(_flank(car, at, q[3], q[4], q[5]), _flank(late, at, q[3], q[4], q[5], -2.0)))
	for n: Node3D in app._traffic.values():
		var kind: String = n.get_meta("kind"); if not TALL.has(kind): continue
		var k: Array = sizes.get(kind, [4.7, 1.9]); free = maxf(free, _flank(car, n.position, n.rotation.y, k[0], k[1]))
	room(free, delta)

## Sideways place that leaves AIR to a vehicle on the left of the car's own lane, from 11 m behind to 30 m ahead; `side` when it does not matter.
func _flank(car: Transform3D, at: Vector3, yaw: float, length: float, width: float, ahead := 30.0) -> float:
	var d := at - car.origin; if absf(d.x) > 40.0 or absf(d.z) > 40.0 or absf(d.y) > 2.5: return side
	var along := -d.dot(car.basis.z); var turn := yaw - atan2(car.basis.z.x, car.basis.z.z); var half := absf(sin(turn)) * length * 0.5 + absf(cos(turn)) * width * 0.5
	if along < -11.0 - length * 0.5 or along > ahead + length * 0.5 or absf(sin(turn)) > 0.35: return side      # one that crosses is gone before the eye has moved
	var flank := d.dot(car.basis.x) + half
	var passed := along < 2.0 and flank - half < -1.2      # the Porsche is by and has moved over: the eye still has to pass it
	return flank + AIR if flank < (0.3 if passed else -0.9) and flank + AIR > side else side

## Glides to `free` (critically damped, the same at every frame rate): quickly enough inwards, unhurried back after two clear seconds.
func room(free: float, delta: float) -> void:
	free = clampf(free, side, maxf(NARROW, side))
	if free >= _want: _want = free; _held = 2.0
	else: _held -= delta; if _held <= 0.0: _want = free
	if _fresh: _at = _want; _slide = 0.0; return
	var w := 2.2 if _want > _at else 0.9; var off := _at - _want; var q := _slide + w * off; var e := exp(-w * delta)
	_at = _want + (off + q * delta) * e; _slide = (_slide - w * q * delta) * e

func follow(car: Transform3D, _speed: float, accel: float, delta: float) -> void:
	var f := -car.basis.z; var yaw := atan2(-f.x, -f.z)
	if _fresh: _yaw = yaw; _pull = 0.0; _fresh = false
	_yaw = lerp_angle(_yaw, yaw, 1.0 - exp(-delta * 3.2))
	_pull = lerpf(_pull, clampf(accel * 0.07, -0.5, 0.5), 1.0 - exp(-delta * 1.8))
	var b := Basis(Vector3.UP, _yaw)
	var eye := car.origin + b * Vector3(_at if make_room else side, height, distance + _pull)
	look_at_from_position(eye, car.origin + b * Vector3(0.35, 0.95, -0.5))
