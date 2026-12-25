extends Node3D
## What the vehicles cost, counted by the renderer itself: xvfb-run godot --path Runtime/app res://vehicle/count.tscn (Vulkan is needed, --headless draws nothing).
## Per car and level: triangles and draw calls of the visible pass and of the shadow passes, nodes. Then 20 cars on a road before the chase camera. A small picture is enough: nothing here depends on its size.
var cam := Camera3D.new(); var sun := DirectionalLight3D.new()
func _ready() -> void:
	var we := WorldEnvironment.new(); we.environment = Environment.new(); add_child(we); sun.rotation = Vector3(-0.8, 0.6, 0); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 220.0; add_child(sun)
	var g := MeshInstance3D.new(); var p := PlaneMesh.new(); p.size = Vector2(500, 500); g.mesh = p; g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(g); cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = 54.0; cam.far = 2000.0; add_child(cam); cam.current = true
	cam.look_at_from_position(Vector3(0, 1.75, 6.6), Vector3(0, 0.95, -3.0)); await _count("empty", null)
	for k: String in ["car", "traffic/sedan", "traffic/exotic_mid", "traffic/city_bus"]:
		for l in [-1, 0, 1, 2, 3]:
			if k != "car" and l == -1: continue
			var c: Node3D = (load("res://vehicle/%s.tscn" % k) as PackedScene).instantiate(); add_child(c); if l >= 0: c.set_lod(l)
			await _count("%s %s" % [k, "as in the app" if l < 0 else "level %d" % l], [c]); c.free()
	var many := []; var kinds := ["sedan", "suv", "hatch", "compact", "estate", "suv_large", "van", "taxi_yellow", "sedan", "suv", "exotic_mid", "city_bus", "box_truck", "sedan", "suv", "hatch", "compact", "sedan", "motorcycle", "suv"]
	for i in kinds.size():
		var c: Node3D = (load("res://vehicle/traffic/%s.tscn" % kinds[i]) as PackedScene).instantiate(); add_child(c); c.position = Vector3([-3.5, 3.5, -7.0, 0.0][i % 4], 0, -6.0 - 7.5 * i); if i % 4 == 2: c.rotation.y = PI
		c.drive({"id": i, "seed": i * 7, "speed": 12.0, "brake": 0.0, "night": 0.0}, 0.033); many.append(c)
	await _count("20 traffic cars, 6 to 150 m", many); var car: Node3D = (load("res://vehicle/car.tscn") as PackedScene).instantiate(); add_child(car); many.append(car); await _count("20 traffic cars and the Porsche", many)
	var t := Time.get_ticks_usec(); for n in 200: for i in kinds.size(): many[i].drive({"id": i, "seed": i * 7, "speed": 12.0, "brake": 0.0, "night": 0.0, "wetness": 0.0}, 0.033)
	print("COUNT drive() of 20 cars: %.2f ms on this machine" % ((Time.get_ticks_usec() - t) / 200000.0)); get_tree().quit()
func _count(what: String, cars: Variant) -> void:
	for i in 4: await RenderingServer.frame_post_draw
	var v := get_viewport().get_viewport_rid(); var out := []
	for pass_ in [RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW]:
		for x in [RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME]: out.append(RenderingServer.viewport_get_render_info(v, pass_, x))
	var n := 0; for c: Node in (cars if cars else []): n += 1 + c.find_children("*", "", true, false).size()
	print("COUNT %-34s visible %8d triangles %4d draws | shadow %8d triangles %4d draws | %4d nodes" % [what, out[0], out[1], out[2], out[3], n])
