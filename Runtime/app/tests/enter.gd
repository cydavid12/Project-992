extends SceneTree
## What the main thread does when a real tile of the built city comes and goes, step by step (core/streamer.gd spreads the steps over frames). Each step is done three times and the
## quickest counts, so that a busy machine does not count as work. No picture, no graphics chip: uploads are not in it.
##   godot --headless --path Runtime/app -s tests/enter.gd -- [most=24: tiles, the heaviest first] [lod=0] [say=1: every tile]
var a := {"most": "24", "lod": "0", "root": "user://worlds/miami"}
var best := {}      # step -> file -> ms
func _time(step: String, file: String, f: Callable) -> void:
	var t := Time.get_ticks_usec(); f.call(); var ms := (Time.get_ticks_usec() - t) / 1000.0; var d: Dictionary = best.get_or_add(step, {}); d[file] = minf(d.get(file, INF), ms)
class NoRig extends "res://light/app_rig.gd":
	func _init() -> void: pass
	func _ready() -> void: pass
	func _process(_d: float) -> void: pass
	func _exit_tree() -> void: pass
class StubMain extends Node3D:
	var tiles := Streamer.new(); var origin := PackedFloat64Array([0.0, 0.0, 0.0]); var cam := Camera3D.new(); var rig: Node3D; var resumes := 0
func _init() -> void: _go.call_deferred()
func _go() -> void:
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	var w := WorldSource.new()
	if not FileAccess.file_exists(a.root + "/world.json") or not w._open(a.root): print("enter: no built city here"); quit(2); return
	var all := w._tiles.keys().filter(func(t: Vector2i) -> bool: return w.lods(t).size() > int(a.lod)); all.sort_custom(func(p: Vector2i, q: Vector2i) -> bool: return w.lods(p)[int(a.lod)].bytes > w.lods(q)[int(a.lod)].bytes)
	var plan: Node = load("res://core/shadow_plan.gd").new(); var m := StubMain.new(); plan.main = m; var rig := NoRig.new(); var bridges := BridgeShow.new(); root.add_child(bridges); var nodes := {}
	for t: Vector2i in all.slice(0, int(a.most)):
		var p: String = w._path(t, int(a.lod)); var id := "%d_%d" % [t.x, t.y]; var scene := load(p) as PackedScene
		if scene == null: continue
		for again in 3:
			var h := [null]; _time("0 instantiate", id, func() -> void: h[0] = scene.instantiate())
			var n: Node3D = h[0]; nodes[id] = n.find_children("*", "", true, false).size()
			_time("1 lamps, signals, shaders", id, func() -> void: StreetLights.announce(n); StreetSignals.announce(n); m.tiles._keep_shaders(n))
			_time("2 into the scene", id, func() -> void: root.add_child(n))
			_time("3a bridges", id, func() -> void: bridges.enter(n, t))
			_time("3b light: lamps, neon", id, func() -> void: rig._tile_in(n))
			_time("3c shadow plan", id, func() -> void: plan._tile(n))
			_time("5 hide", id, func() -> void: n.hide())
			_time("6 free", id, func() -> void: n.free())
			rig._new_posts.clear(); plan._feet.clear(); plan._parts.clear(); rig.neon._fronts.clear(); await process_frame
	print("%d tiles, level %s; nodes a tile: %s" % [nodes.size(), a.lod, nodes.values()])
	for k: String in best: var v: Array = best[k].values(); v.sort(); print("%-28s median %.2f ms, worst %.2f ms (tile %s)" % [k, v[v.size() / 2], v[-1], best[k].find_key(v[-1])])
	if a.has("say"): for f: String in nodes: print("%-8s %5d nodes  " % [f, nodes[f]], best.keys().map(func(k: String) -> String: return "%.1f" % best[k][f]))
	quit()
