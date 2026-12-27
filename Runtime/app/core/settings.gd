class_name Settings extends RefCounted
## User choices and where the drive was, in user://settings.cfg. Written to a second file first, so a crash cannot leave half a file.
const PATH := "user://settings.cfg"
## Birthday effect: optional "MM-DD" date and short name (letters only, ≤ 12), stored only here and never logged.
var values := {"place": "auto", "preset": "auto", "audio": false, "paused": false, "pause_on_battery": false, "all_displays": true, "birthday": "", "birthday_name": "", "birthday_seen": -1, "login_asked": false}
var state := {}     # slug -> director state
func _init() -> void:
	var c := ConfigFile.new()
	if c.load(PATH) != OK: return
	for k: String in values:
		var v: Variant = c.get_value("user", k, values[k])
		if typeof(v) == typeof(values[k]): values[k] = v
	var s: Variant = c.get_value("drive", "state", {})
	if s is Dictionary: state = s
func save() -> void:
	var c := ConfigFile.new()
	for k: String in values: c.set_value("user", k, values[k])
	c.set_value("drive", "state", state)
	if c.save(PATH + ".new") == OK: DirAccess.rename_absolute(PATH + ".new", PATH)
