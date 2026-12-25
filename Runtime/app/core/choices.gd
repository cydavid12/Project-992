extends RefCounted
## Pure logic behind the weather menu: no nodes, no Godot singletons. A chosen weather is kept as the wish and survives place changes.

const WEATHER_ORDER := ["auto", "clear", "cloud", "rain", "storm", "fog", "snow", "dust"]
const WEATHER_TEXT := {
	"auto": "Auto", "clear": "Clear", "cloud": "Cloudy", "rain": "Rain",
	"storm": "Storm", "fog": "Fog", "snow": "Snow", "dust": "Dust",
}
## States each place allows. `auto` is always allowed and is not listed here.
const ALLOWED := {
	"new-york": ["clear", "cloud", "rain", "storm", "fog", "snow"],
	"miami": ["clear", "cloud", "rain", "storm"],
	"dubai": ["clear", "cloud", "rain", "dust", "fog"],
	"tokyo": ["clear", "cloud", "rain", "storm", "fog", "snow"],
	"amalfi": ["clear", "cloud", "rain", "fog"],
	"swiss-alps": ["clear", "cloud", "snow", "fog", "rain"],
	"norway": ["clear", "cloud", "rain", "snow", "fog"],
	"iceland": ["clear", "cloud", "rain", "snow", "fog"],
	"nocturne": ["cloud", "rain", "storm", "fog", "clear"],
	"elysium": ["clear", "cloud", "fog", "rain"],
}
const STEP_GAP_MS := 350

var _wish: String = "auto"
var _manual_place: String = ""
var _manual_weather: String = ""
var _pending: String = ""
var _step_sum: int = 0
var _step_deadline: int = 0

## Pick a weather to remember as the wish across place changes.
func choose(weather: String) -> void:
	_wish = weather

## One menu entry per known weather, in fixed order. `on` marks the wish.
func weather_list(slug: String) -> Array:
	var allowed: Array = ALLOWED.get(slug, [])
	var out: Array = []
	for id in WEATHER_ORDER:
		var enabled: bool = id == "auto" or id in allowed
		var why: String = ""
		if not enabled:
			why = "No %s in %s" % [id, Places.label(slug)]
		out.append({
			"id": id,
			"text": WEATHER_TEXT[id],
			"on": _wish == id,
			"enabled": enabled,
			"why": why,
		})
	return out

## The wish when allowed for `slug`, otherwise "auto".
func effective(slug: String) -> String:
	if _wish != "auto" and _wish in ALLOWED.get(slug, []):
		return _wish
	return "auto"

## Why the wish fell back to auto, or "" when nothing to explain. At most 60 characters.
func note(slug: String) -> String:
	if _wish == "auto" or _wish in ALLOWED.get(slug, []):
		return ""
	var why := "No %s in %s" % [_wish, Places.label(slug)]
	return why.substr(0, 60)

## Previous/Next over the installed places, wrapping round.
static func step(order: Array, current: String, direction: int) -> String:
	var idx := order.find(current)
	if idx < 0: return current
	var n := order.size()
	if n == 0: return current
	var next := (idx + direction) % n
	if next < 0: next += n
	return order[next]

## Record a quick click. Clicks within 350 ms accumulate; opposite clicks cancel.
func request_step(direction: int, now_ms: int) -> void:
	if _step_deadline > 0 and now_ms < _step_deadline:
		_step_sum += direction
	else:
		_step_sum = direction
		_step_deadline = now_ms + STEP_GAP_MS

## Return the accumulated steps once the quiet period has passed, else 0. Consumed once.
func due(now_ms: int) -> int:
	if _step_deadline > 0 and now_ms >= _step_deadline:
		var s := _step_sum
		_step_sum = 0
		_step_deadline = 0
		return s
	return 0

## Remember a manual place/weather choice. Returns true when the weather is allowed there.
func manual(place: String, weather: String) -> bool:
	var ok: bool = weather == "auto" or (ALLOWED.has(place) and weather in ALLOWED[place])
	_manual_place = place
	_manual_weather = weather
	return ok

## Format a headline; appends " · chosen by you" when manual.
func headline(place_label: String, condition: String, hhmm: String, manual: bool) -> String:
	var s := "%s · %s · %s" % [place_label, condition, hhmm]
	if manual: s += " · chosen by you"
	return s

## Clear the manual place and weather choices so the clock chooses again.
func follow_clock() -> void:
	_manual_place = ""
	_manual_weather = ""
	_wish = "auto"

## Show `text` until settled() is called.
func pending(text: String) -> void:
	_pending = text

## Clear the pending message.
func settled() -> void:
	_pending = ""

## The pending message, or "" when none.
func pending_text() -> String:
	return _pending

func to_dict() -> Dictionary:
	return {
		"wish": _wish,
		"manual_place": _manual_place,
		"manual_weather": _manual_weather,
		"pending": _pending,
	}

## Restore known keys with the right types; ignore wrong types and unknown keys.
func from_dict(d: Dictionary) -> void:
	if d is not Dictionary: return
	if d.get("wish") is String and WEATHER_ORDER.has(d["wish"]): _wish = d["wish"]
	if d.has("manual_place") and d["manual_place"] is String: _manual_place = d["manual_place"]
	if d.has("manual_weather") and d["manual_weather"] is String: _manual_weather = d["manual_weather"]
	if d.has("pending") and d["pending"] is String: _pending = d["pending"]
