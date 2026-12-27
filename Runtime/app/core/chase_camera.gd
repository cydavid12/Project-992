class_name ChaseCamera extends Camera3D
## Low tracking shot from straight behind (the owner, 26 December: "the camera is to the side"): steady, no shake, the car always in the middle. Frame-rate independent; the same drive gives the same picture. Position is relative to the car, so moving the
## origin never shakes it.
var distance := 7.2      # with these three the car takes about a third of the picture's width, road and traffic the rest
var height := 1.6
var side := 0.0          # metres to the left (minus) of the car's middle. It was -1.7 until 26 December; everything below still works for such an eye
var _yaw := 0.0
var _pull := 0.0
var _fresh := true
## Calm room: a van or SUV at the left kerb or in the next lane would meet the eye (1.7 m left is 0.75 m beside the Porsche's flank). The eye glides towards the middle long before, stays there while the row
## lasts and goes back slowly. Only sideways (and nearer to the car when a tall one stands right behind), never faster than about 0.6 m/s, and the Porsche stays in the middle of the picture. Off: make_room := false
const TALL := {"suv": 1.68, "suv_large": 1.86, "offroad": 2.20, "taxi_suv": 1.68, "taxi_black": 1.75, "van": 2.52, "delivery_van": 2.52, "box_truck": 3.4, "city_bus": 3.05, "coach": 3.62, "ski_bus": 3.62, "kei": 1.78, "kei_van": 1.78, "snowplough": 2.8,
	"scooter_box": 1.75, "motorcycle": 1.72}      # roofs above the lower edge of the lens, metres as built; lower cars pass under it
const AIR := 0.45             # metres kept between the eye and their flank
const NARROW := -0.2         # never nearer to the middle than this
const CLOSE := 4.3           # nor nearer to the car's middle than this
var make_room := true
var _at := 0.0
var _slide := 0.0
var _want := 0.0
var _held := 0.0
var _reach := 7.2             # the same glide for the distance: a tall vehicle right behind (it stood there when the Porsche moved in before it) lets the eye come up to CLOSE
var _pace := 0.0
var _far := 7.2
var _keep := 0.0
const LANE := 1.1            # metres the eye may be beside the line the Porsche has driven (to the left as far as `side` asks). Posts stand from 2.2 m on; in a bend the eye, which turns a little late, was carried on to them (km 2.24, 10.48, 12.50, 26.61)
var _trail := PackedFloat64Array()      # that line, newest first: x, z every half metre, world metres
var _origin := PackedFloat64Array([0.0, 0.0, 0.0])
var _places := {}             # traffic car -> [along, flank] of the picture before
var _kerb: Array = []         # [x, y, z, yaw, length, width] of tall parked cars, world metres
var _next := -1e9

func _init() -> void:
	keep_aspect = Camera3D.KEEP_WIDTH; fov = 54.0; near = 0.15; far = 12000.0

func cut() -> void: _fresh = true

## Asks the app for what stands or drives beside the car; before follow().
func look_round(app: Node3D, delta: float) -> void:
	_origin = app.origin; _leave_trail(app.car.position)
	if not make_room: return
	var o: PackedFloat64Array = app.origin; var car: Transform3D = app.car.transform; var sizes: Dictionary = app.director.core.sim.KINDS if app.director.get("core") else {}
	if app.elapsed - _next > 0.25 or app.elapsed < _next:
		_next = app.elapsed; _kerb.clear()
		if app.director.has_method("parked"):
			for q: Dictionary in app.director.parked(45.0): if TALL.has(q.kind): var k: Array = sizes.get(q.kind, [4.7, 1.9]); _kerb.append([q.x, q.y, q.z, q.yaw, k[0], k[1]])
		var cast: Node = app.get_node_or_null("Cast")
		if cast and cast.get("parked"):
			for n: Node3D in cast.parked._on.values(): if TALL.has(n.get_meta("kind", "")): var k: Array = sizes.get(n.get_meta("kind"), [4.7, 1.9]); _kerb.append([n.position.x + o[0], n.position.y + o[1], n.position.z + o[2], n.rotation.y, k[0], k[1]])
	var free := side; var back := distance; var late := Transform3D(Basis(Vector3.UP, _yaw), car.origin)      # in a corner the eye still trails along the old street
	for q: Array in _kerb: var at := Vector3(q[0] - o[0], q[1] - o[1], q[2] - o[2]); free = maxf(free, maxf(_flank(car, at, q[3], q[4], q[5]), _flank(late, at, q[3], q[4], q[5], -2.0)))
	var seen := {}
	for id: Variant in app._traffic:
		var n: Node3D = app._traffic[id]; var kind: String = n.get_meta("kind"); if not TALL.has(kind): continue
		var d := n.position - car.origin; if absf(d.x) > 60.0 or absf(d.z) > 60.0 or absf(d.y) > 2.5: continue
		var k: Array = sizes.get(kind, [4.7, 1.9]); var along := -d.dot(car.basis.z); var across := d.dot(car.basis.x); var was: Array = _places.get(id, [along, across]); seen[id] = [along, across]
		var gains: float = clampf((along - was[0]) / delta, 0.0, 12.0) if delta > 0.0 and absf(along - was[0]) < 3.0 else 0.0      # one that comes up from behind: the eye makes room three seconds before
		var nears: float = clampf((across - was[1]) / delta, 0.0, 0.6) if gains > 0.0 else 0.0                                 # and lanes that run together
		var soon := clampf((-along - distance - k[0] * 0.5) / maxf(gains, 0.1), 0.0, 2.0)
		free = maxf(free, _flank(car, n.position + car.basis.x * nears * soon, n.rotation.y, k[0], k[1], 30.0, gains * 3.0))
		back = minf(back, _tail(car, n.position, n.rotation.y, k[0], k[1], gains)); back = minf(back, _tail(late, n.position, n.rotation.y, k[0], k[1], gains))
	_places = seen
	room(free, delta); approach(back, delta)

## How far behind the car's middle the eye may be with this vehicle's nose behind it; `distance` when it does not matter.
func _tail(car: Transform3D, at: Vector3, yaw: float, length: float, width: float, gains: float) -> float:
	var d := at - car.origin; var along := -d.dot(car.basis.z); var turn := yaw - atan2(car.basis.z.x, car.basis.z.z)
	if along > -length * 0.5 or cos(turn) < 0.6: return distance
	var half := absf(sin(turn)) * length * 0.5 + cos(turn) * width * 0.5
	if absf(d.dot(car.basis.x) - _at) > half + 0.3: return distance
	return minf(distance, -along - cos(turn) * length * 0.5 - absf(sin(turn)) * width * 0.5 - AIR - gains * 0.4)

## Sideways place that leaves AIR to a vehicle on the left of the car's own lane, from 11 m behind (and `behind` more) to 30 m ahead; `side` when it does not matter.
func _flank(car: Transform3D, at: Vector3, yaw: float, length: float, width: float, ahead := 30.0, behind := 0.0) -> float:
	var d := at - car.origin; if absf(d.x) > 40.0 or absf(d.z) > 40.0 or absf(d.y) > 2.5: return side
	var along := -d.dot(car.basis.z); var turn := yaw - atan2(car.basis.z.x, car.basis.z.z); var half := absf(sin(turn)) * length * 0.5 + absf(cos(turn)) * width * 0.5
	if along < -11.0 - behind - length * 0.5 or along > ahead + length * 0.5 or absf(sin(turn)) > 0.35: return side      # one that crosses is gone before the eye has moved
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

func _leave_trail(car: Vector3) -> void:
	var x := car.x + _origin[0]; var z := car.z + _origin[2]
	if _trail.size() >= 2:
		var d := Vector2(x - _trail[0], z - _trail[1]).length()
		if d < 0.5: return
		if d > 8.0 or _fresh: _trail.clear()
	_trail = PackedFloat64Array([x, z]) + _trail.slice(0, 40)

## How far the eye has to come back to the right to stay in the lane the Porsche came along; soft, so that it neither jerks nor stops.
func _back_in_lane(eye: Vector3) -> Vector3:
	var best := INF; var to := Vector3.ZERO
	for i in range(0, _trail.size() - 3, 2):
		var a := Vector2(_trail[i + 2] - _origin[0], _trail[i + 3] - _origin[2]); var d := Vector2(_trail[i] - _origin[0], _trail[i + 1] - _origin[2]) - a; var l := d.length()
		if l < 0.1: continue
		d /= l; var q := Vector2(eye.x, eye.z) - a; var u := q.dot(d); var last := i + 4 > _trail.size() - 2
		var far := (q - d * clampf(u, -INF if last else 0.0, l)).length()
		if far < best: best = far; var right := Vector2(-d.y, d.x); var wide := maxf(LANE, 0.05 - side); to = Vector3(right.x, 0.0, right.y) * 0.04 * (log(1.0 + exp(clampf((-wide - q.dot(right)) / 0.04, -20.0, 80.0))) - log(1.0 + exp(clampf((q.dot(right) - LANE) / 0.04, -20.0, 80.0))))      # to the right as well: where two lanes turn side by side the eye was in the car beside (km 12.93)
	return to

func approach(back: float, delta: float) -> void:
	back = clampf(back, minf(CLOSE, distance), distance)
	if back <= _far: _far = back; _keep = 2.0
	else: _keep -= delta; if _keep <= 0.0: _far = back
	if _fresh: _reach = _far; _pace = 0.0; return
	var w := 2.6 if _far < _reach else 0.9; var off := _reach - _far; var q := _pace + w * off; var e := exp(-w * delta)
	_reach = _far + (off + q * delta) * e; _pace = (_pace - w * q * delta) * e

## The picture breathes with the speed: at 140 km/h the lens is 6 degrees wider and the eye 0.35 m farther back, both gliding over a second and a half. 0 switches it off.
var breath := 1.0
var _fast := 0.0
var _lens := LENS
var _fix := Vector3.ZERO
var _cut := true
const LENS := 54.0

func follow(car: Transform3D, speed: float, accel: float, delta: float) -> void:
	var fast := breath * smoothstep(14.0, 40.0, speed); _fast = fast if _fresh else lerpf(_fast, fast, 1.0 - exp(-delta / 1.5))
	var lens := snappedf(LENS + 6.0 * _fast, 0.01); if absf(fov - _lens) < 0.02: fov = lens; _lens = lens      # a picture taken with another lens keeps it
	var f := -car.basis.z; var yaw := atan2(-f.x, -f.z)
	if _fresh: _yaw = yaw; _pull = 0.0; _fresh = false; _cut = true
	_yaw = lerp_angle(_yaw, yaw, 1.0 - exp(-delta * 3.2)) if absf(angle_difference(_yaw, yaw)) < 0.4 or _cut else _yaw + clampf(angle_difference(_yaw, yaw) * (1.0 - exp(-delta * 3.2)), -1.35 * delta, 1.35 * delta)      # never faster than 77 degrees a second round a tight corner
	_pull = lerpf(_pull, clampf(accel * 0.07, -0.5, 0.5), 1.0 - exp(-delta * 1.8))
	var b := Basis(Vector3.UP, _yaw)
	var eye := car.origin + b * Vector3(_at if make_room else side, height, (_reach if make_room else distance) + _pull * clampf((_reach - CLOSE) / 1.5 if make_room else 1.0, 0.0, 1.0) + 0.35 * _fast * clampf((_reach - CLOSE) / 1.5 if make_room else 1.0, 0.0, 1.0))
	var fix := _back_in_lane(eye); _fix = fix if delta <= 0.0 or _cut else _fix.lerp(fix, 1.0 - exp(-delta * 24.0)); _cut = false; eye += _fix      # glides: where the line it came along begins anew it jumped six metres
	look_at_from_position(eye, car.origin + b * Vector3(-0.2 * side, 0.95, -0.5))
