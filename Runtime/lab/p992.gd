extends Node
## Lab hooks for Runtime/app, from outside: fixed cameras anywhere in the world, own hour and weather, streaming around the lab's camera.
var main: Node
var world: PackedFloat64Array            # x, y, z of the lab camera's ground point; empty = follow the app's own drive
const HALF := {"default": [.95, .7, 2.3], "ego": [.95, .65, 2.29], "bus": [1.28, 1.6, 6.0], "truck": [1.25, 1.7, 5.0], "van": [1.0, 1.0, 2.7], "motorcycle": [.4, .75, 1.1], "scooter": [.35, .75, .9], "bicycle": [.3, .8, .9]}

static func fits(m: Node) -> bool: return m.get("tiles") != null and m.get("rig") != null and "director" in m

func lab_setup(cfg: Dictionary) -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS; process_priority = 50
	for n in get_tree().get_nodes_in_group("lab"): if n != self and n.has_method("lab_setup"): cfg = cfg.duplicate(); cfg.date = cfg.get("date", "2026-12-20"); n.lab_setup(cfg)

## What the picture was really drawn with; report.py refuses to score anything below the rule "No pixels, ever".
func quality() -> Dictionary:
	var v := main.get_viewport(); return {"preset": main.preset_name, "automatic": main.automatic, "scale": v.scaling_3d_scale, "upscaler": v.scaling_3d_mode, "size": [v.size.x, v.size.y]}
func lab_ready() -> bool: return main.tiles.jobs.is_empty()
func lab_origin() -> Array: return [main.origin[0], main.origin[1], main.origin[2]]
func tag() -> void:
	for id in main._traffic:
		var n: Node = main._traffic[id]
		if not n.is_in_group("agents"): n.add_to_group("agents"); n.name = "traffic_%s" % id
	if not main.car.is_in_group("agents"): main.car.add_to_group("agents"); main.car.name = "hero_car"; main.ocean.name = "ocean"

## The app's own drive is moved to the road nearest to (x, z) and runs on normally (traffic, light, streaming); our car is hidden, because the lab's camera stands in its place.
func go(x: float, z: float) -> void:
	main.set_process(true); main.opt.values["at"] = "%f,%f" % [x, z]; world = PackedFloat64Array([x, 0.0, z])
	if main.tiles.source.has_method("depth") and main.director.get("core"): main._start_inside(main.tiles.source); main.director.step(0.0, main._clock())
	main._rebase(main.director.ego(), true); main.cam.cut(); main._frame(0.0, true); main.car.hide()
func follow() -> void: world = PackedFloat64Array(); main.car.show(); main.set_process(true)
## Called by the lab for every frame of a frozen sequence: streaming and levels of detail go on around the moving camera.
func lab_frozen_step(cam: Camera3D) -> void: main.tiles.update(cam.global_position.x + main.origin[0], cam.global_position.z + main.origin[2], PackedFloat64Array())
func _process(_delta: float) -> void:
	if not get_tree().paused: tag()

func agent(d: Dictionary, id, kind: String) -> Dictionary:
	return {"id": id, "kind": kind, "pos": [d.x, d.y + HALF.get(kind, HALF.default)[1], d.z], "yaw": -rad_to_deg(d.yaw), "speed": d.get("speed", 0.0), "wants": d.get("wants", d.get("speed", 0.0)), "waiting": d.get("waiting", false), "half": d.get("half", HALF.get(kind, HALF.default))}
func lab_state() -> Dictionary:
	var out := [agent(main.director.ego(), "ego", "ego")]
	for t in main.director.traffic(): out.append(agent(t, t.id, str(t.kind)))
	return {"time": main.elapsed, "agents": out, "standins": Array(main.standins), "tiles": main.tiles.loaded.size(), "tiles_late": main.tiles.late, "sun_deg": rad_to_deg(asin(main.rig.sun_dir.y)), "preset": main.preset_name, "seed": main.opt.num("seed", 992), "clock": main._clock().second_of_day / 3600.0}
