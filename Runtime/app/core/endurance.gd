extends Node
## --endurance=<minutes>: run a headless endurance drive, sampling every 10 s and writing report.json.
## With --headless it runs the logic only and says so in the report. Same report style as capture.gd.
const SAMPLE_MS := 10000.0      # every 10 seconds
const STALL_MS := 50.0          # a stall over this many ms is counted
const FAIL_STALL_MS := 250.0    # fail line: any stall over this
const GROWTH_MB_PER_H := 20.0   # fail line: resident growth per hour must stay under this
const WARMUP_MIN := 5.0         # fit starts after the first 5 minutes

var main: Node3D
var samples := []        # Array of {t_s, frame_ms, video_mb, objects, nodes, tiles, resident_mb}
var frame_times := PackedFloat64Array()
var start_usec := 0
var next_sample_usec := 0
var stalls := 0
var blind := false
var total_minutes := 0.0
var next_save_usec := 0   # a crash in the night must leave what was measured before it

func _ready() -> void:
	process_priority = 100
	blind = DisplayServer.get_name() == "headless"
	var m: float = main.opt.num("endurance", 0.0)
	total_minutes = m if m > 0.0 else 5.0
	if blind:
		set_process(false)
		main.set_process(false)
		Engine.max_fps = 0
	start_usec = Time.get_ticks_usec()
	next_sample_usec = start_usec
	if blind:
		_run_blind()
	else:
		set_process(true)

func _process(_delta: float) -> void:
	frame_times.append(_delta * 1000.0)
	var now := Time.get_ticks_usec()
	if now >= next_sample_usec:
		_sample()
		next_sample_usec = now + SAMPLE_MS * 1000.0
	if now >= next_save_usec:
		if next_save_usec > 0: _write_report(false)
		next_save_usec = now + 600000000
	var elapsed_s := (now - start_usec) / 1e6
	if elapsed_s >= total_minutes * 60.0:
		_write_report()
		get_tree().quit()

func _run_blind() -> void:
	# Headless: drive frames as fast as possible, sampling on the 10 s clock.
	while true:
		var now := Time.get_ticks_usec()
		var elapsed_s := (now - start_usec) / 1e6
		if elapsed_s >= total_minutes * 60.0: break
		var a := Time.get_ticks_usec()
		main._frame(1.0 / 30.0, false)
		frame_times.append((Time.get_ticks_usec() - a) / 1000.0)
		if now >= next_sample_usec:
			_sample()
			next_sample_usec = now + SAMPLE_MS * 1000.0
		await get_tree().process_frame
	_write_report()
	get_tree().quit()

## What the system counts for this process. Godot's own figure is always 0 in the exported app, so a leak would have passed there.
## Starting ps copies the whole process first (fork): with 4 GB that alone is a stall, every 10 s, in the very drive that looks for stalls. The Mac's helper asks without one.
func _resident_mb() -> float:
	var held := Mac.ask(Mac.FOOTPRINT_MB)
	if held > 0.0: return held
	main.hitches.own = 3; var out := []
	if OS.execute("/bin/ps", ["-o", "rss=", "-p", str(OS.get_process_id())], out) == 0 and not out.is_empty() and str(out[0]).strip_edges().is_valid_int(): return int(str(out[0]).strip_edges()) / 1024.0
	return OS.get_static_memory_usage() / 1048576.0

func _sample() -> void:
	var now_usec := Time.get_ticks_usec()
	var t_s := (now_usec - start_usec) / 1e6
	var spread := _spread(frame_times)
	frame_times = PackedFloat64Array()
	var video := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576.0
	var resident := _resident_mb()
	samples.append({
		"t_s": snappedf(t_s, 0.1),
		"frame_ms": spread,
		"video_mb": snappedf(video, 0.1),
		"objects": Performance.get_monitor(Performance.OBJECT_COUNT),
		"nodes": Performance.get_monitor(Performance.OBJECT_NODE_COUNT),
		"tiles": main.tiles.loaded.size(),
		"resident_mb": snappedf(resident, 0.1),
		"worst_ms": snappedf(spread.max if spread.has("max") else 0.0, 0.1),
	})
	var worst: float = spread.max if spread.has("max") else 0.0
	if worst > STALL_MS: stalls += 1
	print("P992 endurance t=%.1f s frame_avg=%.2f ms p95=%.2f p99=%.2f worst=%.2f ms video=%.1f MB objects=%d nodes=%d tiles=%d resident=%.1f MB" % [
		t_s, spread.mean if spread.has("mean") else 0.0, spread.p95 if spread.has("p95") else 0.0,
		spread.p99 if spread.has("p99") else 0.0, worst, video, Performance.get_monitor(Performance.OBJECT_COUNT),
		Performance.get_monitor(Performance.OBJECT_NODE_COUNT), main.tiles.loaded.size(), resident])

func _write_report(finished := true) -> void:
	var growth := _growth_per_hour(samples)
	var stall_50 := stalls
	var stall_250 := stall_over(FAIL_STALL_MS, samples)
	var nodes_ok := _nodes_not_growing(samples)
	var pass_ok := growth < GROWTH_MB_PER_H and stall_250 == 0 and nodes_ok
	var report := {
		"app": ProjectSettings.get_setting("application/config/version"),
		"engine": Engine.get_version_info().string,
		"os": OS.get_name() + " " + OS.get_version(),
		"headless": blind,
		"finished": finished,
		"driven_minutes": snappedf((Time.get_ticks_usec() - start_usec) / 6e7, 0.1),
		"minutes": snappedf(total_minutes, 0.1),
		"samples": samples.size(),
		"growth_mb_per_hour": snappedf(growth, 0.1),
		"stalls_over_50_ms": stall_50,
		"stalls_over_250_ms": stall_250,
		"nodes_growing": not nodes_ok,
		"hourly": range(0, samples.size(), 360).map(func(i: int) -> Dictionary: return samples[i]),
		"hitches": main.hitches.list,
		"pass": pass_ok,
	}
	var dir := OS.get_user_data_dir()
	var f := FileAccess.open(dir.path_join("endurance_report.json"), FileAccess.WRITE)
	f.store_string(JSON.stringify(report, "  ")); f.close()
	print("P992 endurance report: growth %.1f MB/h stalls50=%d stalls250=%d nodes_growing=%s pass_ok=%s" % [
		growth, stall_50, stall_250, not nodes_ok, pass_ok])

static func _spread(a: PackedFloat64Array) -> Dictionary:
	if a.is_empty(): return {}
	var s := a.duplicate(); s.sort(); var out := {"max": snappedf(s[-1], 0.01)}; var sum := 0.0
	for v in s: sum += v
	out.mean = snappedf(sum / s.size(), 0.01)
	for q: int in [50, 90, 95, 99]: out["p%d" % q] = snappedf(s[mini(s.size() - 1, int(ceilf(s.size() * q / 100.0)) - 1)], 0.01)
	return out

static func _growth_per_hour(samples: Array) -> float:
	# Straight-line fit of resident MB vs minutes after the first WARMUP_MIN, reported as MB/hour.
	var pts := []
	var t0 := -1.0
	for s in samples:
		var t := float(s.get("t_s", 0.0)) / 60.0
		if t > WARMUP_MIN:
			if t0 < 0.0: t0 = t
			pts.append([t - t0, float(s.get("resident_mb", 0.0))])
	if pts.size() < 2: return 0.0
	var n: float = float(pts.size()); var sx := 0.0; var sy := 0.0; var sxx := 0.0; var sxy := 0.0
	for p in pts:
		var x: float = p[0]; var y: float = p[1]
		sx += x; sy += y; sxx += x * x; sxy += x * y
	var denom := n * sxx - sx * sx
	if denom == 0.0: return 0.0
	var slope := (n * sxy - sx * sy) / denom     # MB per minute
	return slope * 60.0                          # MB per hour

static func stall_over(ms: float, samples: Array) -> int:
	# Count samples whose worst frame ms exceeds ms.
	var count := 0
	for s in samples:
		var w: float = float(s.get("worst_ms", 0.0))
		if w > ms: count += 1
	return count

static func _nodes_not_growing(samples: Array) -> bool:
	if samples.size() < 2: return true
	if samples.size() >= 90:      # a long drive: cars and tiles come and go, so the middle of the last third is held against that of the first (after 5 minutes)
		var a := samples.slice(30).map(func(s: Dictionary) -> int: return int(s.get("nodes", 0))); var m := a.size() / 3
		var x := a.slice(0, m); var z := a.slice(a.size() - m); x.sort(); z.sort()
		return z[z.size() / 2] <= x[x.size() / 2] * 1.05 + 50
	var first: int = int(samples[0].get("nodes", 0))
	var last: int = int(samples[samples.size() - 1].get("nodes", 0))
	return last <= first

static func snappedf(v: float, dp: float) -> float:
	return roundf(v / dp) * dp
