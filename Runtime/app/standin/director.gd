extends Node
## STAND-IN for Runtime/director: one endless curve, steady speed, a few cars, slow made-up weather. Same methods as the real one.
var _z := 0.0
var _speed := 24.0
var _seed := 992
var _t := 0.0

func setup(ctx: Dictionary) -> void: _seed = int(ctx.get("seed", 992)); _z = float(_seed % 997) * -7.0
func step(delta: float, _clock: Dictionary) -> void:
	_t += delta; var v := 24.0 + 5.0 * sin(_t * 0.09)
	_z -= v * delta / sqrt(1.0 + pow(StandinWorld.slope(_z), 2.0)); _speed = v
func _pose(z: float, lane: float, way := 1.0) -> Dictionary:
	var s := StandinWorld.slope(z); var up := (StandinWorld.height(z - 1.0) - StandinWorld.height(z + 1.0)) * 0.5
	return {"x": StandinWorld.centre(z) + lane, "y": StandinWorld.height(z), "z": z, "yaw": atan(s) + (0.0 if way > 0.0 else PI), "pitch": atan(up) * way, "roll": 0.0}
func ego() -> Dictionary:
	var p := _pose(_z, 3.6); var k := (StandinWorld.slope(_z - 2.0) - StandinWorld.slope(_z + 2.0)) / 4.0
	p.merge({"speed": _speed, "accel": 0.45 * cos(_t * 0.09), "steer": k * 2.46, "brake": 0.0, "lamps": true}); return p
func traffic() -> Array:
	var out := []
	for i in 6:
		var way := 1.0 if i % 2 == 0 else -1.0
		var z := _z - 40.0 - i * 38.0 + (fmod(_t * 3.0, 200.0) if way > 0.0 else -fposmod(_t * 45.0 + i * 60.0, 500.0) * -1.0 - 250.0)
		var p := _pose(z, 3.6 if way > 0.0 else -3.6, way); p.merge({"id": i, "kind": "sedan", "speed": 21.0, "steer": 0.0, "brake": 0.0}); out.append(p)
	return out
func route_ahead(metres: float, step_m: float) -> PackedFloat64Array:
	var out := PackedFloat64Array(); var d := 0.0
	while d < metres: d += step_m; out.append_array([StandinWorld.centre(_z - d), StandinWorld.height(_z - d), _z - d])
	return out
func weather() -> Dictionary:
	var o := OS.get_cmdline_user_args()
	if "--rain" in o: return {"cloud": 0.95, "rain": 0.8, "wetness": 1.0, "fog": 0.15, "humidity": 0.9, "wind_x": 3.0, "wind_z": 1.5, "city_glow": 0.6}
	if "--snow" in o: return {"cloud": 0.95, "snowfall": 0.8, "snow": 0.6, "fog": 0.2, "humidity": 0.7, "wind_x": 1.5, "wind_z": 0.5, "city_glow": 0.6}
	return {"cloud": 0.38 + 0.2 * sin(_t / 300.0 + _seed), "rain": 0.0, "wetness": 0.0, "snow": 0.0, "fog": 0.04, "humidity": 0.5, "wind_x": 3.0, "wind_z": 1.5, "city_glow": 0.6}
func save_state() -> Dictionary: return {"z": _z, "t": _t}
func load_state(s: Dictionary) -> void: _z = float(s.get("z", _z)); _t = float(s.get("t", _t))
