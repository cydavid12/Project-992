class_name Birthday extends RefCounted
## Optional birthday effect: sky text "Happy Birthday" plus an optional short name
## stored only in Settings.values and never logged. The effect fires once per day,
## between 19:00 and 23:00, at a stable time drawn from the date itself.
const START := 19 * 3600      # 19:00
const END := 23 * 3600        # 23:00
const NAME_MAX := 12

var settings: Settings        # may be null; values then live only in memory
var date := ""                # "MM-DD", empty when unset
var name := ""                # short name, letters only, ≤ 12
var _m := 0                   # stored month
var _d := 0                   # stored day
var _played := -1             # year in which it was shown
var _second := 0              # stable second-of-day within [START, END)

func _init(p_settings: Settings = null) -> void:
	settings = p_settings
	if settings: set_date(str(settings.values.get("birthday", "")))      # a damaged value clears itself
	if settings: name = settings.values.get("birthday_name", "")

## There is no menu to type a date into: a text file in the app's own folder does it, "MM-DD" and, if wanted, a first name. It stays on the Mac.
static func from_file(path: String) -> Birthday:
	if not FileAccess.file_exists(path): return null
	var w := FileAccess.get_file_as_string(path).strip_edges().replace("\n", " ").split(" ", false); var b := Birthday.new()
	b.set_date(w[0] if not w.is_empty() else "")
	if w.size() > 1: b.set_name(w[1])
	return b if b.date != "" else null

## Shown this year already: a restart on the same evening does not bring it again.
func shown(year: int) -> void: _played = year

## Store "MM-DD". 29 February is accepted and plays on 28 February in other years.
func set_date(value: String) -> void:
	var parts := value.split("-")
	if parts.size() != 2: _clear(); return
	if not parts[0].is_valid_int() or not parts[1].is_valid_int(): _clear(); return
	var mm: int = parts[0].to_int(); var dd: int = parts[1].to_int()
	if mm < 1 or mm > 12: _clear(); return
	if dd < 1 or dd > _days_in_month(mm): _clear(); return
	date = "%02d-%02d" % [mm, dd]
	_m = mm; _d = dd
	_second = START + (_hash(date) % (END - START))
	if settings: settings.values["birthday"] = date

## Accept letters only, at most NAME_MAX letters; anything else clears the name.
func set_name(value: String) -> void:
	if value.length() > NAME_MAX: name = ""; return
	for c in value:
		if not ((c >= "a" and c <= "z") or (c >= "A" and c <= "Z")): name = ""; return
	name = value
	if settings: settings.values["birthday_name"] = name

## Sky text shown when the birthday effect is active. The name is never logged here.
func sky_text() -> String:
	if name == "": return "Happy Birthday"
	return "Happy Birthday %s" % [name]

## True when the locally-typed date dictionary matches the stored birthday.
## 29 February also matches 28 February in non-leap years.
func is_today(date: Dictionary) -> bool:
	if date == {} or not date.has("month") or not date.has("day"): return false
	var mm: Variant = date.month; var dd: Variant = date.day
	if typeof(mm) != TYPE_INT or typeof(dd) != TYPE_INT: return false
	if mm < 1 or mm > 12 or dd < 1 or dd > 31: return false
	if mm == _m and dd == _d: return true
	# 29 February plays on 28 February in other years.
	if _m == 2 and _d == 29 and mm == 2 and dd == 28: return not _leap(int(date.get("year", 2001)))
	return false

## True once a year: the first call after the stable second drawn from the date, before 23:00.
func due(date: Dictionary, second_of_day: int) -> bool:
	if not is_today(date): return false
	var year := int(date.get("year", 0))
	if _played == year or second_of_day < _second or second_of_day >= END: return false
	_played = year; return true

func _leap(y: int) -> bool: return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)

func _clear() -> void:
	date = ""; _m = 0; _d = 0; _second = 0
	if settings: settings.values["birthday"] = ""

func _days_in_month(mm: int) -> int:
	match mm:
		2: return 29        # 29 February is a valid input
		4, 6, 9, 11: return 30
		_: return 31

## Stable hash of the date string, spread across the four-hour window.
func _hash(s: String) -> int:
	var h := 5381
	for b in s.to_utf8_buffer(): h = (h * 33 + b) % 2147483647
	return h
