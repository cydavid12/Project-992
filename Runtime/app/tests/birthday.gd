extends SceneTree
## Birthday effect tests. godot --headless --path . -s tests/birthday.gd
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _init() -> void:
	var B
	B = load("res://core/birthday.gd").new()
	var S
	S = load("res://core/settings.gd").new()

	# --- set_date validation ---
	B.set_date("03-14"); ok(B.sky_text() == "Happy Birthday", "plain date sets birthday sky text")
	B.set_date("02-29"); ok(B.is_today({"month": 2, "day": 29}), "29 February accepted")
	ok(B.is_today({"month": 2, "day": 28}), "29 February plays on 28 February in non-leap year")
	B.set_date("02-30"); ok(B.sky_text() == "Happy Birthday", "invalid date 02-30 rejected (still default text)")
	ok(B.is_today({"month": 2, "day": 30}) == false, "invalid date never matches")
	ok(B.is_today({}) == false, "empty dictionary never matches")
	ok(B.is_today({"month": 0, "day": 1}) == false, "month 0 rejected")
	ok(B.is_today({"month": 13, "day": 1}) == false, "month 13 rejected")
	ok(B.is_today({"month": 2, "day": 0}) == false, "day 0 rejected")
	ok(B.is_today({"month": "2", "day": "29"}) == false, "string month rejected")

	B.set_date("12-31"); ok(B.is_today({"month": 12, "day": 31}), "end of year matches")
	ok(B.is_today({"month": 1, "day": 1}) == false, "different day does not match")

	# --- due: true once between 19:00 and 23:00 at a stable second ---
	B.set_date("06-15")
	var second := -1
	for s in range(19 * 3600, 23 * 3600):
		if B.due({"month": 6, "day": 15}, s): second = s
	ok(second >= 19 * 3600 and second < 23 * 3600, "due fires once between 19:00 and 23:00: %d" % second)
	ok(second >= 19 * 3600 and second < 23 * 3600, "one moment between 19:00 and 23:00: %d" % second)
	ok(not B.due({"month": 6, "day": 15}, second + 1), "due is false one second later")
	ok(not B.due({"month": 6, "day": 15}, second - 1), "due is false one second before")
	ok(not B.due({"month": 6, "day": 15}, 18 * 3600), "due is false before 19:00")
	ok(not B.due({"month": 6, "day": 15}, 23 * 3600), "due is false at 23:00")
	ok(not B.due({"month": 6, "day": 16}, second), "due is false the next day")

	# --- optional short name, at most 12 letters ---
	B.set_name("Ada"); ok(B.sky_text() == "Happy Birthday Ada", "short name shown")
	B.set_name("A"); ok(B.sky_text() == "Happy Birthday A", "single letter name")
	B.set_name("ABCDEFGHIJKL"); ok(B.sky_text() == "Happy Birthday ABCDEFGHIJKL", "12-letter name allowed")
	B.set_name("ABCDEFGHIJKLM"); ok(B.sky_text() == "Happy Birthday", "13-letter name cleared")
	B.set_name("Ada123"); ok(B.sky_text() == "Happy Birthday", "digits clear the name")
	B.set_name("Ada Lovelace"); ok(B.sky_text() == "Happy Birthday", "space clears the name")
	B.set_name(""); ok(B.sky_text() == "Happy Birthday", "empty name is plain text")

	# --- name stored only in settings.values ---
	var S2
	S2 = load("res://core/settings.gd").new()
	var B2
	B2 = load("res://core/birthday.gd").new(S2)
	B2.set_date("04-02"); B2.set_name("Sam")
	ok(S2.values["birthday"] == "04-02", "date stored in settings.values")
	ok(S2.values["birthday_name"] == "Sam", "name stored in settings.values")
	ok(B2.name == "Sam", "name kept in memory")

	# --- stability: same date always yields the same due second ---
	var B3
	B3 = load("res://core/birthday.gd").new()
	B3.set_date("11-30")
	var s1 := -1; var s2 := -1
	for s in range(19 * 3600, 23 * 3600):
		if B3.due({"month": 11, "day": 30}, s): s1 = s
	var B4: RefCounted = (load("res://core/birthday.gd") as GDScript).new(); B4.set_date("11-30")
	for s in range(19 * 3600, 23 * 3600):
		if B4.due({"month": 11, "day": 30}, s): s2 = s
	ok(s1 == s2 and s1 >= 0, "due second is stable across resets: %d" % s1)

	var C := (load("res://core/birthday.gd") as GDScript); var c: RefCounted = C.new(); c.set_date("06-15")
	ok(c.due({"year": 2027, "month": 6, "day": 15}, 22 * 3600 + 3599), "a missed second still plays before 23:00")
	ok(not c.due({"year": 2027, "month": 6, "day": 15}, 22 * 3600 + 3599), "only once a year")
	ok(c.due({"year": 2028, "month": 6, "day": 15}, 22 * 3600 + 3599), "again the next year")
	c.set_date("02-29")
	ok(not c.is_today({"year": 2028, "month": 2, "day": 28}) and c.is_today({"year": 2028, "month": 2, "day": 29}), "leap year: the 29th only")
	ok(c.is_today({"year": 2027, "month": 2, "day": 28}), "other years: the 28th")
	var broken := Settings.new(); broken.values.birthday = "damaged"
	ok(C.new(broken).date == "", "a damaged saved date clears itself")
	print("birthday: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)
