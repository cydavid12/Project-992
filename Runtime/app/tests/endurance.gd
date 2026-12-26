extends SceneTree
## Tests for core/endurance.gd static arithmetic: spread percentiles, growth-per-hour fit,
## stall counting and node growth check. Uses made-up series; never relies on class_name.
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _init() -> void:
	var E: GDScript = preload("res://core/endurance.gd")
	_spread(E); _growth(E); _stalls(E); _nodes(E); _snapped(E)
	print("P992 endurance tests: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func _spread(E: GDScript) -> void:
	var a := PackedFloat64Array(); for i in 100: a.append(100.0 - i)
	var s: Dictionary = E._spread(a)
	ok(s.p50 == 50.0 and s.p99 == 99.0 and s.max == 100.0 and s.mean == 50.5, "percentiles %s" % s)
	var empty: Dictionary = E._spread(PackedFloat64Array()); ok(empty.is_empty(), "empty spread is empty")

func _growth(E: GDScript) -> void:
	# Resident MB grows 30 MB over 60 minutes after warmup -> 30 MB/hour.
	var samples := []
	for m in range(0, 11):
		var t := (300 + m * 360.0) * 1.0        # seconds: 5 min .. 65 min
		samples.append({"t_s": t, "resident_mb": 100.0 + m * 3.0})   # 30 MB over 60 min = 30 MB/h
	var g: float = E._growth_per_hour(samples)
	ok(absf(g - 30.0) < 1.0, "growth fit recovers 30 MB/h got %.2f" % g)
	# No growth -> 0.
	var flat := []
	for m in range(0, 10):
		var t := (300 + m * 360.0) * 1.0
		flat.append({"t_s": t, "resident_mb": 100.0})
	ok(E._growth_per_hour(flat) == 0.0, "flat series gives zero growth")
	# Too few points after warmup -> 0.
	var few := [{"t_s": 600.0, "resident_mb": 100.0}]
	ok(E._growth_per_hour(few) == 0.0, "single sample gives zero growth")

func _stalls(E: GDScript) -> void:
	var samples := [
		{"worst_ms": 10.0}, {"worst_ms": 60.0}, {"worst_ms": 200.0}, {"worst_ms": 300.0}, {"worst_ms": 5.0}
	]
	ok(E.stall_over(50.0, samples) == 3, "three samples over 50 ms")
	ok(E.stall_over(250.0, samples) == 1, "one sample over 250 ms")
	ok(E.stall_over(1000.0, samples) == 0, "none over 1000 ms")

func _nodes(E: GDScript) -> void:
	var growing := [{"nodes": 100}, {"nodes": 110}]
	var flat := [{"nodes": 100}, {"nodes": 100}]
	var shrinking := [{"nodes": 100}, {"nodes": 90}]
	ok(not E._nodes_not_growing(growing), "nodes growing is not OK")
	ok(E._nodes_not_growing(flat), "flat nodes is OK")
	ok(E._nodes_not_growing(shrinking), "shrinking nodes is OK")
	ok(E._nodes_not_growing([{"nodes": 5}]), "single sample is OK")
	ok(E._nodes_not_growing([]), "empty is OK")
	var calm := []; var leak := []
	for i in 400: calm.append({"nodes": (200 if i == 0 else 3000) + (i * 37) % 300}); leak.append({"nodes": 3000 + (i * 37) % 300 + i * 2})
	ok(E._nodes_not_growing(calm), "coming and going traffic is no leak"); ok(not E._nodes_not_growing(leak), "two nodes more every 10 s are a leak")

func _snapped(E: GDScript) -> void:
	ok(absf(E.snappedf(1.234, 0.1) - 1.2) < 0.001, "snap to 0.1 got %f" % E.snappedf(1.234, 0.1))
	ok(absf(E.snappedf(100.0, 1.0) - 100.0) < 0.001, "snap to 1.0")
