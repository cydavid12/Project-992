extends SceneTree
## Logic test for REGION exotics: fixed seed, 20000 draws per place.
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _init() -> void:
	var REGION := preload("res://director/traffic_sim.gd").REGION
	var KINDS := preload("res://director/traffic_sim.gd").KINDS
	var rng := RandomNumberGenerator.new()
	rng.seed = 12345
	var exotics := ["exotic_mid", "exotic_gt", "classic"]
	for place: String in REGION.keys():
		var t: Dictionary = REGION[place]
		var exo_total := 0.0
		var exo_count := 0
		for k: String in t.keys():
			var w: float = t[k]
			ok(w > 0.0, place + ": weight > 0 for " + k)
			if k in exotics:
				exo_total += w
				exo_count += 1
		ok(exo_count > 0, place + ": has at least one exotic kind")
		var hits := 0
		for j in 20000:
			var w := PackedFloat32Array()
			for k in t.keys():
				w.append(t[k])
			var i := _pick(rng, w)
			if t.keys()[i] in exotics:
				hits += 1
		ok(hits >= 1, place + ": at least one exotic in 20000 draws")
		ok(hits <= 20000 / 25, place + ": no more than 1 in 25 exotic (" + str(hits) + ")")
		ok(exo_total > 0.0, place + ": exotic weight present")
	for place: String in REGION.keys():
		for k: String in REGION[place].keys():
			ok(KINDS.has(k), place + ": " + k + " known to KINDS")
	ok(share(REGION.miami, exotics) < 0.02, "miami: fewer than 2 in 100 on the move")
	_parked(exotics)
	print("exotics.gd: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func share(t: Dictionary, some: Array) -> float:
	var a := 0.0; var b := 0.0
	for k: String in t: a += t[k]; if k in some: b += t[k]
	return b / a

## Bays at the kerb: rare but there, and the ordinary kinds stay evenly spread.
func _parked(some: Array) -> void:
	var text := FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../cast/godot/parked.gd")); var body := "extends RefCounted\n"      # only the choice: the rest needs the built city
	for l in text.split("\n"): if l.begins_with("const KINDS") or l.begins_with("const RARE"): body += l + "\n"
	var code := GDScript.new(); var from := text.find("static func look("); code.source_code = body + text.substr(from, text.find("\n\n", from) - from) + "\n"
	if from < 0 or code.reload() != OK: ok(false, "parked.gd: look() compiles"); return
	var got := {}
	for i in 40000: var k: String = code.look(hash([i, 2, 992])); got[k] = got.get(k, 0) + 1
	var rare := 0
	for k: String in some: ok(got.get(k, 0) > 80, "parked: some " + k); rare += got.get(k, 0)
	ok(rare < 40000 * 0.027 and rare > 40000 * 0.015, "parked: about 1 in 50 is rare (%d of 40000)" % rare); ok(absf(got.van / 40000.0 - 0.979 / 12.0) < 0.01, "parked: vans as before (%d)" % got.van)

func _pick(r: RandomNumberGenerator, w: PackedFloat32Array) -> int:
	var t := 0.0
	for x in w:
		t += x
	var u := r.randf() * t
	for i in w.size():
		u -= w[i]
		if u <= 0.0 and w[i] > 0.0:
			return i
	return maxi(0, w.size() - 1)
