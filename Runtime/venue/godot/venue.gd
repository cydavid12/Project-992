extends Node3D
## What the earlier app knew, in the live world: the ten-place day, tunnels between places, sound, shops, the collection. Made by main.gd, which calls
## place_ego (the car's pose before use), settle (other cars' poses) and frame (after car and sky are set). See Runtime/venue/API.md.
const Schedule := preload("schedule.gd")
const Zone := preload("zone.gd")
const Journey := preload("journey.gd")
var main: Node3D
var journey: Journey
var settings: Object = null          # core/settings.gd of the running wallpaper; null in captures
var zone: Zone
var day := Schedule.Controller.new()
var monitor := Schedule.Monitor.new()
var plan := {}                       # schedule.gd position() or its short form: place, next, left, why
var states := {}                     # place -> director state, for this run; the wallpaper keeps them on disk
var parts: Array = []                # sound, shops, collection
var _wait := 0.0
var built: Array = []

func _init() -> void: name = "Venue"; zone = Zone.system()

func _ready() -> void:
	journey = Journey.new(); journey.main = main; add_child(journey)
	built = WorldSource.installed(main.opt.text("world-root"))
	for f: String in ["sound", "shops", "landmarks", "collection"]:
		var p := "res://venue/%s.gd" % f
		if ResourceLoader.exists(p) and not main.opt.has("no-" + f): var n: Node = (load(p) as GDScript).new(); n.set("main", main); n.set("venue", self); n.name = f.capitalize(); add_child(n); parts.append(n)

func part(n: String) -> Node: return get_node_or_null(n.capitalize())

## UTC of the Mac, or of --time (civil time, today's zone offset).
func now_utc() -> float:
	var c: float = main.civil_unix(); return c - zone.offset(c - zone.offset(c))

func touring() -> bool: return settings != null or main.opt.has("tour")

func _choose() -> void:
	var want: String = main.opt.text("tour") if main.opt.has("tour") or settings == null else settings.values.place
	if want == "1": want = "auto"
	if want == "trip" and day.mode != "trip": day.trip_start = now_utc()
	day.mode = want

## Once a second: where the clock or the user wants to be, told to the director, and the next place loaded in time.
func _steer() -> void:
	built = WorldSource.installed(main.opt.text("world-root")); if built.is_empty(): return
	_choose(); plan = day.target(now_utc(), zone, built); var core: Object = main.director.get("core")
	if core == null or not "host" in core: return
	if plan.next == main.slug and plan.left < 400.0: plan.place = plan.next; plan.left = INF        # the tunnel was taken a little before the hour
	var elsewhere: bool = plan.place != main.slug
	var goal: String = plan.place if elsewhere else plan.next
	if goal != main.slug and not brings(goal): core.host = {"place": main.slug, "next": main.slug, "left": INF}; return     # no tunnel can bring it: the wallpaper cuts
	core.host = {"place": plan.place, "next": plan.next, "left": plan.left if not elsewhere else 0.0, "portals": journey.usable()}
	if goal == main.slug:
		if journey.act.is_empty(): journey.cancel()
	elif core.leaving or elsewhere or plan.left < 90.0: journey.prepare(goal)

## True while a tunnel can bring the wished place: the wallpaper then leaves the change to the drive. False: change with a cut (first start, long sleep).
func brings(slug: String) -> bool:
	return main.director.get("core") != null and not journey.usable().is_empty() and Journey.Link.have(slug) and Journey.Link.have(main.slug) and not journey.next.get("dead", false)

func due(slug: String) -> void:
	var to: String = journey.act.get("to", main.slug)
	if to != main.slug: journey.swap(to)

func memory(slug: String) -> Dictionary: return settings.state.get(slug, {}) if settings else states.get(slug, {})
func remember(slug: String, state: Dictionary) -> void:
	if settings: settings.state[slug] = state
	else: states[slug] = state
func arrived(slug: String) -> void:
	_wait = 0.0; print("P992 arrived in ", slug, " through a tunnel")
	for p: Node in parts: if p.has_method("arrived"): p.arrived(slug)

func place_ego(e: Dictionary) -> void:
	if main.director.has_signal("place_due") and not main.director.is_connected("place_due", due): main.director.connect("place_due", due)
	journey.place_ego(e)
func settle(t: Dictionary) -> void: journey.settle(t)
func in_passage() -> bool: return journey.x_now < INF

func frame(e: Dictionary, w: Dictionary, delta: float) -> void:
	_wait -= delta
	if _wait <= 0.0 and touring(): _wait = 1.0; _steer()
	for p: Node in parts: p.frame(e, w, delta)       # before the tunnel takes the rain out of w
	journey.frame(e, w, delta)

func _exit_tree() -> void: journey.cancel()
