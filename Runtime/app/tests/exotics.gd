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
	var exotics := ["exotic_mid", "exotic_gt", "exotic_open", "classic", "offroad", "limo"]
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
	_miami(KINDS, REGION.miami)
	print("exotics.gd: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

## True rarity: one in thirty on the move, one in 25 at the kerb of Ocean Drive, one in 100 elsewhere, next to none in Wynwood by day; both traffic versions agree.
func _miami(kinds: Dictionary, table: Dictionary) -> void:
	var Rare := preload("res://director/rare.gd"); var Next := preload("res://director/traffic_sim_next.gd"); var all := 0.0; var rare := 0.0; var rest := 0.0
	for k: String in table: all += table[k]; if Rare.KINDS.has(k): rare += table[k]
	rest = all - rare; ok(absf(rare / all - Rare.MOVING) < 0.002, "miami: 1 in %.1f on the move" % (all / rare)); var want := Rare.weights(rest)
	for k: String in Rare.KINDS:
		var q: Array = Rare.KINDS[k]; ok(absf(table.get(k, 0.0) - want[k]) < 0.05, "miami: share of %s %.2f, wanted %.2f" % [k, table.get(k, 0.0), want[k]])
		for sizes: Dictionary in [kinds, Next.KINDS]: ok(sizes.has(k) and sizes[k][0] == q[0] and sizes[k][1] == q[1] and sizes[k][2] == q[2], k + ": same numbers in both versions")
		ok(FileAccess.file_exists("res://vehicle/traffic/%s.tscn" % k) or not DirAccess.dir_exists_absolute("res://vehicle/traffic"), k + ": has a scene")
	for q: Array in [["ocean", 13.5, 23.5, 26.5], ["ocean", 22.5, 23.5, 26.5], ["collins", 13.5, 90.0, 111.0], ["wynwood", 13.5, 300.0, 900.0], ["wynwood", 22.5, 90.0, 111.0], ["other", 13.5, 90.0, 111.0]]:
		var r := RandomNumberGenerator.new(); r.seed = 4711; var got := {}; var hits := 0
		for i in 60000: var k: String = Rare.parked(q[0], q[1], r.randf(), r.randf()); if k != "": hits += 1; got[k] = got.get(k, 0) + 1
		var one := 60000.0 / maxf(hits, 1.0); ok(one > q[2] and one < q[3], "%s at %.1f: one parked car in %.0f is rare" % [q[0], q[1], one]); ok(not got.has("limo"), "no limousine in a bay")
		if q[0] == "ocean": ok(got.classic > got.exotic_mid and got.classic > got.exotic_open, "the open cruiser is the commonest on Ocean Drive")
	ok(Rare.times("wynwood", 13.0) < 0.1 and Rare.times("ocean", 13.0) > 1.0, "moving ones by street"); Rare.on = false; ok(Rare.parked("ocean", 13.0, 0.0, 0.5) == "" and Rare.times("ocean", 13.0) == 0.0, "the switch"); Rare.on = true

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
