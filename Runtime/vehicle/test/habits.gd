extends SceneTree
## Wing, dirt and exhaust pops as numbers: godot --headless --path Runtime/app -s ../vehicle/test/habits.gd (needs no built car)
var bad := 0
func ok(what: String, fine: bool, more := "") -> void:
	print("ok    " if fine else "FAIL  ", what, "  ", more); if not fine: bad += 1
func _init() -> void:
	var at := "res://vehicle/habits.gd"; if not ResourceLoader.exists(at): at = ProjectSettings.globalize_path("res://").path_join("../vehicle/godot/habits.gd")
	var H := load(at) as GDScript; var dt := 1.0 / 30.0
	var h: RefCounted = H.new(); for i in 90: h.blade(12.0, 0.0, 0.0, 0.0, dt)
	ok("wing rests in town", h.wing == 0.0)
	for i in 90: h.blade(31.0, 0.5, 0.0, 0.0, dt)
	ok("wing flat on the causeway", h.wing == 1.0)
	for i in 15: h.blade(30.0, -7.0, 1.0, 0.0, dt)
	ok("wing up within half a second of braking", h.wing < -0.4, "%.2f" % h.wing)
	for i in 60: h.blade(2.0, 0.0, 1.0, 0.0, dt)
	ok("wing back at rest", h.wing == 0.0)
	for i in 90: h.blade(31.0, 0.0, 0.0, 3.0, dt)
	ok("wing stays up in a fast bend", h.wing == 0.0)
	h = H.new(); var clean: float = h.dirt; for i in 300: h.soil(0.0, 0.0, 0.0, 1.0)
	ok("no dirt while standing", h.dirt == clean)
	for i in 3000: h.soil(10.0, 0.0, 0.0, 1.0)
	var lap: float = h.dirt; ok("dirty after 30 km", lap > 0.18 and lap < 0.26, "%.3f" % lap)
	for i in 600: h.soil(10.0, 1.0, 0.8, 1.0)
	ok("ten minutes of rain wash it", h.dirt < 0.06, "%.3f" % h.dirt)
	h = H.new(); var n := 0; for i in 90: h.crackle(20.0, 3.0, dt); n += int(h.popped)
	ok("no pops while pulling", n == 0)
	for i in 60: h.crackle(24.0, -0.5, dt); n += int(h.popped)
	ok("two to four pops on lift-off", n >= 2 and n <= 4, str(n)); ok("and dark again", h.pop == 0.0)
	print("FAILED %d" % bad if bad else "ALL PASS"); quit(1 if bad else 0)
