extends SceneTree
## What a covered window does to the graphics chip, with the real renderer:  Tools/draw --path Runtime/app -s tests/covered.gd -- --standins --window --preset=battery
## Draws 6 pictures, then lets the engine run 10 s without drawing (as macOS does), then draws again. P992_NO_DRAW_GUARD=1 shows how it was.
func _init() -> void: _go.call_deferred()
func _go() -> void:
	var main: Node = load("res://main.tscn").instantiate(); root.add_child(main)
	for i in 6: await RenderingServer.frame_post_draw
	var e: float = main.elapsed; var mem := OS.get_static_memory_usage(); var steps := [0]; var n := 0; var f := Engine.get_frames_drawn(); Engine.max_fps = 0
	var count := func() -> void: if main.elapsed != e: e = main.elapsed; steps[0] += 1
	RenderingServer.render_loop_enabled = false; var t := Time.get_ticks_msec()
	while Time.get_ticks_msec() - t < 10000: await process_frame; count.call(); n += 1
	f = Engine.get_frames_drawn() - f; var grown := (OS.get_static_memory_usage() - mem) / 1048576.0; RenderingServer.render_loop_enabled = true; t = Time.get_ticks_msec(); await RenderingServer.frame_post_draw
	print("P992 covered: %d turns of the engine without a shown picture, %d of them drawn unseen, %d steps handed to the graphics chip, %.1f MB more held, next picture after %d ms" % [n, f, steps[0], grown, Time.get_ticks_msec() - t]); quit()
