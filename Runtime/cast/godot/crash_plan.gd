class_name CrashPlan extends RefCounted
## A road accident worked out before it is shown: bodies on tyres, contacts that crush and hardly spring back, drivers who see too late.
## Runs on a worker thread from numbers alone. The whole course is recorded and judged; only a course that leaves the Porsche's lane free is ever played.
##
## Frame: x metres across, z metres along; the crashing cars drive towards -z with yaw 0. x = 0 is the middle of the Porsche's way, the lanes of the crash lie on one side of it.
## Yaw as everywhere in the app: 0 looks along -z, positive turns left.
const G := 9.81
const MOST := 6                          # cars in one course
const RATE := 60.0                       # samples per second in the record
const WIDTH := 12                        # numbers per sample: x z yaw speed steer brake pitch roll slip_front slip_rear heave trouble
const LONGEST := 24.0
const FREE := 2.0                        # no corner of a wreck comes nearer than this to the middle of the Porsche's way; half of the Porsche is 0.95
const SOFT := {"front": 8.0e5, "rear": 6.5e5, "side": 4.5e5}      # N per metre of crushed sheet metal over a contact 1.5 m wide, for a 1500 kg car
const MASS := {"compact": 1200.0, "hatch": 1300.0, "sedan": 1550.0, "estate": 1650.0, "sedan_old": 1500.0, "pickup": 2300.0, "taxi_yellow": 1600.0, "taxi_suv": 1950.0, "suv": 1900.0, "suv_large": 2300.0, "van": 2200.0, "delivery_van": 3200.0, "box_truck": 7500.0, "city_bus": 13000.0, "coach": 15000.0, "exotic_mid": 1550.0, "exotic_gt": 1650.0}

class Car extends RefCounted:
	var id := 0; var kind := "sedan"; var seed_ := 0; var role := "by"
	var x := 0.0; var z := 0.0; var yaw := 0.0; var vx := 0.0; var vz := 0.0; var w := 0.0
	var m := 1500.0; var inertia := 2600.0; var hl := 2.4; var hw := 0.92; var axle := 1.35
	var lane := 0.0; var want := 14.0; var react := 0.7
	var steer := 0.0; var brake := 0.0; var push := 0.0; var locked := false; var rear_grip := 1.0
	var fx := 0.0; var fz := 0.0; var tq := 0.0
	var slip_f := 0.0; var slip_r := 0.0; var seen_t := -1.0; var hit_t := -1.0; var dv := 0.0; var trouble := false; var rest := false; var turned := 0.0
	var lvx := 0.0; var lvz := 0.0; var pitch := 0.0; var pitch_v := 0.0; var roll := 0.0; var roll_v := 0.0; var heave := 0.0; var heave_v := 0.0
	var dents: Array = []                # {x, z, dx, dz, d, t0, t1}: point on the outline, direction into the car, depth, from when to when
	var track := PackedFloat32Array()
	func put(o: Dictionary, r: RandomNumberGenerator) -> void:
		id = int(o.get("id", 0)); kind = o.get("kind", "sedan"); seed_ = int(o.get("seed", id)); role = o.get("role", "by"); x = o.x; z = o.z; yaw = float(o.get("yaw", 0.0)); var v := float(o.get("speed", 14.0)); vx = -sin(yaw) * v; vz = -cos(yaw) * v; lvx = vx; lvz = vz
		m = MASS.get(kind, 1500.0) * r.randf_range(1.0, 1.12); hl = float(o.get("length", 4.8)) * 0.5; hw = float(o.get("width", 1.85)) * 0.5; axle = hl * 0.58; inertia = m * (hl * hl + hw * hw) / 3.0 * 0.92; lane = float(o.get("lane", x)); want = float(o.get("want", v)); react = r.randf_range(0.55, 0.85)
	func speed() -> float: return sqrt(vx * vx + vz * vz)

var cars: Array[Car] = []
var story := "rear"
var grip := 0.85
var outer := 99.0                        # |x| that no corner passes: the kerb, or farther out where solid things are known
var solids = null                # a private copy of the solid things near by, or null
var line = null                  # CrashLine: turns this frame into the world, for the solid things
var hits: Array = []                     # {t, x, z, y, nx, nz, dv, a, b, kind}: b = -1 for a solid thing
var t := 0.0
var wait := 0.0                          # seconds of ordinary driving before anything may go wrong
var t0 := -1.0                           # the mistake happens
var first := -1.0                        # first contact, or the moment the tail is lost
var rest := -1.0                         # everybody stands
var refused := ""
var energy := PackedFloat32Array()       # joules at every sample: all motion and what the bent metal still gives back, less what the engines put in. It can only fall
var _engine := 0.0
var debris := {}                         # story "shed": where the load leaves the lorry: {t, x, z, v}
var _pairs := {}
var _by := {}
var _r := RandomNumberGenerator.new()
var _side := 1.0
var _late := 1.2
var _aim := 0.0
var _held := 0.0

## d: story, cars [{id kind seed role x z yaw speed length width lane}], grip, outer, solids, line. Tries `tries` variations and keeps the first that passes.
static func make(d: Dictionary, seed_: int, tries := 14, ms := 900) -> CrashPlan:
	var began := Time.get_ticks_msec(); var last: CrashPlan = null
	for k in (tries * 3 if d.story == "spin" else tries):
		var p := CrashPlan.new(); p._r.seed = hash([seed_, k]); p.story = d.story; p.grip = d.get("grip", 0.85); p.outer = d.get("outer", 99.0); p.solids = d.get("solids"); p.line = d.get("line"); p.wait = d.get("wait", 0.0)
		for c: Dictionary in d.cars: var q := Car.new(); q.put(c, p._r); p.cars.append(q)
		p._work(); last = p
		if p.refused == "" or Time.get_ticks_msec() - began > ms: break
	return last

func _work() -> void:
	_side = signf(cars[0].x) if cars[0].x != 0.0 else 1.0; _late = _r.randf_range(0.95, 1.5); _aim = _r.randf_range(-0.6, 1.6)
	var samples := 0
	while t < LONGEST + wait:
		if t >= samples / RATE - 1e-6:
			_think(); _note(); samples += 1
			refused = _bad()
			if refused == "" and t0 < 0.0 and t > 13.0 + wait: refused = "no opportunity"
			if refused == "" and t0 >= 0.0 and first < 0.0 and t > t0 + 6.0: refused = "nothing happened"
			if refused != "": return
			if rest >= 0.0 and t > rest + 0.4 and _quiet(): break
		var close := false
		for i in cars.size():
			for j in range(i + 1, cars.size()): if absf(cars[i].x - cars[j].x) + absf(cars[i].z - cars[j].z) < cars[i].hl + cars[j].hl + 3.0: close = true
		var n := 4 if close or solids != null else 2
		for m: Dictionary in _pairs.values(): if not m.get("open", false) and t - float(m.get("t", -9.0)) < 0.5: n = 12      # metal on metal wants short steps
		for k in n: _step(1.0 / RATE / n)
		t += 1.0 / RATE
	refused = _verdict()

## Everybody else stands in the queue or has driven past.
func _quiet() -> bool:
	var front := 1e9
	for c in cars: if c.role != "by" or c.trouble: front = minf(front, c.z - c.hl)
	for c in cars: if c.role == "by" and c.speed() > 0.1 and c.z + c.hl > front - 6.0: return false
	return true

## Leaves our lane free, stays on the road. Asked at every sample.
func _bad() -> String:
	for c in cars:
		var s := absf(sin(c.yaw)); var k := absf(cos(c.yaw)); var half := s * c.hl + k * c.hw
		if c.x * _side - half < FREE: return "comes into the Porsche's lane"
		if c.x * _side + half > outer: return "leaves the road"
	return ""

func _verdict() -> String:
	if rest < 0.0: return "does not come to rest"
	var worst := 0.0
	for h: Dictionary in hits: worst = maxf(worst, h.dv)
	if story in ["rear", "touch"] and (hits.is_empty() or worst < (1.6 if story == "rear" else 0.7)): return "nothing happened"
	if worst > 9.5: return "too hard for people to walk away from"
	if story == "spin" and cars[0].turned < 1.3: return "caught it"
	if story == "shed" and debris.is_empty(): return "kept its load"
	var low := energy[0]; for e in energy: low = minf(low, e); if e - low > energy[0] * 0.003: return "the sum of its motion does not come out"      # a contact too stiff for the step: another variation is right
	return ""

# ---------------------------------------------------------------- drivers
func _find(role: String) -> Car:
	for c in cars: if c.role == role: return c
	return null

func _think() -> void:
	var a := _find("a"); var b := _find("b")
	for c in cars:
		c.locked = false; c.push = 0.0; c.brake = 0.0; var v := c.speed()
		_keep_lane(c, v); _follow(c, v)
	match story:
		"rear":                          # the one in front brakes hard, the one behind looks up too late
			var gap := (a.z - a.hl) - (b.z + b.hl); var va := a.speed(); var vb := b.speed()
			if t0 < 0.0:
				a.brake = 0.0; a.push = clampf((vb + 3.0 - va) * 0.8, -1.0, 2.4)
				if t < wait: a.push = clampf((vb - va + (gap - va * 0.62 - 4.0) * 0.2) * 0.8, -1.5, 2.0)
				elif gap < va * 0.62 + 1.5: t0 = t
			if t0 >= 0.0:
				b.brake = 0.92; b.push = 0.0; b.trouble = true
				if t < t0 + _late: a.brake = 0.0; a.push = 0.0
				else: a.brake = 0.95; a.steer += -0.09 * _side * (1.0 if _aim > 0.2 else -0.35); a.trouble = true
		"touch":                         # changes lanes into the one beside it
			var off := (a.z - a.hl) - (b.z + b.hl * 0.1 + _aim)
			if t0 < 0.0:
				a.brake = 0.0; b.brake = 0.0; b.push = clampf((b.want - b.speed()) * 0.8, -1.0, 1.2); a.push = clampf(off * 0.55 + (b.speed() - a.speed()) * 1.3, -4.0, 2.4)
				if a.push < -1.0: a.brake = -a.push / G; a.push = 0.0
				_held = _held + 1.0 / RATE if absf(off) < 0.9 and t > wait else 0.0
				if _held > 0.35: t0 = t
			if t0 >= 0.0:
				if a.hit_t < 0.0 and b.hit_t < 0.0: a.lane = b.x; a.brake = 0.0; a.steer = clampf(a.steer, -0.075, 0.075) + 0.018 * signf(a.x - b.x)
				elif t < maxf(a.hit_t, b.hit_t) + 0.45: a.steer = signf(b.x - a.x) * 0.05; b.steer = signf(b.x - a.x) * -0.09 * (0.6 + _late * 0.4)      # both wrench the wheel
		"spin":                          # standing water under the driven wheels while it pulls out
			if t0 < 0.0 and t > 0.5 + wait: t0 = t
			if t0 >= 0.0 and t < t0 + 0.75 + 0.15 * _aim: a.rear_grip = 0.30; a.push = 4.0; a.steer = lerpf(0.004, 0.05, (_late - 0.95) / 0.55) * _side * (-1.0 if _aim > -0.2 else 1.0); a.brake = 0.0
			elif t0 >= 0.0: a.rear_grip = minf(1.0, a.rear_grip + 0.02); a.trouble = true
		"shed":                          # brakes for a bump, the load goes on without it
			if t0 < 0.0 and t > 0.7 + wait: t0 = t; debris = {"t": t, "x": a.x, "z": a.z + a.hl, "v": a.speed()}; first = t
			if t0 >= 0.0: a.brake = 0.0 if t < t0 + 0.9 else 0.38; a.trouble = t > t0 + 0.9
	for c in cars:
		if c.trouble or c.hit_t >= 0.0:
			var since := t - maxf(c.hit_t, t0); var slide := _slide(c)
			if c.hit_t >= 0.0 and since < 0.30: c.brake = 0.0; c.push = 0.0
			elif c.role != "a" or story != "shed": c.brake = maxf(c.brake, 0.95); c.push = 0.0; c.locked = absf(slide) > 0.35 or c.hit_t >= 0.0 and c.dv > 5.0
			if absf(slide) > 0.06 and c.speed() > 3.0 and not (story == "touch" and since < 0.45): c.steer = clampf(slide * 0.75, -0.5, 0.5)      # steers into the slide, too late to matter much
	if t0 >= 0.0 and rest < 0.0:
		var moving := false
		for c in cars: if (c.role != "by" or c.trouble) and (c.speed() > 0.12 or absf(c.w) > 0.05): moving = true
		if not moving and (t > t0 + 1.5) and (first >= 0.0): rest = t

## Angle between where it points and where it goes.
func _slide(c: Car) -> float:
	if c.speed() < 1.0: return 0.0
	return wrapf(atan2(-c.vx, -c.vz) - c.yaw, -PI, PI)

func _keep_lane(c: Car, v: float) -> void:
	var aim := -atan2(c.lane - c.x, 7.0 + 0.9 * v); c.steer = clampf(wrapf(aim - c.yaw, -PI, PI) * 0.8 - c.w * 0.14, -0.4, 0.4)
	if v < 1.0: c.steer *= v

## Keeps its distance (the intelligent driver model); a sudden standing thing only counts after the reaction time.
func _follow(c: Car, v: float) -> void:
	var calm := c.want; var gap := 1e9; var ahead := 0.0
	for o in cars:
		if o == c or o.z > c.z: continue
		if (o.trouble or o.hit_t >= 0.0) and c.role == "by" and t > maxf(o.hit_t, t0) + 0.8 and c.z - o.z < 45.0: calm = minf(calm, 6.5)      # everybody slows down to look
		var half := absf(sin(o.yaw)) * o.hl + absf(cos(o.yaw)) * o.hw; var long := absf(cos(o.yaw)) * o.hl + absf(sin(o.yaw)) * o.hw
		if absf(o.x - c.x) > half + c.hw + 0.35 and absf(o.x - c.lane) > half + c.hw + 0.35: continue
		var d := (c.z - c.hl) - (o.z + long)
		if d > -2.0 and d < gap: gap = d; ahead = maxf(-o.vz, 0.0)
	if not debris.is_empty() and c.role == "by" and absf(float(debris.x) - c.x) < 2.6:      # boxes on the road
		var d := c.z - c.hl - float(debris.z) - 2.0
		if d > -2.0 and d < gap: gap = d; ahead = 0.0
	var star := 3.0 + maxf(0.0, v * 1.0 + v * (v - ahead) / 3.5); var want := 1.4 * (1.0 - pow(v / maxf(calm, 1.0), 4.0) - pow(star / maxf(gap, 0.3), 2.0))
	if want < -3.5 and c.seen_t < 0.0: c.seen_t = t
	if want < -1.5 and c.seen_t >= 0.0 and t < c.seen_t + c.react: want = 0.0
	if want < -0.15: c.brake = clampf(-want / G / maxf(grip, 0.2), 0.0, 0.97)
	else: c.push = maxf(want, 0.0)
	if gap < 4.0 and v < 0.8 and ahead < 0.5: c.brake = maxf(c.brake, 0.5); c.push = 0.0
	if c.role == "by" and c.brake > 0.5 and v < 6.0: c.trouble = true

# ---------------------------------------------------------------- physics
func _step(dt: float) -> void:
	for c in cars: _tyres(c, dt)
	for i in cars.size():
		for j in range(i + 1, cars.size()):
			var a := cars[i]; var b := cars[j]; var rx := b.x - a.x; var rz := b.z - a.z; var reach := a.hl + b.hl + 0.5
			if rx * rx + rz * rz < reach * reach: _touch(i, j, a, b, dt)
	if solids != null: for i in cars.size(): _solid(i, cars[i], dt)
	for c in cars:
		c.vx += c.fx / c.m * dt; c.vz += c.fz / c.m * dt; c.w += c.tq / c.inertia * dt
		if c.brake > 0.3 and c.vx * c.vx + c.vz * c.vz < 0.012 and absf(c.w) < 0.05: c.vx = 0.0; c.vz = 0.0; c.w = 0.0
		c.x += c.vx * dt; c.z += c.vz * dt; c.yaw += c.w * dt; c.turned += absf(c.w) * dt
	if story == "spin" and first < 0.0 and absf(_slide(cars[0])) > 0.35: first = t

## Two axles, each with a grip circle. A rolling tyre pushes sideways by its slip angle, a locked one drags against its motion.
func _tyres(c: Car, dt: float) -> void:
	c.fx = 0.0; c.fz = 0.0; c.tq = 0.0
	var s := sin(c.yaw); var k := cos(c.yaw); var f := Vector2(-s, -k); var along := (c.vx - c.lvx) * f.x + (c.vz - c.lvz) * f.y
	var shift := clampf(along * RATE, -9.0, 9.0) * c.m * 0.55 / (2.0 * c.axle)
	for q in 2:
		var arm := c.axle if q == 0 else -c.axle; var px := f.x * arm; var pz := f.y * arm; var vx := c.vx + c.w * pz; var vz := c.vz - c.w * px
		var yw := c.yaw + (c.steer if q == 0 else 0.0); var wf := Vector2(-sin(yw), -cos(yw)); var wr := Vector2(cos(yw), -sin(yw)); var vl := vx * wf.x + vz * wf.y; var vs := vx * wr.x + vz * wr.y; var sp := sqrt(vl * vl + vs * vs)
		var load := maxf(c.m * G * 0.5 - (shift if q == 0 else -shift), c.m * G * 0.12); var mu := grip * (1.0 if q == 0 else c.rear_grip); var most := mu * load; var fl := 0.0; var fs := 0.0; var cap := 0.4 * c.m * 0.5 / dt; var slip := 0.0
		if c.locked:
			if sp > 1e-3: var d := minf(most * 0.82, cap * sp); fl = -vl / sp * d; fs = -vs / sp * d
			slip = sp
		else:
			var al := atan2(vs, absf(vl) + 0.6); fs = -most * sin(1.5 * atan(9.0 * al)); fs = clampf(fs, -cap * absf(vs), cap * absf(vs))
			fl = -signf(vl) * minf(c.brake * most, cap * absf(vl)) + (c.push * c.m * (0.5 if q == 0 else 0.5) if story != "spin" or c.role != "a" else (c.push * c.m if q == 1 else 0.0)) - vl * c.m * 0.006
			var sum := sqrt(fl * fl + fs * fs)
			if sum > most: fl *= most / sum; fs *= most / sum
			_engine += maxf(fl * vl, 0.0) * dt
			slip = maxf(absf(sin(al)) * sp - 0.9, 0.0) * 1.2 + (0.22 * sp if c.brake > 0.85 else 0.0)
			if q == 1 and c.rear_grip < 0.6 and c.push > 2.0: slip = maxf(slip, 3.0)
		if q == 0: c.slip_f = slip
		else: c.slip_r = slip
		var fx := wf.x * fl + wr.x * fs; var fz := wf.y * fl + wr.y * fs; c.fx += fx; c.fz += fz; c.tq += pz * fx - px * fz

## Overlap of two boxes: the metal between them is crushed, pushes back while it is crushed and hardly springs open again.
func _touch(i: int, j: int, a: Car, b: Car, dt: float) -> void:
	var poly := _overlap(a, b); var key := i * 16 + j; var mem: Dictionary = _pairs.get(key, {})
	if poly.size() < 3:
		if not mem.is_empty() and not mem.get("open", false): mem.open = true; mem.until = t; mem.hold = 0.0
		return
	var c := Vector2.ZERO
	for p in poly: c += p
	c /= poly.size()
	var ab := Vector2(b.x - a.x, b.z - a.z)
	if mem.is_empty() or mem.get("open", false) and t - float(mem.until) > 0.25:
		var best := 1e9; var axis := 0
		for q in 4:
			var n := _axis(a if q < 2 else b, q % 2); var d := _span(a, n) + _span(b, n) - absf(ab.dot(n))
			if d < best: best = d; axis = q
		mem = {"axis": axis, "crush": 0.0, "hit": hits.size()}; _pairs[key] = mem
		hits.append({"t": t, "x": c.x, "z": c.y, "y": 0.55, "nx": 0.0, "nz": 0.0, "dv": 0.0, "a": i, "b": j, "kind": "car", "v": 0.0}); if first < 0.0: first = t
	mem.open = false; mem.t = t
	var n := _axis(a if int(mem.axis) < 2 else b, int(mem.axis) % 2); if ab.dot(n) < 0.0: n = -n
	var pen := _span(a, n) + _span(b, n) - absf(ab.dot(n))
	mem.hold = 0.0
	if pen <= 0.0: return
	var tn := Vector2(-n.y, n.x); var lo := 1e9; var hi := -1e9
	for p in poly: var u := p.dot(tn); lo = minf(lo, u); hi = maxf(hi, u)
	var wide := clampf((hi - lo) / 1.5, 0.35, 1.0); var ka := _stiff(a, n) * wide; var kb := _stiff(b, -n) * wide; var k := ka * kb / (ka + kb); var was: float = mem.crush
	mem.crush = maxf(was, pen)
	if pen >= was: mem.k = k
	else: k = mem.k      # what was bent springs back with the stiffness it was bent with
	var force := k * pen if pen >= was else maxf(0.0, k * was - 15.0 * k * (was - pen))
	mem.hold = force * force / (30.0 * k); var h: Dictionary = hits[mem.hit]; h.nx = n.x; h.nz = n.y
	_shove(a, b, c, n, force, dt, h)
	if mem.crush > was: _dent(a, c, -n, mem.crush * kb / (ka + kb)); _dent(b, c, n, mem.crush * ka / (ka + kb))

func _shove(a: Car, b: Car, c: Vector2, n: Vector2, force: float, dt: float, h: Dictionary) -> void:
	var ra := c - Vector2(a.x, a.z); var va := Vector2(a.vx + a.w * ra.y, a.vz - a.w * ra.x); var vb := Vector2.ZERO; var rb := Vector2.ZERO
	if b: rb = c - Vector2(b.x, b.z); vb = Vector2(b.vx + b.w * rb.y, b.vz - b.w * rb.x)
	var tn := Vector2(-n.y, n.x); var rub := (va - vb).dot(tn); h.v = maxf(h.v, (va - vb).length()); var f := -n * force - tn * clampf(rub / 0.4, -1.0, 1.0) * 0.42 * force
	a.fx += f.x; a.fz += f.y; a.tq += ra.y * f.x - ra.x * f.y; var da := force * dt / a.m; a.dv += da; h.dv += da if b == null else maxf(da, force * dt / b.m)
	if a.hit_t < 0.0: a.hit_t = t
	h["last"] = t; h["rub"] = absf(rub)
	if b:
		b.fx -= f.x; b.fz -= f.y; b.tq -= rb.y * f.x - rb.x * f.y; b.dv += force * dt / b.m
		if b.hit_t < 0.0: b.hit_t = t

static func _axis(c: Car, q: int) -> Vector2: return Vector2(cos(c.yaw), -sin(c.yaw)) if q == 0 else Vector2(-sin(c.yaw), -cos(c.yaw))
static func _span(c: Car, n: Vector2) -> float: return c.hw * absf(cos(c.yaw) * n.x - sin(c.yaw) * n.y) + c.hl * absf(sin(c.yaw) * n.x + cos(c.yaw) * n.y)
static func to_car(c: Car, p: Vector2) -> Vector2:      # x right, y backwards (local z)
	var d := p - Vector2(c.x, c.z); return Vector2(d.x * cos(c.yaw) - d.y * sin(c.yaw), d.x * sin(c.yaw) + d.y * cos(c.yaw))
func _stiff(c: Car, n: Vector2) -> float:                 # n: out of the car
	var y := n.x * sin(c.yaw) + n.y * cos(c.yaw); var share := c.m / 1500.0; return (SOFT.front if y < -0.7 else SOFT.rear if y > 0.7 else SOFT.side) * clampf(share, 0.8, 3.0)

func _dent(c: Car, p: Vector2, inward: Vector2, d: float) -> void:
	var q := to_car(c, p); var s := sin(c.yaw); var k := cos(c.yaw); var into := Vector2(inward.x * k - inward.y * s, inward.x * s + inward.y * k); var out := -into
	var go := minf((c.hw - signf(out.x) * q.x) / maxf(absf(out.x), 1e-4), (c.hl - signf(out.y) * q.y) / maxf(absf(out.y), 1e-4)); q += out * clampf(go, 0.0, 3.0)      # out to the skin
	for e: Dictionary in c.dents:
		if Vector2(e.x, e.z).distance_to(q) < 0.9:
			if d > e.d: e.d = d; e.t1 = t
			return
	c.dents.append({"x": q.x, "z": q.y, "dx": into.x, "dz": into.y, "d": d, "t0": t, "t1": t + 0.02})

## Corners of a's box cut by b's box.
func _overlap(a: Car, b: Car) -> PackedVector2Array:
	var poly := PackedVector2Array()
	for q: Vector2 in [Vector2(-a.hw, -a.hl), Vector2(a.hw, -a.hl), Vector2(a.hw, a.hl), Vector2(-a.hw, a.hl)]:
		poly.append(to_car(b, Vector2(a.x + q.x * cos(a.yaw) + q.y * sin(a.yaw), a.z - q.x * sin(a.yaw) + q.y * cos(a.yaw))))
	for e in 4:
		var out := PackedVector2Array(); var n := poly.size(); var lim := b.hw if e < 2 else b.hl; var sg := 1.0 if e % 2 == 0 else -1.0
		for i in n:
			var p := poly[i]; var q := poly[(i + 1) % n]; var dp := lim - sg * (p.x if e < 2 else p.y); var dq := lim - sg * (q.x if e < 2 else q.y)
			if dp >= 0.0: out.append(p)
			if (dp >= 0.0) != (dq >= 0.0): out.append(p.lerp(q, dp / (dp - dq)))
		poly = out
		if poly.is_empty(): return poly
	for i in poly.size(): var p := poly[i]; poly[i] = Vector2(b.x + p.x * cos(b.yaw) + p.y * sin(b.yaw), b.z - p.x * sin(b.yaw) + p.y * cos(b.yaw))
	return poly

## Trunks, posts, walls, rails, parked cars: solids.gd says how deep a box sits in each and which way is out.
func _solid(i: int, c: Car, dt: float) -> void:
	var w: Array = line.world(c.x, c.z); var turn: float = w[1]; var box := {"x": w[0].x, "z": w[0].z, "yaw": c.yaw + turn, "length": c.hl * 2.0, "width": c.hw * 2.0}
	if not _by.has(i) or t - float(_by[i][0]) > 0.25:                 # who is near is asked four times a second
		var l := PackedInt32Array()
		for id: int in int(solids._ax.size()): if absf(solids._ax[id] - box.x) + absf(solids._az[id] - box.z) < 26.0 or solids._sh[id] == 1 and absf(solids._bx[id] - box.x) + absf(solids._bz[id] - box.z) < 26.0 + absf(solids._bx[id] - solids._ax[id]) + absf(solids._bz[id] - solids._az[id]): l.append(id)
		_by[i] = [t, l]
	for id: int in _by[i][1]:
		var q: Vector3 = solids._pen_vec(box, id)
		if q.z <= 0.0: continue
		var out := Vector2(q.x, q.y).normalized().rotated(turn); var n := -out; var key := 1000 + i * 4096 + id; var mem: Dictionary = _pairs.get(key, {})      # yaw turns against Vector2.rotated: x, z is a left-handed plane
		var side := Vector2(cos(c.yaw), -sin(c.yaw)); var fore := Vector2(-sin(c.yaw), -cos(c.yaw)); var p := Vector2(c.x, c.z) + side * clampf(n.dot(side) * 9.0, -1.0, 1.0) * c.hw + fore * clampf(n.dot(fore) * 9.0, -1.0, 1.0) * c.hl
		if solids._sh[id] == 0: var s: Array = line.local(solids._ax[id], solids._az[id]); p = Vector2(s[0], s[1])
		if mem.is_empty(): mem = {"crush": 0.0, "hit": hits.size()}; _pairs[key] = mem; hits.append({"t": t, "x": p.x, "z": p.y, "y": 0.5, "nx": n.x, "nz": n.y, "dv": 0.0, "a": i, "b": -1, "kind": solids._kind[id], "v": 0.0}); if first < 0.0: first = t
		var k := _stiff(c, n) * (0.55 if solids._sh[id] == 0 else 1.0); var was: float = mem.crush; mem.crush = maxf(was, q.z); var force := k * q.z if q.z >= was else maxf(0.0, k * was - 15.0 * k * (was - q.z)); _shove(c, null, p, n, force, dt, hits[mem.hit])
		if mem.crush > was: _dent(c, p, -n, mem.crush)

# ---------------------------------------------------------------- the record
func _note() -> void:
	var sum := -_engine
	for m: Dictionary in _pairs.values(): sum += float(m.get("hold", 0.0))
	for c in cars: sum += 0.5 * c.m * (c.vx * c.vx + c.vz * c.vz) + 0.5 * c.inertia * c.w * c.w
	energy.append(sum)
	for c in cars:
		var dt := 1.0 / RATE; var s := sin(c.yaw); var k := cos(c.yaw); var ax := (c.vx - c.lvx) / dt; var az := (c.vz - c.lvz) / dt; c.lvx = c.vx; c.lvz = c.vz; var al := clampf(-ax * s - az * k, -22.0, 22.0); var ar := clampf(ax * k - az * s, -22.0, 22.0)
		for q in 2:
			c.pitch_v += (130.0 * (al * 0.0034 - c.pitch) - 8.5 * c.pitch_v) * dt * 0.5; c.pitch += c.pitch_v * dt * 0.5; c.roll_v += (110.0 * (ar * 0.0048 - c.roll) - 7.0 * c.roll_v) * dt * 0.5; c.roll += c.roll_v * dt * 0.5
			c.heave_v += (150.0 * (-minf(absf(al) + absf(ar), 25.0) * 0.0008 - c.heave) - 9.0 * c.heave_v) * dt * 0.5; c.heave += c.heave_v * dt * 0.5
		c.track.append_array([c.x, c.z, c.yaw, 0.0 if c.locked else -c.vx * s - c.vz * k, c.steer, c.brake, c.pitch, c.roll, c.slip_f, c.slip_r, c.heave, 1.0 if c.trouble or c.hit_t >= 0.0 else 0.0])

func samples() -> int: return cars[0].track.size() / WIDTH
func seconds() -> float: return (samples() - 1) / RATE

## Car i at time s: the WIDTH numbers, in between two samples.
func at(i: int, s: float) -> PackedFloat32Array:
	var tr := cars[i].track; var f := clampf(s, 0.0, seconds()) * RATE; var a := mini(int(f), samples() - 2); var u := f - a; var o := PackedFloat32Array(); o.resize(WIDTH)
	for k in WIDTH: var p := tr[a * WIDTH + k]; o[k] = p + (tr[(a + 1) * WIDTH + k] - p) * u
	return o

## Dents of car i at time s: up to two, deepest first, as (x, z, angle of the push, depth).
func dents(i: int, s: float) -> Array[Vector4]:
	var out: Array[Vector4] = []
	for e: Dictionary in cars[i].dents:
		if s <= e.t0: continue
		out.append(Vector4(e.x, e.z, atan2(e.dx, e.dz), float(e.d) * smoothstep(float(e.t0), float(e.t1) + 0.04, s)))
	out.sort_custom(func(a: Vector4, b: Vector4) -> bool: return a.w > b.w); return out.slice(0, 2)
