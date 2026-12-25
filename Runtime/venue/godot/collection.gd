extends Node
## The earlier app's extras in the live world: trip log, collection of seen events, world clock, pace of events, volume. Kept in user://venue.cfg.
## The wallpaper's menu shows what menu() lists and sends the picks to pick(); nothing here draws.
const Book := preload("logbook.gd")
const PATH := "user://venue.cfg"
const PACE := {"calm": [240.0, 480.0], "normal": [60.0, 180.0], "lively": [60.0, 80.0]}
var main: Node3D
var venue: Node3D
var book := Book.new()
var choice := {"volume": 0.5, "pace": "normal", "trip_minutes": 6}
var _wait := 0.0
var _saved := 0.0
var _due := -1.0
var _keep := true

func _ready() -> void:
	_keep = not (main.opt.has("shot") or main.opt.has("bench") or main.opt.has("lab"))
	var c := ConfigFile.new(); if not _keep or c.load(PATH) != OK: return
	for k: String in choice: var v: Variant = c.get_value("choice", k, choice[k]); if typeof(v) == typeof(choice[k]): choice[k] = v
	choice.volume = clampf(choice.volume, 0.0, 1.0); choice.trip_minutes = clampi(choice.trip_minutes, 3, 60); if not PACE.has(choice.pace): choice.pace = "normal"
	var b: Variant = c.get_value("book", "data", {}); if b is Dictionary: book.restore(b)
	venue.day.trip_minutes = choice.trip_minutes

func save() -> void:
	if not _keep: return
	var c := ConfigFile.new(); for k: String in choice: c.set_value("choice", k, choice[k])
	c.set_value("book", "data", book.save()); if c.save(PATH + ".new") == OK: DirAccess.rename_absolute(PATH + ".new", PATH)
func _exit_tree() -> void: save()

## Events that really stand in the picture: ids from nodes in the group "event_player" (rt/cast). What nobody draws is never counted as seen.
func _on_screen() -> Dictionary:
	var out := {}
	for n: Node in get_tree().get_nodes_in_group("event_player"):
		if n.has_method("showing"): for x: Dictionary in n.showing(): out["%s %s" % [x.id, x.get("t0", 0)]] = [main.slug, x.id]
	return out

func frame(e: Dictionary, _w: Dictionary, delta: float) -> void:
	_wait += delta; if _wait < 1.0: return
	var now: float = main.civil_unix(); var news := book.drive(e.speed, _wait, main.slug, now, floori(now / 86400.0)); news = book.observe(_on_screen(), now) or news; _saved += _wait; _wait = 0.0
	if news or _saved > 300.0: _saved = 0.0; save()
	var core: Object = main.director.get("core")
	if core and core.events.next_t != _due:                 # the director has just set the next opportunity: stretch or shorten it
		if choice.pace != "normal" and core.events.next_t > core.local: core.events.next_t = core.local + randf_range(PACE[choice.pace][0], PACE[choice.pace][1])
		_due = core.events.next_t

func arrived(_slug: String) -> void: book.interrupt()

static func miles() -> bool: return OS.get_locale().get_slice("_", 1) in ["US", "GB", "LR", "MM"]
## Lines and choices for the menu: {text}, {text, id, on} or {text, items: [...]}.
func menu() -> Array:
	var c: float = main.civil_unix(); var d := Time.get_date_dict_from_unix_time(int(c)); var p: Dictionary = venue.plan; var out := []
	if p.get("left", INF) < INF: out.append({"text": "Next: %s at %s" % [Places.label(p.next), Time.get_time_string_from_unix_time(int(c + p.left)).left(5)]})
	var sky := "Moon: " + Book.moon(c); var s := Book.shower(d.month, d.day); out.append({"text": sky + (", " + s + " tonight" if s != "" else "")})
	var t: Dictionary = book.trip; var run := book.streak(floori(c / 86400.0))
	out.append({"text": "Driven %s in %d of 10 places%s" % [Book.distance(t.metres, miles()), t.places.size(), ", %d days in a row" % run if run > 1 else ""] if t.seconds > 0.0 else "The log starts with the first drive"})
	var rows := []; var core: Object = main.director.get("core")
	if core: for q: Array in book.collection(core.events.all, Places.ORDER): if q[1] > 0 or q[0] in venue.built: rows.append({"text": "%s: %d of %d" % [Places.label(q[0]), q[1], q[2]]})
	if not rows.is_empty(): out.append({"text": "Moments seen", "items": rows})
	out.append({"text": "Volume", "items": [["Very quiet", 0.25], ["Quiet", 0.5], ["Normal", 0.75], ["Full", 1.0]].map(func(q: Array) -> Dictionary: return {"text": q[0], "id": "volume %s" % q[1], "on": absf(choice.volume - q[1]) < 0.01})})
	out.append({"text": "Events", "items": [["Few", "calm"], ["Normal", "normal"], ["Many", "lively"]].map(func(q: Array) -> Dictionary: return {"text": q[0], "id": "pace " + q[1], "on": choice.pace == q[1]})})
	out.append({"text": "Start the log again", "id": "reset"}); return out
func pick(id: String) -> void:
	var v := id.get_slice(" ", 1)
	match id.get_slice(" ", 0):
		"volume": choice.volume = float(v)
		"pace": choice.pace = v; _due = -1.0
		"reset": book = Book.new()
	save()
