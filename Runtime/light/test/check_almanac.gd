extends SceneTree
func _init():
	var places = JSON.parse_string(FileAccess.get_file_as_string("res://light/data/places.json"))
	var worst := 0.0
	for r in JSON.parse_string(FileAccess.get_file_as_string("res://almanac_ref.json")):
		var d := Time.get_datetime_dict_from_datetime_string(r[1] + ":00", false)
		var a := P992Almanac.at(places[r[0]], d, d.hour + d.minute / 60.0)
		var e := maxf(P992Almanac.direction(r[2], r[3]).angle_to(a.sun_dir), P992Almanac.direction(r[4], r[5]).angle_to(a.moon_dir))
		worst = maxf(worst, maxf(rad_to_deg(e), absf(a.moon_illum - r[6])))
	print("almanac: worst difference to World/sky.py %.4f degrees" % worst)
	quit(0 if worst < 0.02 else 1)
