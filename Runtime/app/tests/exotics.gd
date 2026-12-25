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
	var exotics := ["exotic_mid", "exotic_gt"]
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
		ok(hits <= 20000 / 15, place + ": no more than 1 in 15 exotic (" + str(hits) + ")")
		ok(exo_total > 0.0, place + ": exotic weight present")
	for place: String in REGION.keys():
		for k: String in REGION[place].keys():
			ok(KINDS.has(k), place + ": " + k + " known to KINDS")
	print("exotics.gd: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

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
