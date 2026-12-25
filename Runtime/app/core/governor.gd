class_name Governor extends RefCounted
## Automatic quality: moves the 3D scale toward a frame-time target, then the preset when the scale is at its end. Slow on purpose,
## because every change of size restarts the temporal history. Heat and battery put a ceiling on the preset.
var target_ms := 33.3
var tier := 1
var ceiling := 3
var changes := 0
var _sum := 0.0
var _n := 0
var _hold := 0.0
var _good := 0.0
var _limit_after_drop := 0.0

## `work_ms` is the busier of GPU and CPU per frame. Returns {} or {scale} or {tier}.
func observe(work_ms: float, delta: float, scale: float, lo: float, hi: float) -> Dictionary:
	_hold -= delta; _limit_after_drop -= delta; _sum += work_ms; _n += 1
	if tier > ceiling: tier = ceiling; return _changed({"tier": tier}, 6.0)
	if _n < 45: return {}
	var load_ := _sum / _n / target_ms; _sum = 0.0; _n = 0
	_good = _good + 1.5 if load_ < 0.62 else 0.0
	if _hold > 0.0: return {}
	if load_ > 0.88:
		_limit_after_drop = 120.0
		if scale > lo + 0.01: return _changed({"scale": maxf(lo, scale * clampf(sqrt(0.75 / load_), 0.8, 0.95))}, 4.0)
		if tier > 0: tier -= 1; return _changed({"tier": tier}, 8.0)
	elif _good > 12.0 and _limit_after_drop <= 0.0:
		_good = 0.0
		if scale < hi - 0.01: return _changed({"scale": minf(hi, scale * 1.06)}, 8.0)
		if tier < ceiling: tier += 1; return _changed({"tier": tier}, 30.0)
	return {}

func _changed(d: Dictionary, hold: float) -> Dictionary: _hold = hold; changes += 1; return d
