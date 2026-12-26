extends RefCounted
## Solid things the cars must not drive through: trunks, posts, rails, walls, parked cars.
## A hash, not physics bodies: a tile can hold thousands of trees, and a 40 m/s car at a low frame rate is a sweep, not a sample.
## Nature, streets and cast call add() / remove(); the Porsche is never passed to sweep() or present() (it brakes or steers).
signal hit(kind: String, position: Vector3, energy: float, direction: Vector3)

const CELL := 8.0
const _KEY := 200003
## mass, bounce (share of the closing speed), friction. A post is light so a side tap keeps its speed; a wall does not.
const BODY := {"tree": Vector3(8000, 0.05, 0.50), "post": Vector3(80, 0.16, 0.18), "rail": Vector3(500, 0.10, 0.32), "wall": Vector3(100000, 0.07, 0.55), "parked": Vector3(1500, 0.12, 0.40)}
const VEHICLE := {"compact": 1200.0, "hatch": 1300.0, "sedan": 1550.0, "estate": 1650.0, "suv": 1900.0, "suv_large": 2300.0, "kei": 850.0, "kei_van": 950.0, "taxi_yellow": 1650.0, "taxi_suv": 1900.0, "taxi_black": 1500.0, "taxi_cream": 1600.0, "van": 2200.0, "delivery_van": 3200.0, "box_truck": 7500.0, "city_bus": 13000.0, "coach": 15000.0, "scooter": 160.0, "motorcycle": 220.0, "exotic_mid": 1550.0, "exotic_gt": 1650.0, "exotic_open": 2500.0, "classic": 1950.0, "offroad": 2600.0, "limo": 2900.0}

var notes := PackedStringArray()   # one line per solid the guard moved or dropped, for the log and the tests
var guest := {}                     # crash-guest id -> last corrected {pose, crumple, speed}; cast does not read this yet
static var world: Object = null    # the hash of the running drive: the cast's parked cars go in there. Tests that only call new() leave it alone.
var _ax := PackedFloat32Array()
var _az := PackedFloat32Array()
var _bx := PackedFloat32Array()     # segment end, or a box's half-width
var _bz := PackedFloat32Array()
var _r := PackedFloat32Array()
var _xx := PackedFloat32Array()     # box width-axis in the ground plane
var _xz := PackedFloat32Array()
var _zx := PackedFloat32Array()
var _zz := PackedFloat32Array()
var _y := PackedFloat32Array()
var _top := PackedFloat32Array()    # a tree under a bridge does not stop a car on it
var _cy := NAN                      # height of the road under the car that is asked about; NAN: heights are not compared
var _sh := PackedByteArray()        # 0 circle, 1 segment, 2 box
var _on := PackedByteArray()
var _kind := PackedStringArray()
var _tile: Array = []
var _in: Array = []                 # 64-bit hash keys this solid occupies; a packed 32-bit key would truncate and leave the old cell
var _by := {}
var _hash := {}
var _alive := 0
var _free := PackedInt32Array()   # places of solids whose tile has gone, for the next ones: a night drives past the same trees ten times
var _seen := PackedInt32Array()
var _gen := 0
var _cand := PackedInt32Array()
var _cn := 0
var _car := {}
var _hold := {}
var _ht := 0.0
var _hid := -1
var _hnx := 0.0
var _hnz := 0.0
var _hpx := 0.0
var _hpz := 0.0


func live() -> bool:
	return _alive > 0


func count() -> int:
	return _alive


func holding(id) -> bool:
	return _hold.has(id)


func clear() -> void:
	_ax = PackedFloat32Array(); _az = PackedFloat32Array(); _bx = PackedFloat32Array(); _bz = PackedFloat32Array()
	_r = PackedFloat32Array(); _xx = PackedFloat32Array(); _xz = PackedFloat32Array(); _zx = PackedFloat32Array(); _zz = PackedFloat32Array()
	_y = PackedFloat32Array(); _top = PackedFloat32Array(); _cy = NAN; _sh = PackedByteArray(); _on = PackedByteArray(); _kind = PackedStringArray()
	_tile = []; _in = []; _by = {}; _hash = {}; _alive = 0; _seen = PackedInt32Array(); _gen = 0; _car = {}; _hold = {}; guest = {}; notes = PackedStringArray(); _free = PackedInt32Array()


## kind: tree (size.x = trunk radius), post (size.x = radius, pole along local +Y), rail/wall (length size.x along local X, thickness size.z), parked (width size.x, length size.z, centred on the origin).
func add(kind: String, xf: Transform3D, size: Vector3, tile = null) -> int:
	var tall := maxf(size.y, 1.0)
	var id := _place(xf.origin.y, xf.origin.y + tall, tile)
	var k := kind
	if k == "trunk":
		k = "tree"
	if k == "bollard" or k == "pole":
		k = "post"
	if k == "fence":
		k = "rail"
	if k == "tree":
		_circle(id, xf.origin.x, xf.origin.z, maxf(size.x, 0.04))
	elif k == "post":
		var top := xf.origin + xf.basis.y * size.y
		var dx := top.x - xf.origin.x
		var dz := top.z - xf.origin.z
		var rad := maxf(size.x, 0.03)
		if dx * dx + dz * dz < 0.0009:                 # a vertical pole is a circle on the ground
			_circle(id, xf.origin.x, xf.origin.z, rad)
		else:
			_segment(id, xf.origin.x, xf.origin.z, top.x, top.z, rad)
	elif k == "rail" or k == "wall":
		_y[id] = xf.origin.y - tall * 0.5                  # these two come by their middle, the others by their foot
		_top[id] = xf.origin.y + tall * 0.5
		var axis := xf.basis.x
		axis.y = 0.0
		axis = Vector3(1, 0, 0) if axis.length_squared() < 1e-8 else axis.normalized()
		var h := maxf(size.x, 0.05) * 0.5
		_segment(id, xf.origin.x - axis.x * h, xf.origin.z - axis.z * h, xf.origin.x + axis.x * h, xf.origin.z + axis.z * h, maxf(size.z, 0.04) * 0.5)
	else:
		k = "parked"
		_parked(id, xf, size)
	_kind[id] = k
	_enlist(id, tile)
	return id


func _enlist(id: int, tile) -> void:
	_alive += 1
	if tile != null:
		if not _by.has(tile):
			_by[tile] = []
		(_by[tile] as Array).append(id)
	_bind(id)


## A number for a new solid: one that has left, or the next.
func _place(y: float, top: float, tile) -> int:
	var id := _ax.size()
	if _free.is_empty():
		_ax.append(0.0); _az.append(0.0); _bx.append(0.0); _bz.append(0.0); _r.append(0.0)
		_xx.append(1.0); _xz.append(0.0); _zx.append(0.0); _zz.append(1.0); _y.append(y); _top.append(top)
		_sh.append(0); _on.append(1); _kind.append(""); _tile.append(tile); _in.append([])
	else:
		id = _free[_free.size() - 1]; _free.resize(_free.size() - 1)
		_ax[id] = 0.0; _az[id] = 0.0; _bx[id] = 0.0; _bz[id] = 0.0; _r[id] = 0.0
		_xx[id] = 1.0; _xz[id] = 0.0; _zx[id] = 0.0; _zz[id] = 1.0; _y[id] = y; _top[id] = top
		_sh[id] = 0; _on[id] = 1; _kind[id] = ""; _tile[id] = tile; _in[id] = []
	return id


## Rows of solids.p9s, 9 numbers each: kind (place in KIND), x, y, z of the foot, direction x, z, length (0: round), half thickness, height.
const KIND := ["tree", "post", "rail", "wall", "wall"]
func take(w: PackedFloat32Array, from: int, to: int, tile) -> void:
	for i in range(from * 9, to * 9, 9):
		var id := _place(w[i + 2], w[i + 2] + w[i + 8], tile)
		_kind[id] = KIND[int(w[i])]
		if w[i + 6] == 0.0:
			_circle(id, w[i + 1], w[i + 3], w[i + 7])
		else:
			_segment(id, w[i + 1], w[i + 3], w[i + 1] + w[i + 4] * w[i + 6], w[i + 3] + w[i + 5] * w[i + 6], w[i + 7])
		_enlist(id, tile)


## A parked car of the cast: solid while it is drawn.
func later(kind: String, xf: Transform3D, size: Vector3, tile = null) -> Dictionary:
	remove(tile)
	add(kind, xf, size, tile)
	return {}


func remove(tile) -> int:
	var ids: Array = _by.get(tile, [])
	var n := 0
	for id in ids:
		if id < _on.size() and _on[id] == 1:
			_on[id] = 0
			_unbind(id)
			_alive -= 1
			n += 1
		_free.append(id)
	_by.erase(tile)
	return n


## Before the tile is shown: anything in the Porsche's swept path, or in a driving lane, is moved aside or not drawn. One log line each, with the kilometre.
## path is the lane centre in metres. lanes: {a: Vector2, b: Vector2, half: float}.
func guard(tile, path: PackedVector2Array, car_width: float, lanes: Array) -> Array:
	var half := car_width * 0.5 + 0.3                      # the body is half a car wide; 0.3 m is the margin that must stay empty
	var out := []
	for id in _by.get(tile, []):
		if _on[id] != 1:
			continue
		var stood := Vector2(_ax[id], _az[id])
		var km := _km(path, stood)
		var moved := false
		for _try in 4:
			var push := _worst(id, path, half, lanes)
			if push == Vector2.ZERO:
				break
			_shift(id, push.x, push.y)
			moved = true
		var dropped := _worst(id, path, half, lanes) != Vector2.ZERO
		if dropped:
			_on[id] = 0
			_unbind(id)
			_alive -= 1
		if not moved and not dropped:
			continue
		var line := "solid %s km %.3f %s" % [_kind[id], km, "not drawn, in the lane" if dropped else "moved off the lane"]
		if notes.size() < 400:
			notes.append(line)
		print(line)
		out.append({"id": id, "kind": _kind[id], "km": km, "dropped": dropped})
	return out


## Closest solid in front of `at`, within `reach`. `half` is how wide the probe is (half the car). `d` is metres to the contact, or the dictionary is empty.
func nearest_ahead(at: Vector2, dir: Vector2, reach: float, half: float, y := NAN) -> Dictionary:
	_cy = y
	var L := dir.length()
	if L < 1e-6 or reach <= 0.0 or _alive == 0:
		return {}
	var d := dir / L
	var pad := half + 1.5
	_gather(minf(at.x, at.x + d.x * reach) - pad, minf(at.y, at.y + d.y * reach) - pad, maxf(at.x, at.x + d.x * reach) + pad, maxf(at.y, at.y + d.y * reach) + pad)
	var best := reach + 1.0
	var bid := -1
	for n in _cn:
		var id: int = _cand[n]
		var t := _ray_id(at.x, at.y, d.x, d.y, id, half, reach)
		if t >= -1e-3 and t < best:
			best = t
			bid = id
	if bid < 0:
		return {}
	return {"d": best, "kind": _kind[bid], "id": bid, "x": at.x + d.x * best, "z": at.y + d.y * best}


## Move one car for `dt` seconds. The box is swept, so a thin trunk is hit even when the step is longer than the trunk. Slot 0, the Porsche, is not a caller.
## body: x, z, yaw (0 faces -Z, the same yaw the traffic uses), vx, vz, w, length, width, mass, crumple.
func sweep(b: Dictionary, dt: float) -> Dictionary:
	b.struck = false
	if dt <= 0.0:
		return b
	_cy = b.get("y", NAN)
	if _alive == 0:                                    # nothing to hit, but the car still travels
		b.x = float(b.x) + float(b.vx) * dt
		b.z = float(b.z) + float(b.vz) * dt
		b.yaw = float(b.yaw) + float(b.w) * dt
		return b
	var left := dt
	for _step in 6:
		if left <= 1e-5:
			break
		if b.vx * b.vx + b.vz * b.vz < 0.0004 and absf(b.w) < 0.02:
			break
		var slice := left
		if absf(b.w) * slice > 0.4:                        # rotation is sliced; the translation inside a slice is one sweep
			slice = minf(left, 0.4 / maxf(absf(b.w), 0.05))
		_soonest(b, slice)
		if _hid < 0:
			b.x += b.vx * slice
			b.z += b.vz * slice
			b.yaw += b.w * slice
			left -= slice
			continue
		if _ht > 0.0:
			b.x += b.vx * _ht
			b.z += b.vz * _ht
			b.yaw += b.w * _ht
		_bounce(b)
		b.x += _hnx * 0.006
		b.z += _hnz * 0.006
		left -= _ht
		if _ht <= 1e-4 and b.vx * _hnx + b.vz * _hnz < 0.05:
			break
	if b.struck or absf(b.w) * dt > 0.02:             # a straight miss is already separated by the sweep; a spin can still end inside
		_shove(b)
	return b


## True when the box does not sit in a solid (a centimetre of slack for the skin the sweep leaves).
func apart(b: Dictionary) -> bool:
	if _alive == 0:
		return true
	_cy = b.get("y", NAN)
	var ext := 0.5 * sqrt(b.length * b.length + b.width * b.width) + 1.0
	_gather(b.x - ext, b.z - ext, b.x + ext, b.z + ext)
	for n in _cn:
		if _pen(b, _cand[n]) > 0.02:
			return false
	return true


## A traffic car that has left its lane, or a crash guest. The sim keeps its own lane state; this only corrects the pose we publish.
## `axle` is how far the pose origin sits behind the box centre. sim.pose() is the rear axle, 0.28 of the length behind the centre; guests pass 0.
func present(id, pose: Transform3D, speed: float, length: float, width: float, kind: String, dt: float, born: float, axle := 0.0) -> Dictionary:
	var f := -pose.basis.z
	var yaw := atan2(-f.x, -f.z)
	var x := pose.origin.x + f.x * axle
	var z := pose.origin.z + f.z * axle
	var mass := float(VEHICLE.get(kind, 1500.0))
	var st: Dictionary = _car.get(id, {})
	if st.is_empty() or st.born != born or dt <= 1e-5:
		_car[id] = {"x": x, "z": z, "yaw": yaw, "w": 0.0, "length": length, "width": width, "mass": mass, "crumple": 0.0, "born": born, "y": pose.origin.y}
		_hold.erase(id)
		return {"pose": pose, "crumple": 0.0, "speed": speed}
	var dx : float = x - st.x
	var dz : float = z - st.z
	var dist := sqrt(dx * dx + dz * dz)
	_cy = pose.origin.y
	var spd := maxf(speed, 0.05)
	var T := clampf(dist / spd, 1e-4, 1.0)
	if not _hold.has(id) and not _near(st.x, st.z, x, z, length):
		st.x = x
		st.z = z
		st.yaw = yaw
		st.y = pose.origin.y
		return {"pose": pose, "crumple": st.crumple, "speed": speed}
	var body := {"x": st.x, "z": st.z, "yaw": st.yaw, "vx": dx / T, "vz": dz / T, "w": st.w if _hold.has(id) else wrapf(yaw - st.yaw, -PI, PI) / T, "length": length, "width": width, "mass": mass, "crumple": st.crumple, "y": pose.origin.y}
	sweep(body, T)
	var off := absf(body.x - x) > 0.08 or absf(body.z - z) > 0.08 or absf(wrapf(body.yaw - yaw, -PI, PI)) > 0.08
	if body.get("struck", false):
		_hold[id] = true
	if _hold.has(id) and off:
		if body.vx * body.vx + body.vz * body.vz < 0.16:
			body.w *= 0.5
		st.x = body.x
		st.z = body.z
		st.yaw = body.yaw
		st.w = body.w
		st.crumple = body.crumple
		st.y = pose.origin.y
		var sp := sqrt(body.vx * body.vx + body.vz * body.vz)
		var bf := -_basis(body.yaw).z
		return {"pose": Transform3D(_basis(body.yaw), Vector3(body.x - bf.x * axle, st.y, body.z - bf.z * axle)), "crumple": st.crumple, "speed": sp}
	st.x = x
	st.z = z
	st.yaw = yaw
	st.crumple = body.crumple
	st.y = pose.origin.y
	st.w = 0.0
	return {"pose": pose, "crumple": st.crumple, "speed": speed}


func present_guest(q: Dictionary, dt: float) -> void:
	var id := "g" + str(q.get("id", 0))
	var yaw := float(q.get("yaw", 0.0))
	var pose := Transform3D(_basis(yaw), Vector3(float(q.get("x", 0.0)), float(q.get("y", 0.0)), float(q.get("z", 0.0))))
	var r := present(id, pose, float(q.get("speed", 0.0)), float(q.get("length", 4.6)), float(q.get("width", 1.9)), "sedan", dt, float(q.get("seed", 1)))
	if _hold.has(id):
		guest[id] = r


## The car is back in its lane and not looked after: its last place must not become the start of the next sweep, half a town away.
func leave(id) -> void:
	_car.erase(id)


## No guest is on the road: what was kept about earlier ones goes (every wreck and spun car has a new name).
func forget_guests() -> void:
	guest.clear()
	for id in _car.keys():
		if id is String:
			_car.erase(id)
			_hold.erase(id)


func _basis(yaw: float) -> Basis:
	var fx := -sin(yaw)
	var fz := -cos(yaw)
	var b := Basis()
	b.x = Vector3(-fz, 0.0, fx)                            # local +X is right when yaw 0 faces -Z
	b.y = Vector3(0, 1, 0)
	b.z = Vector3(-fx, 0.0, -fz)
	return b


func _circle(id: int, x: float, z: float, rad: float) -> void:
	_sh[id] = 0
	_ax[id] = x
	_az[id] = z
	_r[id] = rad


func _segment(id: int, ax: float, az: float, bx: float, bz: float, rad: float) -> void:
	_sh[id] = 1
	_ax[id] = ax
	_az[id] = az
	_bx[id] = bx
	_bz[id] = bz
	_r[id] = rad


func _parked(id: int, xf: Transform3D, size: Vector3) -> void:
	var right := Vector2(xf.basis.x.x, xf.basis.x.z)
	if right.length_squared() < 1e-8:
		right = Vector2(1, 0)
	right = right.normalized()
	var along := Vector2(-right.y, right.x)               # local Z, so the length follows a real rotation
	_sh[id] = 2
	_ax[id] = xf.origin.x
	_az[id] = xf.origin.z
	_bx[id] = maxf(size.x, 0.2) * 0.5
	_bz[id] = maxf(size.z, 0.2) * 0.5
	_xx[id] = right.x
	_xz[id] = right.y
	_zx[id] = along.x
	_zz[id] = along.y


func _key(ix: int, iz: int) -> int:
	return (ix + 100000) * _KEY + (iz + 100000)


func _bind(id: int) -> void:
	var box: Array = _bounds(id)
	var i0 := int(floor((box[0]) / CELL))
	var i1 := int(floor((box[2]) / CELL))
	var j0 := int(floor((box[1]) / CELL))
	var j1 := int(floor((box[3]) / CELL))
	if i1 - i0 > 48:
		i1 = i0 + 48
	if j1 - j0 > 48:
		j1 = j0 + 48
	var keys: Array = []
	for i in range(i0, i1 + 1):
		var row := (i + 100000) * _KEY
		for j in range(j0, j1 + 1):
			var k := row + (j + 100000)
			keys.append(k)
			var bucket = _hash.get(k)             # an Array, not a packed copy: get() on a packed array copies, and the key does not fit in 32 bits
			if bucket == null:
				bucket = []
				_hash[k] = bucket
			bucket.append(id)
	_in[id] = keys


func _unbind(id: int) -> void:
	if id >= _in.size():
		return
	var keys: Array = _in[id]
	for k in keys:
		var bucket = _hash.get(k)
		if bucket == null:
			continue
		var w := []
		for t in bucket:
			if t != id:
				w.append(t)
		if w.is_empty():
			_hash.erase(k)
		else:
			_hash[k] = w
	_in[id] = []


func _bounds(id: int) -> Array:
	var m := 0.05
	var r := _r[id] + m
	if _sh[id] == 0:
		return [_ax[id] - r, _az[id] - r, _ax[id] + r, _az[id] + r]
	if _sh[id] == 1:
		return [minf(_ax[id], _bx[id]) - r, minf(_az[id], _bz[id]) - r, maxf(_ax[id], _bx[id]) + r, maxf(_az[id], _bz[id]) + r]
	var minx := _ax[id]
	var maxx := _ax[id]
	var minz := _az[id]
	var maxz := _az[id]
	for sx in [-1.0, 1.0]:
		for sz in [-1.0, 1.0]:
			var x : float = _ax[id] + sx * _xx[id] * _bx[id] + sz * _zx[id] * _bz[id]
			var z : float = _az[id] + sx * _xz[id] * _bx[id] + sz * _zz[id] * _bz[id]
			minx = minf(minx, x)
			maxx = maxf(maxx, x)
			minz = minf(minz, z)
			maxz = maxf(maxz, z)
	return [minx - m, minz - m, maxx + m, maxz + m]


func _shift(id: int, dx: float, dz: float) -> void:
	_unbind(id)
	_ax[id] = _ax[id] + dx                            # assignment, not +=: a packed array element is a copy
	_az[id] = _az[id] + dz
	if _sh[id] == 1:
		_bx[id] = _bx[id] + dx
		_bz[id] = _bz[id] + dz
	_bind(id)


func _gather(minx: float, minz: float, maxx: float, maxz: float) -> void:
	_cn = 0
	_gen += 1
	if _gen > 2000000000:
		_gen = 1
		_seen.fill(0)
	if _seen.size() < _on.size():
		_seen.resize(_on.size())
	var i0 := int(floor(minx / CELL))
	var i1 := int(floor(maxx / CELL))
	var j0 := int(floor(minz / CELL))
	var j1 := int(floor(maxz / CELL))
	for i in range(i0, i1 + 1):
		var row := (i + 100000) * _KEY
		for j in range(j0, j1 + 1):
			var bucket = _hash.get(row + (j + 100000))
			if bucket == null:
				continue
			for id in bucket:
				if _on[id] == 0 or _seen[id] == _gen:
					continue
				if _top[id] < _cy + 0.12 or _y[id] > _cy + 1.6:      # on the storey below or above; never true for NAN
					continue
				_seen[id] = _gen
				if _cn >= _cand.size():
					_cand.resize(_cn + 64)
				_cand[_cn] = id
				_cn += 1


func _near(x0: float, z0: float, x1: float, z1: float, length: float) -> bool:
	var pad := length
	_gather(minf(x0, x1) - pad, minf(z0, z1) - pad, maxf(x0, x1) + pad, maxf(z0, z1) + pad)
	return _cn > 0


func _soonest(b: Dictionary, slice: float) -> void:
	_ht = slice + 1.0
	_hid = -1
	var x0 : float = b.x
	var z0 : float = b.z
	var bvx : float = b.vx
	var bvz : float = b.vz
	var bl : float = b.length
	var bw : float = b.width
	var half := 0.5 * sqrt(bl * bl + bw * bw)          # bounding circle: anything farther than this cannot touch the box
	var ext := half + 0.3
	var x1 : float = x0 + bvx * slice
	var z1 : float = z0 + bvz * slice
	_gather(minf(x0, x1) - ext, minf(z0, z1) - ext, maxf(x0, x1) + ext, maxf(z0, z1) + ext)
	if _cn == 0:
		return
	var mvx : float = x1 - x0
	var mvz : float = z1 - z0
	var vv : float = mvx * mvx + mvz * mvz
	var keep := 0
	var id := 0
	for n in _cn:
		id = _cand[n]
		if _sh[id] == 0:
			var dx0 : float = _ax[id] - x0
			var dz0 : float = _az[id] - z0
			var u := 0.0
			if vv > 1e-8:
				u = clampf((dx0 * mvx + dz0 * mvz) / vv, 0.0, 1.0)
			var ex : float = dx0 - mvx * u
			var ez : float = dz0 - mvz * u
			var lim : float = half + _r[id]
			if ex * ex + ez * ez > lim * lim:
				continue
		_cand[keep] = id
		keep += 1
	_cn = keep
	if _cn == 0:
		return
	var fx := -sin(b.yaw)
	var fz := -cos(b.yaw)
	var rx := -fz
	var rz := fx
	var hx : float = bw * 0.5
	var hz : float = bl * 0.5
	var vlx : float = -(bvx * rx + bvz * rz)
	var vlz : float = -(bvx * fx + bvz * fz)
	var travel := ext + slice * sqrt(bvx * bvx + bvz * bvz) + 0.5
	var reach2 := travel * travel
	for n in _cn:
		id = _cand[n]
		var dx : float = _ax[id] - x0
		var dz : float = _az[id] - z0
		if _sh[id] != 1 and dx * dx + dz * dz > reach2:
			continue
		var t := 1e30
		if _sh[id] == 0:
			t = _hit_round(dx * rx + dz * rz, dx * fx + dz * fz, vlx, vlz, hx, hz, _r[id], slice)
		elif _sh[id] == 1:
			var ax : float = dx * rx + dz * rz
			var az : float = dx * fx + dz * fz
			var bx : float = (_bx[id] - b.x) * rx + (_bz[id] - b.z) * rz
			var bz : float = (_bx[id] - b.x) * fx + (_bz[id] - b.z) * fz
			t = _toi_seg(ax, az, bx, bz, vlx, vlz, hx, hz, _r[id], slice)
		else:
			t = _toi_box(b, id, hx, hz, fx, fz, rx, rz, slice)
		if t <= slice and (t < _ht - 1e-8 or (absf(t - _ht) <= 1e-8 and id < _hid)):
			_ht = t
			_hid = id
	if _hid < 0:
		return
	_normal_at(b, _hid, _ht, fx, fz, rx, rz, hx, hz)


func _normal_at(b: Dictionary, id: int, t: float, fx: float, fz: float, rx: float, rz: float, hx: float, hz: float) -> void:
	var cx : float = b.x + b.vx * t
	var cz : float = b.z + b.vz * t
	var nlx := 0.0
	var nlz := 1.0
	var clx := 0.0
	var clz := 0.0
	var got: Array = [0.0, 1.0, 0.0, 0.0]
	if _sh[id] == 0:
		var dx : float = _ax[id] - cx
		var dz : float = _az[id] - cz
		got = _point_normal(dx * rx + dz * rz, dx * fx + dz * fz, hx, hz)
	elif _sh[id] == 1:
		var ax : float = (_ax[id] - cx) * rx + (_az[id] - cz) * rz
		var az : float = (_ax[id] - cx) * fx + (_az[id] - cz) * fz
		var bx : float = (_bx[id] - cx) * rx + (_bz[id] - cz) * rz
		var bz : float = (_bx[id] - cx) * fx + (_bz[id] - cz) * fz
		got = _seg_normal(ax, az, bx, bz, _r[id], hx, hz)
	else:
		var ox : float = _ax[id] - cx
		var oz : float = _az[id] - cz
		var lx : float = ox * rx + oz * rz
		var lz : float = ox * fx + oz * fz
		got = _box_normal(lx, lz, hx, hz, id, rx, rz, fx, fz)
	nlx = got[0]
	nlz = got[1]
	clx = got[2]
	clz = got[3]
	_hnx = nlx * rx + nlz * fx
	_hnz = nlx * rz + nlz * fz
	var nL := sqrt(_hnx * _hnx + _hnz * _hnz)
	if nL > 1e-6:
		_hnx /= nL
		_hnz /= nL
	_hpx = cx + clx * rx + clz * fx
	_hpz = cz + clx * rz + clz * fz


## Local normal from a solid's centre toward the car, and the contact on the car's rectangle.
func _point_normal(lx: float, lz: float, hx: float, hz: float) -> Array:
	var cx := clampf(lx, -hx, hx)
	var cz := clampf(lz, -hz, hz)
	var dx := cx - lx
	var dz := cz - lz
	var L := sqrt(dx * dx + dz * dz)
	if L > 1e-5:
		return [dx / L, dz / L, cx, cz]
	var px := hx - absf(lx)
	var pz := hz - absf(lz)
	if px < pz:
		var s := 1.0 if lx > 0.0 else -1.0
		return [-s, 0.0, s * hx, lz]
	var s2 := 1.0 if lz > 0.0 else -1.0
	return [0.0, -s2, lx, s2 * hz]


func _bounce(b: Dictionary) -> void:
	var id := _hid
	var vn : float = b.vx * _hnx + b.vz * _hnz
	if vn >= 0.0:
		return
	var prop: Vector3 = BODY.get(_kind[id], BODY["wall"])
	var mass := float(b.mass)
	var ms := prop.x
	var absorb := ms / (ms + mass)
	var reduced := mass * ms / (ms + mass)
	var spd := sqrt(b.vx * b.vx + b.vz * b.vz)
	var glance := absf(vn) < spd * 0.72                    # a shallow angle keeps the speed along the solid; a square hit does not
	var bounce := minf(1.15, absf(vn) * prop.y * maxf(absorb, 0.2))
	var vtx : float = b.vx - vn * _hnx
	var vtz : float = b.vz - vn * _hnz
	var vt := sqrt(vtx * vtx + vtz * vtz)
	var drop := minf(vt, prop.z * (0.22 if glance else 1.0) * maxf(absorb, 0.25) * absf(vn))
	var nvx : float = b.vx + (-vn + bounce) * _hnx
	var nvz : float = b.vz + (-vn + bounce) * _hnz
	if vt > 1e-4:
		nvx -= vtx / vt * drop
		nvz -= vtz / vt * drop
	var Jx : float = mass * (nvx - b.vx)
	var Jz : float = mass * (nvz - b.vz)
	var rx : float = _hpx - b.x
	var rz : float = _hpz - b.z
	var inertia : float = mass * (b.length * b.length + b.width * b.width) / 12.0
	b.w = clampf(b.w + (rz * Jx - rx * Jz) / maxf(inertia, 1.0), -6.0, 6.0)
	b.vx = nvx
	b.vz = nvz
	var energy : float = 0.5 * reduced * vn * vn
	var dent := clampf(energy / 80000.0, 0.0, 1.0) * (0.35 + 0.65 * absorb)
	b.crumple = clampf(float(b.get("crumple", 0.0)) + dent, 0.0, 1.0)
	b.struck = true
	if absf(vn) > 0.35:
		var pos := Vector3(_hpx, _y[id] + 0.5, _hpz)
		var dir := Vector3(-_hnx, 0.0, -_hnz)
		hit.emit(_kind[id], pos, energy, dir)


func _shove(b: Dictionary) -> void:
	var ext := 0.5 * sqrt(b.length * b.length + b.width * b.width) + 1.0
	for _try in 3:
		_gather(b.x - ext, b.z - ext, b.x + ext, b.z + ext)
		var worst := 0.0
		var px := 0.0
		var pz := 0.0
		for n in _cn:
			var pen := _pen_vec(b, _cand[n])
			if pen.z > worst:
				worst = pen.z
				px = pen.x
				pz = pen.y
		if worst < 0.001:
			return
		var L := sqrt(px * px + pz * pz)
		if L < 1e-6:
			return
		b.x += px / L * (worst + 0.004)
		b.z += pz / L * (worst + 0.004)
		var vn : float = b.vx * px + b.vz * pz
		if vn < 0.0:
			b.vx -= px / L * vn
			b.vz -= pz / L * vn


func _pen(b: Dictionary, id: int) -> float:
	return _pen_vec(b, id).z


## x, y = push direction, z = depth. Zero depth when the box is clear.
func _pen_vec(b: Dictionary, id: int) -> Vector3:
	var fx := -sin(b.yaw)
	var fz := -cos(b.yaw)
	var rx := -fz
	var rz := fx
	var hx : float = b.width * 0.5
	var hz : float = b.length * 0.5
	if _sh[id] == 0:
		var dx : float = _ax[id] - b.x
		var dz : float = _az[id] - b.z
		var lx : float = dx * rx + dz * rz
		var lz : float = dx * fx + dz * fz
		var cx := clampf(lx, -hx, hx)
		var cz := clampf(lz, -hz, hz)
		var ex : float = lx - cx
		var ez : float = lz - cz
		var dist := sqrt(ex * ex + ez * ez)
		var rad := _r[id]
		if dist > 1e-5:
			if dist >= rad:
				return Vector3.ZERO
			var nlx : float = -ex / dist
			var nlz : float = -ez / dist
			return Vector3(nlx * rx + nlz * fx, nlx * rz + nlz * fz, rad - dist)
		var px : float = hx - absf(lx)
		var pz : float = hz - absf(lz)
		if px < pz:
			var s := 1.0 if lx > 0.0 else -1.0
			return Vector3(-s * rx, -s * rz, rad + px)
		var s2 := 1.0 if lz > 0.0 else -1.0
		return Vector3(-s2 * fx, -s2 * fz, rad + pz)
	if _sh[id] == 1:
		var ax : float = (_ax[id] - b.x) * rx + (_az[id] - b.z) * rz
		var az : float = (_ax[id] - b.x) * fx + (_az[id] - b.z) * fz
		var bx : float = (_bx[id] - b.x) * rx + (_bz[id] - b.z) * rz
		var bz : float = (_bx[id] - b.x) * fx + (_bz[id] - b.z) * fz
		var got: Array = _seg_normal(ax, az, bx, bz, _r[id], hx, hz)
		var dist2: float = got[4]
		if dist2 >= _r[id]:
			return Vector3.ZERO
		return Vector3(got[0] * rx + got[1] * fx, got[0] * rz + got[1] * fz, _r[id] - dist2)
	return _pen_parked(b, id, fx, fz, rx, rz, hx, hz)


func _pen_parked(b: Dictionary, id: int, fx: float, fz: float, rx: float, rz: float, hx: float, hz: float) -> Vector3:
	var best := 1e20
	var nx := 0.0
	var nz := 0.0
	var axes := [[rx, rz], [fx, fz], [_xx[id], _xz[id]], [_zx[id], _zz[id]]]
	for a in axes:
		var anx: float = a[0]
		var anz: float = a[1]
		var h1 := hx * absf(rx * anx + rz * anz) + hz * absf(fx * anx + fz * anz)
		var h2 := _bx[id] * absf(_xx[id] * anx + _xz[id] * anz) + _bz[id] * absf(_zx[id] * anx + _zz[id] * anz)
		var sep : float = (_ax[id] - b.x) * anx + (_az[id] - b.z) * anz
		var overlap := h1 + h2 - absf(sep)
		if overlap < 0.0:
			return Vector3.ZERO
		if overlap < best:
			best = overlap
			var sgn := -1.0 if sep >= 0.0 else 1.0
			nx = anx * sgn
			nz = anz * sgn
	return Vector3(nx, nz, best)


func _hit_round(lx: float, lz: float, vlx: float, vlz: float, hx: float, hz: float, rad: float, tmax: float) -> float:
	var dx := maxf(absf(lx) - hx, 0.0)
	var dz := maxf(absf(lz) - hz, 0.0)
	if dx * dx + dz * dz <= rad * rad:
		return 0.0
	var best := 1e30
	var t := 0.0
	if absf(vlx) > 1e-8:
		for s in [-1.0, 1.0]:
			t = (s * (hx + rad) - lx) / vlx
			if t < 0.0 or t > tmax or t >= best:
				continue
			if absf(lz + t * vlz) <= hz:
				best = t
	if absf(vlz) > 1e-8:
		for s in [-1.0, 1.0]:
			t = (s * (hz + rad) - lz) / vlz
			if t < 0.0 or t > tmax or t >= best:
				continue
			if absf(lx + t * vlx) <= hx:
				best = t
	var rr := rad * rad
	for cx in [-hx, hx]:
		for cz in [-hz, hz]:
			t = _ray_circle(lx - cx, lz - cz, vlx, vlz, rr)
			if t < 0.0 or t > tmax or t >= best:
				continue
			var x := lx + t * vlx
			var z := lz + t * vlz
			if absf(x) >= hx - 0.002 and absf(z) >= hz - 0.002:
				best = t
	return best


func _ray_circle(fx: float, fz: float, vx: float, vz: float, r2: float) -> float:
	var c := fx * fx + fz * fz - r2
	if c <= 0.0:
		return 0.0
	var a := vx * vx + vz * vz
	if a < 1e-12:
		return -1.0
	var b := fx * vx + fz * vz
	var disc := b * b - a * c
	if disc < 0.0:
		return -1.0
	var s := sqrt(disc)
	var t := (-b - s) / a
	if t >= 0.0:
		return t
	t = (-b + s) / a
	return t if t >= 0.0 else -1.0


func _toi_seg(ax: float, az: float, bx: float, bz: float, vlx: float, vlz: float, hx: float, hz: float, rad: float, tmax: float) -> float:
	var best := _hit_round(ax, az, vlx, vlz, hx, hz, rad, tmax)
	var t2 := _hit_round(bx, bz, vlx, vlz, hx, hz, rad, tmax)
	if t2 < best:
		best = t2
	for sx in [-1.0, 1.0]:
		for sz in [-1.0, 1.0]:
			var t := _toi_point_capsule(sx * hx, sz * hz, -vlx, -vlz, ax, az, bx, bz, rad, tmax)
			if t < best:
				best = t
	return best


func _toi_point_capsule(px: float, pz: float, vx: float, vz: float, ax: float, az: float, bx: float, bz: float, rad: float, tmax: float) -> float:
	var best := 1e30
	var t := _ray_circle(px - ax, pz - az, vx, vz, rad * rad)
	if t >= 0.0 and t <= tmax:
		best = t
	t = _ray_circle(px - bx, pz - bz, vx, vz, rad * rad)
	if t >= 0.0 and t <= tmax and t < best:
		best = t
	var dx := bx - ax
	var dz := bz - az
	var L2 := dx * dx + dz * dz
	if L2 < 1e-8:
		return best
	var L := sqrt(L2)
	var C0 := (px - ax) * dz - (pz - az) * dx
	var Cv := vx * dz - vz * dx
	if absf(Cv) < 1e-8:
		return best
	var rhs := rad * L
	for sgn in [-1.0, 1.0]:
		var ts : float = (sgn * rhs - C0) / Cv
		if ts < 0.0 or ts > tmax or ts >= best:
			continue
		var qx : float = px + vx * ts - ax
		var qz : float = pz + vz * ts - az
		var s : float = (qx * dx + qz * dz) / L2
		if s >= 0.0 and s <= 1.0:
			best = ts
	return best


func _toi_box(b: Dictionary, id: int, hx: float, hz: float, fx: float, fz: float, rx: float, rz: float, tmax: float) -> float:
	var enter := -1e20
	var exit := 1e20
	var axes := [[rx, rz], [fx, fz], [_xx[id], _xz[id]], [_zx[id], _zz[id]]]
	for a in axes:
		var anx: float = a[0]
		var anz: float = a[1]
		var h1 := hx * absf(rx * anx + rz * anz) + hz * absf(fx * anx + fz * anz)
		var h2 := _bx[id] * absf(_xx[id] * anx + _xz[id] * anz) + _bz[id] * absf(_zx[id] * anx + _zz[id] * anz)
		var rad := h1 + h2
		var sep : float = (_ax[id] - b.x) * anx + (_az[id] - b.z) * anz
		var vn : float = b.vx * anx + b.vz * anz
		var t_in: float
		var t_out: float
		if absf(vn) < 1e-8:
			if absf(sep) > rad:
				return 1e30
			t_in = -1e20
			t_out = 1e20
		else:
			var t1 : float = (sep - rad) / vn
			var t2 : float = (sep + rad) / vn
			t_in = minf(t1, t2)
			t_out = maxf(t1, t2)
		if t_in > enter:
			enter = t_in
		if t_out < exit:
			exit = t_out
		if enter > exit:
			return 1e30
	if exit < 0.0 or enter > tmax:
		return 1e30
	return 0.0 if enter < 0.0 else enter


func _box_normal(lx: float, lz: float, hx: float, hz: float, id: int, rx: float, rz: float, fx: float, fz: float) -> Array:
	# lx, lz is the parked centre in the car frame. The shallower face is the contact; the point sits on that face toward the other car, so an offset hit spins.
	var best := 1e20
	var nlx := 0.0
	var nlz := -1.0
	var faces := [[1.0, 0.0, hx + _proj(id, rx, rz), lx], [0.0, 1.0, hz + _proj(id, fx, fz), lz]]
	for f in faces:
		var overlap: float = f[2] - absf(f[3])
		if overlap < best and overlap > -0.5:
			best = overlap
			var s := 1.0 if f[3] > 0.0 else -1.0
			nlx = -s * f[0]
			nlz = -s * f[1]
	if absf(nlx) > absf(nlz):
		return [nlx, nlz, -nlx * hx, clampf(lz, -hz, hz)]
	return [nlx, nlz, clampf(lx, -hx, hx), -nlz * hz]


func _proj(id: int, ax: float, az: float) -> float:
	return _bx[id] * absf(_xx[id] * ax + _xz[id] * az) + _bz[id] * absf(_zx[id] * ax + _zz[id] * az)


func _seg_normal(ax: float, az: float, bx: float, bz: float, rad: float, hx: float, hz: float) -> Array:
	var best := 1e20
	var nlx := 0.0
	var nlz := 1.0
	var clx := 0.0
	var clz := 0.0
	var dist := 1e20
	var d := 0.0
	for p in [[ax, az], [bx, bz]]:
		var cx := clampf(p[0], -hx, hx)
		var cz := clampf(p[1], -hz, hz)
		var dx : float = cx - p[0]
		var dz : float = cz - p[1]
		d = sqrt(dx * dx + dz * dz)
		if d < best:
			best = d
			dist = d
			clx = cx
			clz = cz
			if d > 1e-5:
				nlx = dx / d
				nlz = dz / d
			else:
				var inside: Array = _point_normal(p[0], p[1], hx, hz)
				nlx = inside[0]
				nlz = inside[1]
	var dxs := bx - ax
	var dzs := bz - az
	var L2 := dxs * dxs + dzs * dzs
	if L2 > 1e-8:
		for sx in [-hx, hx]:
			for sz in [-hz, hz]:
				var s := clampf(((sx - ax) * dxs + (sz - az) * dzs) / L2, 0.0, 1.0)
				var qx := ax + dxs * s
				var qz := az + dzs * s
				var ex : float = sx - qx
				var ez : float = sz - qz
				d = sqrt(ex * ex + ez * ez)
				if d < best:
					best = d
					dist = d
					clx = sx
					clz = sz
					if d > 1e-5:
						nlx = ex / d
						nlz = ez / d
	if best > rad + 1.0:
		return [0.0, 1.0, 0.0, 0.0, best]
	return [nlx, nlz, clx, clz, dist]


func _ray_id(ox: float, oz: float, dx: float, dz: float, id: int, extra: float, reach: float) -> float:
	if _sh[id] == 0:
		return _ray_circle(ox - _ax[id], oz - _az[id], dx, dz, (_r[id] + extra) * (_r[id] + extra))
	if _sh[id] == 1:
		return _toi_point_capsule(ox, oz, dx, dz, _ax[id], _az[id], _bx[id], _bz[id], _r[id] + extra, reach)
	var lx := (ox - _ax[id]) * _xx[id] + (oz - _az[id]) * _xz[id]
	var lz := (ox - _ax[id]) * _zx[id] + (oz - _az[id]) * _zz[id]
	var vlx := dx * _xx[id] + dz * _xz[id]
	var vlz := dx * _zx[id] + dz * _zz[id]
	return _hit_round(lx, lz, vlx, vlz, _bx[id], _bz[id], extra, reach)


func _samples(id: int) -> Array:
	if _sh[id] == 0:
		return [[_ax[id], _az[id], _r[id]]]
	if _sh[id] == 1:
		return [[_ax[id], _az[id], _r[id]], [_bx[id], _bz[id], _r[id]], [(_ax[id] + _bx[id]) * 0.5, (_az[id] + _bz[id]) * 0.5, _r[id]]]
	var pts := [[_ax[id], _az[id], 0.0]]
	for sx in [-1.0, 1.0]:
		for sz in [-1.0, 1.0]:
			pts.append([_ax[id] + sx * _xx[id] * _bx[id] + sz * _zx[id] * _bz[id], _az[id] + sx * _xz[id] * _bx[id] + sz * _zz[id] * _bz[id], 0.0])
	return pts


func _worst(id: int, path: PackedVector2Array, half: float, lanes: Array) -> Vector2:
	var best := Vector2.ZERO
	var best_l := 0.0
	for p in _samples(id):
		var at := Vector2(p[0], p[1])
		var rad: float = p[2]
		var push := _push_path(at, rad, path, half)
		for lane in lanes:
			var q := _push_seg(at, rad, lane.a, lane.b, float(lane.half))
			if q.length_squared() > push.length_squared():
				push = q
		var L := push.length_squared()
		if L > best_l:
			best = push
			best_l = L
	return best


func _push_path(p: Vector2, rad: float, path: PackedVector2Array, half: float) -> Vector2:
	var best := Vector2.ZERO
	if path.size() < 2:
		return best
	for i in path.size() - 1:
		var q := _push_seg(p, rad, path[i], path[i + 1], half)
		if q.length_squared() > best.length_squared():
			best = q
	return best


func _push_seg(p: Vector2, rad: float, a: Vector2, b: Vector2, half: float) -> Vector2:
	var ab := b - a
	var L2 := ab.length_squared()
	if L2 < 1e-8:
		return Vector2.ZERO
	var t := clampf((p - a).dot(ab) / L2, 0.0, 1.0)
	var q := a + ab * t
	var d := p - q
	var dist := d.length()
	var need := half + rad + 0.05
	if dist + 1e-3 >= need:                            # a hair inside the margin is already off the lane
		return Vector2.ZERO
	var dirn := d / dist if dist > 0.02 else Vector2(ab.y, -ab.x) / sqrt(L2)
	return dirn * (need - dist)


func _km(path: PackedVector2Array, p: Vector2) -> float:
	if path.size() < 2:
		return 0.0
	var best_d := 1e20
	var best_s := 0.0
	var acc := 0.0
	for i in path.size() - 1:
		var a: Vector2 = path[i]
		var b: Vector2 = path[i + 1]
		var ab := b - a
		var L := ab.length()
		if L < 1e-6:
			continue
		var t := clampf((p - a).dot(ab) / (L * L), 0.0, 1.0)
		var d := (a + ab * t).distance_to(p)
		if d < best_d:
			best_d = d
			best_s = acc + L * t
		acc += L
	return best_s / 1000.0
