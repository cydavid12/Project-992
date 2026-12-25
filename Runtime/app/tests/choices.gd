extends SceneTree
## Logic tests for core/choices.gd: no nodes, no singletons.
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _find_id(list: Array, id: String) -> Dictionary:
	for e in list:
		if e.id == id: return e
	return {}

func _init() -> void:
	var C: RefCounted = load("res://core/choices.gd").new()

	## 1. weather_list: order, enable/why per place.
	var ny := C.weather_list("new-york") as Array
	ok(ny.size() == 8, "8 entries")
	var ids := []
	for e in ny: ids.append(e.id)
	ok(ids == ["auto", "clear", "cloud", "rain", "storm", "fog", "snow", "dust"], "order: auto first")
	ok(ny[0].on == true and ny[0].enabled == true and ny[0].why == "", "auto on, enabled, no why")
	var snow := _find_id(ny, "snow")
	ok(snow.enabled == true and snow.why == "", "NY snow allowed")
	var mi := C.weather_list("miami") as Array
	var mi_snow := _find_id(mi, "snow")
	ok(mi_snow.enabled == false, "Miami snow disabled")
	ok(mi_snow.why == "No snow in Miami", "why message %s" % mi_snow.why)
	var mi_dust := _find_id(mi, "dust")
	ok(mi_dust.enabled == false, "Miami dust disabled")
	ok(mi_dust.why == "No dust in Miami", "dust why %s" % mi_dust.why)
	var dub := C.weather_list("dubai") as Array
	var dub_snow := _find_id(dub, "snow")
	ok(dub_snow.enabled == false and dub_snow.why == "No snow in Dubai", "Dubai snow %s" % dub_snow.why)
	var dub_dust := _find_id(dub, "dust")
	ok(dub_dust.enabled == true, "Dubai dust allowed")
	var noc := C.weather_list("nocturne") as Array
	var noc_clear := _find_id(noc, "clear")
	ok(noc_clear.enabled == true and noc_clear.on == false, "Nocturne clear allowed not on")
	ok(noc[0].enabled == true and noc[0].on == true, "Nocturne auto on when wish auto")

	## 2/3. wish survives place change; effective and note.
	C.choose("snow")
	ok(C.effective("new-york") == "snow", "wish kept for NY")
	ok(C.note("new-york") == "", "no note when allowed")
	ok(C.effective("miami") == "auto", "miami falls back to auto")
	var mn := C.note("miami") as String
	ok(mn == "No snow in Miami", "note explains %s" % mn)
	ok(mn.length() <= 60, "note under 60 chars")
	C.choose("dust")
	ok(C.effective("dubai") == "dust", "dubai dust effective")
	ok(C.effective("miami") == "auto", "miami dust not allowed auto")
	ok(C.note("miami") == "No dust in Miami", "dust note")
	ok(C.note("dubai") == "", "no note for dubai dust")
	ok(C.effective("nocturne") == "auto", "nocturne no dust -> auto")
	ok(C.note("nocturne") == "No dust in Nocturne", "nocturne dust note")

	## step over installed places wrapping.
	ok(C.step(["a", "b", "c"], "a", 1) == "b", "next")
	ok(C.step(["a", "b", "c"], "c", 1) == "a", "wrap next")
	ok(C.step(["a", "b", "c"], "a", -1) == "c", "prev wrap")
	ok(C.step(["a", "b", "c"], "b", -1) == "a", "prev")
	ok(C.step(["a", "b", "c"], "zzz", 1) == "zzz", "unknown stays")

	## request_step accumulation and due.
	C.request_step(1, 100)
	ok(C.due(200) == 0, "0 before deadline")
	C.request_step(1, 250)
	C.request_step(1, 300)
	ok(C.due(400) == 0, "still 0 before 450 ms deadline")
	ok(C.due(500) == 3, "summed steps once after deadline")
	ok(C.due(600) == 0, "consumed once -> 0")
	## opposite clicks cancel (deadline 450 ms)
	C.request_step(1, 100)
	C.request_step(-1, 200)
	C.request_step(-1, 300)
	ok(C.due(500) == -1, "opposites cancel")
	## gap resets
	C.request_step(1, 600)
	ok(C.due(1000) == 1, "gap resets then due returns")
	C.request_step(1, 1100)
	ok(C.due(1500) == 1, "second click its own sum")

	## 4. manual and headline.
	ok(C.manual("miami", "rain") == true, "manual miami rain ok")
	ok(C.manual("miami", "snow") == false, "manual miami snow not ok")
	ok(C.headline("Miami", "Light rain", "14:32", true) == "Miami · Light rain · 14:32 · chosen by you", "headline manual")
	ok(C.headline("Miami", "Light rain", "14:32", false) == "Miami · Light rain · 14:32", "headline auto")

	## follow_clock clears choices.
	C.follow_clock()
	ok(C.effective("new-york") == "auto", "follow clock resets wish")
	## pending
	C.pending("loading places")
	ok(C.pending_text() == "loading places", "pending text")
	C.settled()
	ok(C.pending_text() == "", "settled clears")

	## 6. to_dict / from_dict.
	C.choose("storm")
	C.manual("tokyo", "snow")
	C.pending("synced")
	var d := C.to_dict() as Dictionary
	ok(d.has("wish") and d["wish"] == "storm", "dict wish")
	ok(d.has("manual_place") and d["manual_place"] == "tokyo", "dict manual place")
	ok(d.has("manual_weather") and d["manual_weather"] == "snow", "dict manual weather")
	ok(d.has("pending") and d["pending"] == "synced", "dict pending")
	var C2: RefCounted = load("res://core/choices.gd").new()
	C2.from_dict(d)
	ok(C2.effective("tokyo") == "storm", "restored wish effective")
	ok(C2.note("tokyo") == "", "restored no note")
	ok(C2.pending_text() == "synced", "restored pending")
	## ignore wrong types and unknown values.
	var C3: RefCounted = load("res://core/choices.gd").new()
	C3.from_dict({"wish": 123, "manual_place": [], "manual_weather": true, "pending": {}, "bogus": "x"})
	ok(C3.effective("miami") == "auto", "wrong types ignored -> auto")
	ok(C3.pending_text() == "", "wrong pending type ignored")

	print("choices tests: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)
