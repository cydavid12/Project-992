class_name Calendar extends RefCounted
## Which days of the year show in the city, and how: pure functions of the Mac's own date and clock. Moon, meteors and fireworks belong to the
## sky show and director/events.json; the birthday to core/birthday.gd. No festival's or sponsor's name ever stands on a sign.
const WARM := Color(1.0, 0.63, 0.30)
const WHITE := Color(1.0, 0.92, 0.80)
## people, cars: how much fuller the town is. lights: [first colour, second colour, share of palms wrapped]. banner: what the plane over the bay pulls.
const DAYS := {
	"new_year": {"people": 1.35, "cars": 1.10, "lights": [WHITE, Color(1.0, 0.72, 0.25), 0.8], "banner": ["HAPPY NEW YEAR"]},
	"holidays": {"people": 1.05, "cars": 1.0, "lights": [WARM, WARM, 0.75], "banner": ["HAPPY HOLIDAYS MIAMI", "SEASONS GREETINGS"]},
	"independence": {"people": 1.35, "cars": 1.10, "lights": [Color(1.0, 0.07, 0.05), Color(0.10, 0.22, 1.0), 0.8], "banner": ["HAPPY 4TH OF JULY"]},
	"halloween": {"people": 1.10, "cars": 1.0, "lights": [Color(1.0, 0.30, 0.03), Color(0.50, 0.10, 1.0), 0.35], "banner": ["HAPPY HALLOWEEN"]},
	"pride": {"people": 1.35, "cars": 1.05, "lights": [Color(1.0, 0.12, 0.42), Color(0.10, 0.55, 1.0), 0.6], "banner": ["LOVE IS LOVE"]},
	"deco_weekend": {"people": 1.20, "cars": 1.05, "lights": [Color(0.15, 0.85, 0.80), Color(1.0, 0.25, 0.50), 0.5], "banner": ["WELCOME TO THE BEACH"]},
	"memorial_weekend": {"people": 1.35, "cars": 1.10, "lights": [Color(1.0, 0.07, 0.05), Color(0.10, 0.22, 1.0), 0.4], "banner": ["THANK YOU FOR YOUR SERVICE"]},
	"art_week": {"people": 1.20, "cars": 1.15, "banner": ["ART IS EVERYWHERE"]},
	"spring_break": {"people": 1.30, "cars": 1.05, "banner": ["SPRING BREAK MIAMI", "SEE YOU AT THE BEACH"]},
	"thanksgiving": {"people": 0.80, "cars": 0.75, "banner": ["HAPPY THANKSGIVING"]},
}
const PLAIN := ["SUNSET CRUISE TONIGHT", "FRESH STONE CRAB TODAY", "WILL YOU MARRY ME", "LIVE MUSIC BY THE BAY", "RENT A KAYAK TODAY"]

## Weekday of any date, 0 = Sunday.
static func weekday(y: int, m: int, d: int) -> int: return posmod(floori(_day(y, m, d)) + 4, 7)
static func _day(y: int, m: int, d: int) -> int: return floori(Time.get_unix_time_from_datetime_dict({"year": y, "month": m, "day": d, "hour": 0, "minute": 0, "second": 0}) / 86400.0)
## Day of the month of the n-th such weekday; n = -1: the last one.
static func nth(y: int, m: int, wd: int, n: int) -> int:
	if n > 0: return 1 + posmod(wd - weekday(y, m, 1), 7) + 7 * (n - 1)
	var last: int = 31 if m == 12 else _day(y, m + 1, 1) - _day(y, m, 1); return last - posmod(weekday(y, m, last) - wd, 7)

## Every occasion of this local date and hour, the most special first. A night belongs to the evening it began on, until 3 o'clock.
static func today(unix: float) -> PackedStringArray:
	var d := Time.get_datetime_dict_from_unix_time(int(unix)); var out := PackedStringArray()
	if (d.month == 12 and d.day == 31 and d.hour >= 17) or (d.month == 1 and d.day == 1): out.append("new_year")
	var e := Time.get_datetime_dict_from_unix_time(int(unix) - 3 * 3600); var y: int = e.year; var m: int = e.month; var t := _day(y, m, e.day)
	var within := func(first: int, last: int) -> bool: return t >= first and t <= last
	var thanks := _day(y, 11, nth(y, 11, 4, 4)); var memorial := _day(y, 5, nth(y, 5, 1, -1)); var art := _day(y, 12, nth(y, 12, 5, 1)); var deco := _day(y, 1, nth(y, 1, 5, 2)); var pride := _day(y, 4, nth(y, 4, 5, 2))
	if within.call(_day(y, 7, 3), _day(y, 7, 4)): out.append("independence")
	if t == thanks: out.append("thanksgiving")
	if within.call(_day(y, 10, 24), _day(y, 10, 31)): out.append("halloween")
	if within.call(pride, pride + 2): out.append("pride")
	if within.call(deco, deco + 2): out.append("deco_weekend")
	if within.call(memorial - 2, memorial): out.append("memorial_weekend")
	if within.call(art - 2, art + 2): out.append("art_week")
	if t > thanks and m >= 11 or m == 1 and e.day <= 6: out.append("holidays")      # lights go up the day after Thanksgiving and come down at Epiphany
	if m == 3: out.append("spring_break")
	return out

static func people(days: PackedStringArray) -> float: return DAYS[days[0]].people if not days.is_empty() else 1.0
static func cars(days: PackedStringArray) -> float: return DAYS[days[0]].cars if not days.is_empty() else 1.0
## The first occasion that has lights says their colours: [] when no palm is wrapped.
static func lights(days: PackedStringArray) -> Array:
	for k in days: if DAYS[k].has("lights"): return DAYS[k].lights
	return []
static func banner(days: PackedStringArray, pick: int) -> String:
	var l: Array = DAYS[days[0]].banner if not days.is_empty() and pick % 3 != 0 else PLAIN      # not every plane is there for the day
	return l[posmod(pick / 3, l.size())]
