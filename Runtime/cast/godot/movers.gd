class_name CastMovers extends Node3D
## Trains, boats, aircraft and flocks that the director moves all the time (movers()): drawn with the recorded actors, reused, only within `reach`.
const LOOK := {"train": "train_metro", "boat": "boat_yacht", "aircraft": "airliner", "birds": "seabird_flock"}
const REACH := {"train": 900.0, "boat": 2200.0, "aircraft": 9000.0, "birds": 520.0}
const KINDS := {"commuter": "train_commuter", "metro": "train_metro", "metromover": "train_metro", "monorail": "train_metro", "freight": "train_freight", "steam": "train_steam", "tram": "tram_ghost", "ferry": "boat_ferry", "speedboat": "boat_speed", "yacht": "boat_yacht", "sail": "boat_yacht", "fishing": "boat_fishing", "ship": "boat_big_ferry", "cargo": "boat_big_ferry", "cruise": "boat_big_ferry", "motorboat": "boat_speed"}
var _on := {}; var _t := 0.0; var trains := CastTrains.new()

func _init() -> void: add_child(trains)

func clear() -> void:
	for a: Array in _on.values(): a[0].queue_free()
	_on = {}; trains.clear()

func step(delta: float, ctx: Dictionary, list: Array) -> void:
	_t += delta; var seen := {}; trains.step(delta, ctx, list)
	for m: Dictionary in list:
		if m.has("cars"): continue        # stands on a built line: trains.gd draws it
		var kind := String(m.get("kind", "")).to_lower(); var name_: String = LOOK.get(m.what, "")
		for k: String in KINDS: if k in kind: name_ = KINDS[k]; break
		if name_ == "" or not CastActor.exists(name_): continue
		var v := Vector2(m.xz.x - ctx.x, m.xz.y - ctx.z)
		if v.length() > REACH[m.what] or v.dot(ctx.fwd) < -180.0 or (m.what == "train" and (float(m.get("raised", 0.0)) < 0.0 or float(m.get("raised", 0.0)) > 0.0 and not m.has("y"))): continue        # raised, but nothing built below it: no train
		seen[m.id] = true
		if not _on.has(m.id):
			if _on.size() > 26: continue
			if not CastActor.ready_to_open(name_): CastActor.prepare(name_); continue
			var a := CastActor.new(); add_child(a); a.open(name_); a.far_level = 300.0; _on[m.id] = [a, float(int(m.id) % 13)]
			if m.what == "boat": var w := CastFx.cloud({"color": Color(0.86, 0.90, 0.92), "size": 1.0 + absf(a.info.box[0][2]) * 0.35, "grow": 3.5, "life": 6.0, "n": 50, "speed": Vector3(0, 0.15, 0.4), "spread": 40.0, "box": Vector3(absf(a.info.box[0][0]) * 0.5, 0.05, 0.4), "alpha": 0.45, "reach": 200.0}); a.add_child(w); w.position = Vector3(0, 0.12, float(a.info.box[1][2]) * 0.9)
		var q: Array = _on[m.id]; var n: CastActor = q[0]; var y: float = ctx.sea if m.what == "boat" else ctx.y + float(m.get("height", 0.0)) if m.what != "train" else float(m.get("y", ctx.y)); n.position = Vector3(m.xz.x - ctx.origin[0], y - ctx.origin[1], m.xz.y - ctx.origin[2]); n.rotation.y = atan2(-m.dir.x, -m.dir.y); n.at(fmod(_t + q[1], maxf(n.seconds, 0.1))); n.set_look("lamp", lerpf(0.2, 1.0, ctx.night))
		if m.what == "birds": n.scale = Vector3.ONE; n.position -= Vector3(m.dir.x, 0, m.dir.y) * (fmod(_t + q[1], n.seconds) / n.seconds - 0.5) * 170.0        # its own way through the flock's circle is taken out
	for k: Variant in _on.keys(): if not seen.has(k): _on[k][0].queue_free(); _on.erase(k)
