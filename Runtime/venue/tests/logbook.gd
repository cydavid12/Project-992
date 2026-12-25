extends SceneTree
## Swift cases: FeatureTests (odometer, visits, streaks), WorldEventTests (moon, seasons, showers) against logbook.gd
const B := preload("res://venue/logbook.gd")
var n := 0; var bad := 0
func ok(c: bool, w: String) -> void: n += 1; if not c: bad += 1; print("FAIL ", w)
func at(y: int, m: int, d: int, h := 0) -> float: return Time.get_unix_time_from_datetime_dict({"year": y, "month": m, "day": d, "hour": h, "minute": 0, "second": 0})
func _init() -> void:
	var t := at(2027, 3, 1, 12); var day := int(t / 86400.0); var b := B.new()
	for i in 100: b.drive(20.0, 0.5, "norway", t + i / 2.0, day)
	ok(absf(b.trip.metres - 1000.0) < 1e-6 and absf(b.trip.places.norway.metres - 1000.0) < 1e-6 and absf(b.trip.places.norway.seconds - 50.0) < 1e-6, "odometer %s" % b.trip)
	var m: float = b.trip.metres; ok(not b.drive(20.0, 3600.0, "norway", t, day) and not b.drive(NAN, 1.0, "norway", t, day) and not b.drive(20.0, -1.0, "norway", t, day) and b.trip.metres == m, "sleep is not road")
	b.drive(5000.0, 1.0, "norway", t, day); ok(absf(b.trip.metres - m - 90.0) < 1e-6, "top speed")
	b = B.new(); var c := [t]; var go := func(p: String, s: int) -> void: for i in s: b.drive(10.0, 1.0, p, c[0], day); c[0] += 1.0
	go.call("tokyo", 10); go.call("miami", 30); ok(not b.trip.places.has("tokyo") and b.trip.places.miami.visits == 1, "passing through is not a visit")
	b.interrupt(); c[0] += 60.0; go.call("miami", 30); ok(b.trip.places.miami.visits == 1, "a short break"); go.call("tokyo", 30); c[0] += 7200.0; go.call("miami", 30); ok(b.trip.places.miami.visits == 2 and absf(b.trip.places.miami.first - t - 29.0) <= 1.0, "second visit")
	b = B.new(); var dr := func(o: int, s := 61) -> void: for i in s: b.drive(10.0, 1.0, "miami", t, day + o)
	dr.call(0); dr.call(1); dr.call(2); ok(b.streak(day + 2) == 3 and b.streak(day + 3) == 3 and b.streak(day + 4) == 0, "streak"); dr.call(3, 30); ok(b.trip.days == 3, "half a minute is no day"); dr.call(5); dr.call(1); ok([b.trip.days, b.trip.longest, b.streak(day + 5)] == [4, 3, 1], "gap and clock set back")
	var k := B.new(); k.restore(JSON.parse_string(JSON.stringify(b.save()))); ok(k.trip.days == 4 and k.streak(day + 5) == 1 and absf(k.trip.metres - b.trip.metres) < 1e-6, "saved and read")
	k = B.new(); k.restore({"trip": {"metres": -4, "days": "x", "places": 3, "run": 2}}); ok([k.trip.metres, k.trip.days, k.trip.longest] == [0.0, 0, 2], "damaged file %s" % k.trip)
	ok(B.moon(at(2024, 4, 8, 18)) == "new moon" and B.moon(at(2025, 3, 14, 7)) == "full moon" and B.moon_lit(at(2024, 4, 8, 18)) < 0.02 and B.moon_lit(at(2025, 3, 14, 7)) > 0.98 and B.moon(at(2025, 3, 7, 12)) == "first quarter" and B.moon(at(2025, 3, 22, 12)) == "last quarter", "moon at two eclipses")
	ok(B.season(3, 19) == "winter" and B.season(3, 20) == "spring" and B.season(12, 21) == "winter" and B.season(6, 21, true) == "winter" and B.shower(8, 12) == "Perseids" and B.shower(8, 14) == "", "seasons and showers")
	b = B.new(); b.observe({"a 1": ["miami", "dolphins"]}, 5.0); b.observe({"a 1": ["miami", "dolphins"]}, 6.0); b.observe({}, 7.0); b.observe({"a 2": ["miami", "dolphins"]}, 8.0); ok(b.seen.miami.dolphins == [5.0, 8.0, 2], "each showing once %s" % b.seen)
	ok(b.collection([{"id": "dolphins", "place": "miami"}, {"id": "meteor", "place": "*"}, {"id": "x", "place": "tokyo"}], ["miami"]) == [["miami", 1, 2]], "collection"); ok(B.distance(1234567.0, false) == "1,235 km" and B.distance(1234.0, false) == "1.2 km" and B.title("masked-acrobat") == "Masked acrobat", "texts")
	print("venue logbook: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)
