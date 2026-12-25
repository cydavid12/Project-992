extends SceneTree
## The Swift cases of Tests/P992CoreTests/ScheduleTests.swift (and the picks of the controller) against schedule.gd.
##   godot --headless --path Runtime/app -s <repo>/Runtime/venue/tests/schedule.gd
const S := preload("res://venue/schedule.gd")
const Z := preload("res://venue/zone.gd")
var n := 0; var bad := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

## Civil time in a zone to an instant (the first one when the hour comes twice, as Calendar does).
func at(y: int, mo: int, d: int, h: int, mi: int, s := 0.0, z: Z = null) -> float:
	var c := float(Time.get_unix_time_from_datetime_dict({"year": y, "month": mo, "day": d, "hour": 0, "minute": 0, "second": 0})) + h * 3600.0 + mi * 60.0
	if z == null: return c + s
	var t := c - z.offset(c - 86400.0)
	return (t if t + z.offset(t) == c else c - z.offset(c + 86400.0)) + s

func _init() -> void:
	var utc := Z.utc(); var ny: Z = Z.named("America/New_York"); var be: Z = Z.named("Europe/Berlin"); var tk: Z = Z.named("Asia/Tokyo")
	ok(ny.offset(at(2027, 1, 15, 12, 0)) == -18000 and ny.offset(at(2027, 7, 15, 12, 0)) == -14400, "New York offsets")
	ok(be.offset(at(2027, 1, 15, 12, 0)) == 3600 and be.offset(at(2060, 7, 15, 12, 0)) == 7200, "Berlin offsets, also after the table ends")
	ok(tk.offset(at(2027, 7, 1, 0, 0)) == 32400 and tk.next_change(at(2027, 7, 1, 0, 0)) == INF, "Tokyo never changes")
	ok(ny.next_change(at(2027, 1, 1, 0, 0)) == at(2027, 3, 14, 7, 0) and be.next_change(at(2027, 6, 1, 0, 0)) == at(2027, 10, 31, 1, 0), "changes of 2027")
	# testEveryMinuteAndBoundary
	for m in 1440:
		var p := S.position(at(2027, 1, 15, m / 60, m % 60), utc)
		ok(p.slot == m / 144 and absf(p.left - ((m / 144 + 1) * 144 - m) * 60.0) < 1e-4, "minute %d" % m)
	for k in 10:
		var p := S.position(at(2027, 1, 15, 0, k * 144, -1.0), utc)
		ok(p.slot == (k + 9) % 10 and p.next == S.ORDER[k] and absf(p.left - 1.0) < 1e-4 and p.tunnel == "emerging", "one second before slot %d" % k)
	var late := S.position(at(2027, 1, 15, 23, 59, 59.0), utc); ok(late.place == "tokyo" and late.next == "nocturne", "midnight")
	ok(S.position(at(2027, 1, 15, 20, 0), utc).place == "new-york" and S.position(at(2027, 1, 15, 21, 36), utc).place == "tokyo", "evening")
	# testDaylightSavingForecastMatchesClock
	for q: Array in [[at(2027, 3, 13, 22, 0, 0.0, ny), ny], [at(2027, 11, 6, 22, 0, 0.0, ny), ny], [at(2027, 3, 27, 22, 0, 0.0, be), be], [at(2027, 10, 30, 22, 0, 0.0, be), be]]:
		for m in 720:
			var p := S.position(q[0] + m * 60.0 + 0.5, q[1])
			ok(S.position(p.at - 0.01, q[1]).place == p.place and S.position(p.at + 0.01, q[1]).place == p.next, "forecast %s +%d min" % [q[1].name, m])
	var spring := S.position(at(2027, 3, 14, 1, 30, 0.0, ny), ny); ok(spring.clock_change and absf(spring.left - 1800.0) < 1e-3 and spring.next == "norway", "spring in New York %s" % spring)
	var autumn := S.position(at(2027, 10, 31, 1, 59, 0.0, be) + 1800.0, be); ok(autumn.place == "norway" and autumn.next == "nocturne" and autumn.clock_change, "autumn in Berlin %s" % autumn)
	# testUnplayablePlacesAreSkippedUnderTheirOwnNames
	var t := at(2027, 1, 15, 20, 0); var p := S.position(t, utc, ["nocturne", "norway", "dubai"])
	ok([p.scheduled, p.place, p.next] == ["new-york", "nocturne", "norway"] and p.substitute and p.at == at(2027, 1, 16, 2, 24), "skipped places %s" % p)
	var only := S.position(t, utc, ["tokyo"]); ok(only.place == "tokyo" and only.left == INF and only.tunnel == "open", "a single place")
	ok(S.position(t, utc, []).place == "new-york", "no list means all")
	# testClockMonitor
	var mon := S.Monitor.new(); var a := at(2027, 1, 15, 2, 23, 58.0)
	var see := func(w: float, up: float, z: Z) -> Array: return mon.observe(w, up, S.position(w, z))
	ok(see.call(a, 0.0, utc)[0] == "steady" and see.call(a + 1, 1.0, utc)[0] == "steady" and see.call(a + 3, 3.0, utc)[0] == "steady", "announced boundary")
	ok(see.call(a + 63, 63.0, utc) == ["resume", 60.0], "short sleep"); ok(see.call(a + 20063, 20063.0, utc) == ["jump", 20000.0], "long sleep")
	ok(see.call(a + 20064, 20064.0, tk) == ["jump", 1.0], "time zone"); ok(see.call(a, 20065.0, utc) == ["jump", 1.0], "clock set back")
	# the user's choice
	var c := S.Controller.new(); ok(c.target(t, utc, ["miami", "tokyo"]).place == "tokyo", "clock, next built place")
	c.mode = "miami"; ok(c.target(t, utc, ["miami", "tokyo"]).place == "miami" and c.target(t, utc, ["tokyo"]).place == "tokyo", "chosen place, or the clock when it is gone")
	ok(c.step("tokyo", 1, ["miami", "tokyo"]) == "miami" and c.step("miami", -1, ["miami", "tokyo"]) == "tokyo", "next and previous")
	c.mode = "trip"; c.trip_start = t; ok(c.target(t + 361.0, utc, ["miami", "tokyo", "dubai"]).place == "dubai" and c.target(t + 361.0, utc, ["miami", "tokyo", "dubai"]).next == "tokyo", "road trip")
	print("venue schedule: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)
