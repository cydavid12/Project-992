extends RefCounted
## One generator per subsystem, all derived from the installation seed. Permanent things use `at`, which has no state.
var seed0 := 0
var _g := {}


func _init(s := 1) -> void:
	seed0 = s


func of(sub: String) -> RandomNumberGenerator:
	if not _g.has(sub):
		var r := RandomNumberGenerator.new()
		r.seed = hash([seed0, sub])
		_g[sub] = r
	return _g[sub]


## 0..1, always the same for the same place in the world, whatever happened before.
static func at(a: int, b: int, c := 0) -> float:
	var h := (a * 73856093) ^ (b * 19349663) ^ (c * 83492791)
	h = ((h ^ (h >> 15)) * 2246822519) & 0x7fffffff
	h = ((h ^ (h >> 13)) * 3266489917) & 0x7fffffff
	return float(h ^ (h >> 16)) / 2147483648.0


func save() -> Dictionary:
	var d := {}
	for k in _g:
		d[k] = [str(_g[k].seed), str(_g[k].state)]
	return {"seed": str(seed0), "streams": d}


func restore(d: Dictionary) -> void:
	seed0 = int(d.seed)
	_g = {}
	for k in d.streams:
		var r := RandomNumberGenerator.new()
		r.seed = int(d.streams[k][0])
		r.state = int(d.streams[k][1])
		_g[k] = r


static func pick(r: RandomNumberGenerator, w: PackedFloat32Array) -> int:
	var t := 0.0
	for x in w:
		t += x
	var u := r.randf() * t
	for i in w.size():
		u -= w[i]
		if u <= 0.0 and w[i] > 0.0:
			return i
	return maxi(0, w.size() - 1)
