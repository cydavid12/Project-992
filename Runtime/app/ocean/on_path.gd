extends "res://director/director.gd"
## Test only (app_shot.gd): the director with the car put at a chosen metre of the set path. Everything else (weather, boats, clock) stays the director's.
var line: Array = []; var at_m := 0.0; var fast := 14.0
func _p(m: float) -> Vector3: var i := clampi(int(m / 5.0), 0, line.size() - 2); var a: Array = line[i]; var b: Array = line[i + 1]; return Vector3(a[0], a[1], a[2]).lerp(Vector3(b[0], b[1], b[2]), clampf(m / 5.0 - i, 0.0, 1.0))
func step(delta: float, clock: Dictionary) -> void: super.step(delta, clock); at_m += fast * delta
func ego() -> Dictionary: var e := super.ego().duplicate(); var a := _p(at_m - 1.5); var b := _p(at_m + 1.5); var c := _p(at_m); e.merge({"x": c.x, "y": c.y, "z": c.z, "yaw": atan2(a.x - b.x, a.z - b.z), "pitch": atan2(b.y - a.y, 3.0), "roll": 0.0, "speed": fast}, true); return e
func traffic() -> Array: return []
func route_ahead(metres: float, step_m: float) -> PackedFloat64Array:
	var out := PackedFloat64Array(); var d := step_m
	while d <= metres: var p := _p(at_m + d); out.append_array([p.x, p.y, p.z]); d += step_m
	return out
func movers() -> Array: var p := _p(at_m); return core.ambient.at_time(core.local, Vector2(p.x, p.z), 4000.0, fposmod(core.local / 3600.0, 24.0), 4.0, 20000.0)
