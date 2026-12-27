extends "res://tests/events_play.gd"
## Every event and every car once, for core/programs.json: see tests/programs_list.gd. Takes the arguments of events_play.gd (--part=1/4, --only=...).
## Each event only until everything it brings has stood in the scene for some seconds.
var P := Programs.new(); var found := {}; var _t := 0
func frame(dt := STEP) -> void:
	super.frame(dt); _t += 1
	if _t % 8 == 0: P.of_tree(root, found)
func one(id: String) -> void:
	start(id, 0.5); var places := spots(id)
	for km: float in places.slice(0, 3):
		start(id, km); for i in 45: frame()
		var ev: CastEvents = cast.events; ev.missed.clear(); var x: Dictionary = m.director.core.events.play(id, m.director.core.local); if x.is_empty(): break
		var t := 0.0; var on := 0.0
		while t < 90.0 and on < 12.0:
			if int(t / STEP) % 10 == 0: await process_frame
			frame(); t += STEP; if ev._on.values().any(func(q: Dictionary) -> bool: return q.id == id): on += STEP
			elif on > 0.0 or ev.missed.has(id): break
		if on > 0.0: P.of_tree(root, found); print("seen %s, %d pairs" % [id, found.size()]); return
	print("NOT SEEN ", id)
func _finalize() -> void:
	var have := {}; for q: Array in P.open(): for c: Array in Programs.covers(q): have[Programs.key(c)] = c
	var n := have.size(); for k: String in found: if not have.has(k): have[k] = found[k][0]; print("  new: ", k.left(150))
	print("P992 programs: %d pairs known, %d new" % [n, have.size() - n]); Programs.save(have, Programs.LIST)
