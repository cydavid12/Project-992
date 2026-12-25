extends Node
## Lab hooks for Runtime/app, from outside: fixed cameras anywhere in the world, own hour and weather, streaming around the lab's camera.
var main: Node
var weather := {}
var world: PackedFloat64Array            # x, y, z of the lab camera's ground point; empty = follow the app's own drive
const HALF := {"default": [.95, .7, 2.3], "ego": [.95, .65, 2.29], "bus": [1.28, 1.6, 6.0], "truck": [1.25, 1.7, 5.0], "van": [1.0, 1.0, 2.7], "motorcycle": [.4, .75, 1.1], "scooter": [.35, .75, .9], "bicycle": [.3, .8, .9]}

static func fits(m: Node) -> bool: return m.get("tiles") != null and m.get("rig") != null and "director" in m

func lab_setup(cfg: Dictionary) -> void:
	weather = {"clear": {}, "overcast": {"cloud": .95}, "rain": {"cloud": 1.0, "rain": .7, "wetness": 1.0, "humidity": .95}, "fog": {"cloud": .7, "fog": .75, "humidity": 1.0}}.get(cfg.get("weather", "clear"), {})
	process_mode = Node.PROCESS_MODE_ALWAYS; process_priority = 50

func lab_ready() -> bool: return main.tiles.jobs.is_empty()
func lab_origin() -> Array: return [main.origin[0], main.origin[1], main.origin[2]]
func tag() -> void:
	for id in main._traffic:
		var n: Node = main._traffic[id]
		if not n.is_in_group("agents"): n.add_to_group("agents"); n.name = "traffic_%s" % id
	if not main.car.is_in_group("agents"): main.car.add_to_group("agents"); main.car.name = "hero_car"; main.ocean.name = "ocean"

## Take over from the app's loop: the world around (x, z) is loaded and lit, the car stays where it is.
func go(x: float, z: float) -> void:
	main.set_process(false); world = PackedFloat64Array([x, 0.0, z]); main._rebase({"x": x, "z": z}); step(0.0, true)
func follow() -> void: world = PackedFloat64Array(); main.set_process(true)
func step(delta: float, eager := false) -> void:
	if world.is_empty(): return
	var w: Dictionary = main.director.weather().duplicate(); w.merge(weather, true)
	main.rig.update(main._clock().utc, main.place.lat, main.place.lon, w, delta); main.tiles.update(world[0], world[2], PackedFloat64Array(), eager); main.car.transform = main.pose(main.director.ego())
	if main.ocean.has_method("set_state"): main.ocean.set_state({"time": main.elapsed, "level": main.place.get("sea_level", 0.0), "wind": Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)), "sun_dir": main.rig.sun_dir, "camera": get_viewport().get_camera_3d().global_position, "origin_x": main.origin[0], "origin_y": main.origin[1], "origin_z": main.origin[2]})
## Called by the lab for every frame of a frozen sequence: streaming and levels of detail go on around the moving camera.
func lab_frozen_step(cam: Camera3D) -> void: main.tiles.update(cam.global_position.x + main.origin[0], cam.global_position.z + main.origin[2], PackedFloat64Array())
func _process(delta: float) -> void:
	if not get_tree().paused: step(delta); tag()

func agent(d: Dictionary, id, kind: String) -> Dictionary:
	return {"id": id, "kind": kind, "pos": [d.x, d.y + HALF.get(kind, HALF.default)[1], d.z], "yaw": -rad_to_deg(d.yaw), "speed": d.get("speed", 0.0), "wants": d.get("wants", d.get("speed", 0.0)), "waiting": d.get("waiting", false), "half": d.get("half", HALF.get(kind, HALF.default))}
func lab_state() -> Dictionary:
	var out := [agent(main.director.ego(), "ego", "ego")]
	for t in main.director.traffic(): out.append(agent(t, t.id, str(t.kind)))
	return {"time": main.elapsed, "agents": out, "standins": Array(main.standins), "tiles": main.tiles.loaded.size(), "tiles_late": main.tiles.late, "sun_deg": rad_to_deg(asin(main.rig.sun_dir.y)), "preset": main.preset_name, "seed": main.opt.num("seed", 992), "clock": main._clock().second_of_day / 3600.0}
