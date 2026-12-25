extends SceneTree
## Records what the app would play during a real-time drive through a tunnel: --out=/abs/x.wav --road="Collins Avenue" [--seconds=40]. No device needed.
func _init() -> void: run.call_deferred()
func run() -> void:
	var main: Node3D = load("res://main.tscn").instantiate(); root.add_child(main); main.set_process(false); var o: Options = main.opt
	var cap := AudioEffectCapture.new(); cap.buffer_length = 4.0; AudioServer.add_bus_effect(0, cap); var g: Object = main.director.core.graph; var goal := -1; var start := -1
	for e: int in g.portals_out: if g.names[g.edge_name[e]] == o.text("road", "Collins Avenue"): goal = e
	for l in g.nl:
		for c in range(g.lane_conn0[l], g.lane_conn0[l + 1]): if g.lane_edge[g.conn_to[c]] == goal: start = g.lane_edge[l]
	var st: Dictionary = main.director.save_state(); st.edge = start; st.s = 6.0; main.director.load_state(st); var core: Object = main.director.core; core.leaving = true; core.sim.route = PackedInt32Array([start, goal]); core.sim.ridx = 0
	main._rebase(main.director.ego(), true); main.cam.cut(); main._frame(0.0, true)
	var data := PackedFloat32Array(); var t0 := Time.get_ticks_usec(); var last := t0; var rows := PackedStringArray(); var tick := 0; var most := 0.0
	while (last - t0) / 1e6 < o.num("seconds", 40.0):
		await process_frame; var now := Time.get_ticks_usec(); if now - last < 30000: OS.delay_usec(2000); continue
		main._frame((now - last) / 1e6, false); last = now; var v := cap.get_buffer(cap.get_frames_available())
		var i := data.size(); data.resize(i + v.size() * 2)
		for q in v: data[i] = q.x; data[i + 1] = q.y; i += 2
		tick += 1
		if tick % 45 == 0: var s: Dictionary = main.venue.part("sound").scene; rows.append("%5.1f s  v %4.1f  rpm %4.0f  load %.2f  tunnel %.2f  voices %d" % [(now - t0) / 1e6, s.speed, s.rpm, s.load, s.tunnel, s.voices])
	print("\n".join(rows)); var b := PackedByteArray(); b.resize(data.size() * 2)
	for i in data.size(): b.encode_s16(i * 2, clampi(roundi(data[i] * 32767.0), -32768, 32767))
	var w := AudioStreamWAV.new(); w.format = AudioStreamWAV.FORMAT_16_BITS; w.stereo = true; w.mix_rate = int(AudioServer.get_mix_rate()); w.data = b; w.save_to_wav(o.text("out")); print("dropped ", cap.get_discarded_frames(), " frames, rate ", w.mix_rate, " seconds ", data.size() / 2.0 / w.mix_rate); quit()
