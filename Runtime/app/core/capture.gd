extends Node
## --shot=<file.png> [--frames=N] [--times=07:30,12:00,...]: draw N frames per picture, save, quit. With several times the files are
## <name>_1.png, <name>_2.png, ... --headless draws nothing: it runs the frames and reports only.
var main: Node3D
func _ready() -> void:
	process_priority = 100
	if main.opt.has("bench"): _bench(); return
	if main.fixed_step <= 0.0: main.fixed_step = 1.0 / 30.0
	_shot()
func _shot() -> void:
	var blind := DisplayServer.get_name() == "headless"; var out: String = main.opt.text("shot", "user://shot.png"); var bad := 0
	if blind: main.set_process(false); Engine.max_fps = 0
	var times: PackedStringArray = main.opt.text("times", main.opt.text("time")).split(",")
	for n in times.size():
		if main.opt.has("times"): await get_tree().process_frame; main._set_clock(times[n]); main.resume_after_gap()      # not from inside the drawing of a frame: loading would stand still
		main.whereabouts()
		for i in int(main.opt.num("frames", 48)):
			if blind:
				main._frame(1.0 / 30.0, false)     # headless runs the drive as fast as it can: ten steps to one engine frame
				if i % 10 == 0: await get_tree().process_frame
			else: await RenderingServer.frame_post_draw
		var p := out if times.size() == 1 else out.get_basename() + "_%d.png" % (n + 1)
		if not blind:
			var img := get_viewport().get_texture().get_image()
			if img.save_png(p) != OK: bad += 1
		print("P992 shot ", "none (headless)" if blind else p, " ", get_viewport().size, " x", snappedf(get_viewport().scaling_3d_scale, 0.01), " ", main.preset_name, " sun ", snappedf(rad_to_deg(asin(main.rig.sun_dir.y)), 0.1), " tiles ", main.tiles.loaded.size(), " stand-ins ", main.standins, " z ", snappedf(main.director.ego().z, 1.0), " rebased to ", main.origin[2], " nodes ", Performance.get_monitor(Performance.OBJECT_NODE_COUNT), " objects ", Performance.get_monitor(Performance.OBJECT_COUNT), " memory MB ", snappedf(OS.get_static_memory_usage() / 1048576.0, 0.1), " textures MB ", roundi(RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED) / 1048576.0), " buffers MB ", roundi(RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_BUFFER_MEM_USED) / 1048576.0), " triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), " worst script ms ", snappedf(main.worst_ms, 0.1))
		main.worst_ms = 0.0
	get_tree().quit(1 if bad else 0)

## --bench[=seconds per section] [--out=<folder>] [--sections=a,b]: drives the same seeded route with each preset, by day and by night, with the
## frame limit off, then once at the real 30 fps limit. Writes report.json, frames.csv, pictures, and one zip (on the Mac: on the Desktop).
const SECTIONS := ["battery-day", "balanced-day", "balanced-night", "high-day", "high-night", "ultra-day", "paced-day"]
const COLUMNS := "section,t_ms,frame_ms,gpu_ms,cpu_ms,script_ms,draws,primitives,video_mb,tiles,late,compiled_draw"

func _bench() -> void:
	var length: float = main.opt.num("bench", 1.0); if length <= 1.0: length = 20.0
	var mac := OS.get_name() == "macOS"; var stamp := Time.get_datetime_string_from_system().replace(":", "").replace("T", "-")
	var dir: String = main.opt.text("out", OS.get_user_data_dir().path_join("benchmarks/" + stamp)); DirAccess.make_dir_recursive_absolute(dir)
	if mac: get_window().size = DisplayServer.screen_get_size(); get_window().position = DisplayServer.screen_get_position(); Mac.keep_shown(get_window())
	Mac.ask(Mac.ACTIVITY_BEGIN); DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var csv := FileAccess.open(dir.path_join("frames.csv"), FileAccess.WRITE); csv.store_line(COLUMNS)
	var report := {"app": ProjectSettings.get_setting("application/config/version"), "engine": Engine.get_version_info().string, "os": OS.get_name() + " " + OS.get_version(),
		"cpu": OS.get_processor_name(), "cores": OS.get_processor_count(), "memory_mb": roundi(OS.get_memory_info().physical / 1048576.0),
		"gpu": RenderingServer.get_video_adapter_name(), "driver": RenderingServer.get_current_rendering_driver_name(), "helper": Mac.present(),
		"software_renderer": RenderingServer.get_video_adapter_name().contains("llvmpipe"), "window": [get_window().size.x, get_window().size.y], "picture": [get_viewport().get_visible_rect().size.x, get_viewport().get_visible_rect().size.y], "screen_pixels": [DisplayServer.screen_get_size().x, DisplayServer.screen_get_size().y], "screen_scale": DisplayServer.screen_get_scale(),
		"world": main.slug, "stand_ins": Array(main.standins), "seconds_per_section": length, "on_battery": Mac.ask(Mac.ON_BATTERY), "sections": []}
	for name: String in main.opt.text("sections", ",".join(SECTIONS)).split(","): report.sections.append(await _section(name, length, dir, csv))
	csv.close(); report.thermal_end = Mac.ask(Mac.THERMAL)
	var f := FileAccess.open(dir.path_join("report.json"), FileAccess.WRITE); f.store_string(JSON.stringify(report, "  ")); f.close()
	var zip := (OS.get_system_dir(OS.SYSTEM_DIR_DESKTOP) if mac else dir).path_join("Project 992 benchmark %s.zip" % stamp); var z := ZIPPacker.new()
	if z.open(zip) != OK: zip = dir.path_join("benchmark.zip"); z.open(zip)
	for n in DirAccess.get_files_at(dir):
		if n.ends_with(".zip"): continue
		z.start_file(n); z.write_file(FileAccess.get_file_as_bytes(dir.path_join(n))); z.close_file()
	z.close(); print("P992 benchmark ", zip)
	if mac: OS.shell_show_in_file_manager(zip); OS.set_restart_on_exit(true, PackedStringArray())   # back to being the wallpaper
	get_tree().quit()

func _section(name: String, length: float, dir: String, csv: FileAccess) -> Dictionary:
	var kind := name.split("-"); var preset: String = "balanced" if kind[0] == "paced" else kind[0]
	main.elapsed = 0.0; main._set_clock("2026-06-21T" + ("22:30:00" if kind[1] == "night" else "17:00:00"))
	main.opt.values.seed = main.opt.text("seed", "992"); main.open_world(main.slug); main.set_quality(preset); main.whereabouts()
	Engine.max_fps = 30 if kind[0] == "paced" else 0
	for i in 20: await RenderingServer.frame_post_draw     # pipelines, history buffers and fog settle
	var frames := PackedFloat64Array(); var gpu := PackedFloat64Array(); var cpu := PackedFloat64Array(); var per_second := []
	var begin := Time.get_ticks_usec(); var last := begin; var second := begin; var cpu0 := Mac.ask(Mac.CPU_SECONDS); var compiled0 := _compiled()
	var tiles0: int = main.tiles.added; var late := 0; var hitches := 0; var peak := 0.0
	while last - begin < length * 1e6:
		await RenderingServer.frame_post_draw
		var now := Time.get_ticks_usec(); var ms := (now - last) / 1000.0; last = now
		frames.append(ms); gpu.append(main.gpu_ms()); cpu.append(main.cpu_ms()); late = maxi(late, main.tiles.late); hitches += int(ms > 50.0)
		var video := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576.0
		csv.store_line("%s,%.2f,%.3f,%.3f,%.3f,%.3f,%d,%d,%.1f,%d,%d,%d" % [name, (now - begin) / 1000.0, ms, gpu[-1], cpu[-1], main._script_ms,
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
			video, main.tiles.loaded.size(), main.tiles.late, _compiled() - compiled0])
		if now - second >= 1000000:
			var c := Mac.ask(Mac.CPU_SECONDS); var mb := Mac.ask(Mac.FOOTPRINT_MB); peak = maxf(peak, mb)
			per_second.append({"footprint_mb": snappedf(mb, 0.1), "video_mb": snappedf(video, 0.1), "gpu_percent": Mac.ask(Mac.GPU_PERCENT), "cpu_percent": snappedf((c - cpu0) * 1e8 / (now - second), 0.1) if c >= 0.0 else -1.0, "thermal": Mac.ask(Mac.THERMAL)})
			cpu0 = c; second = now
	var img := get_viewport().get_texture().get_image(); img.save_jpg(dir.path_join(name + ".jpg"), 0.92)
	return {"name": name, "preset": preset, "scale": get_viewport().scaling_3d_scale, "upscaler": get_viewport().scaling_3d_mode, "frames": frames.size(), "fps": snappedf(frames.size() / ((last - begin) / 1e6), 0.01),
		"frame_ms": _spread(frames), "gpu_ms": _spread(gpu), "cpu_ms": _spread(cpu), "frames_over_50_ms": hitches, "pipelines_compiled_while_drawing": _compiled() - compiled0,
		"tiles_loaded": main.tiles.added - tiles0, "tiles_late": late, "tile_mb": snappedf(main.tiles.used_mb, 0.1), "footprint_peak_mb": snappedf(peak, 0.1), "per_second": per_second}

func _compiled() -> int: return RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW)

static func _spread(a: PackedFloat64Array) -> Dictionary:
	if a.is_empty(): return {}
	var s := a.duplicate(); s.sort(); var out := {"max": snappedf(s[-1], 0.01)}; var sum := 0.0
	for v in s: sum += v
	out.mean = snappedf(sum / s.size(), 0.01)
	for q: int in [50, 90, 95, 99]: out["p%d" % q] = snappedf(s[mini(s.size() - 1, int(ceilf(s.size() * q / 100.0)) - 1)], 0.01)
	return out
