extends SceneTree
## Tests for core/start_show.gd (pure intro logic). No picture, no network.
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _init() -> void:
	var S := preload("res://core/start_show.gd")
	var s := S.new()

	## ---- ranges and fixed points ----
	var a := s.at(0.0)
	ok(a.has("black") and a.has("tail") and a.has("engine") and a.has("crank"), "at() has all keys")
	ok(a.black == 1.0 and a.tail == 0.0 and a.engine == 0.0, "t=0 black")
	ok(not a.crank and a.headlamps == 0.0 and a.hold and a.shake == 0.0 and not a.done, "t=0 flags")

	a = s.at(0.4)
	ok(a.black == 1.0 and a.shake == 0.0, "still black before 0.8")

	a = s.at(0.8)
	ok(a.black == 1.0 and a.tail == 0.0, "tail starts at 0.8")

	a = s.at(1.4)
	ok(a.tail > 0.0 and a.tail < 1.0 and absf(a.tail - 0.5) < 0.01, "tail mid at 1.4 %s" % a)

	a = s.at(2.0)
	ok(a.tail == 1.0 and a.crank and a.engine == 0.0, "tail on, crank at 2.0")

	a = s.at(2.8)
	ok(a.crank and a.engine == 0.0, "crank still, engine silent at 2.8")

	a = s.at(2.9)
	ok(not a.crank and a.engine == 0.0, "crank ends, engine catches at 2.9")

	a = s.at(3.0)
	ok(absf(a.engine - 0.4) < 0.01, "engine flare at 3.0 %s" % a.engine)

	a = s.at(3.15)
	ok(a.engine == 1.0, "engine idle at 3.15")

	a = s.at(3.2)
	ok(a.headlamps == 0.0, "headlamps start at 3.2 (continuous from 0)")

	a = s.at(3.25)
	ok(a.headlamps > 0.0 and a.headlamps < 1.0, "headlamps turn on after 3.2 %s" % a.headlamps)

	a = s.at(3.5)
	ok(a.headlamps == 1.0, "headlamps on by 3.5")

	a = s.at(4.2)
	ok(a.black == 0.0, "picture open at 4.2")

	a = s.at(5.0)
	ok(a.hold and a.shake > 0.0, "hold + shake at 5.0")

	a = s.at(5.6)
	ok(not a.hold and a.shake == 0.0 and a.black == 0.0 and a.tail == 1.0 and a.engine == 1.0, "hold ends at 5.6")

	a = s.at(7.0)
	ok(a.done and a.black == 0.0 and a.tail == 1.0 and a.engine == 1.0 and a.shake == 0.0, "done at 7.0")

	a = s.at(8.0)
	ok(a.done and a.black == 0.0 and a.tail == 1.0 and a.engine == 1.0 and a.shake == 0.0, "stable after done")

	## ---- determinism ----
	var x := s.at(2.5); var y := s.at(2.5)
	ok(x == y, "same t gives same answer")

	## ---- continuity (max 0.12 per 1/60 s, booleans exempt) ----
	var dt := 1.0 / 60.0; var prev := s.at(0.0); var worst := 0.0
	var t := dt
	while t < 8.0:
		var c := s.at(t)
		for k: String in ["black", "tail", "engine", "headlamps", "shake"]:
			var d := absf(c.get(k) - prev.get(k)); worst = maxf(worst, d)
		prev = c; t += dt
	ok(worst <= 0.12 + 1e-4, "no per-frame step above 0.12 (worst %.4f)" % worst)

	## ---- reduced motion skips black and shake ----
	s.reduced_motion = true
	ok(s.at(0.4).black == 0.0 and s.at(0.4).shake == 0.0, "reduced motion skips black/shake")
	ok(s.at(5.5).shake == 0.0 and s.at(5.5).black == 0.0, "reduced motion late")
	ok(s.at(5.5).tail == 1.0 and s.at(5.5).engine == 1.0, "reduced motion keeps tail/engine")
	s.reduced_motion = false

	## ---- wake: 1.2 s, tail dips to 0.55 and returns ----
	var w := s.wake(0.0)
	ok(w.black == 0.0 and w.engine == 1.0 and not w.crank and w.headlamps == 1.0 and not w.hold and w.shake == 0.0 and not w.done, "wake(0) nothing else")
	w = s.wake(0.6)
	ok(absf(w.tail - 0.55) < 0.01, "wake tail dips to 0.55 at 0.6 %s" % w.tail)
	w = s.wake(1.2)
	ok(w.tail == 1.0, "wake tail returns by 1.2")
	w = s.wake(2.0)
	ok(w.tail == 1.0 and w.black == 0.0, "wake stable after 1.2")

	## ---- idle_shake ----
	var v := s.idle_shake(0.0, 800.0, 0.1)
	ok(v.length() > 0.0 and v.length() <= 0.0008 + 1e-6, "idle shake <= 0.0008 m at low speed %s" % v)
	v = s.idle_shake(0.0, 800.0, 2.0)
	ok(v == Vector3.ZERO, "no shake at 2 m/s")
	v = s.idle_shake(0.0, 800.0, 1.0)
	ok(v.length() > 0.0 and v.length() < 0.0008, "shake fades by 2 m/s %s" % v)
	v = s.idle_shake(0.0, 800.0, 0.4)
	var v2 := s.idle_shake(1.0, 800.0, 0.4)
	ok(v != v2, "idle shake varies with time, never camera motion")
	var hi := s.idle_shake(0.0, 6000.0, 0.1)   ## rpm/60*3 = 300 Hz folds below 24
	ok(hi.length() <= 0.0008 + 1e-6, "high rpm folded stays bounded %s" % hi)

	var show2: RefCounted = (load("res://core/start_show.gd") as GDScript).new()
	ok(not show2.wake(0.5).hold and not show2.wake(0.5).done and show2.wake(1.2).done, "after sleep the car drives on and the show ends")
	print("start_show tests: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)
