extends SceneTree
## Where main-thread time goes while streaming: worst and mean milliseconds of each streamer step over 6000 frames. Run it alone.
func _init() -> void:
	var t := Streamer.new(); root.add_child(t); t.radius = 1900.0; t.start(StandinWorld.new()); var d: Node = load("res://standin/director.gd").new(); d.setup({"seed": 0})
	var s := {"director": [0.0, 0.0], "route": [0.0, 0.0], "plan": [0.0, 0.0], "collect": [0.0, 0.0], "rebase": [0.0, 0.0]}
	var clock := func(k: String, f: Callable) -> void:
		var a := Time.get_ticks_usec(); f.call(); var ms := (Time.get_ticks_usec() - a) / 1000.0; s[k][0] = maxf(s[k][0], ms); s[k][1] += ms / 6000.0
	t.update(d.ego().x, 0.0, d.route_ahead(1200.0, 96.0), true)
	for i in 6000:
		clock.call("director", func() -> void: d.step(1.0 / 30.0, {}))
		var e: Dictionary = d.ego(); var r := [null]
		clock.call("route", func() -> void: r[0] = d.route_ahead(1200.0, 96.0))
		if i % 6 == 0: clock.call("plan", func() -> void: t._plan(e.x, e.z, r[0]))
		clock.call("collect", func() -> void: t._collect(1))
		if i % 2000 == 1999: clock.call("rebase", func() -> void: t.rebase(PackedFloat64Array([0.0, 0.0, snappedf(e.z, 256.0)])))
		OS.delay_usec(200)
	for k: String in s: print("%-9s worst %.2f ms  mean %.3f ms" % [k, s[k][0], s[k][1]])
	while not t.jobs.is_empty(): t._collect(8); OS.delay_msec(1)
	d.free(); t.free(); quit()
