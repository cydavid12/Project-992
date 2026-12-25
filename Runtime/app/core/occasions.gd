class_name Occasions extends Node
## The calendar in the living city: fuller or calmer days, palms wrapped in lights, a plane with a banner over the bay by day, and once a year, for
## the person whose Mac this is, a drone show. main.gd calls frame(). Off: --no-occasions. Tests: --birthday=NAME, --banner[=TEXT], --day=pride, --occasion-at=SECONDS.
const CALL_OFF := 22.7 * 3600.0      # from here on the show no longer waits for the open bay
const ON_THE_BAY := ["pull"]         # the causeways in the set drive
const BIRTHDAY_FILE := "birthday.txt"
var main: Node3D
var days := PackedStringArray()
var birthday: Birthday
var show: DroneShow
var plane: BannerPlane
var flights := 0
var _wait := 1.0
var _next := 0.0
var _owed := false
var _keep := true

func _ready() -> void:
	name = "Occasions"; _keep = not (main.opt.has("shot") or main.opt.has("bench") or main.opt.has("profile") or main.opt.has("endurance") or main.opt.has("lab"))
	_next = 240.0 + 60.0 * (hash(int(main.civil_unix() / 60.0)) % 20); look()

## The settings are the wallpaper's; a picture or test run has none and celebrates nobody.
func use(settings: Settings) -> void:
	read_file("user://" + BIRTHDAY_FILE, settings); birthday = Birthday.new(settings)

## There is no menu to type a date into. A text file in the settings folder does it: "MM-DD" and, if wanted, a first name. It stays on the Mac.
static func read_file(path: String, settings: Settings) -> bool:
	if not FileAccess.file_exists(path): return false
	var w := FileAccess.get_file_as_string(path).strip_edges().split(" ", false); var b := Birthday.new(settings)
	b.set_date(w[0] if not w.is_empty() else ""); b.set_name(""); settings.values["birthday_name"] = ""
	if w.size() > 1: b.set_name(w[1])
	return b.date != ""

func look() -> void:
	days = Calendar.today(main.civil_unix()) if main.slug == "miami" else PackedStringArray()
	if main.opt.has("day"): days = PackedStringArray([main.opt.text("day")])
	if main.opt.has("no-occasions"): days = PackedStringArray()
	var l := Calendar.lights(days); var a: Color = l[0] if not l.is_empty() else Color.BLACK; var b: Color = l[1] if not l.is_empty() else Color.BLACK
	RenderingServer.global_shader_parameter_set("p992_festive", Vector4(a.r, a.g, a.b, l[2] if not l.is_empty() else 0.0)); RenderingServer.global_shader_parameter_set("p992_festive_b", Vector4(b.r, b.g, b.b, 0.0))

static func dry(w: Dictionary) -> bool: return float(w.get("rain", 0.0)) < 0.05 and float(w.get("fog", 0.0)) < 0.55 and Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)).length() < 11.0

## Open water and a straight road: only there can the sky be read.
func _open_view(e: Dictionary) -> bool:
	if not e.get("stretch", "") in ON_THE_BAY: return false
	var r: PackedFloat64Array = main.director.route_ahead(600.0, 100.0)
	if r.size() < 18: return false
	return absf(Vector2(-sin(e.yaw), -cos(e.yaw)).angle_to(Vector2(r[15] - e.x, r[17] - e.z))) < 0.16

func _heading(e: Dictionary) -> Vector3:
	var r: PackedFloat64Array = main.director.route_ahead(600.0, 100.0)
	return Vector3(r[15] - e.x, 0, r[17] - e.z) if r.size() >= 18 else Vector3(-sin(e.yaw), 0, -cos(e.yaw))

func frame(e: Dictionary, w: Dictionary, delta: float) -> void:
	var wind := Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)).length()
	if show and not show.fly(delta, main.origin, wind): show.queue_free(); show = null
	if plane and not plane.fly(delta, main.origin, wind): plane.queue_free(); plane = null
	_wait += delta
	if _wait < 1.0: return
	_wait = 0.0; _next -= 1.0
	if not main.opt.has("no-occasions"): look(); _begin(e, w)

func _begin(e: Dictionary, w: Dictionary) -> void:
	var c: Dictionary = main._clock(); var from := PackedFloat64Array([e.x, e.y, e.z]); var sun: float = main.rig.sun_dir.y
	if main.opt.has("birthday") and flights == 0: flights = 1; _party(PackedStringArray(["HAPPY BIRTHDAY", main.opt.text("birthday").to_upper()]), from, e)
	if main.opt.has("banner") and flights == 0: flights = 1; _tow(main.opt.text("banner") if main.opt.text("banner") != "1" else Calendar.banner(days, 3), from, e)
	if birthday and not show:
		if birthday.due(Time.get_datetime_dict_from_unix_time(int(c.civil_unix)), int(c.second_of_day)): _owed = true
		if _owed and not birthday.is_today(Time.get_datetime_dict_from_unix_time(int(c.civil_unix))): _owed = false
		if _owed and sun < -0.08 and dry(w) and (_open_view(e) or c.second_of_day > CALL_OFF):
			_owed = false; birthday.shown(int(Time.get_datetime_dict_from_unix_time(int(c.civil_unix)).year)); _party(birthday.lines(), from, e)
	if _keep and not plane and not show and _next <= 0.0 and main.slug == "miami" and sun > 0.12 and c.second_of_day > 10 * 3600 and dry(w) and _open_view(e):
		flights += 1; _next = 1500.0 + 60.0 * (hash(flights * 7919 + int(c.civil_unix / 86400.0)) % 30); _tow(Calendar.banner(days, hash(int(c.civil_unix / 60.0)) & 0xFFFF), from, e)

func _party(lines: PackedStringArray, from: PackedFloat64Array, e: Dictionary) -> void: show = DroneShow.new(); add_child(show); show.start(lines, from, _heading(e)); show.fly(0.0, main.origin, 0.0); _skip(show)
func _tow(text: String, from: PackedFloat64Array, e: Dictionary) -> void: plane = BannerPlane.new(); add_child(plane); plane.start(text, from, _heading(e)); plane.fly(0.0, main.origin, 0.0); _skip(plane)
## Pictures only: --occasion-at=25 shows it 25 seconds after its start.
func _skip(what: Node3D) -> void: for i in int(main.opt.num("occasion-at") * 10.0): what.call("fly", 0.1, main.origin, 4.0)
