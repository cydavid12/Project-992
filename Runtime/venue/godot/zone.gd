extends RefCounted
## A time zone read from the system's own table (TZif, as macOS and Linux keep it in /etc/localtime), because Godot only tells today's offset.
## Needed to know a clock change before it comes: it moves the tour to another place (Sources/P992Core/RouteSchedule.swift).
var name := ""
var fixed := 0                    # seconds east of UTC when there is no table
var _at := PackedInt64Array()     # instants of change
var _off := PackedInt32Array()    # offset from that instant on
var _first := 0
var _rule := []                   # [standard offset, summer offset, start rule, end rule] from the footer, for years beyond the table


static func utc(seconds := 0) -> RefCounted:
	var z: RefCounted = (load("res://venue/zone.gd") as GDScript).new(); z.fixed = seconds; z._first = seconds; return z

## The Mac's zone. Falls back to today's fixed offset when the table cannot be read.
static func system() -> RefCounted:
	var z: RefCounted = (load("res://venue/zone.gd") as GDScript).new()
	var bias := int(Time.get_time_zone_from_system().bias) * 60
	if not z.read("/etc/localtime") or z.offset(Time.get_unix_time_from_system()) != bias: return utc(bias)
	return z

static func named(id: String) -> RefCounted:
	var z: RefCounted = (load("res://venue/zone.gd") as GDScript).new()
	for d in ["/usr/share/zoneinfo/", "/var/db/timezone/zoneinfo/"]:
		if z.read(d + id): z.name = id; return z
	return null

func read(path: String) -> bool:
	var b := FileAccess.get_file_as_bytes(path)
	if b.size() < 44 or b.slice(0, 4).get_string_from_ascii() != "TZif": return false
	var p := StreamPeerBuffer.new(); p.data_array = b; p.big_endian = true
	var head := func(o: int) -> Array: p.seek(o + 20); return range(6).map(func(_i: int) -> int: return p.get_u32())
	var h: Array = head.call(0); var o := 44; var wide := 4
	if b[4] >= 50:                                  # version 2 and later repeat everything with 64-bit times
		o += h[3] * 5 + h[4] * 6 + h[5] + h[2] * 8 + h[1] + h[0]
		h = head.call(o); o += 44; wide = 8
	var n: int = h[3]; var kinds: int = h[4]
	_at.resize(n); _off.resize(n); p.seek(o)
	for i in n: _at[i] = p.get_64() if wide == 8 else p.get_32()
	var index := b.slice(o + n * wide, o + n * wide + n)
	var t := o + n * wide + n; var of := []; var summer := []
	for k in kinds: p.seek(t + k * 6); of.append(p.get_32()); summer.append(p.get_u8())
	for i in n: _off[i] = of[index[i]]
	_first = of[maxi(summer.find(0), 0)] if kinds else 0
	if wide == 8:
		var end: int = t + kinds * 6 + h[5] + h[2] * 12 + h[1] + h[0]
		_footer(b.slice(end).get_string_from_ascii().strip_edges())
	return true

## POSIX rule such as EST5EDT,M3.2.0,M11.1.0 or <+04>-4
func _footer(s: String) -> void:
	var part := s.split(",")
	var r := RegEx.create_from_string("^(<[^>]+>|[A-Za-z]+)([-+0-9:]+)(?:(<[^>]+>|[A-Za-z]+)([-+0-9:]*))?$").search(part[0])
	if r == null: return
	var std := -_hms(r.get_string(2)); fixed = std
	if r.get_string(3) == "" or part.size() < 3: _rule = [std]; return
	_rule = [std, -_hms(r.get_string(4)) if r.get_string(4) != "" else std + 3600, _when(part[1]), _when(part[2])]

static func _hms(s: String) -> int:
	var neg := s.begins_with("-"); var v := 0; var m := 3600
	for q in s.trim_prefix("-").trim_prefix("+").split(":"): v += int(q) * m; m /= 60
	return -v if neg else v

static func _when(s: String) -> Array:
	var a := s.split("/"); var d := a[0].trim_prefix("M").split(".")
	return [int(d[0]), int(d[1]), int(d[2]), _hms(a[1]) if a.size() > 1 else 7200] if a[0].begins_with("M") and d.size() == 3 else []

static func day_number(y: int, m: int, d: int) -> int:
	return int(Time.get_unix_time_from_datetime_dict({"year": y, "month": m, "day": d, "hour": 0, "minute": 0, "second": 0})) / 86400

## Local seconds since 1970 at which a rule strikes in a year.
static func _strike(y: int, w: Array) -> int:
	var first := day_number(y, w[0], 1); var d: int = first + posmod(w[2] - posmod(first + 4, 7), 7) + 7 * (w[1] - 1)
	var next := day_number(y + (1 if w[0] == 12 else 0), w[0] % 12 + 1, 1)
	while d >= next: d -= 7
	return d * 86400 + w[3]

## The two changes of a year by rule: [[instant, offset after it], ...], earlier first.
func _year(y: int) -> Array:
	if _rule.size() < 4 or _rule[2].is_empty() or _rule[3].is_empty(): return []
	var a := [_strike(y, _rule[2]) - _rule[0], _rule[1]]; var b := [_strike(y, _rule[3]) - _rule[1], _rule[0]]
	return [a, b] if a[0] < b[0] else [b, a]

func offset(t: float) -> int:
	if _at.is_empty() and _rule.is_empty(): return fixed
	if not _at.is_empty() and t < _at[_at.size() - 1]:
		var i := _at.bsearch(floori(t), false) - 1
		return _off[i] if i >= 0 else _first
	if _rule.is_empty(): return _off[_off.size() - 1]
	var y: int = Time.get_datetime_dict_from_unix_time(int(t) + int(_rule[0])).year; var o: int = _off[_off.size() - 1] if not _at.is_empty() else int(_rule[0])
	for k in range(y - 1, y + 2):
		for c: Array in _year(k):
			if c[0] <= t: o = c[1]
	return o

## The next instant after t at which the offset changes, INF when there is none.
func next_change(t: float) -> float:
	var now := offset(t)
	for i in range(_at.bsearch(floori(t), false), _at.size()):
		if _at[i] > t and _off[i] != now: return _at[i]
	var y: int = Time.get_datetime_dict_from_unix_time(int(t)).year
	for k in range(y - 1, y + 3):
		for c: Array in _year(k):
			if c[0] > t and c[1] != now and (_at.is_empty() or c[0] > _at[_at.size() - 1]): return c[0]
	return INF
