extends RefCounted
## What the car body shows, computed per picture from the 10 Hz drive: pose, steering, wheels, suspension, lamps, gear.
## Constants as in Motion/constants.json.
const WB := 2.457
const NOSE := 3.51
const R_F := 0.342          # rolling radius: tyre less its flattening
const R_R := 0.359
const RATIOS := [3.75, 2.38, 1.72, 1.34, 1.11, 0.96, 0.84]
const FINAL := 4.54

var sim
var yaw := 0.0
var ready := false
var steer := 0.0
var steer_rate := 0.0
var spin_f := 0.0
var spin_r := 0.0
var heave := Vector2.ZERO
var pitch := Vector2.ZERO
var roll := Vector2.ZERO
var brake := false
var brake_t := 0.0
var blink := 0
var blink_t := 0.0
var gear := 1
var gear_t := 9.0
var rpm := 900.0
var travel := 0.0
var at := Transform3D()
var speed := 0.0
var accel := 0.0
var last_o := 0.0
var lie := Callable()       # odometer -> metres up, metres higher on the right for each metre across (world_director.gd)
var track_error := 0.0      # rear axle from the middle of its lane


func _init(s) -> void:
	sim = s


func _front(o: float) -> Vector3:
	var q := Vector3.ZERO
	for w in [[-2.4, 0.12], [-1.2, 0.23], [0.0, 0.30], [1.2, 0.23], [2.4, 0.12]]:
		q += sim._at(0, o + w[0]) * w[1]
	return q


static func _spring(x: Vector2, aim: float, hz: float, damp: float, dt: float) -> Vector2:
	var w := TAU * hz
	var n := maxi(1, ceili(dt / 0.008))
	for i in n:
		x.y += (w * w * (aim - x.x) - 2.0 * damp * w * x.y) * dt / n
		x.x += x.y * dt / n
	return x


## u: 0..1 between the last two ticks; dt: time since the last picture.
func frame(u: float, dt: float) -> Dictionary:
	var va: float = sim.v0[0]
	var vb: float = sim.v[0]
	speed = lerpf(va, vb, u)
	accel = lerpf(sim.a0[0], sim.a[0], u)
	var o: float = sim.shown(0, u)
	sim.drawn_at = u
	sim.nose_at = o
	var f := _front(o - (NOSE - WB))
	if not ready or absf(o - last_o) > 30.0:
		var b: Vector3 = sim._at(0, o - NOSE)
		yaw = atan2(-(f.x - b.x), -(f.z - b.z))
		ready = true
		last_o = o
	var ds := maxf(o - last_o, 0.0)
	last_o = o
	var f1 := _front(o - (NOSE - WB) + 0.4)
	var f0 := _front(o - (NOSE - WB) - 0.4)
	var course := atan2(-(f1.x - f0.x), -(f1.z - f0.z))      # over the lane change as well: _at() gives the way over the road
	var n := maxi(1, ceili(ds / 0.25))
	for i in n:                                          # the rear axle is towed by the front axle, as on a real car
		yaw += sin(angle_difference(yaw, course)) * ds / n / WB
	yaw = wrapf(yaw, -PI, PI)
	var st := clampf(angle_difference(yaw, course), -0.62, 0.62)
	if dt > 0.0:
		var want := (st - steer) / dt
		steer_rate = clampf(want, -1.1, 1.1)
		steer += steer_rate * dt
	var fwd := Vector3(-sin(yaw), 0.0, -cos(yaw))
	var r := f - fwd * WB
	var under: Vector3 = sim._at(0, o - NOSE)
	sim.drawn_at = -1.0
	sim.nose_at = -1.0
	r.y = under.y
	var side := Vector2(r.x - under.x, r.z - under.z)
	track_error = absf(side.x * fwd.z - side.y * fwd.x)
	spin_f = fposmod(spin_f + ds / maxf(cos(st), 0.5) / R_F, TAU)
	spin_r = fposmod(spin_r + ds / R_R, TAU)
	travel += ds
	var lat := speed * speed * tan(steer) / WB
	var rough := (sin(travel * 0.83) + 0.7 * sin(travel * 2.17 + 1.3) + 0.5 * sin(travel * 4.9 + 0.4)) * 0.0009 * minf(speed / 8.0, 1.6)
	heave = _spring(heave, rough, 1.7, 0.8, dt)
	pitch = _spring(pitch, accel * 0.0014 + rough * 0.25, 1.9, 0.8, dt)
	roll = _spring(roll, -lat * 0.0027, 2.0, 0.8, dt)
	_lamps(dt)
	_gears(dt)
	var road := (f - r).normalized()
	at = Transform3D(Basis.looking_at(road, Vector3.UP), r)
	if lie.is_valid():                                       # as the drawn road lies: its fall to the side, and what it is higher or lower than the line of the lane
		var q: Vector2 = lie.call(o - NOSE + WB * 0.5)
		at.basis *= Basis(Vector3.BACK, atan(q.y))
		at.origin.y += q.x
	return {"pose": at, "speed": speed, "accel": accel, "lateral": lat, "steer": steer, "steering_wheel": steer * 13.0, "steer_left": atan(WB * tan(steer) / maxf(WB - 0.815 * tan(steer), 0.5)), "steer_right": atan(WB * tan(steer) / maxf(WB + 0.815 * tan(steer), 0.5)),
		"spin_front": spin_f, "spin_rear": spin_r, "heave": heave.x, "pitch": pitch.x, "roll": roll.x, "brake": brake, "indicator": blink, "indicator_lit": blink != 0 and fposmod(blink_t, 0.667) < 0.36, "gear": gear, "rpm": rpm}


func _lamps(dt: float) -> void:
	brake_t += dt
	if not brake and (accel < -0.45 or (speed < 0.05 and accel <= 0.0)):
		brake = true
		brake_t = 0.0
	elif brake and accel > -0.30 and brake_t > 0.4 and not (speed < 0.05 and accel <= 0.05):
		brake = false
	var g = sim.g
	var want := 0
	var p: PackedInt32Array = sim.path[0]
	var kerb := -1 if g.left else 1                       # +1 = right
	if sim.lc_dir[0] != 0:
		want = -kerb * int(sim.lc_dir[0])
	elif sim.latq[0] < 0.7:
		want = -1 if sim.lat0[0] > 0.0 else 1
	else:
		for m in range(sim.pi[0], p.size()):
			var d: float = sim.start[0][m] - sim.odo[0]
			if d > maxf(speed * 3.5, 32.0):
				break
			if p[m] >= g.nl:
				var k: int = g.conn_dir[p[m] - g.nl]
				if k != 0 and k != 5:
					want = -1 if k == 1 or k == 3 else 1
					break
	if want != blink and (want != 0 or blink_t > 2.0):
		blink = want
		blink_t = 0.0
	blink_t += dt


func _gears(dt: float) -> void:
	gear_t += dt
	var base := maxf(speed, 0.0) / R_R * 60.0 / TAU * FINAL
	var fire: float = clampf(maxf(sim.push * float(accel > 0.6), (accel - 1.0) / 4.0), 0.0, 1.0)      # full throttle revs out; firm braking goes down through the gears
	var slow := clampf((-accel - 1.2) / 2.5, 0.0, 1.0) * float(speed > 6.0)
	if gear_t > lerpf(1.6, 0.35, maxf(fire, slow)):
		var hi := lerpf(3300.0, 8600.0, fire)
		if base * RATIOS[gear - 1] > hi and gear < 7:
			gear += 1
			gear_t = 0.0
		elif gear > 1 and base * RATIOS[gear - 1] < maxf(lerpf(1500.0, 3900.0, maxf(fire, slow)), 0.0) and base * RATIOS[gear - 2] < hi * 0.97 + 900.0 * slow:
			gear -= 1
			gear_t = 0.0
	var aim := maxf(base * RATIOS[gear - 1], 900.0 if speed < 0.3 else 1100.0)
	rpm += (aim - rpm) * (1.0 - exp(-dt / 0.09))
