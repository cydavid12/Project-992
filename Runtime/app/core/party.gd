class_name Party extends Node
## Once a year, for the person whose Mac this is: drones write a birthday wish over the city, between 19:00 and 23:00, when it is dark and dry.
## Asks for nothing and says nothing: the date comes from birthday.txt in the app's own folder (Birthday.from_file), read at the start and once an hour.
const FILE := "user://birthday.txt"
const SHOW := "res://cast/skyshow.gd"
const LATEST := 22.7 * 3600.0        # from here on it no longer waits for a better place or an empty sky
var main: Node
var file := FILE
var birthday: Birthday
var _owed := false
var _wait := 0.0
var _read := 0.0

func _process(delta: float) -> void:
	if not main.is_processing(): return            # paused or covered: it waits for eyes
	_wait -= delta; _read -= delta
	if _read <= 0.0: _read = 3600.0; look()
	if _wait > 0.0 or birthday == null: return
	_wait = 1.0; step(main._clock(), main.weather_fixed if not main.weather_fixed.is_empty() else main.director.weather(), main.rig.sun_dir.y)

func look() -> void:
	birthday = Birthday.from_file(file)
	var s: Object = _settings(); if birthday and s: birthday.shown(int(s.values.birthday_seen))

func _settings() -> Object:
	for n: Node in main.get_children(): if n.get("settings") is Settings: return n.settings
	return null

## True when it began.
func step(c: Dictionary, w: Dictionary, sun: float) -> bool:
	var day := Time.get_datetime_dict_from_unix_time(int(c.civil_unix)); var second := int(c.second_of_day)
	if birthday.due(day, second): _owed = true
	if not _owed: return false
	if not birthday.is_today(day): _owed = false; return false
	var core: Object = main.director.get("core")
	if core == null or not ResourceLoader.exists(SHOW) or sun > -0.08 or float(w.get("rain", 0.0)) > 0.05: return false
	if second < LATEST and (core.events.can.is_valid() and not core.events.can.call("birthday_drones") or not core.events.active.is_empty()): return false
	var sky: GDScript = load(SHOW); sky.set("wish", birthday.name.to_upper())
	var x: Dictionary = core.events.play("birthday_drones", core.local)
	if x.is_empty(): return false
	_owed = false
	var s: Object = _settings(); if s: s.values.birthday_seen = int(day.year); s.save()
	return true
