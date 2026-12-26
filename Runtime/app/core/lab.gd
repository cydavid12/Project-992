extends Node
## Hooks for the visual quality lab (Runtime/lab/API.md), in group "lab". The same cfg gives the same world.
var main: Node3D
var _line := PackedFloat64Array()
const SKY := {"clear": {"cloud": 0.15}, "overcast": {"cloud": 0.95}, "fog": {"cloud": 0.7, "fog": 0.6}, "drizzle": {"cloud": 0.85, "rain": 0.22, "wetness": 0.5, "fog": 0.05}, "storm": {"cloud": 1.0, "rain": 0.95, "wetness": 1.0, "fog": 0.2, "wind_x": 9.0, "wind_z": 4.0, "gust": 16.0, "state": "storm"}, "drying": {"cloud": 0.25, "rain": 0.0, "wetness": 0.45, "humidity": 0.8}, "mist": {"cloud": 0.45, "fog": 0.55, "humidity": 0.95, "wind_x": 0.8, "wind_z": 0.3}, "rain": {"cloud": 0.95, "rain": 0.7, "wetness": 1.0, "fog": 0.1}, "snow": {"cloud": 0.95, "snowfall": 0.7, "snow": 0.6}}

func _init() -> void: add_to_group("lab"); process_mode = Node.PROCESS_MODE_ALWAYS

func lab_setup(cfg: Dictionary) -> void:
	main.fixed_step = 1.0 / 30.0; main.opt.values.seed = str(int(cfg.get("seed", 992))); main.opt.values.lab = "1"; main.opt.values["no-label"] = "1"
	var h := float(cfg.get("hour", 13.0)); main.elapsed = 0.0
	main._set_clock("%sT%02d:%02d:00" % [cfg.get("date", "2026-06-21"), int(h), int(fmod(h, 1.0) * 60.0)])
	main.weather_fixed = sky_for(cfg.get("weather", "clear"), float(cfg.get("wetness", 0.0)))
	main.open_world(String(cfg.get("slug", main.slug)).trim_suffix("-ocean")); _line = main.director.route_ahead(4000.0, 2.0)

static func sky_for(name: String, wet := 0.0) -> Dictionary:
	var w: Dictionary = SKY.get(name, SKY.clear).duplicate(); w.wetness = maxf(w.get("wetness", 0.0), wet)
	w.merge({"rain": 0.0, "snowfall": 0.0, "snow": 0.0, "fog": 0.0, "humidity": 0.45, "wind_x": 2.5, "wind_z": 1.0, "city_glow": 0.6}); return w

func lab_ready() -> bool:
	var c: Vector3 = main.cam.global_position; var o: PackedFloat64Array = main.origin
	main.tiles.update(c.x + o[0], c.z + o[2], PackedFloat64Array()); return main.tiles.jobs.is_empty() and main.tiles.late == 0

func lab_route(s: float) -> Transform3D:
	var n := _line.size() / 3
	if n < 2: return main.car.global_transform
	var i := clampi(int(s / 2.0), 0, n - 2); var o: PackedFloat64Array = main.origin; var u := clampf(s / 2.0 - i, 0.0, 1.0)
	var a := Vector3(_line[i * 3] - o[0], _line[i * 3 + 1] - o[1], _line[i * 3 + 2] - o[2]); var b := Vector3(_line[i * 3 + 3] - o[0], _line[i * 3 + 4] - o[1], _line[i * 3 + 5] - o[2])
	return Transform3D(Basis.looking_at((b - a).normalized(), Vector3.UP) if a.distance_to(b) > 0.01 else Basis(), a.lerp(b, u))

func lab_origin() -> Vector3: return Vector3(main.origin[0], main.origin[1], main.origin[2])

func lab_state() -> Dictionary:
	var out := []; var all: Array = main.director.traffic(); var me: Dictionary = main.director.ego(); me.merge({"id": "ego", "kind": "porsche"}); all.append(me)
	for t: Dictionary in all:
		out.append({"id": t.id, "kind": t.kind, "pos": [t.x, t.y, t.z], "yaw": fposmod(-rad_to_deg(float(t.yaw)), 360.0), "speed": t.speed, "wants": t.get("wants", t.speed), "waiting": float(t.speed) < 0.3, "half": [t.get("width", 1.9) * 0.5, 0.7, t.get("length", 4.6) * 0.5]})
	return {"time": main.elapsed, "agents": out}
