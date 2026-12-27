class_name CastEvents extends Node3D
## Plays the director's announced moments. SCENES says how each id looks and where it may stand; what finds no fitting place (no water in view, no straight road, no lane) is dropped
## and counted in `missed`, never forced. World positions are 64-bit [x, y, z]. One scene of each id at a time; everything is taken away behind the car.
# at: water, sky, far (on the horizon), road (straight stretch ahead), lane (oncoming lane), walk (pavement), ledge (roof edge), route (over the street)
const SCENES := {
	"supercar_pass": {"do": "car", "cars": ["exotic"], "way": "pass"}, "supercar_falls_behind": {"do": "car", "cars": ["exotic"], "way": "behind"}, "supercar_convoy": {"do": "car", "cars": ["exotic", "exotic", "exotic"], "way": "pass"}, "supercar_parade": {"do": "car", "cars": ["exotic", "exotic", "exotic", "exotic", "exotic"], "way": "pass"},
	"classic_racer": {"do": "car", "cars": ["classic"], "way": "oncoming"}, "classic_roadster": {"do": "car", "cars": ["cruiser"], "way": "oncoming"}, "vintage_line": {"do": "car", "cars": ["cruiser", "classic", "cruiser"], "way": "oncoming"}, "gold_supercar": {"do": "car", "cars": ["wedge"], "way": "pass", "paint": [0.55, 0.33, 0.07, 1.0]}, "convertible_alongside": {"do": "car", "cars": ["roadster"], "way": "pace"},
	"black_car": {"do": "car", "cars": ["suv_large"], "way": "oncoming", "paint": [0.004, 0.004, 0.005, 0.2]}, "black_car_again": {"do": "car", "cars": ["suv_large"], "way": "oncoming", "paint": [0.004, 0.004, 0.005, 0.2]}, "headlamp_flash": {"do": "car", "cars": ["exotic"], "way": "oncoming", "flash": true}, "cab_crosses": {"do": "car", "cars": ["taxi_yellow"], "way": "oncoming"},
	"police_passes_on_call": {"do": "car", "cars": ["suv"], "way": "pass", "looks": [POLICE]}, "motorcyclist": {"do": "car", "cars": ["motorcycle"], "way": "pass", "paint": [0.01, 0.01, 0.012, 0.3]}, "light_trail_rider": {"do": "car", "cars": ["motorcycle"], "way": "pass", "trail": true}, "scooters": {"do": "car", "cars": ["scooter", "scooter"], "way": "oncoming"},
	"ski_bus": {"do": "car", "cars": ["ski_bus"], "way": "oncoming"}, "snowplough": {"do": "car", "cars": ["snowplough"], "way": "oncoming"},
	"junction_bump": {"do": "wreck", "story": "rear|touch"}, "load_shed": {"do": "wreck", "story": "shed"}, "lemon_truck": {"do": "crash", "a": "spill_lemons", "at": "lane"}, "supercar_spin": {"do": "wreck", "story": "spin"}, "hydrant_jet": {"do": "crash", "a": "hydrant", "at": "lane", "water": true}, "snowbank_slide": {"do": "crash", "a": "snowbank", "at": "lane"}, "recovery_truck": {"do": "wreck", "story": "rear", "after": true},
	"dolphins": {"do": "sea", "a": "dolphins", "most": 260}, "dolphins_bay": {"do": "sea", "a": "dolphins", "most": 400}, "two_whales": {"do": "sea", "a": "two_whales", "most": 900}, "orca_pod": {"do": "sea", "a": "orca_pod", "most": 700},
	"speedboat": {"do": "boat", "a": "boat_speed", "v": 15.0}, "airboat": {"do": "boat", "a": "airboat", "v": 14.0}, "ferry": {"do": "boat", "a": "boat_ferry", "v": 7.0}, "distant_ferry": {"do": "boat", "a": "boat_big_ferry", "v": 9.0}, "fishing_boat": {"do": "boat", "a": "boat_fishing", "v": 4.0}, "sailboats": {"do": "boat", "a": "boat_yacht", "v": 3.0, "n": 3}, "longship": {"do": "boat", "a": "boat_longship", "v": 3.5}, "boat_aground": {"do": "boat", "a": "boat_speed", "v": 0.0, "shore": true},
	"seaplane": {"do": "fly", "a": "seaplane", "v": 42.0, "h": 90.0}, "seaplane_lands": {"do": "fly", "a": "seaplane", "v": 33.0, "h": 40.0, "sink": 1.6}, "helicopter_rooftops": {"do": "fly", "a": "helicopter", "v": 28.0, "h": 110.0}, "avalanche_helicopter": {"do": "fly", "a": "helicopter", "v": 24.0, "h": 180.0}, "airship": {"do": "fly", "a": "airship", "v": 9.0, "h": 190.0}, "aircraft_lights": {"do": "fly", "a": "airliner", "v": 95.0, "h": 900.0}, "aircraft_low": {"do": "fly", "a": "airliner", "v": 80.0, "h": 380.0},
	"hot_air_balloon": {"do": "fly", "a": "balloon", "v": 2.5, "h": 170.0, "drift": true}, "balloons": {"do": "fly", "a": "balloon", "v": 2.0, "h": 200.0, "drift": true, "n": 5}, "delivery_drones": {"do": "fly", "a": "drone", "v": 11.0, "h": 24.0, "n": 5, "gap": 5.0},
	"bird_flock": {"do": "pass", "a": "seabird_flock", "h": 11.0, "most": 75}, "seabirds": {"do": "pass", "a": "seabird_flock", "h": 10.0, "most": 75}, "elysium_birds": {"do": "pass", "a": "seabird_flock", "h": 30.0}, "bats_moon": {"do": "pass", "a": "bats", "h": 11.0, "most": 70}, "falcon": {"do": "pass", "a": "falcon", "h": 1.0, "along": true}, "pigeons_burst": {"do": "pass", "a": "pigeon_flock", "at": "walk", "h": 0.2},
	"dragon": {"do": "pass", "a": "dragon", "h": 55.0, "most": 420}, "giant_glider": {"do": "pass", "a": "giant_glider", "h": 58.0, "most": 420}, "wingsuit": {"do": "pass", "a": "wingsuit", "h": 200.0, "most": 420}, "gliding_hero": {"do": "pass", "a": "glide_partner", "h": 31.0, "along": true, "most": 90, "tall": 16.0}, "cape_partner": {"do": "pass", "a": "glide_partner", "h": 31.0, "along": true, "most": 90, "tall": 16.0},
	"acrobat_lines": {"do": "pass", "a": "acrobat", "h": 20.5, "along": true, "most": 100, "tall": 18.0}, "acrobat_silhouette": {"do": "ledge", "a": "ledge_watcher"}, "ledge_figure": {"do": "ledge", "a": "ledge_watcher"}, "gargoyle_figure": {"do": "ledge", "a": "ledge_watcher"},
	"hologram_fish": {"do": "pass", "a": "holo_fish", "h": 13.0, "holo": true, "most": 90, "along": true}, "skyline_shadow": {"do": "stand", "a": "skyline_colossus", "face": true}, "robot_statue_eyes": {"do": "stand", "a": "robot_statue", "face": true}, "troll_rock": {"do": "stand", "a": "rock_giant", "face": true, "most": 420}, "camels_dune": {"do": "stand", "a": "camels", "most": 420}, "reindeer_shore": {"do": "stand", "a": "reindeer", "most": 200}, "ice_hotel_glow": {"do": "stand", "a": "ice_hotel", "face": true, "most": 420}, "clock_strikes": {"do": "stand", "a": "clock_tower", "face": true, "most": 420},
	"new_year_fireworks": {"do": "sky", "f": "fireworks"}, "wedding_fireworks": {"do": "sky", "f": "fireworks"}, "drone_show": {"do": "sky", "f": "drones"}, "searchlight": {"do": "sky", "f": "beam"}, "signal_light_clouds": {"do": "sky", "f": "beam"}, "meteor": {"do": "sky", "f": "meteor"}, "fireball": {"do": "sky", "f": "meteor", "big": true}, "meteor_shower": {"do": "sky", "f": "meteor", "many": true}, "rocket_launch": {"do": "sky", "f": "rocket"}, "heat_lightning": {"do": "sky", "f": "lightning"}, "tower_lightning": {"do": "sky", "f": "lightning"},
	"steam_burst": {"do": "steam"}, "geyser": {"do": "geyser"}, "petals": {"do": "petals"}, "holiday_lights": {"do": "strings"}, "halloween_lights": {"do": "strings", "warm": true},
	"villain_chase": {"do": "cross", "a": "villain_chase", "lit": true}, "police_side_street": {"do": "cross", "car": "suv", "siren": true, "paint": [0.55, 0.55, 0.55, 0.0], "v": 19.0}, "ghost_tram": {"do": "rail", "a": "tram_ghost", "v": 7.0}, "lowrider": {"do": "car", "cars": ["sedan"], "way": "oncoming", "hop": true, "paint": [0.10, 0.012, 0.07, 0.7]},
	"train_passes": {"do": "mover"}, "metro": {"do": "mover"}, "freight_train": {"do": "mover"}, "steam_train": {"do": "mover"},
	"hikers": {"do": "folk", "n": 5, "side": 6.0, "hike": true}, "umbrellas_cross": {"do": "folk", "n": 12, "side": 5.0, "umb": true}, "ticker_parade": {"do": "folk", "n": 48, "side": -3.6, "rows": 3, "confetti": true, "road": true}, "lantern_procession": {"do": "folk", "n": 34, "side": 6.0, "rows": 2, "lamps": true},
	"flamingos": {"do": "pass", "a": "seabird_flock", "h": 15.0, "most": 95, "wash": [1.0, 0.42, 0.40], "scale": 2.2}, "jet_wing": {"do": "pass", "a": "wingsuit", "h": 190.0, "most": 420, "smoke": true},
	"floating_temple": {"do": "hover", "a": "floating_temple", "up": 0.17}, "floating_island": {"do": "hover", "a": "floating_temple", "up": 0.13}, "second_moon": {"do": "sky", "f": "moon"}, "partial_rainbow": {"do": "sky", "f": "rainbow", "day": true}, "steam_rainbow": {"do": "sky", "f": "rainbow", "day": true, "steam": true},
	"waterspout": {"do": "bank", "size": 260.0, "n": 46, "column": true, "tone": [0.42, 0.45, 0.48]}, "sand_wall": {"do": "bank", "size": 1500.0, "n": 40, "wide": 7000.0, "tone": [0.62, 0.44, 0.26]}, "powder_slide": {"do": "bank", "size": 120.0, "n": 46, "slide": true, "tone": [0.92, 0.94, 0.97]}, "fissure_glow": {"do": "sky", "f": "glow"}, "lava_river": {"do": "sky", "f": "glow"}, "sun_shaft": {"do": "sky", "f": "shaft", "day": true}, "smoke_trail": {"do": "sky", "f": "trail", "day": true},
	"fountain_show": {"do": "fountain"},
	"running_horses": {"do": "run", "a": "horses"}, "ibex": {"do": "stand", "a": "ibex", "most": 160}, "gondola": {"do": "cable"}, "glacier_calves": {"do": "stand", "a": "glacier", "face": true, "most": 2500, "least": 700}, "elevated_sparks": {"do": "sparks"},
	"neon_wave": {"do": "neon", "wave": true}, "neon_flicker": {"do": "neon", "flicker": true}, "drift_coupe_idles": {"do": "meet", "n": 1}, "drift_meet": {"do": "meet", "n": 5}, "cab_gridlock_parts": {"do": "queue"},
	"aurora_surge": {"do": "sky", "f": "aurora"}, "aurora_corona": {"do": "sky", "f": "aurora", "crown": true}, "alpenglow": {"do": "sky", "f": "alpen", "day": true}, "whale_cloud": {"do": "whale"}, "forest_pulse": {"do": "pulse"}, "ice_climbers": {"do": "climb"},
	"wind_lifted_fall": {"do": "fall"}, "upward_fall": {"do": "fall", "up": true},
	# Miami's own (26 December). looks: one entry per car: paint, siren, livery
	"hypercar_oncoming": {"do": "car", "cars": ["hyper"], "way": "oncoming"}, "scooters_beach": {"do": "car", "cars": ["scooter", "scooter"], "way": "oncoming"}, "riders_pass": {"do": "car", "cars": ["motorcycle", "motorcycle", "motorcycle", "motorcycle"], "way": "pass", "gap": 9.0, "stagger": 0.55}, "roadster_pair": {"do": "car", "cars": ["roadster", "roadster"], "way": "pace"},
	"classic_cruise": {"do": "car", "cars": ["cruiser", "cruiser", "cruiser"], "way": "oncoming"}, "police_oncoming": {"do": "car", "cars": ["suv"], "way": "oncoming", "v": 21.0, "looks": [POLICE]}, "ambulance_passes": {"do": "car", "cars": ["van"], "way": "pass", "looks": [{"paint": [0.62, 0.62, 0.60, 0.0], "siren": true}]},
	"motorcade": {"do": "car", "cars": ["suv", "suv_large", "suv_large", "suv_large", "suv"], "way": "oncoming", "v": 17.0, "looks": [POLICE, BLACK, BLACK, BLACK, POLICE]}, "police_crosses": {"do": "cross", "car": "suv", "looks": [POLICE], "v": 19.0}, "car_meet": {"do": "meet", "n": 4},
	"yacht_passes": {"do": "boat", "a": "boat_yacht", "v": 4.0}, "powerboats": {"do": "boat", "a": "boat_speed", "v": 21.0, "n": 3}, "fishing_boat_home": {"do": "boat", "a": "boat_fishing", "v": 4.6},
	"helicopter_bay": {"do": "fly", "a": "helicopter", "v": 34.0, "h": 95.0}, "helicopter_light": {"do": "fly", "a": "helicopter", "v": 13.0, "h": 85.0, "light": true}, "airship_bay": {"do": "fly", "a": "airship", "v": 11.0, "h": 170.0},
	"fireworks_bay": {"do": "sky", "f": "fireworks"}, "drone_show_bay": {"do": "sky", "f": "drones"}, "birthday_drones": {"do": "sky", "f": "drones", "wish": true}, "searchlights": {"do": "sky", "f": "beam"}, "blossom_drift": {"do": "petals"},
	"supercars_oncoming": {"do": "car", "cars": ["wedge", "gt"], "way": "oncoming"}, "supercar_pair": {"do": "car", "cars": ["hyper", "roadster"], "way": "pass"}, "underglow_pass": {"do": "car", "cars": ["classic", "gt"], "way": "pass", "looks": [{"paint": [0.012, 0.006, 0.03, 0.6], "glow": [0.55, 0.08, 1.0]}, {"paint": [0.01, 0.01, 0.012, 0.5], "glow": [0.05, 0.65, 1.0]}]},
	"bike_flies_by": {"do": "car", "cars": ["motorcycle"], "way": "pass", "rush": 7.0}, "night_race": {"do": "car", "cars": ["wedge", "hyper"], "way": "pass", "rush": 8.0, "gap": 11.0}, "police_chase": {"do": "car", "cars": ["gt", "suv"], "way": "pass", "rush": 7.0, "gap": 34.0, "looks": [{}, POLICE]}, "pigeons_up": {"do": "pass", "a": "pigeon_flock", "at": "walk", "h": 0.2},
	"cyclists_pack": {"do": "ride", "n": 6}, "banner_plane": {"do": "fly", "a": "seaplane", "v": 24.0, "h": 75.0, "banner": true}, "jet_low": {"do": "fly", "a": "airliner", "v": 82.0, "h": 300.0},
}
const POLICE := {"paint": [0.010, 0.011, 0.013, 0.1], "siren": true, "livery": true}
const BLACK := {"paint": [0.004, 0.004, 0.005, 0.2]}
const BANNERS := ["SUNSET CRUISE AT SEVEN", "MARRY ME ANA", "BEACH SOCCER SUNDAY", "HAPPY HOUR TILL EIGHT", "WELCOME HOME LUCIA"]
var missed := {}; var played := {}
var also: Array = []                   # small ones of life.gd, for the next frame's guests
var street: CastStreet                 # its cars at the kerb and on the hard shoulder are in the way of an accident (crash.gd), and the other way round
var guests: Array = []                 # for the director: our vehicles and wrecks
var _on := {}                          # event key -> scene
var _done := {}
var _water := {}; var _ledges := PackedVector3Array(); var _roofs := {}; var _walks := {}; var _ledge_a := PackedFloat32Array(); var _walk := PackedVector3Array()
var _trail := PackedVector3Array()     # where the Porsche has been, newest last, 2 m apart
var _ahead := PackedVector3Array(); var _skip := 0
var ctx := {}
var parked: CastParked
var people: CastPeople
var _pending := {}                     # announced, still looking for its place: key -> [event, until]
var _line := PackedVector2Array()      # the Porsche's set path, every 5 m, and where on it the car is
var at_m := -1.0
## Seconds an event may look for its place. The director only announces what `can` says fits here, so a longer wait would only play it somewhere it was not meant for; after that it hears `failed`.
const PATIENCE := {"car": 60.0, "pass": 60.0, "crash": 130.0, "folk": 90.0, "sea": 60.0, "boat": 45.0, "ride": 60.0, "cross": 60.0, "ledge": 120.0, "meet": 60.0}
## Metres along the set path where an event belongs, where the kind of stretch alone (NEEDS) does not say it. Below zero: metres before its end, so that they stay in place when the drive grows in the middle.
const SPOTS := {
	"miami": {},                        # by the kind of street, not by metres: WHERE
	"new-york": {"acrobat_lines": [[300, 3800], [24500, 30075]], "cape_partner": [[300, 3800], [24500, 30075]], "ledge_figure": [[300, 9000], [24500, 33000]], "ticker_parade": [[600, 3800], [7500, 10200]]},
}

func _init() -> void: add_to_group("event_player"); add_to_group("sounding")

## What stands in the picture now: [{id, t0}]. For the collection and the sound.
func showing() -> Array:
	var cam := get_viewport().get_camera_3d(); var out := []
	if cam == null: return out
	for s: Dictionary in _on.values():
		if s.do == "mover" or s.do == "strings" and (ctx.night < 0.05 or s.homes.is_empty()): continue
		if s.do in ["sky", "petals", "strings"]: out.append({"id": s.id, "t0": s.e.first}); continue
		var at: Array = s.nodes.filter(func(n: Node) -> bool: return n is Node3D and n.is_visible_in_tree() and cam.is_position_in_frustum((n as Node3D).global_position))
		if not at.is_empty() or s.do in ["pass", "crash"] and along(s.p) > 0.0: out.append({"id": s.id, "t0": s.e.first})
	return out

## For the sound (venue/sound.gd): everything of ours with an engine or a siren: [key, place in world metres, kind, siren, event id]. And what bangs in this picture: [sound, gain, place].
const LEADS := {"motorcade": [0]}          # of several patrol cars only these have the siren on
const BANGS := {"merge_touch": [[1.73, "crash_metal", 0.5]], "spin_wet": [[0.75, "tyre_screech", 0.45], [3.04, "crash_metal", 0.6]]}      # seconds of the contacts in World/incidents.py
var bangs: Array = []
func _struck(place: Vector3, change: float, _kind: String) -> void: bangs.append(["crash_metal", clampf(change / 6.0, 0.15, 1.3), place + Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2])])
func heard() -> Array:
	var out := []; if ctx.is_empty(): return out
	var o := Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2])
	for s: Dictionary in _on.values():
		match s.do:
			"car":
				var k := 0; for c: Dictionary in s.cars: out.append([(c.n as Node).get_instance_id(), (c.n as Node3D).position + o, SCENES[s.id].cars[k], bool(c.look.get("siren", false)) and (not LEADS.has(s.id) or k in LEADS[s.id]), s.id]); k += 1
			"cross": if s.get("car") is Node3D: out.append([(s.car as Node).get_instance_id(), (s.car as Node3D).position + o, SCENES[s.id].get("car", "suv"), true, s.id])
			"wreck":                                                      # accidents worked out live (crash.gd): its bodies slide and strike
				var c: Object = s.get("scene")
				if c and c.has_signal("struck") and not c.is_connected("struck", _struck): c.connect("struck", _struck)
				if c and c.get("plan") != null and float(c.get("t")) > 0.0:
					for i: int in c.cars.size():
						var q: Variant = c.plan.at(i, c.t)
						if q is Array or q is PackedFloat32Array or q is PackedFloat64Array: if q.size() > 9 and maxf(q[8], q[9]) > 2.5 and ctx.wetness < 0.4: out.append(["skid%d" % (c.cars[i] as Node).get_instance_id(), (c.cars[i] as Node3D).global_position + o, "skid", false, s.id])
			"meet": for c: Array in s.cars: out.append([(c[0] as Node).get_instance_id(), c[1], "exotic", false, s.id])
			"boat": if float(s.v) > 0.0: for b: Array in s.boats: out.append([(b[0] as Node).get_instance_id(), b[1], s.a, false, s.id])
			"fly": if not s.get("drift", false): for q: Array in s.fleet: out.append([(q[0] as Node).get_instance_id(), q[1], s.a, false, s.id])
	return out

func open(dir: String) -> void:
	for k: String in _on.keys(): _end(k)
	_called = 0.0; _done = {}; _pending = {}; _line = []; _height = []; at_m = -1.0; _trail = []; _water = {}; _ledges = []; var d := CastStore.read(dir.path_join("cast.p9ca"))
	if d.is_empty(): return
	var w: PackedFloat32Array = d.get("water_xz", PackedFloat32Array())
	for i in w.size() / 2: _water[Vector2i(floori(w[i * 2] / 60.0), floori(w[i * 2 + 1] / 60.0))] = Vector2(w[i * 2], w[i * 2 + 1])
	if d.has("ledge_p"): _ledges = CastStore.vec3(d.ledge_p); _ledge_a = d.ledge_a
	_roofs = {}; for i in _ledges.size(): _roofs.get_or_add(Vector2i(floori(_ledges[i].x / 128.0), floori(_ledges[i].z / 128.0)), PackedInt32Array()).append(i)
	_walk = CastStore.vec3(d.spot_p); _walks = {}; for i in range(0, _walk.size(), 3): _walks.get_or_add(Vector2i(floori(_walk[i].x / 128.0), floori(_walk[i].z / 128.0)), PackedInt32Array()).append(i)

var _plan: Object = null                # the director's world_events.gd: asks `can`, hears `failed`

## For the director, before it announces anything: is there a scene, its model, and the right stretch of street within the next 200 m?
func can(id: String) -> bool:
	if ctx.is_empty(): return true
	var s: Dictionary = SCENES.get(id, {"do": "none"})
	if s.do == "none" or s.has("off") or s.has("a") and not CastActor.exists(s.a) or s.has("f") and s.f != "rocket" and not s.get("day", false) and ctx.night < 0.3 or s.do == "neon" and ctx.night < 0.45: return false
	if s.do in ["mover"] or s.do in ["sea", "boat"] and _water.is_empty() or s.do in ["strings", "neon"] and roofs(ctx.x, ctx.z, 210.0).size() < 8: return false
	if s.do == "ride" and not CastActor.exists("cyclist0"): return false
	for n: String in s.get("cars", []) + ([s.car] if s.has("car") else []): if not CastEvents.has_car(n): return false
	if s.do == "car" and _busy(s): return false
	if s.do == "wreck" and (ctx.graph == null or _on.values().any(func(q: Dictionary) -> bool: return q.do == "wreck")): return false
	if s.do in ["crash", "folk"] and _on.values().any(func(q: Dictionary) -> bool: return q.do in ["crash", "folk"] or q.do == "wreck" and not q.get("wait", false)): return false
	if s.do == "wreck" and at_m >= 0.0: return [0.0, 200.0, 400.0].all(func(m: float) -> bool: return _spot_at(id, at_m + m))      # finding the right cars takes a while: the stretch must go on
	return at_m < 0.0 or [0.0, 50.0, 100.0, 150.0, 200.0].any(func(m: float) -> bool: return _spot_at(id, at_m + m))

## A visitor in our direction, a wreck and people on the road never share the street.
func _busy(s: Dictionary) -> bool: return _on.values().any(func(q: Dictionary) -> bool: return q.do in ["crash", "folk"] or q.do == "wreck" and not q.get("wait", false) or q.do == "car" and (q.way != "oncoming" and s.way != "oncoming" or q.way == s.way))
## Numbers of the roof edges round a point: the city has 5,700 of them, and looking at all took milliseconds.
func roofs(x: float, z: float, r: float, cells := _roofs) -> PackedInt32Array:
	var out := PackedInt32Array()
	for i in range(floori((x - r) / 128.0), floori((x + r) / 128.0) + 1):
		for j in range(floori((z - r) / 128.0), floori((z + r) / 128.0) + 1): if cells.has(Vector2i(i, j)): out.append_array(cells[Vector2i(i, j)])
	return out
## Open water round us, a point every 60 m.
func _waters(from: float, to: float) -> Array:
	var out := []; var n := ceili(to / 60.0); var c := Vector2i(floori(ctx.x / 60.0), floori(ctx.z / 60.0)); var here := Vector2(ctx.x, ctx.z)
	for i in range(-n, n + 1):
		for j in range(-n, n + 1): var w: Variant = _water.get(c + Vector2i(i, j)); if w != null: var r: float = (w - here).length(); if r >= from and r <= to: out.append(w)
	return out
func _failed(id: String) -> void: if _plan and _plan.has_method("failed"): _plan.failed(id, ctx.now)

func step(delta: float, c: Dictionary, director: Node, traffic: Array) -> void:
	_dir = director
	ctx = c; if not c.has("look"): c.look = c.fwd                       # look: where the camera looks on the ground. It stands straight behind the car since 26 December; until then it looked 15 degrees to the right
	var core: Object = director.get("core"); _plan = core.events if core and "events" in core else null
	if _plan and "can" in _plan and _plan.can != can: _plan.can = can
	wink = 0.0; guests = also; also = []; bangs = []; var here := Vector3(c.x, c.y, c.z)
	if _trail.is_empty() or _trail[-1].distance_to(here) > 60.0: _trail = [here]
	elif _trail[-1].distance_to(here) > 2.0: _trail.append(here)
	if _trail.size() > 90: _trail = _trail.slice(-80)
	_skip = 0 if not _on.is_empty() or not _pending.is_empty() or c.cut or _skip >= 5 or _ahead.size() < 3 else _skip + 1
	if _skip == 0:                                                 # nothing on: five pictures out of six do without a new look along the way
		var way: PackedFloat64Array = director.route_ahead(400.0, 4.0); _ahead = [here]
		for i in way.size() / 3: _ahead.append(Vector3(way[i * 3], way[i * 3 + 1], way[i * 3 + 2]))
		if _ahead.size() > 2: _ahead[0] = _ahead[1] * 2.0 - _ahead[2]      # the lane, not the car in it: while the Porsche changes lanes the line had a kink
	for e: Dictionary in (director.events_() if director is Cast else director.events() if director.has_method("events") else []): _offer(e, true)
	_where_on_path()
	if _called > 0.0 and ctx.now >= _called: _police_comes()
	for k: String in _pending.keys():
		if ctx.speed < 2.0: _pending[k][1] += delta                    # at a red lamp nobody looks for a place: the time does not count
		if ctx.now > _pending[k][1]:
			if not missed.has(_pending[k][0].id): missed[_pending[k][0].id] = "no fitting place in time"
			_done[k] = true; _failed(_pending[k][0].id); _pending.erase(k)
		elif c.now >= _pending[k][2] or c.now < _pending[k][2] - 2.0: _pending[k][2] = c.now + 0.3; _offer(_pending[k][0])      # looking for a place costs up to some milliseconds: not in every picture
	for k: String in _on.keys():
		var s: Dictionary = _on[k]; s.t += delta
		var span := maxf(float(s.e.t1) - float(s.e.t0), 4.0) + (12.0 if s.do != "car" else 280.0) ## a run() that never returns false still ends
		if s.t > span or not call("_run_" + s.do, s, delta, traffic):
			if s.do == "car" and s.way != "oncoming" and s.cars.all(func(q: Dictionary) -> bool: return float(q.get("back", 0.0)) > 0.0) and not s.has("shown"): missed[s.id] = "never got past us"; _failed(s.id)      # a queue: it does not count
			_end(k)
		elif s.do == "car" and not s.has("shown") and s.cars.any(func(q: Dictionary) -> bool: return q.s > 0.0): s.shown = true
	if director.has_method("guests"):
		guests.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return absf(a.ahead_m) < absf(b.ahead_m)); director.guests(guests.slice(0, 16))

func _where_on_path() -> void:
	if _line.is_empty() and at_m == -1.0:
		at_m = -2.0; var d: Variant = null
		for f in ["res://director/paths/%s.json" % ctx.slug]: if FileAccess.file_exists(f): d = JSON.parse_string(FileAccess.get_file_as_string(f))
		if d is Dictionary: for q: Array in d.line: _line.append(Vector2(q[0], q[2])); _height.append(q[1])
	if _line.is_empty(): return
	var n := _line.size(); var here := Vector2(ctx.x, ctx.z); var last := int(at_m / 5.0); var best := 1e9; var hit := last
	var near := at_m >= 0.0 and _line[last % n].distance_to(here) < 40.0
	for i in (range(last - 6, last + 16) if near else range(0, n, 2)):
		var j := posmod(i, n); var d := _line[j].distance_squared_to(here)
		if d < best and (_line[(j + 1) % n] - _line[j]).dot(ctx.fwd) > 0.0: best = d; hit = j
	at_m = hit * 5.0 if best < 2500.0 else -3.0

## Which kind of stretch each scene needs: spots/<place>.json, made once per path by run.tscn --scan (metres from, metres to).
## The kind of street an event wants as well: director/busy.gd street_class(), "town" is all but causeways and open shore. From the same file.
const WHERE := {"neon_wave": "ocean", "lowrider": "ocean|collins|wynwood|brickell_side|avenue", "pigeons_up": "town", "pigeons_burst": "town", "hydrant_jet": "town"}
const NEEDS := {"junction_bump": "wreck", "supercar_spin": "wreck", "load_shed": "wreck", "recovery_truck": "wreck", "lemon_truck": "lane", "hydrant_jet": "lane|road", "snowbank_slide": "lane", "ticker_parade": "lane|road", "cab_gridlock_parts": "lane", "ghost_tram": "lane", "villain_chase": "cross", "police_side_street": "cross", "drift_coupe_idles": "cross", "drift_meet": "cross",
	"acrobat_lines": "tall", "cape_partner": "tall", "gliding_hero": "tall", "dolphins": "sea", "dolphins_bay": "sea", "orca_pod": "sea", "two_whales": "sea", "speedboat": "water", "airboat": "water", "flamingos": "water", "boat_aground": "water", "ferry": "water", "sailboats": "water", "fishing_boat": "water", "longship": "water", "fountain_show": "water",
	"supercar_pass": "road", "supercar_convoy": "road", "supercar_parade": "road", "gold_supercar": "road", "convertible_alongside": "road", "police_passes_on_call": "road", "motorcyclist": "road", "light_trail_rider": "road", "supercar_falls_behind": "road",
	"classic_racer": "lane", "classic_roadster": "lane", "vintage_line": "lane", "black_car": "lane", "black_car_again": "lane", "headlamp_flash": "lane", "hypercar_oncoming": "lane", "supercars_oncoming": "lane", "cyclists_pack": "lane", "supercar_pair": "road", "underglow_pass": "road", "scooters_beach": "lane", "classic_cruise": "lane", "police_oncoming": "lane", "motorcade": "lane", "riders_pass": "road", "bike_flies_by": "road", "night_race": "road", "police_chase": "road", "roadster_pair": "road", "ambulance_passes": "road", "police_crosses": "cross", "car_meet": "cross", "yacht_passes": "water", "powerboats": "water", "fishing_boat_home": "water", "cab_crosses": "lane", "scooters": "lane", "ski_bus": "lane", "snowplough": "lane", "lowrider": "lane"}
var _found := {}

## The kinds of stretch that exist here: metre by metre along the path, 20 m apart (tests only, a minute per place).
func scan(slug: String) -> Dictionary:
	var out := {"lane": [], "road": [], "spin": [], "two": [], "cross": [], "tall": [], "sea": [], "water": [], "town": [], "ocean": [], "collins": [], "wynwood": [], "brickell_side": [], "avenue": [], "causeway": [], "other": [], "wreck": []}; var n := _line.size(); var last := {}; var room := false
	for m in range(0, n, 4):
		var a := _line[m]; var b := _line[(m + 2) % n]; ctx.fwd = (b - a).normalized(); ctx.look = ctx.fwd; ctx.x = a.x; ctx.z = a.y; ctx.y = _height[m]; _ahead = []; _trail = []
		for i in 68: var j := (m + i) % n; _ahead.append(Vector3(_line[j].x, _height[j], _line[j].y))
		_ahead = _even(_ahead); var ok := {}; var at := ruler(48.0, 88.0); at = at + 32.0 if at > 0.0 else at; ok.two = at > 0.0 and two_towards(at - 20.0) and two_towards(at + 10.0) and two_towards(at + 32.0); ok.lane = at > 0.0 and absf(oncoming(at + 10.0)) >= 2.9 and absf(oncoming(at + 10.0)) <= 12.5; at = ruler(222.0, 96.0); ok.spin = at > 0.0 and beside(at + 40.0) != 0.0 and beside(at + 88.0) != 0.0 and beside(30.0) != 0.0; ok.road = [-1.0, 1.0].any(func(k: float) -> bool: return [0.0, 25.0, 50.0, 80.0, 110.0].all(func(u: float) -> bool: return lane_at(u, k) != 0.0));      # as _open_car asks for it
		ok.cross = not crossing(45.0, 110.0).is_empty()
		at = straight(60.0, 90.0, 0.09); ok.tall = at > 0.0 and _walled(way(at + 45.0)[0], 16.0); ok.sea = _sees(water_near(130.0, 260.0, 0.42)); ok.water = _sees(water_near(260.0, 900.0, 0.42))
		var klass: String = CastParked.Busy.street_class(get_parent()._street_name(ctx.graph, ctx.x, ctx.z)); ok[klass] = true
		if m % 20 == 0: room = _wreck_room(m)
		ok.wreck = room; ok.town = klass != "causeway" and not ok.water
		for k: String in out:
			ok[k] = ok.get(k, false)
			if ok[k] and last.get(k, false): out[k][-1][1] = m * 5 + 20
			elif ok[k]: out[k].append([m * 5, m * 5 + 20])
		last = ok
	for k: String in ["ocean", "collins", "wynwood", "brickell_side", "avenue", "causeway", "wreck"]:      # a cross street that is nearer for a moment does not end them
		var l: Array = []
		for q: Array in out[k]:
			if not l.is_empty() and q[0] - l[-1][1] <= (300 if k == "wreck" else 140): l[-1][1] = q[1]
			else: l.append(q)
		out[k] = l if k != "wreck" else l.filter(func(q: Array) -> bool: return q[1] - q[0] >= 300)      # finding the cars takes a while
	var short := {"road": 80, "lane": 60, "cross": 60, "two": 60, "water": 40, "sea": 40, "ocean": 200}
	for k: String in short: var least: int = short[k]; out[k] = out[k].filter(func(q: Array) -> bool: return q[1] - q[0] >= least)      # past before anything can begin there
	return {"place": slug, "length_m": n * 5, "line": str(hash(_line)), "stretches": out}

## Whether other cars could have an accident from here on: a straight stretch with lanes beside ours and no junction near, as crash.gd asks for it. In town there is hardly any.
class Along:
	var ev: CastEvents; var m := 0
	func route_ahead(far_: float, gap: float) -> PackedFloat64Array:
		var o := PackedFloat64Array(); var n := ev._line.size()
		for i in range(1, int(far_ / gap) + 1): var f := i * gap / 5.0; var a := (m + int(f)) % n; var b := (a + 1) % n; var q := ev._line[a].lerp(ev._line[b], f - int(f)); o.append_array([q.x, lerpf(ev._height[a], ev._height[b], f - int(f)), q.y])
		return o
func _wreck_room(m: int) -> bool:
	var was: Variant = ctx.director; var way_ := Along.new(); way_.ev = self; way_.m = m; ctx.director = way_; var c := CastCrash.new(); c.ev = self; var good := 0
	for turn in 16:
		c._step = 0; c._turn = turn
		for k in 4:
			c._seek([])
			if c._step == 0: break
		good += int(c._step == 4)
	c.free(); ctx.director = was; return good >= 4

func _even(p: PackedVector3Array) -> PackedVector3Array:           # 5 m apart -> 4 m apart, as route_ahead gives them
	var o := PackedVector3Array()
	for i in int((p.size() - 1) * 5 / 4.0): var f := i * 0.8; o.append(p[int(f)].lerp(p[mini(int(f) + 1, p.size() - 1)], f - int(f)))
	return o
var _height := PackedFloat32Array()

func _on_spot(id: String) -> bool: return _spot_at(id, at_m)
func _spot_at(id: String, m: float) -> bool:
	if _found.get("place", "") != ctx.slug:
		var f := "res://cast/spots/%s.json" % ctx.slug; _found = JSON.parse_string(FileAccess.get_file_as_string(f)) if FileAccess.file_exists(f) else {"place": ctx.slug, "stretches": {}}
		if not _line.is_empty() and str(_found.get("line", "")) != str(hash(_line)): push_warning("spots/%s.json belongs to another drive: events now look for their places by themselves. Make it anew: tests/events_play.gd -- --scan=.." % ctx.slug); _found = {"place": ctx.slug, "stretches": {}}
	if not _line.is_empty(): m = fposmod(m, _line.size() * 5.0)
	if at_m >= 0.0 and not _found.stretches.is_empty() and not fits(id, _found.stretches, m): return false
	var l: Array = SPOTS.get(ctx.slug, {}).get(id, [])
	var end := _line.size() * 5.0; return l.is_empty() or at_m < 0.0 or l.any(func(q: Array) -> bool: var o := end if q[0] < 0 else 0.0; return m >= q[0] + o and m <= q[1] + o)

## Whether metre m of the drive has room for this event (with `ahead`: or begins to within so many metres). s: the stretches of spots/<place>.json.
static func fits(id: String, s: Dictionary, m: float, ahead := 0.0) -> bool:
	for want: Dictionary in [NEEDS, WHERE]:
		if want.has(id) and not Array(String(want[id]).split("|")).any(func(k: String) -> bool: return s.get(k, []).any(func(q: Array) -> bool: return m + ahead >= q[0] and m <= q[1])): return false
	return true

func _offer(e: Dictionary, first := false) -> void:
	var k := "%s@%d" % [e.id, int(e.t0)]
	if _done.has(k) or first and _pending.has(k): return
	if _done.size() > 400: for q: String in _done.keys().slice(0, 200): _done.erase(q)      # long past
	if SCENES.has(e.id) and SCENES[e.id].has("off"): _done[k] = true; missed[e.id] = SCENES[e.id].off; return
	if not SCENES.has(e.id) or SCENES[e.id].do == "none": _done[k] = true; missed[e.id] = "no scene yet"; _failed(e.id); return
	var s: Dictionary = SCENES[e.id].duplicate(); s.id = e.id; s.e = e.duplicate(); s.t = 0.0; s.nodes = []; 
	if not _pending.has(k): _pending[k] = [e.duplicate(), ctx.now + PATIENCE.get(s.do, 40.0), ctx.now + 0.3]
	if not _on_spot(e.id): missed[e.id] = "waits for its stretch"; return
	if s.do == "car" and _busy(s): return
	if s.do in ["crash", "wreck", "folk"] and _on.values().any(func(q: Dictionary) -> bool: return q.do in ["crash", "wreck", "folk", "car", "ride", "cross"] and not q.get("wait", false) and s.do != "wreck"): return      # one at a time on the road
	if s.has("a"):
		if not CastActor.exists(s.a): _done[k] = true; _pending.erase(k); missed[e.id] = "not built"; _failed(e.id); return
		if not CastActor.ready_to_open(s.a): CastActor.prepare(s.a); return                  # comes a moment later, without a hitch
	if not (s.get("cars", []) + ([s.car] if s.has("car") else []) + (["gt", "classic", "roadster"] if s.do == "meet" else [])).all(func(n: String) -> bool: return CastEvents.car_ready(n)): return
	if s.get("looks", []).any(func(l: Dictionary) -> bool: return l.get("livery", false)) and not CastStreet.ready_things(): return
	if s.get("guests", false) and not ctx.reacts: _done[k] = true; _pending.erase(k); missed[e.id] = "traffic cannot react yet"; return
	var long := float(e.t1) - float(e.t0); s.e.t0 = ctx.now; s.e.t1 = ctx.now + long; s.e.first = e.t0; var why: String = call("_open_" + s.do, s)
	if why != "": missed[e.id] = why; _drop(s); return                                         # tried again until its patience ends
	missed.erase(e.id); _done[k] = true; _pending.erase(k); _on[k] = s; played[e.id] = int(played.get(e.id, 0)) + 1

func _drop(s: Dictionary) -> void:
	for n: Node in s.nodes: n.queue_free()
func _end(k: String) -> void: _drop(_on[k]); _on.erase(k)

# ---------------------------------------------------------------- places
func rel(p: Vector3) -> Vector3: return Vector3(p.x - ctx.origin[0], p.y - ctx.origin[1], p.z - ctx.origin[2])
func far(p: Vector3) -> float: return Vector2(p.x - ctx.x, p.z - ctx.z).length()
func lateral(p: Vector3) -> float: return Vector2(p.x - ctx.x, p.z - ctx.z).dot(Vector2(-ctx.fwd.y, ctx.fwd.x))
func along(p: Vector3) -> float: return Vector2(p.x - ctx.x, p.z - ctx.z).dot(ctx.fwd)
## Point on our way, s metres ahead (behind if negative), and its direction. x of the result's side is +right.
func way(s: float, side := 0.0) -> Array:
	var p: Vector3; var d: Vector3
	if s >= 0.0:
		var f := s / 4.0; var i := clampi(int(f), 0, maxi(_ahead.size() - 2, 0))
		if _ahead.size() < 2: return [Vector3(ctx.x, ctx.y, ctx.z) + Vector3(ctx.fwd.x, 0, ctx.fwd.y) * s, Vector3(ctx.fwd.x, 0, ctx.fwd.y)]
		p = _ahead[i].lerp(_ahead[i + 1], f - i); d = _ahead[mini(i + 2, _ahead.size() - 1)] - _ahead[maxi(i - 1, 0)]
	else:
		var f := (_trail.size() - 1) + s / 2.0
		if f < 0.0 or _trail.size() < 3: return [Vector3(ctx.x, ctx.y, ctx.z) + Vector3(ctx.fwd.x, 0, ctx.fwd.y) * s, Vector3(ctx.fwd.x, 0, ctx.fwd.y)]
		var i := clampi(int(f), 0, _trail.size() - 2); p = _trail[i].lerp(_trail[i + 1], f - i); d = _trail[mini(i + 2, _trail.size() - 1)] - _trail[maxi(i - 1, 0)]
	d = d.normalized(); return [p + Vector3(-d.z, 0.0, d.x) * side, d]

## Our way jumps sideways by a whole lane the moment the Porsche begins to change lanes, and everything placed beside it jumped along: a visitor in the next lane from one picture
## to the next into the Porsche. So what drives (`c`, at c.s metres) keeps its place on the road: this is what its distance aside changes by.
func _slip(c: Dictionary, delta: float) -> float:
	var by := 0.0
	if c.has("was"):
		var s: float = c.was[1] - ctx.speed * delta; var q := way(s); var d: Vector3 = q[1]; var right := Vector3(-d.z, 0.0, d.x); by = ((c.was[0] as Vector3) - q[0]).dot(right)
		if (s < 0.0) != (c.s < 0.0): by += (Vector3(ctx.x, ctx.y, ctx.z) - way(0.0)[0]).dot(right) * (1.0 if s < 0.0 else -1.0)      # behind us our own track counts, ahead of us the lane
	c.was = [way(c.s)[0], c.s]; return by if absf(by) < 12.0 else 0.0

## A straight stretch of `length` that starts at least `from` metres ahead: its start, or -1.
func straight(from: float, length: float, limit := 0.05) -> float:
	for s in range(int(from), 336 - int(length), 8):
		var a: Vector3 = way(s)[1]; var m: Vector3 = way(s + length * 0.5)[1]; var b: Vector3 = way(s + length)[1]
		if absf(a.x * b.z - a.z * b.x) < limit and absf(a.x * m.z - a.z * m.x) < limit and a.dot(b) > 0.9: return float(s)
	return -1.0

## A stretch as a ruler: every point within `off` metres of the line, sideways and in height. Recorded crashes are straight; on a bend they would cross our lane.
func ruler(from: float, length: float, off := 0.6) -> float:
	for s in range(int(from), 336 - int(length), 5):
		var a: Vector3 = way(s)[0]; var b: Vector3 = way(s + length)[0]; var d := b - a
		if Vector2(d.x, d.z).length() < length - 1.5: continue
		var good := true
		for u in range(5, int(length), 5): if (way(s + u)[0] as Vector3).distance_to(a + d * (u / length)) > off: good = false; break
		if good: return float(s)
	return -1.0

## Sideways distance (left is negative) of the lane coming towards us at s metres ahead, 0 if there is none.
func oncoming(s: float) -> float:
	var l := lanes_towards(s); return l[0] if not l.is_empty() else 0.0

## All lanes towards us there, the nearest first (sideways distances).
func lanes_towards(s: float) -> Array:
	var g: Object = ctx.graph; var out := []
	if g == null: return out
	var q := way(s); var p: Vector3 = q[0]; var d: Vector3 = q[1]; var right := Vector2(-d.z, d.x)
	for e: int in g.edges_near(p.x, p.z, 18.0):
		var l0: int = g.edge_lane0[e]
		for l in range(l0, l0 + g.edge_lanes[e]):
			var hit := 0.0
			for u in range(0, int(g.lane_len[l]) + 1, 6):
				var x: Vector3 = g.pos(l, u); var v := Vector2(x.x - p.x, x.z - p.z)
				if absf(v.x * d.x + v.y * d.z) > 4.0 or absf(x.y - p.y) > 2.0: continue
				var h: Vector2 = g.dir(l, u); var side := v.dot(right)
				if h.x * d.x + h.y * d.z < -0.95 and absf(side) > 2.4 and absf(side) < 17.0: hit = side
			if hit != 0.0 and not out.any(func(o: float) -> bool: return absf(o - hit) < 1.0): out.append(hit)
	out.sort_custom(func(x: float, y: float) -> bool: return absf(x) < absf(y)); return out

## Two lanes side by side coming towards us, for cars that touch while changing lanes. Without them one car would stand on the pavement.
func two_towards(s: float) -> bool:
	var l := lanes_towards(s); return l.size() > 1 and signf(l[0]) == signf(l[1]) and absf(l[1] - l[0]) > 2.6 and absf(l[1] - l[0]) < 4.3

func water_near(dist: float, most := 1e9, wide := 0.9) -> Vector3:
	var best := Vector3.INF; var score := 1e9
	for w: Vector2 in (_waters(60.0, most) if most < 1500.0 else _water.values()):
		var v := w - Vector2(ctx.x, ctx.z); var r: float = v.length()
		if r > most or r < 60.0 or r > 6000.0: continue
		var a = absf(v.angle_to(ctx.look))
		if a > wide: continue
		var q = absf(log(r / dist)) + a * 0.8
		if q < score: score = q; best = Vector3(w.x, ctx.sea, w.y)
	return best

## No house between us and p, as far as the roof edges at the streets tell.
func _sees(p: Vector3) -> bool: return p != Vector3.INF and clear_between(Vector3(ctx.x, ctx.y, ctx.z), p)
func clear_between(from: Vector3, p: Vector3) -> bool:
	var a := Vector2(from.x, from.z); var d := Vector2(p.x, p.z) - a; var l := d.length(); d /= l
	for i in roofs((a.x + p.x) * 0.5, (a.y + p.z) * 0.5, minf(l * 0.5, 450.0) + 14.0): var q := _ledges[i]; var v := Vector2(q.x, q.z) - a; var u := v.dot(d); if u > 12.0 and u < l and absf(v.cross(d)) < 13.0: return false
	return true

func wet(p: Vector3) -> bool: return _water.has(Vector2i(floori(p.x / 60.0), floori(p.z / 60.0)))

func _actor(s: Dictionary, p: Vector3, yaw: float, n := "") -> CastActor:
	var a := CastActor.new(); add_child(a); a.open(s.a if n == "" else n, s.get("holo", false)); a.rotation.y = yaw; a.position = rel(p); a.at(0.0); s.nodes.append(a); s.p = p; return a

static func yaw_of(d: Vector3) -> float: return atan2(-d.x, -d.z)

# ---------------------------------------------------------------- cars that visit
## Models come from a thread before the event starts, so that a visitor never costs a picture. Once loaded they stay (they are the traffic's own).
static var _models := {}
static func _files(n: String) -> Array:               # by the names the models have now (TrafficCar.GONE: one sports car took the place of four)
	var out := []
	for k: String in (["wedge", "hyper", "gt", "roadster"] if n == "exotic" else [n]): var f: String = TrafficCar.GONE.get(k, k); if not f in out: out.append(f)
	return out
static func has_car(n: String) -> bool: return CastEvents._files(n).all(func(k: String) -> bool: return ResourceLoader.exists(TrafficCar.DIR + k + ".glb"))
static func car_ready(n: String) -> bool:
	var all := true
	for k: String in CastEvents._files(n):
		if _models.has(k) or TrafficCar._lib.has(k): continue      # the app builds every kind at its start
		var f := TrafficCar.DIR + k + ".glb"
		if Loads.here(f) or ResourceLoader.has_cached(f): _models[k] = Loads.take(f)
		else: Loads.ask(f); all = false
	return all

func _car(kind: String, sd: int) -> TrafficCar:
	var c := TrafficCar.new(); var all := ["wedge", "hyper", "gt", "roadster"]; c.kinds = PackedStringArray([all[absi(sd) % 4] if kind == "exotic" else kind])
	if TrafficCar.GONE.get(c.kinds[0], c.kinds[0]) == "wedge" and kind == "exotic": c.kinds = PackedStringArray(["wedge", "concept"])      # as the traffic has them: so one can become the other (_hand_over)
	add_child(c); return c

## The lane beside ours in our direction at s metres (behind if negative), on that side (-1 left, 1 right): its distance, 0 if there is none.
func lane_at(s: float, sign_: float) -> float:
	var g: Object = ctx.graph
	if g == null: return 3.3 * sign_
	var q := way(s); var p: Vector3 = q[0]; var d: Vector3 = q[1]; var right := Vector2(-d.z, d.x); var best := 0.0
	for e: int in g.edges_near(p.x, p.z, 14.0):
		for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
			for u in range(0, int(g.lane_len[l]) + 1, 6):
				var x: Vector3 = g.pos(l, u); var v := Vector2(x.x - p.x, x.z - p.z)
				if absf(v.x * d.x + v.y * d.z) > 4.0 or absf(x.y - p.y) > 2.0: continue
				var h: Vector2 = g.dir(l, u); var side := v.dot(right) * sign_
				if h.x * d.x + h.y * d.z > 0.95 and side > 2.4 and side < 5.2 and (best == 0.0 or side < absf(best)): best = side * sign_
	return best

func _open_car(s: Dictionary) -> String:
	var on := oncoming(90.0) if s.way == "oncoming" else 0.0; var left := 0.0
	if s.way != "oncoming":                                         # they drive in a real lane beside ours, the fast side if there is one
		var fast := -1.0 if not ctx.left_hand else 1.0
		for k: float in [fast, -fast]: if left == 0.0 and [-20.0, 0.0, 25.0, 50.0, 80.0, 110.0].all(func(u: float) -> bool: return lane_at(u, k) != 0.0): left = lane_at(0.0, k)
		if left == 0.0: return "no lane beside ours"
	if s.way == "oncoming" and (on == 0.0 or absf(on) > 12.5): return "wait"      # beyond a wide median nobody would notice them
	if s.way == "oncoming": for m: float in [60.0, 120.0]: var q: Vector3 = way(m)[0]; if absf(Vector2(q.x - ctx.x, q.z - ctx.z).angle_to(ctx.look)) > 0.21: return "wait"      # out of a bend they would be past before they are seen
	if s.way != "oncoming" and ctx.speed < 3.0: return "wait"
	if s.way == "oncoming" and parked:                               # one-way streets and narrow ones: cars stand at the kerb where it would come along
		if ctx.now < float(s.get("bays_t", 0.0)): return "wait"
		for m in range(0, 316, 4): if parked.on_bay(way(m, on)[0]): s.bays_t = ctx.now + 1.0; return "wait"
	s.side = on if s.way == "oncoming" else left; s.cars = [] ; var k := 0
	for n: String in SCENES[s.id].cars:
		var c := _car(n, int(s.e.seed) + k * 7); s.nodes.append(c); var gap := float(s.get("gap", 15.0)); var h := hash([s.e.seed, k]) & 0x7fffffff
		s.cars.append({"n": c, "s": {"pass": -34.0 - k * gap, "behind": 300.0, "pace": -30.0 - k * gap, "oncoming": 300.0 + k * 13.0}[s.way], "v": ctx.speed if s.way != "oncoming" else float(s.get("v", 12.0 + (h % 40) * 0.1)), "off": s.side, "id": h, "yaw": null, "look": s.looks[k] if s.has("looks") else {}, "aside": float(s.get("stagger", 0.0)) * (1.0 if k % 2 else -1.0)}); k += 1
	if s.get("trail", false): var t := CastFx.Points.new(90); add_child(t); s.nodes.append(t); s.ribbon = t; s.past = []
	return ""

## Two short blinks of the high beam, seconds after the hand touched the lever.
static func blink(u: float) -> float: return 1.0 if u >= 0.0 and u < 0.17 or u >= 0.34 and u < 0.51 else 0.0
var held := 0                          # steps not taken for the Porsche's sake, for the tests
var wink := 0.0                        # our own headlamps: main.gd passes it to the Porsche
## Every visitor lives by the rule of the traffic: it goes nowhere where its body would come within ROOM of the Porsche's in the next four seconds, whether the Porsche keeps its speed, pulls away or brakes.
## Else it brakes (or, in front of us, keeps to its side and goes on). And whatever was foreseen wrongly: a step that would bring it nearer than half of that is not taken, it stays where it is.
const ROOM := 0.5
static func apart(p: Vector2, h: Vector2, l: float, w: float, q: Vector2, k: Vector2, m: float, n: float) -> float:      # metres between two bodies seen from above, at least; below zero: they touch
	var d := q - p; var best := -1e9; var hr := Vector2(-h.y, h.x); var kr := Vector2(-k.y, k.x)
	for u: Vector2 in [h, hr, k, kr]: best = maxf(best, absf(d.dot(u)) - 0.5 * (absf(h.dot(u)) * l + absf(hr.dot(u)) * w + absf(k.dot(u)) * m + absf(kr.dot(u)) * n))
	return best

func _to_us(p: Vector3, yaw: float, l: float, w: float) -> float: return apart(Vector2(p.x, p.z), Vector2(-sin(yaw), -cos(yaw)), l, w, Vector2(ctx.x, ctx.z), ctx.fwd, 4.57, 1.9)

## Metres to the nearest car of the traffic, and of its own company: the owner saw cars standing in each other. 99 when none is near.
func _to_others(p: Vector3, yaw: float, l: float, w: float, traffic: Array, own: Array, me: Dictionary) -> float:
	var best := 99.0; var at := Vector2(p.x, p.z); var h := Vector2(-sin(yaw), -cos(yaw)); var K: Dictionary = ctx.core.sim.KINDS if ctx.get("core") != null else {}
	for t: Dictionary in traffic:
		if absf(t.x - p.x) > 14.0 or absf(t.z - p.z) > 14.0 or absf(t.y - p.y) > 2.2: continue
		var k: Array = K.get(t.kind, [4.8, 1.9]); best = minf(best, apart(at, h, l, w, Vector2(t.x, t.z), Vector2(-sin(t.yaw), -cos(t.yaw)), k[0], k[1]))
	for o: Dictionary in own:
		if o == me or not o.has("at") or not (o.n as Node3D).visible or absf(o.at[0].x - p.x) > 14.0 or absf(o.at[0].z - p.z) > 14.0: continue
		best = minf(best, apart(at, h, l, w, Vector2(o.at[0].x, o.at[0].z), Vector2(-sin(o.at[1]), -cos(o.at[1])), float(o.n._now.info.L), float(o.n._now.info.W)))
	return best

func _in_our_way(c: Dictionary, l: float, w: float, towards: bool) -> bool:
	var v: float = c.v; var me: float = ctx.speed
	if absf(c.s) > (me + v + 8.0) * 4.0 + 12.0: return false
	for pull: float in [0.0, 5.0, -5.0]:
		for n in 9:
			var t := n * 0.5; var goes := maxf(me + pull * minf(t, 1.6), 0.0); var we := (me + goes) * 0.5 * minf(t, 1.6) + goes * maxf(t - 1.6, 0.0); var a := way(we); var x: float = c.s - v * t if towards else c.s + v * t; var b := way(x, c.off + c.aside)
			if absf(x - we) > 12.0 or absf((a[0] as Vector3).y - (b[0] as Vector3).y) > 2.5: continue
			if apart(Vector2(b[0].x, b[0].z), Vector2(b[1].x, b[1].z).normalized(), l, w, Vector2(a[0].x, a[0].z), Vector2(a[1].x, a[1].z).normalized(), 4.57, 1.9) < ROOM: return true
	return false

## As fast as a careful driver goes round the bend that is under it and just ahead.
func _bend(c: Dictionary, towards: bool) -> float:
	var x: float = c.s; var a: Vector3 = way(x)[1]; var most := 99.0
	for k in 3: var b: Vector3 = way(x + (k + 1) * (-9.0 if towards else 9.0))[1]; var turn := absf(a.signed_angle_to(b, Vector3.UP)); if turn > 0.04: most = minf(most, sqrt(2.8 * 9.0 / turn + 5.0 * 9.0 * k)); a = b
	return maxf(most, 3.0)

## A visitor that cannot go on as it was meant to becomes an ordinary car of the traffic, the same one in the same place: that keeps its distance, waits at lamps and turns off by itself.
const AS := {"gt": "exotic_gt", "wedge": "exotic_mid", "concept": "exotic_mid", "tourer": "exotic_open", "suv": "suv", "van": "van", "compact": "compact", "hatch": "hatch", "pickup": "pickup", "classic": "classic", "offroad": "offroad"}
var _dir: Node
func _hand_over(s: Dictionary, c: Dictionary) -> bool:
	if _dir == null or not _dir.has_method("give") or not c.has("at") or not (c.get("look", {}) as Dictionary).is_empty() or s.has("paint") or s.get("trail", false) or s.get("hop", false): return false
	var k: String = AS.get(String((c.n._now.root as Node).name), ""); var core: Object = ctx.get("core"); var p: Vector3 = c.at[0]
	if k == "" or core == null or core.sim == null or not core.sim.KINDS.has(k) or _to_us(p, c.at[1], 5.0, 2.0) < 1.0: return false
	if not _dir.give({"id": int(c.id), "kind": k, "x": p.x, "y": p.y, "z": p.z, "yaw": c.at[1], "speed": c.v}): return false
	c.gone = true; handed_over += 1; return true
var handed_over := 0

func _run_car(s: Dictionary, delta: float, traffic: Array) -> bool:
	var alive := false; var me: float = ctx.speed; var before := 1e9
	for c: Dictionary in s.cars:
		if c.get("gone", false): c.n.visible = false; continue
		var want: float
		match s.way:
			"pass": want = me + (7.5 if c.s < 30.0 else 5.0 if s.t < 60.0 else 9.0) + float(s.get("rush", 0.0))
			"behind": want = maxf(me - (14.0 if c.s > 90.0 else 5.5), 4.0)
			"pace": want = me + clampf((1.5 + sin(s.t * 0.35) * 2.5 - c.s) * 0.6, -4.0, 6.0) if s.t < float(s.e.t1) - float(s.e.t0) else me + 6.0
			_: want = c.get_or_add("cruise", c.v)
		if s.way != "oncoming":                                   # keeps its distance from real traffic in its lane
			for t: Dictionary in traffic:
				var u = Vector2(t.x - ctx.x, t.z - ctx.z); var f = u.dot(ctx.fwd); var r: float = u.dot(Vector2(-ctx.fwd.y, ctx.fwd.x))
				if absf(r - c.off) < 1.9 and f > c.s + 2.0 and f < c.s + 9.0 + c.v * 0.9: want = minf(want, float(t.speed) * (0.9 if f < c.s + 8.0 else 1.0))
			if me < 1.5 and c.s < 6.0: want = 0.0 if c.s > -14.0 else minf(want, 4.0)          # it waits at the same red lamp
			if before - c.s < minf(float(s.get("gap", 15.0)) - 2.0, 11.0): want = minf(want, c.v - 0.5)
			if absf(c.off) < 2.0 and c.s < 0.0: want = minf(want, me + clampf((-c.s - 13.0) * 0.4, -8.0, 3.0))      # behind us in our lane: it keeps its distance
			want = minf(want, _bend(c, false)); var info: Dictionary = c.n._now.info; var tight := _in_our_way(c, float(info.L), float(info.W), false); c.tight = tight
			if tight: want = maxf(want, me + 3.0) if c.s > 3.5 else minf(want, maxf(me - 5.0, 0.0))      # in front of us it goes on and keeps to its side; beside or behind us it lets us go
			c.waits = float(c.get("waits", 0.0)) + delta if (tight or c.get("blocked", false) or float(c.get("waits", 0.0)) > 2.0) and me < 0.5 and c.v < 0.5 else 0.0
			before = c.s; c.v = move_toward(c.v, want, (3.2 if want > c.v else 7.0 if tight else 5.0) * delta); c.s += (c.v - me) * delta
			c.look_t = float(c.get("look_t", 0.0)) - delta
			if c.look_t <= 0.0: c.look_t = 0.3; c.lane = lane_at(minf(c.s, 300.0), signf(s.side)); c.next = lane_at(minf(c.s + 14.0 + c.v * 1.5, 320.0), signf(s.side))
			if c.next == 0.0 or c.lane == 0.0:                     # the lane ends or we have changed into it: in front it moves over, else it drops behind us and waits
				if c.s < 24.0: c.v = move_toward(c.v, maxf(me - 6.0, 0.0), 6.5 * delta)
			var free: bool = c.lane == 0.0 and (c.s > 24.0 or c.s < -13.0)      # stays in the lane beside ours while there is one
			if c.lane == 0.0 and not free: c.off = move_toward(c.off, signf(s.side) * maxf(absf(s.side), 3.0), 1.5 * delta); s.side = signf(s.side) * maxf(absf(s.side), 3.0)
			elif c.lane != 0.0: s.side = c.lane
			if free:
				for t: Dictionary in traffic: var u = Vector2(t.x - ctx.x, t.z - ctx.z); if absf(u.dot(ctx.fwd) - c.s) < 16.0 and absf(u.dot(Vector2(-ctx.fwd.y, ctx.fwd.x))) < 1.9: free = false
			if tight and c.s < 30.0 and absf(0.0 if free else s.side) < absf(c.off): pass                 # not towards us now
			elif c.lane != 0.0 or free: c.off = move_toward(c.off, 0.0 if free else s.side, (1.1 if absf(c.off - s.side) > 0.8 or free else 2.5) * delta)
		else:
			var info: Dictionary = c.n._now.info; var tight := _in_our_way(c, float(info.L), float(info.W), true); want = 0.0 if tight else minf(want, _bend(c, true)); c.waits = float(c.get("waits", 0.0)) + delta if (tight or c.get("blocked", false) or float(c.get("waits", 0.0)) > 2.0) and me < 0.5 and c.v < 0.5 else 0.0; c.v = move_toward(c.v, want, (3.0 if want > c.v else 7.0) * delta); c.s -= (c.v + me) * delta
		c.off += _slip(c, delta); var q := way(c.s, c.off + c.aside); var p: Vector3 = q[0]; var d: Vector3 = q[1] if s.way != "oncoming" else -q[1]; var yaw := yaw_of(d); var n: TrafficCar = c.n
		c.yaw = yaw if c.yaw == null else lerp_angle(c.yaw, yaw, 1.0 - exp(-delta * 6.0))
		var L := float(n._now.info.L); var W := float(n._now.info.W) if float(n._now.info.L) > 2.6 else 0.9
<<<<<<< HEAD
=======
		if s.way == "oncoming" and c.has("at") and c.s > 32.0 and c.s < 130.0 and not c.has("asked_") and (way(c.s - 28.0)[1] as Vector3).dot(way(c.s)[1]) < 0.8:
			c.asked_ = true; if _hand_over(s, c): n.visible = false; continue              # we turn off there: it does not come round our corner through the queue
		if c.has("at") and (float(c.get("waits", 0.0)) > 3.0 or c.get("stopped", false)) and _hand_over(s, c): n.visible = false; continue
		if c.has("at") and c.v > 1.0:                             # somebody will be where it will be: it brakes in time, a stop from full speed is no stop
			var f_ := Vector3(-sin(c.yaw), 0.0, -cos(c.yaw)); var soon := traffic.map(func(t: Dictionary) -> Dictionary: return {"x": t.x - sin(t.yaw) * float(t.speed) * 0.8, "z": t.z - cos(t.yaw) * float(t.speed) * 0.8, "y": t.y, "yaw": t.yaw, "kind": t.kind}) if int(s.t * 10.0) != int((s.t - delta) * 10.0) else []
			if not soon.is_empty(): c.near_ = _to_others(p + f_ * (c.v * 0.8 + c.v * c.v / 16.0), c.yaw, L, W, soon, [], c) < 0.4
			if c.get("near_", false): c.v = maxf(c.v - 9.0 * delta, 0.0)
		if not c.has("at") and _to_others(p, c.yaw, L, W, traffic, s.cars, c) < 0.8:      # somebody is where it would begin: it begins further off, and nobody sees it before
			c.s += 6.0 if s.way == "oncoming" else -6.0; c.erase("was"); c.yaw = null; n.visible = false; alive = true; continue
		if c.has("at"):
			var gap_ := _to_others(p, c.yaw, L, W, traffic, s.cars, c)
			if gap_ < 0.35 and gap_ < _to_others(c.at[0], c.at[1], L, W, traffic, s.cars, c) - 0.001: p = c.at[0]; c.yaw = c.at[1]; c.v = 0.0; c.stopped = true
			else: c.stopped = false
>>>>>>> fin/lanes-on-design
		c.blocked = false
		if c.has("at") and absf(p.y - float(ctx.y)) < 2.5:
			var gap := _to_us(p, c.yaw, L, W)
			if gap < ROOM * 0.5 and gap < _to_us(c.at[0], c.at[1], L, W):      # it would come too near: it stands where it was
				p = c.at[0]; c.yaw = c.at[1]; c.v = 0.0; held += 1; c.blocked = true
			if float(c.get("waits", 0.0)) > 2.0 and not (c.get("trail", []) as Array).is_empty():      # nose to nose, each waits for the other: it rolls back the way it came until we get by
				var t: Array = c.trail[-1]; var d_: Vector3 = (t[0] as Vector3) - (c.at[0] as Vector3); var go := 1.3 * delta; c.v = 0.0; c.blocked = true
				if d_.length() <= go: p = t[0]; c.yaw = t[1]; c.trail.pop_back()
				else: p = (c.at[0] as Vector3) + d_.normalized() * go; c.yaw = lerp_angle(c.at[1], t[1], go / d_.length())
<<<<<<< HEAD
			elif c.v > 0.3 and ((c.get_or_add("trail", []) as Array).is_empty() or (c.trail[-1][0] as Vector3).distance_to(p) > 0.5): c.trail.append([p, c.yaw]); if c.trail.size() > 40: c.trail.pop_front()
			if c.blocked:
=======
				var now_ := _to_us(p, c.yaw, L, W); if now_ < 0.12 and now_ < _to_us(c.at[0], c.at[1], L, W): p = c.at[0]; c.yaw = c.at[1]      # its nose swings towards us: not that way
			elif c.v > 0.3 and ((c.get_or_add("trail", []) as Array).is_empty() or (c.trail[-1][0] as Vector3).distance_to(p) > 0.5): c.trail.append([p, c.yaw]); if c.trail.size() > 40: c.trail.pop_front()
			if c.blocked or c.get("stopped", false):
>>>>>>> fin/lanes-on-design
				var u := way(c.s); var e: Vector3 = p - u[0]; c.s += e.dot(u[1]); u = way(c.s); c.off = (p - (u[0] as Vector3)).dot(Vector3(-u[1].z, 0.0, u[1].x)) - c.aside; c.was = [u[0], c.s]
		c.at = [p, c.yaw]; n.position = rel(p); n.rotation.y = c.yaw; n.visible = c.s < 322.0 and c.s > -70.0
		var st := {"id": c.id, "seed": c.id, "speed": c.v, "steer": 0.0, "brake": 0.0, "night": ctx.night, "wetness": ctx.wetness, "indicator": 0}
		if s.get("flash", false):                                  # the Porsche greets first, the other answers
			if c.s < 170.0 and not s.has("asked"): s.asked = s.t
			if s.has("asked"): var u: float = s.t - float(s.asked); wink = blink(u); st.flash = blink(u - 1.1)
		n.drive(st, delta)
		if s.has("paint"): var x: Array = s.paint; n._put("paint", Vector4(x[0], x[1], x[2], x[3]))
		_dress(c, n, s.t)
		if s.get("hop", false): n.position.y += absf(sin(s.t * 5.2)) * 0.16 * clampf(1.4 - absf(c.s - 40.0) / 35.0, 0.0, 1.0); n.rotation.x = 0.05 * sin(s.t * 5.2) * clampf(1.4 - absf(c.s - 40.0) / 35.0, 0.0, 1.0)
		if s.get("trail", false): _ribbon(s, rel(p) + Vector3(0, 0.55, 0) - d * -0.9)
		guests.append({"id": "cast%d" % c.id, "x": p.x, "z": p.z, "yaw": c.yaw, "speed": c.v, "length": L, "width": W, "y": p.y, "hazard": false, "ahead_m": c.s})
		if (c.s > -45.0 if s.way != "pass" else c.s < 318.0) and not (s.way == "pace" and c.s > 318.0) and s.t < 240.0 and not (s.way != "oncoming" and _tired(c, delta)): alive = true      # never taken away in the picture
	return alive

## Half a minute behind us without a way past (a queue, a red lamp, one lane): it has turned off somewhere. Never while it can be seen.
func _tired(c: Dictionary, delta: float) -> bool:
	c.back = float(c.get("back", 0.0)) + delta if c.s < -9.0 else 0.0
	return c.back > 30.0

## Paint, livery and light bar of one car. c.look: {paint, siren, livery}; c also keeps the light bar's nodes.
func _dress(c: Dictionary, n: TrafficCar, t: float) -> void:
	var l: Dictionary = c.get("look", {})
	if l.is_empty(): return
	if l.has("paint"): n._put("paint", Vector4(l.paint[0], l.paint[1], l.paint[2], l.paint[3]))
	if l.get("livery", false) and not c.has("sides"): c.sides = CastStreet.police_sides(n)
	if l.get("siren", false): _siren(c, n, t)
	if l.has("glow"):                                                # coloured light under the sills, as people drive it here at night
		if not c.has("under"): c.under = OmniLight3D.new(); c.under.omni_range = 4.2; c.under.omni_attenuation = 1.3; c.under.light_specular = 0.6; c.under.shadow_enabled = false; c.under.light_color = Color(l.glow[0], l.glow[1], l.glow[2]); c.under.position = Vector3(0, 0.22, 0); n.add_child(c.under)
		c.under.light_energy = 1.6 * ctx.night

func _siren(s: Dictionary, n: Node3D, t: float) -> void:
	if not s.has("bar"):
		var bar := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = Vector3(1.05, 0.09, 0.26); bar.mesh = b; var m := StandardMaterial3D.new(); m.albedo_color = Color(0.03, 0.03, 0.05); m.roughness = 0.15; bar.material_override = m; bar.position = Vector3(0, float(n._now.info.H) + 0.05, 0.15); n.add_child(bar); s.bar = bar; s.glow = CastFx.Points.new(8); n.add_child(s.glow); var l := OmniLight3D.new(); l.omni_range = 26.0; l.light_specular = 0.4; l.position = bar.position + Vector3(0, 0.3, 0); n.add_child(l); s.lamp = l
	var a := fmod(t * 2.6, 1.0); var red := a < 0.5; var on := fmod(a * 6.0, 1.0) < 0.6; var y: float = s.bar.position.y + 0.02; var c := Color(8, 0.25, 0.15) if red else Color(0.2, 0.6, 9)
	for i in 8: s.glow.put(i, Vector3((i % 4 - 1.5) * 0.27, y, 0.15 + (0.17 if i < 4 else -0.17)), 0.42 if on and (i % 4 < 2) == red else 0.0001, c)      # before and behind the bar: inside it nobody saw them
	s.lamp.light_color = Color(1, 0.08, 0.05) if red else Color(0.1, 0.3, 1.0); s.lamp.light_energy = (0.25 + 1.3 * ctx.night) if on else 0.0

func _ribbon(s: Dictionary, p: Vector3) -> void:
	var w = Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2]); var past: Array = s.past
	if past.is_empty() or (past[-1] as Vector3).distance_to(p + w) > 0.45: past.append(p + w)
	if past.size() > 90: past.pop_front()
	for i in 90: s.ribbon.put(i, (past[i] as Vector3) - w if i < past.size() else Vector3(0, -99, 0), 0.7, Color(0.1, 1.6, 2.6) * pow(float(i) / maxf(past.size(), 1.0), 1.6))

# ---------------------------------------------------------------- crashes
## Somebody has telephoned: some seconds after we have passed an accident a police car comes towards us with its lights on, as soon as the road has a place for it.
var _called := 0.0; var _call_ends := 0.0; var _call_seen := 0
func _police_comes() -> void:
	if ctx.now > _call_ends or ctx.now < _called - 60.0 or int(played.get("police_oncoming", 0)) > _call_seen: _called = 0.0; return
	_called = ctx.now + 1.0
	if _on.is_empty() and can("police_oncoming") and _plan and _plan.has_method("play"): _called = ctx.now + 65.0; _plan.play("police_oncoming", ctx.now)

## Accidents out of the real traffic, worked out live (crash.gd). The older recorded ones follow below.
func _open_wreck(s: Dictionary) -> String:
	if not ctx.reacts or ctx.graph == null or not ResourceLoader.exists("res://vehicle/traffic/sedan.tscn"): return "traffic cannot react yet"
	var c = CastCrash.new(); add_child(c); c.setup(self, s); s.nodes.append(c); s.scene = c; s.wait = true; s.e.t1 = float(s.e.t0) + 1800.0; s.p = Vector3(ctx.x, ctx.y, ctx.z); return ""
func _run_wreck(s: Dictionary, delta: float, traffic: Array) -> bool:
	var on: bool = s.scene.run(delta, traffic)
	if s.wait and s.scene.state == "play": s.wait = false; s.t = 0.0
	if not on and s.wait: missed[s.id] = s.scene.why; _failed(s.id)
	elif not on and not s.scene.after: _called = ctx.now + 10.0; _call_ends = ctx.now + 240.0; _call_seen = int(played.get("police_oncoming", 0))
	return on

## A lane beside ours in our direction at s metres ahead: its sideways distance, 0 if none.
func beside(s: float) -> float:
	var g: Object = ctx.graph
	if g == null: return 0.0
	var q := way(s); var p: Vector3 = q[0]; var d: Vector3 = q[1]; var right := Vector2(-d.z, d.x); var best := 0.0
	for e: int in g.edges_near(p.x, p.z, 14.0):
		for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
			for u in range(0, int(g.lane_len[l]) + 1, 6):
				var x: Vector3 = g.pos(l, u); var v := Vector2(x.x - p.x, x.z - p.z)
				if absf(v.x * d.x + v.y * d.z) > 4.0 or absf(x.y - p.y) > 2.0: continue
				var h: Vector2 = g.dir(l, u); var side := v.dot(right)
				if h.x * d.x + h.y * d.z > 0.95 and absf(side) > 2.4 and absf(side) < 5.0 and (best == 0.0 or side > best): best = side
	return best

## Nobody else in that strip: cars of the director between a and b metres ahead, near `side`.
func _clear(a: float, b: float, side: float, traffic: Array) -> bool:
	for s in range(int(a), int(b), 6):
		var p: Vector3 = way(s, side)[0]
		for t: Dictionary in traffic: if Vector2(t.x - p.x, t.z - p.z).length() < 6.5: return false
	return true

## True if we already look along the way at that point: not before a corner that hides it.
func in_view(s: float) -> bool:
	var q := way(s); var v := Vector2(q[0].x - ctx.x, q[0].z - ctx.z); return v.dot(ctx.fwd) > v.length() * 0.975 and Vector2(q[1].x, q[1].z).normalized().dot(ctx.fwd) > 0.95

func _open_crash(s: Dictionary) -> String:
	var traffic: Array = ctx.traffic; var mirror := 1.0
	if s.at == "road":                                             # it overtakes us first, then loses the car 130 m ahead or farther
		if ctx.speed < 5.0: return "wait"
		var at := ruler(222.0, 96.0)
		if at < 0.0: return "wait"
		var side := beside(at + 40.0)
		if side == 0.0: return "no second lane"
		mirror = signf(side); var rest: Vector3 = way(at + 55.0)[0] + (way(at + 55.0)[1] as Vector3) * 31.0 + Vector3(-(way(at + 55.0)[1] as Vector3).z, 0, (way(at + 55.0)[1] as Vector3).x) * 4.1 * mirror
		for u in range(int(at) + 20, 336, 5): if (way(u)[0] as Vector3).distance_to(rest) < 3.9: return "our own way goes through there"
		var q := way(at + 55.0); s.d = q[1]; s.actor = _actor(s, q[0], yaw_of(q[1])); s.actor.scale = Vector3(mirror, 1, 1); s.actor.visible = false; s.side = side
		if people: people.keep_out(q[0], 60.0, q[1], side)
		s.mirror = mirror; s.actor.rotation.x = asin(clampf((q[1] as Vector3).y, -0.12, 0.12))
		var c := _car("wedge", 3); s.nodes.append(c); s.guest = {"n": c, "s": -34.0, "v": ctx.speed + 5.0}; s.wait = true; return ""
	var at := ruler(clampf(float(s.e.distance), 116.0, 150.0), 88.0)      # its cars begin there: near by they would appear out of nothing
	if at > 0.0: at += 32.0                                             # the ruler begins where the recording does
	if at < 0.0 or not in_view(at): return "wait"
	var side := oncoming(at + 10.0)
	if s.a in ["hydrant", "aftermath", "snowbank"] and side != 0.0: side = lanes_towards(at + 10.0)[-1]      # these happen at the kerb
	var same := false
	if side == 0.0 and s.a == "hydrant": side = beside(at + 10.0); same = side != 0.0                     # a one-way avenue: the cab ahead of us in the kerb lane
	if side == 0.0 or absf(side) < 2.9 or not _clear(14.0, at + 70.0, side, traffic): return "wait"
	if s.a == "merge_touch" and not (two_towards(at - 20.0) and two_towards(at + 10.0) and two_towards(at + 32.0)): return "no two lanes"
	side += signf(side) * (clampf(3.75 - absf(side), 0.0, 1.0) + {"merge_touch": 0.35, "aftermath": -3.0, "spill_boxes": 0.8, "spill_lemons": 0.8, "hydrant": 0.4}.get(s.a, 0.0))      # wrecks come to rest a metre nearer to us: room for it
	var q := way(at + 8.0, side); var d: Vector3 = q[1] if same else -q[1]; s.d = d; s.actor = _actor(s, q[0], yaw_of(d)); s.actor.scale.x = -1.0 if same and side < 0.0 else 1.0; s.actor.rotation.x = asin(clampf(d.y, -0.12, 0.12))
	if parked: parked.keep_out(q[0], 48.0, q[1], side)
	if people: people.keep_out(q[0], 46.0, q[1], side)
	return ""

func _run_crash(s: Dictionary, delta: float, traffic: Array) -> bool:
	var a: CastActor = s.actor; a.position = rel(s.p)
	if s.get("wait", false):
		s.t = 0.0; var c: Dictionary = s.guest; var begin: Vector3 = s.p - s.d * 60.0; var v := begin - Vector3(ctx.x, ctx.y, ctx.z); var gap: float = v.dot(Vector3(ctx.fwd.x, 0, ctx.fwd.y)) - c.s; var want := 25.0
		for t: Dictionary in traffic: var u := Vector2(t.x - ctx.x, t.z - ctx.z); var f := u.dot(ctx.fwd); if absf(u.dot(Vector2(-ctx.fwd.y, ctx.fwd.x)) - s.side) < 1.9 and f > c.s + 2.0 and f < c.s + 10.0 + c.v * 0.9: want = minf(want, float(t.speed))
		c.v = move_toward(c.v, want, 4.5 * delta); c.s += (c.v - ctx.speed) * delta; c.side = float(c.get("side", s.side)) + _slip(c, delta); var q := way(c.s, c.side); var n: TrafficCar = c.n; n.position = rel(q[0]); n.rotation.y = yaw_of(q[1]); n.drive({"id": 77, "seed": 3, "speed": c.v, "night": ctx.night, "wetness": ctx.wetness}, delta)
		var o: Array = a.info.get("paint", [0.62, 0.13, 0.01]); if o.size() == 3: n._put("paint", Vector4(o[0], o[1], o[2], 0.3))
		guests.append({"id": "spin", "x": q[0].x, "y": q[0].y, "z": q[0].z, "yaw": yaw_of(q[1]), "speed": c.v, "length": 4.5, "width": 1.95, "hazard": false, "ahead_m": c.s})
		if gap <= 0.0 and not s.get("off", false):
			s.off = c.v < 17.0 or along(s.p) < 105.0                  # too slow or too near: nothing happens, it was just a passing car
			if not s.off: s.wait = false; a.visible = true; n.visible = false
		return c.s < 235.0 and c.s > -60.0 if s.get("off", false) else float(ctx.now) < float(s.e.t0) + 60.0
	for b: Array in BANGS.get(s.a, []): if s.t >= b[0] and s.t - delta < b[0]: bangs.append([b[1], b[2], s.p])
	var t: float = fmod(s.t, a.seconds) if s.get("loop", false) else s.t; a.at(t); var over: bool = s.t >= a.seconds
	if over and not s.get("loop", false): a.set_look("lamp", 1.0 if fmod(s.t, 0.7) < 0.35 else 0.15)                     # hazards go on blinking
	if not s.has("smoke") and s.t > 1.2 and s.a in ["spin_wet"]: s.smoke = CastFx.cloud({"color": Color(0.72, 0.73, 0.74), "size": 3.6, "grow": 4.0, "life": 2.8, "n": 60, "speed": Vector3(0, 0.8, 0), "spread": 60.0, "box": Vector3(0.9, 0.1, 1.6), "alpha": 0.34, "drag": 0.5}); add_child(s.smoke); s.nodes.append(s.smoke)
	if s.get("water", false) and not s.has("jet") and s.t > 1.9:
		s.jet = CastFx.cloud({"color": Color(0.80, 0.86, 0.90), "size": 1.1, "grow": 5.0, "life": 1.9, "n": 130, "speed": Vector3(0, 11.5, 0), "spread": 5.0, "gravity": Vector3(0, -9.8, 0), "alpha": 0.55}); a.add_child(s.jet); s.jet.position = _hydrant(a)
	var k := 0
	for i: int in _bodies(a):
		if not a.shows(i, t): continue
		var w: Vector3 = a.transform * a.where(i, t); var h: Vector3 = w + Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2]); var past: Vector3 = a.transform * a.where(i, maxf(t - 0.2, 0.0) if a.shows(i, maxf(t - 0.2, 0.0)) else t); var v := (w - past).length() / 0.2; var yaw: float = yaw_of(a.transform.basis * a.points(i, t)) if not "INC_" in String(a.info.parts[i]) else yaw_of(s.d)
		if s.has("smoke") and k == 0: s.smoke.position = w; s.smoke.emitting = v > 2.0
		guests.append({"id": "wreck%d" % k, "x": h.x, "y": s.p.y, "z": h.z, "yaw": yaw, "speed": 0.0 if v < 0.5 else v, "length": 8.0 if s.a.begins_with("spill") else 5.0, "width": 2.3, "hazard": s.t > 1.0, "ahead_m": along(h)}); k += 1
	# taken away once behind us, or after 40 s as soon as nobody can see it
	s.stuck = (float(s.get("stuck", 0.0)) + delta) if ctx.speed < 0.4 and guests.any(func(g: Dictionary) -> bool: return g.hazard and g.ahead_m > 0.0 and g.ahead_m < 22.0) else 0.0
	if s.stuck > 60.0: return false                                  # we stand behind it: a minute is enough
	var f := along(s.p); return f > -60.0 and not (s.t > 40.0 and (f < -20.0 or f > 260.0)) and s.t < 240.0

var _body_cache := {}
func _bodies(a: CastActor) -> Array:
	var key: String = String(a.info.name)
	if not _body_cache.has(key):
		var l := []
		for i in a.info.parts.size(): if String(a.info.parts[i]).to_lower().ends_with("_body") or String(a.info.parts[i]).to_lower().ends_with("body") or String(a.info.parts[i]) in ["INC_boxes", "INC_lemons"]: l.append(i)
		_body_cache[key] = l
	return _body_cache[key]

func _hydrant(a: CastActor) -> Vector3:
	var i := -1
	for k in a.info.parts.size(): if "stub" in String(a.info.parts[k]).to_lower(): i = k; break
	return Vector3(3.4, 0.2, -8.0) if i < 0 else a.where(i, a.seconds) + Vector3(0, 0.15, 0)

# ---------------------------------------------------------------- sea
## They swim across or along our view and come up three times over; each recording begins and ends under water.
func _open_sea(s: Dictionary) -> String:
	var c := _course(3.0, 24.0, 70.0 + ctx.speed * 1.5, minf(110.0 + ctx.speed * 4.0, float(s.most)) if s.a == "dolphins" else float(s.most) + ctx.speed * 6.0, 120.0, 1.1)      # near enough from the start: when the Porsche had to stop, dolphins 220 m off stayed specks
	if c.is_empty(): return "no water in view"
	var by := 1e9; var to := Vector3.ZERO; for m in range(20, 380, 20): var q: Vector3 = way(m)[0]; var u := Vector3(q.x - c[0].x, 0, q.z - c[0].z); if u.length() < by: by = u.length(); to = u
	c[0] += to.normalized() * clampf(by - 34.0, 0.0, 24.0)           # the points lie 45 m and more from the shore; they come nearer
	s.d = c[1]; s.actor = _actor(s, c[0], yaw_of(c[1])); s.spray = {}; s.round = 0; s.actor.add_to_group("wakes"); s.actor.set_meta("wake", [3.0, 3.0, 1.2]); return ""

func _run_sea(s: Dictionary, _d: float, _t: Array) -> bool:
	var a: CastActor = s.actor; var n := int(s.t / a.seconds)
	if n > s.round:
		s.round = n; s.spray = {}
		if wet(s.p + s.d * 34.0): s.p += s.d * 34.0                    # else the shore or the causeway itself: they stay
	var t := fmod(s.t, a.seconds); a.at(t)
	a.position = rel(s.p); var i := 0
	for c: Array in a.info.cues:
		if t > float(c[1]) and not s.spray.has(i) and not "ring" in String(c[0]):
			s.spray[i] = true; var blow := "blow" in String(c[0]); var f := CastFx.cloud({"color": Color(0.85, 0.89, 0.92), "size": 2.6 if blow else 1.3, "grow": 3.0, "life": 2.6 if blow else 1.1, "n": 26, "speed": Vector3(0, 5.5 if blow else 3.2, 0), "spread": 9.0 if blow else 42.0, "gravity": Vector3(0, -1.2 if blow else -6.0, 0), "drag": 1.4, "alpha": 0.5, "once": true}); a.add_child(f); f.position = Vector3(c[2][0], c[2][2] + 0.1, -c[2][1]); f.emitting = true
		i += 1
	return n < 3 and along(s.p) > -120.0

## A place and a course on open water that bring the boat from afar into our view and keep it there: we follow our street at our speed (beyond 390 m straight on). [place, direction] or [].
## close: metres at which it is well seen. Counted in plain numbers and only the best few are looked at for houses: about 4 ms.
func _course(v: float, seconds: float, near := 330.0, far_ := 800.0, close := 220.0, good := 0.4) -> Array:
	var here := Vector2(ctx.x, ctx.z); var from := _waters(near, far_).filter(func(w: Vector2) -> bool: return absf((w - here).angle_to(ctx.look)) < 0.60); var steps := mini(int(seconds / 3.0), 8); var list := []; var turn: float = ctx.fwd.angle_to(ctx.look); var we := PackedVector2Array(); var look := PackedVector2Array()
	if from.is_empty(): return []
	for i in steps + 1:                                            # where we are and where we look, every 3 s
		var m: float = maxf(ctx.speed, 8.0) * 3.0 * i; var q := way(minf(m, 380.0)); var f := Vector2(q[1].x, q[1].z).normalized(); we.append(Vector2(q[0].x, q[0].z) + f * maxf(m - 380.0, 0.0)); look.append(f.rotated(turn))
	for n in mini(from.size(), 14):
		var w: Vector2 = from[(n * 7919 + int(ctx.x)) % from.size()]
		for k in 10:
			var d := Vector2.from_angle(TAU * k / 10.0); var sum := 0.0
			for i in range(1, steps + 1):
				var q := w + d * (v * 3.0 * i)
				if not _water.has(Vector2i(floori(q.x / 60.0), floori(q.y / 60.0))): sum -= 0.3 * (steps - i); break
				var u := q - we[i]; var f := look[i]; var a := u.dot(f)
				if a > 20.0 and absf(u.cross(f)) < a * 0.46: var c := close / a; sum += minf(c * c, 2.5)
			if sum > good: list.append([sum, w, d])
			if v == 0.0: break
	list.sort_custom(func(a: Array, b: Array) -> bool: return a[0] > b[0])
	for q: Array in list.slice(0, 5): var p := Vector3(q[1].x, ctx.sea, q[1].y); if _sees(p): return [p, Vector3(q[2].x, 0, q[2].y)]
	return []

func _open_boat(s: Dictionary) -> String:
	var n := int(s.get("n", 1)); var c := _course(float(s.v), float(s.e.t1) - float(s.e.t0))
	if c.is_empty(): return "no water in view"
	var p: Vector3 = c[0]; var best: Vector3 = c[1]
	s.d = best; s.boats = []; s.p0 = p
	for k in n:
		var q := p - best * 38.0 * k + Vector3(-best.z, 0, best.x) * 14.0 * (k % 2); var a := _actor(s, q, yaw_of(best)); s.boats.append([a, q])
		if float(s.v) > 0.0: a.add_to_group("wakes"); a.set_meta("wake", [float(s.v), float(a.info.box[1][2]) - float(a.info.box[0][2]), float(a.info.box[1][0]) - float(a.info.box[0][0])])      # the sea draws its waves (ocean.gd)
		if float(s.v) > 0.0: var big: float = absf(a.info.box[0][2]) ; var w := CastFx.cloud({"color": Color(0.86, 0.90, 0.92), "size": 0.9 + big * 0.42, "grow": 3.5, "life": clampf(float(s.v) * 0.7, 3.0, 11.0), "n": 70, "speed": Vector3(0, 0.15, 0.4), "spread": 40.0, "box": Vector3(big * 0.16, 0.05, 0.4), "alpha": 0.5, "reach": 260.0}); a.add_child(w); w.position = Vector3(0, 0.12, float(a.info.box[1][2]) * 0.92); w.emitting = true
		if s.id == "speedboat" and float(s.v) > 0.0: var plume := CastFx.cloud({"color": Color(0.92, 0.94, 0.95), "size": 1.6, "grow": 2.2, "life": 1.1, "n": 18, "speed": Vector3(0, 7.5, 0.2), "spread": 14.0, "gravity": Vector3(0, -6.0, 0), "alpha": 0.55, "reach": 80.0}); a.add_child(plume); plume.position = Vector3(0, 0.5, float(a.info.box[1][2]) * 0.7); plume.emitting = true ## spray to about 4.7 m, over the wall; the only extra texture is the existing puff
	if s.get("shore", false): s.boats[0][0].rotation.z = 0.16
	return ""

## The course was laid for the speed we had. When a lamp or a queue holds us, a boat that is still a speck comes round towards our shore, in a wide bend and only where it has water before it.
func _steer(s: Dictionary, delta: float) -> void:
	if float(s.v) < 3.5: return
	var p: Vector3 = s.boats[0][1]; s.look_t = float(s.get("look_t", 0.0)) - delta
	if s.look_t <= 0.0:
		s.look_t = 0.6; s.turn = 0.0
		var clear := func(d: Vector3) -> bool: return wet(p + d * 60.0) and wet(p + d * 110.0)
		if not clear.call(s.d):                                   # water ends before it: round, to the side that has some
			for a: float in [0.5, -0.5, 1.0, -1.0, 1.7, -1.7]: if clear.call((s.d as Vector3).rotated(Vector3.UP, -a)): s.turn = signf(a) * 0.3; break
		elif along(p) > 60.0:
			var q: Vector3 = way(clampf(90.0 + ctx.speed * 4.0, 90.0, 260.0))[0]; var v := Vector3(p.x - q.x, 0, p.z - q.z); var to := q + v.normalized() * 100.0 - p
			if v.length() > 190.0: var off := Vector2(s.d.x, s.d.z).angle_to(Vector2(to.x, to.z)); if absf(off) > 0.12 and clear.call((s.d as Vector3).rotated(Vector3.UP, -signf(off) * 0.4)): s.turn = signf(off) * 0.13
	var now := move_toward(float(s.get("turns", 0.0)), float(s.get("turn", 0.0)), delta * 0.15); s.turns = now
	if absf(now) < 0.0005: return
	s.d = s.d.rotated(Vector3.UP, -now * delta); for b: Array in s.boats: b[0].rotation.y = yaw_of(s.d)

func _run_boat(s: Dictionary, delta: float, _t: Array) -> bool:
	_steer(s, delta)
	for b: Array in s.boats: b[1] += s.d * float(s.v) * delta; b[0].position = rel(b[1]); b[0].at(fmod(s.t, b[0].seconds) if float(s.v) > 0.0 else 0.0); b[0].set_look("lamp", ctx.night)
	return (wet(s.boats[0][1]) or s.t < 5.0) and ctx.now < float(s.e.t1) + 20.0 and along(s.boats[0][1]) > -200.0

# ---------------------------------------------------------------- air
func _open_fly(s: Dictionary) -> String:
	# The chase camera sees 27 degrees to each side and about 13 up; houses close the sides. So: near the middle, low above the roofs, on a slanting course.
	var least := 45.0 if s.a == "drone" else 170.0 if s.a == "seaplane" else 260.0; var r := clampf(float(s.e.distance), least, 5000.0); var out := Vector3(ctx.look.x, 0, ctx.look.y).rotated(Vector3.UP, -float(s.e.bearing) * 0.22); var h := clampf(r * 0.17, minf(float(s.h), 24.0), maxf(float(s.h), r * 0.13)); var turn := (0.75 + 0.35 * sin(float(int(s.e.seed) % 100))) * float(s.e.side); var course := out.rotated(Vector3.UP, turn)
	if s.a != "drone" and (_walled(way(60.0)[0], 20.0) or _walled(way(110.0)[0], 20.0)):           # between towers only the slot over the avenue is open
		var d: Vector3 = way(150.0)[1]; out = Vector3(d.x, 0, d.z).normalized().rotated(Vector3.UP, -float(s.e.bearing) * 0.05); course = out.rotated(Vector3.UP, PI - 0.10 * float(s.e.side)) if int(s.e.seed) % 2 else out.rotated(Vector3.UP, 0.08 * float(s.e.side)); r = clampf(r, 260.0, 520.0); h = r * 0.165
	var way_ := float(s.v) * (float(s.e.t1) - float(s.e.t0)); var mid := Vector3(ctx.x, ctx.y + h, ctx.z) + out * r; s.fleet = []; s.d = course
	for k in int(s.get("n", 1)):
		var g := float(s.get("gap", 130.0)); var q := mid - course * (minf(way_ * 0.3, r * 0.35) if not s.get("drift", false) else 0.0) - course * g * k + Vector3(0, sin(k * 2.4) * g * 0.25, 0) + out * cos(k * 1.7) * g * 0.8; var a := _actor(s, q, yaw_of(course)); a.far_level = 1200.0; s.fleet.append([a, q])
	if s.get("banner", false):                                         # letters one behind the other on a line, as the beach planes tow them; both sides readable
		var m := MeshInstance3D.new(); var tx := TextMesh.new(); tx.text = BANNERS[int(s.e.seed) % BANNERS.size()]; tx.font_size = 128; tx.pixel_size = 0.0165; tx.depth = 0.0; tx.curve_step = 6.0; m.mesh = tx; var mat := StandardMaterial3D.new(); mat.albedo_color = Color(0.36, 0.012, 0.012); mat.cull_mode = BaseMaterial3D.CULL_DISABLED; mat.roughness = 0.9; m.material_override = mat; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(m); s.nodes.append(m); s.banner_ = m; var line := MeshInstance3D.new(); var cy := CylinderMesh.new(); cy.top_radius = 0.025; cy.bottom_radius = 0.025; cy.height = 22.0; cy.radial_segments = 4; line.mesh = cy; line.material_override = mat; line.rotation.z = PI / 2.0; line.position.x = tx.get_aabb().size.x * 0.5 + 11.0; m.add_child(line); s.long = tx.get_aabb().size.x * 0.5 + 27.0
	if s.get("light", false): var b := CastFx.beam(maxf(h, 60.0) * 1.15, 0.5, 11.0, Color(0.80, 0.88, 1.0, 0.16)); add_child(b); s.nodes.append(b); s.beam = b
	return ""

func _run_fly(s: Dictionary, delta: float, _t: Array) -> bool:
	var seen := false
	for f: Array in s.fleet:
		f[1] += s.d * float(s.v) * delta - Vector3(0, float(s.get("sink", 0.0)) * delta, 0); if f[1].y < ctx.sea + 1.0: return false
		f[0].position = rel(f[1]); f[0].at(fmod(s.t + f[0].get_index() * 0.7, f[0].seconds)); f[0].set_look("lamp", lerpf(0.25, 1.0, ctx.night)); if far(f[1]) < 7000.0 and along(f[1]) > -300.0: seen = true
	if s.has("banner_"):                                             # read from where we are: the letters run with the flight or against it
		var c: Vector3 = s.d; var f0: Node3D = s.fleet[0][0]; var see: Vector3 = f0.position - (ctx.eye as Vector3); var flip := -1.0 if c.cross(Vector3.UP).dot(see) > 0.0 else 1.0; s.banner_.position = f0.position - c * float(s.long) + Vector3(0, -1.0 + 0.25 * sin(s.t * 1.7), 0); s.banner_.basis = Basis(Vector3.UP, atan2(-c.z, c.x) if flip < 0.0 else atan2(c.z, -c.x))
		(s.banner_.get_child(0) as Node3D).position.x = absf((s.banner_.get_child(0) as Node3D).position.x) * (1.0 if flip < 0.0 else -1.0)
	if s.has("beam"): var a: Vector3 = s.fleet[0][0].position + Vector3(0, -1.6, 0); var side: Vector3 = s.d.cross(Vector3.UP); s.beam.look_at_from_position(a, a + Vector3.DOWN + s.d * (0.25 + 0.30 * sin(s.t * 0.31)) + side * 0.45 * sin(s.t * 0.53 + 1.0), s.d)      # looking for somebody
	return seen and ctx.now < float(s.e.t1) + 45.0

## An actor with its own path that passes the car's view once.
func _open_pass(s: Dictionary) -> String:
	var r := clampf(float(s.e.distance), 38.0, float(s.get("most", 220.0))); var p: Vector3; var d: Vector3
	var hh := minf(float(s.h), 1.5 + maxf(r, 28.0) * tan(0.16)) ## stay under the chase camera's sky
	if s.get("at", "") == "walk":
		p = _near_walk(clampf(30.0 + ctx.speed * 2.2, 34.0, 64.0))
		if p == Vector3.INF or far(p) > 70.0: return "no pavement in view"      # farther off they have flown before we are there
		var over := Vector3(ctx.fwd.x, 0, ctx.fwd.y); over = over.rotated(Vector3.UP, 0.4 * signf(Vector2(p.x - ctx.x, p.z - ctx.z).dot(Vector2(-ctx.fwd.y, ctx.fwd.x))))      # up and over the street, in front of us
		s.actor = _actor(s, p + Vector3(0, hh, 0), yaw_of(over)); return ""
	if s.get("along", false):
		var at := straight(minf(r, 60.0), 90.0, 0.09)
		if at < 0.0: return "wait"
		var q := way(at + 45.0); p = q[0]; d = q[1]
		if s.has("tall") and not _walled(p, float(s.tall)): return "wait"
	else:
		var out := Vector3(ctx.look.x, 0, ctx.look.y).rotated(Vector3.UP, -float(s.e.bearing) * 0.5); p = Vector3(ctx.x, ctx.y, ctx.z) + out * (r + minf(ctx.speed, 32.0) * 5.0); d = out.rotated(Vector3.UP, 1.2 * float(s.e.side))      # we meet them in the middle of their way: at 100 km/h that is 140 m farther on
	s.actor = _actor(s, p + Vector3(0, hh, 0), yaw_of(d)); s.actor.far_level = 160.0; s.actor.scale = Vector3.ONE * float(s.get("scale", 1.0))
	if s.has("wash"): s.actor.set_look("wash", Color(s.wash[0], s.wash[1], s.wash[2]))
	if s.get("holo", false): s.actor.set_look("gain", 1.6)
	return ""

func _run_pass(s: Dictionary, _d: float, _t: Array) -> bool:
	var a: CastActor = s.actor; a.at(s.t); a.position = rel(s.p); _rim(s); return s.t < a.seconds

## A soft edge of city light on a lone figure at night: a small lamp above and behind it, seen from us.
func _rim(s: Dictionary) -> void:
	if ctx.night < 0.2 or not s.a in ["acrobat", "glide_partner", "ledge_watcher"]: return
	if not s.has("rim"): var l := OmniLight3D.new(); l.omni_range = 6.5; l.light_color = Color(0.72, 0.84, 1.0); l.shadow_enabled = false; add_child(l); s.nodes.append(l); s.rim = l
	var a: CastActor = s.actor; var w: Vector3 = a.transform * a.where(0, minf(s.t, a.seconds)); s.rim.position = w + (w - (ctx.eye as Vector3)).normalized() * 1.7 + Vector3(0, 1.9, 0); s.rim.light_energy = 2.6 * ctx.night

func _near_walk(r: float) -> Vector3:
	var best := Vector3.INF; var score := 1e9
	for i in roofs(ctx.x, ctx.z, 100.0, _walks):
		var p := _walk[i]; var f := along(p)
		var aside := absf(Vector2(p.x - ctx.x, p.z - ctx.z).dot(ctx.fwd.orthogonal()))
		if f < 28.0 or f > 95.0 or aside > f * 0.24: continue               # inside the lens, not down a side street
		var q = absf(far(p) - r) + aside * 0.7
		if q < score: score = q; best = p
	return best

func _walled(p: Vector3, h: float) -> bool:
	var l := false; var r := false; var d := Vector3(ctx.fwd.x, 0, ctx.fwd.y)
	for i in roofs(p.x, p.z, 42.0):
		var v := _ledges[i] - p
		if Vector2(v.x, v.z).length() < 42.0 and _ledges[i].y - p.y > h: if v.x * -d.z + v.z * d.x > 0.0: r = true
		else: l = true
	return l and r

func _open_ledge(s: Dictionary) -> String:
	var best := -1; var score := 1e9
	for i in roofs(ctx.x, ctx.z, 135.0):
		var p := _ledges[i]; var f := along(p); var h: float = p.y - ctx.y
		if f < 32.0 or f > 130.0 or h < 6.0 or h > 24.0: continue
		var side = Vector2(p.x - ctx.x, p.z - ctx.z).dot(ctx.fwd.orthogonal())
		if absf(side) > minf(30.0, f * 0.40) or h > f * 0.19: continue                          # inside the picture
		var out := Vector3(-sin(_ledge_a[i * 2]), 0, -cos(_ledge_a[i * 2])); var to := Vector3(ctx.x - p.x, 0, ctx.z - p.z).normalized(); var q := absf(f - 55.0) + absf(h - 11.0) * 2.0 - out.dot(to) * 20.0
		if q < score: score = q; best = i
	if best < 0: return "wait"
	s.actor = _actor(s, _ledges[best], _ledge_a[best * 2]); return ""

func _run_ledge(s: Dictionary, _d: float, _t: Array) -> bool:
	var a: CastActor = s.actor; a.at(minf(s.t, a.seconds)); a.position = rel(s.p); _rim(s); return s.t < a.seconds and along(s.p) > -30.0

## Stands somewhere beyond the road: only where the ground is known not to be a street or a house is left to the place; far ones stand on the horizon.
func _open_stand(s: Dictionary) -> String:
	var r := clampf(float(s.e.distance), float(s.get("least", 90.0)), float(s.get("most", 6000.0))); var out := Vector3(ctx.look.x, 0, ctx.look.y).rotated(Vector3.UP, -clampf(float(s.e.bearing), -0.45, 0.45)); var p := Vector3(ctx.x, ctx.y, ctx.z) + out * r; var h: Variant = ctx.ground.call(p)
	if h == null and r < 700.0: return "no known ground"
	if h != null: p.y = h
	s.actor = _actor(s, p, yaw_of(-out) if s.get("face", false) else yaw_of(out.cross(Vector3.UP))); s.actor.far_level = 200.0; return ""

func _run_stand(s: Dictionary, _d: float, _t: Array) -> bool:
	var a: CastActor = s.actor; a.at(minf(s.t, a.seconds)); a.position = rel(s.p); return s.t < a.seconds and along(s.p) > -60.0

# ---------------------------------------------------------------- effects
func _open_steam(s: Dictionary) -> String:
	var at := clampf(float(s.e.distance), 24.0, 48.0); var q := way(at, 1.9 * float(s.e.side)); s.p = q[0]
	var f = CastFx.cloud({"color": Color(0.93, 0.93, 0.92), "size": 3.6, "grow": 5.0, "life": 4.6, "n": 110, "speed": Vector3(0, 2.6, 0), "spread": 10.0, "gravity": Vector3(ctx.wind.x * 0.10, 0.25, ctx.wind.y * 0.10), "drag": 0.3, "alpha": 0.62}); add_child(f); s.nodes.append(f); s.f = f; return ""
func _run_steam(s: Dictionary, _d: float, _t: Array) -> bool: s.f.position = rel(s.p); s.f.emitting = s.t < 12.0; return s.t < 17.0 and along(s.p) > -30.0

func _open_geyser(s: Dictionary) -> String:
	var out := Vector3(ctx.look.x, 0, ctx.look.y).rotated(Vector3.UP, -float(s.e.bearing) * 0.7); s.p = Vector3(ctx.x, ctx.y, ctx.z) + out * clampf(float(s.e.distance), 150.0, 700.0); var h: Variant = ctx.ground.call(s.p)
	if h == null: return "no known ground"
	s.p.y = h; var f = CastFx.cloud({"color": Color(0.86, 0.88, 0.90), "size": 9.0, "grow": 5.0, "life": 5.0, "n": 160, "speed": Vector3(0, 26.0, 0), "spread": 5.0, "gravity": Vector3(ctx.wind.x * 0.3, -6.5, ctx.wind.y * 0.3), "drag": 1.0, "alpha": 0.6, "reach": 80.0}); add_child(f); s.nodes.append(f); s.f = f; return ""
func _run_geyser(s: Dictionary, _d: float, _t: Array) -> bool: s.f.position = rel(s.p); s.f.emitting = s.t > 1.0 and s.t < 11.0; return s.t < 18.0

func _open_petals(s: Dictionary) -> String:
	var f = CastFx.cloud({"color": Color(0.85, 0.52, 0.60), "size": 0.045, "grow": 1.0, "life": 9.0, "n": 420, "speed": Vector3(0.6, -0.5, 0.2), "spread": 60.0, "gravity": Vector3(ctx.wind.x * 0.05, -0.12, ctx.wind.y * 0.05), "box": Vector3(22, 6, 30), "alpha": 1.0, "reach": 60.0}); add_child(f); s.nodes.append(f); s.f = f; return ""
func _run_petals(s: Dictionary, _d: float, _t: Array) -> bool: var q := way(24.0); s.f.position = rel(q[0]) + Vector3(0, 6.5, 0); return ctx.now < float(s.e.t1)

## Lights on lines across the street, between the houses, along the way ahead.
## Lights of the season on the fronts along the way ahead: a hanging string under the edge of each roof (or at the second floor), warm on most houses, coloured on some. All of them one draw.
const HOMES := 34; const BULBS := 18
func _open_strings(s: Dictionary) -> String:
	if ctx.slug == "miami" and at_m >= 0.0 and (at_m < 2300.0 or at_m > _line.size() * 5.0 - 1640.0): return "core/holiday.gd has dressed these fronts"      # the hotels of Ocean Drive and Collins Avenue
	s.homes = {}; s.next = 0.0; s.free = range(HOMES); s.pts = CastFx.Points.new(HOMES * BULBS); add_child(s.pts); s.nodes.append(s.pts); s.at = 1e12; for i in HOMES * BULBS: s.pts.put(i, Vector3(0, -999, 0), 0.001, Color.BLACK)
	return ""
func _run_strings(s: Dictionary, delta: float, _t: Array) -> bool:
	if s.at != ctx.origin[0] + ctx.origin[2] * 3.0: s.at = ctx.origin[0] + ctx.origin[2] * 3.0; s.homes.clear(); s.free = range(HOMES); s.next = 0.0
	s.pts.visible = ctx.night > 0.05; s.next -= delta
	if s.next > 0.0: return ctx.now < float(s.e.t1)
	s.next = 0.5
	for i: int in s.homes.keys(): if along(_ledges[i]) < -25.0 or far(_ledges[i]) > 230.0:
		for b in BULBS: s.pts.put(int(s.homes[i]) * BULBS + b, Vector3(0, -999, 0), 0.001, Color.BLACK)
		s.free.append(s.homes[i]); s.homes.erase(i)
	var warm := [Color(1.0, 0.56, 0.22), Color(1.0, 0.56, 0.22), Color(1.0, 0.70, 0.42)]; var gay := [Color(1.0, 0.10, 0.05), Color(0.10, 0.85, 0.16), Color(1.0, 0.55, 0.12), Color(0.12, 0.30, 1.0)]; var spook := [Color(1.0, 0.30, 0.03), Color(0.45, 0.08, 0.95)]; var put := 0
	for i in roofs(ctx.x, ctx.z, 210.0):
		if put >= 6 or s.free.is_empty(): break                       # a few at a time
		var p := _ledges[i]; var h := hash([i, 31]) & 0x7fffffff
		if s.homes.has(i) or h % 5 == 0 or along(p) < 12.0 or far(p) > 210.0: continue
		var yaw := _ledge_a[i * 2]; var out := Vector3(-sin(yaw), 0, -cos(yaw)); var right := Vector3(-out.z, 0, out.x); var y := minf(p.y - 0.5, _ledge_a[i * 2 + 1] + 6.6 + (h >> 4) % 3 * 0.5); var tone: Array = spook if s.get("warm", false) else gay if (h >> 7) % 4 == 0 else warm; var slot: int = s.free.pop_back(); s.homes[i] = slot; put += 1
		for b in BULBS: var u := (b + 0.5) / BULBS; var sag := absf(sin(u * PI * 3.0)) * 0.34; s.pts.put(slot * BULBS + b, rel(Vector3(p.x, y - sag, p.z) + out * 0.32 + right * (u - 0.5) * 6.4), 0.13, (tone[b % tone.size()] as Color) * 7.0)
	return ctx.now < float(s.e.t1)

func _open_sky(s: Dictionary) -> String:
	if s.f == "rainbow":
		var sun: Vector3 = ctx.get("sun", Vector3(0.2, 0.3, 0.9))
		if sun.y < 0.04 or sun.y > 0.6: return "wait" ## do not start a bow the sky show would kill at once
	if s.f == "fireworks" and ctx.slug == "miami" and (String(s.id).begins_with("new_year") or CastHeavens.Plan.show_time(ctx.now) >= -0.5): return "heavens.gd runs it by the calendar"
	if s.f != "rocket" and not s.get("day", false) and ctx.night < 0.25: return "too light"
	var n: Node3D = load("res://cast/skyshow.gd").new(); add_child(n); s.nodes.append(n); s.n = n; var out := Vector3(ctx.look.x, 0, ctx.look.y).rotated(Vector3.UP, -clampf(float(s.e.bearing), -0.4, 0.4)); n.start(s, out, ctx); return ""
func _run_sky(s: Dictionary, delta: float, _t: Array) -> bool: return s.n.run(s.t, delta, ctx, self) and ctx.now < float(s.e.t1) + 4.0

# ---------------------------------------------------------------- side streets, tracks, crowds
## Where a street crosses our way between a and b metres ahead: [point, direction] or [].
func crossing(a: float, b: float) -> Array:
	var g: Object = ctx.graph
	if g == null: return []
	for s in range(int(a), int(b), 6):
		var q := way(s); var p: Vector3 = q[0]; var d: Vector3 = q[1]; var sides := [false, false]; var found := Vector2.ZERO
		for e: int in g.edges_near(p.x, p.z, 26.0):
			var l: int = g.edge_lane0[e]; var n: float = g.lane_len[l]
			for u in [0.0, n]:
				var h: Vector2 = g.dir(l, u); var x: Vector3 = g.pos(l, u)
				if absf(h.x * d.x + h.y * d.z) < 0.3 and absf(x.y - p.y) < 1.5 and n > 30.0: sides[0 if (x.x - p.x) * -d.z + (x.z - p.z) * d.x > 0.0 else 1] = true; found = h
		if sides[0] and sides[1]: return [p, Vector3(found.x, 0, found.y)]
	return []

func _open_cross(s: Dictionary) -> String:
	var q := crossing(45.0, clampf(90.0 + ctx.speed * 7.0, 130.0, 230.0))
	if q.is_empty() or Vector2(q[0].x - ctx.x, q[0].z - ctx.z).normalized().dot(ctx.fwd) < 0.97: return "wait"
	if s.has("car") and Vector2(q[0].x - ctx.x, q[0].z - ctx.z).length() < 40.0 + ctx.speed * 7.0: return "wait"      # it is over the crossing (5 s) long before we are there
	if s.has("car") and parked:
		if ctx.now < float(s.get("bays_t", 0.0)): return "wait"
		for m in range(-98, 113, 4): if parked.on_bay(q[0] + (q[1] as Vector3) * m, 2.5): s.bays_t = ctx.now + 1.0; return "wait"
	s.p = q[0]; s.d = q[1] * float(s.e.side)
	if s.has("a"): s.actor = _actor(s, q[0], yaw_of((q[1] as Vector3).cross(Vector3.UP)))
	else: s.car = _car(s.car, int(s.e.seed)); s.nodes.append(s.car)
	return ""

func _run_cross(s: Dictionary, _d: float, traffic: Array) -> bool:
	if s.has("actor"):
		if s.get("lit", false):
			if not s.has("lamps"):
				s.lamps = []
				for q in ["needle", "wasp", "ram"]: var l := SpotLight3D.new(); l.spot_range = 34.0; l.spot_angle = 34.0; l.light_energy = 7.0; l.light_color = Color(1.0, 0.86, 0.66); s.actor.add_child(l); s.lamps.append([l, s.actor.piece("SHOW_vil_" + q)]); var g := OmniLight3D.new(); g.omni_range = 9.0; g.light_energy = 0.9; g.light_color = Color(1.0, 0.45, 0.25); g.position = Vector3(0, 2.6, 2.5); l.add_child(g)
			for q: Array in s.lamps: var w: Vector3 = s.actor.where(q[1], s.t); var v: Vector3 = w - s.actor.where(q[1], maxf(s.t - 0.15, 0.0)); (q[0] as Node3D).position = w + Vector3(0, 0.9, 0); if v.length() > 0.05: (q[0] as Node3D).rotation.y = yaw_of(v)
		s.actor.at(s.t); s.actor.position = rel(s.p); return s.t < s.actor.seconds
	var u_: float = s.get_or_add("u", float(s.v)); var at_: Vector3 = s.p + s.d * float(s.get_or_add("x", -95.0)); var yaw_ := yaw_of(s.d)
	var shut := _to_others(at_ + s.d * (1.5 + u_ * u_ / 14.0), yaw_, 4.9, 1.95, traffic, [], {}) < 0.5 or _to_others(at_ + s.d * 2.0, yaw_, 4.9, 1.95, traffic, [], {}) < 0.4      # somebody stands or drives there: it brakes, then goes on
	if shut and float(s.x) <= -95.0: s.car.visible = false; return s.t < 20.0      # not set down in others: it comes when the place is free, or not at all
	s.car.visible = true
	s.u = move_toward(u_, 0.0 if shut else float(s.v), (9.0 if shut else 4.0) * _d); s.x = float(s.x) + float(s.u) * _d
	var x: float = s.x; var p: Vector3 = s.p + s.d * x; var n: TrafficCar = s.car; n.position = rel(p); n.rotation.y = yaw_of(s.d); n.drive({"id": 4242, "seed": 1, "speed": s.u, "night": ctx.night, "wetness": ctx.wetness}, _d); if s.has("paint"): n._put("paint", Vector4(s.paint[0], s.paint[1], s.paint[2], s.paint[3])); _siren(s, n, s.t)
	else:
		if not s.has("look"): s.look = s.looks[0]
		_dress(s, n, s.t)
	guests.append({"id": "cross", "x": p.x, "z": p.z, "yaw": yaw_of(s.d), "speed": s.u, "length": 4.7, "width": 1.9, "hazard": false, "ahead_m": along(p)}); return x < 110.0

func _open_rail(s: Dictionary) -> String:
	var side := oncoming(90.0)
	if side == 0.0: return "wait"
	s.side = side; s.s = 200.0; s.actor = _actor(s, way(200.0, side)[0], 0.0); return ""
func _run_rail(s: Dictionary, delta: float, _t: Array) -> bool:
	s.s -= (float(s.v) + ctx.speed) * delta; s.side += _slip(s, delta); var q := way(s.s, s.side); s.actor.position = rel(q[0]); s.actor.rotation.y = yaw_of(-q[1]); s.actor.at(fmod(s.t, s.actor.seconds)); s.actor.set_look("lamp", 0.4 + ctx.night); return s.s > -40.0 and s.t < 90.0

func _open_mover(_s: Dictionary) -> String: return ""              # the director's own train is drawn by movers.gd
func _run_mover(s: Dictionary, _d: float, _t: Array) -> bool: return s.t < 1.0

var _crowd: CastCrowd
func _open_folk(s: Dictionary) -> String:
	if s.get("confetti", false) and not ctx.reacts: return "traffic cannot react yet"
	if s.get("umb", false) and ctx.rain < 0.12: return "dry"
	if s.get("road", false):                                       # takes the lane beside ours or the one coming towards us
		var lane := oncoming(95.0)
		if lane == 0.0: lane = beside(95.0)
		if absf(lane) < 3.2 or not in_view(110.0) or not _clear(60.0, 180.0, lane, ctx.traffic): return "wait"
		s.side = lane + signf(lane) * 0.7; s.sign = signf(lane); s.e.distance = 140.0
	if _crowd == null: _crowd = CastCrowd.new(); add_child(_crowd)
	if _crowd.info.is_empty() or s.get("season", "") != ctx.season: _crowd.load_season(ctx.season)
	s.side = float(s.side) if s.side < 0.0 or s.get("road", false) else float(s.side) * float(s.e.side); var at := clampf(float(s.e.distance), 40.0, 110.0); s.p = way(at)[0]; s.at = 0.0; s.folk = []; var rows := int(s.get("rows", 1)); var list: PackedInt32Array = _crowd.hikers if s.get("hike", false) and not _crowd.hikers.is_empty() else _crowd.walkers
	for k in int(s.n): var h := hash([s.e.seed, k]) & 0x7fffffff; s.folk.append([list[h % list.size()], (h >> 8) % 16, (k / rows) * 1.5 + (h % 10) * 0.05, (k % rows - (rows - 1) * 0.5) * 1.05 + ((h >> 5) % 10) * 0.03, (h >> 12) % 20 * 0.1])
	s.line = []; for i in 40: s.line.append(way(at + i * 3.0 - 45.0, s.side))
	if s.get("lamps", false): s.pts = CastFx.Points.new(int(s.n)); add_child(s.pts); s.nodes.append(s.pts)
	if s.get("confetti", false): var f := CastFx.cloud({"color": Color(0.8, 0.8, 0.75), "size": 0.07, "grow": 1.0, "life": 9.0, "n": 900, "speed": Vector3(0.4, -0.9, 0), "spread": 50.0, "gravity": Vector3(0, -0.35, 0), "box": Vector3(14, 5, 40), "alpha": 1.0, "reach": 70.0}); add_child(f); s.nodes.append(f); s.paper = f
	return ""

func _run_folk(s: Dictionary, delta: float, _t: Array) -> bool:
	s.at += 1.15 * delta; var i := 0
	for q: Array in s.folk:
		var m: float = 60.0 + (s.at - q[2]) * -1.0; var f := clampf(m / 3.0, 0.0, 38.9); var a: Array = s.line[int(f)]; var b: Array = s.line[int(f) + 1]; var d: Vector3 = -a[1]; var p: Vector3 = (a[0] as Vector3).lerp(b[0], f - int(f)) + Vector3(-d.z, 0, d.x) * float(q[3]); var r := rel(p); var clip := "walk_umbrella" if s.get("umb", false) and _crowd.has_clip(q[0], "walk_umbrella") else "walk_walk"
		_crowd.add(q[0], q[1], r, yaw_of(d), _crowd.row(q[0], clip, s.at + q[4], q[1]), 0, 0, r.distance_to(ctx.eye), clip == "walk_umbrella", i + 1)
		if s.has("pts"): s.pts.put(i, r + Vector3(-d.z, 0, d.x) * 0.32 + Vector3(0, 0.95, 0) + d * 0.2, 0.42, Color(1.0, 0.55, 0.20) * 3.0)
		i += 1
	_crowd.flush()
	if s.get("road", false):
		for j in 4: var q := clampf((60.0 + s.at - 3.5 - j * 6.5) / 3.0, 0.0, 38.0); var c: Vector3 = s.line[clampi(int((60.0 - s.at + 3.5 + j * 6.5) / 3.0), 0, 39)][0]; guests.append({"id": "parade%d" % j, "x": c.x, "y": c.y, "z": c.z, "yaw": 0.0, "speed": 0.0, "length": 7.0, "width": 3.2, "hazard": true, "ahead_m": along(c)})
	if s.has("paper"): s.paper.position = rel(s.p) + Vector3(0, 16, 0)
	var go = ctx.now < float(s.e.t1) and along(s.p) > -70.0
	if not go: _crowd.flush()
	return go

# ---------------------------------------------------------------- big far things
func _open_hover(s: Dictionary) -> String:
	var out := Vector3(ctx.look.x, 0, ctx.look.y).rotated(Vector3.UP, -float(s.e.bearing) * 0.5); var r := clampf(float(s.e.distance), 900.0, 6000.0); s.actor = _actor(s, Vector3(ctx.x, ctx.y + r * float(s.up), ctx.z) + out * r, yaw_of(-out)); s.actor.far_level = 1e6; return ""
func _run_hover(s: Dictionary, _d: float, _t: Array) -> bool:
	s.actor.at(fmod(s.t, s.actor.seconds * 2.0) if fmod(s.t, s.actor.seconds * 2.0) < s.actor.seconds else s.actor.seconds * 2.0 - fmod(s.t, s.actor.seconds * 2.0)); s.actor.position = rel(s.p) + Vector3(0, sin(s.t * 0.1) * 6.0, 0); return ctx.now < float(s.e.t1) and along(s.p) > 0.0

func _open_bank(s: Dictionary) -> String:
	var out := Vector3(ctx.look.x, 0, ctx.look.y).rotated(Vector3.UP, -float(s.e.bearing) * 0.5); var r := clampf(float(s.e.distance), 700.0, 8000.0); s.p = Vector3(ctx.x, ctx.y, ctx.z) + out * r; var z := float(s.size); var wide := float(s.get("wide", 0.0)); var col: bool = s.get("column", false)
	if col and _water.is_empty(): return "no water in view"
	var f := CastFx.cloud({"color": Color(s.tone[0], s.tone[1], s.tone[2]), "size": z, "grow": 1.6 if not s.get("slide", false) else 4.0, "life": 26.0 if not s.get("slide", false) else 9.0, "n": s.n, "speed": Vector3(0, 34.0, 0) if col else Vector3(0, 3, 0), "spread": 2.0 if col else 80.0, "box": Vector3(18, 5, 18) if col else Vector3(maxf(wide * 0.5, 60.0), z * 0.25, 60), "alpha": 0.8, "reach": 5000.0}); f.preprocess = 26.0 if not s.get("slide", false) else 0.0; add_child(f); s.nodes.append(f); s.f = f; f.rotation.y = yaw_of(out); return ""
func _run_bank(s: Dictionary, _d: float, _t: Array) -> bool:
	s.f.position = rel(s.p) + (Vector3(0, 240.0 - s.t * 13.0, 0) if s.get("slide", false) else Vector3(0, float(s.size) * 0.2, 0)); return ctx.now < float(s.e.t1)

func _open_fountain(s: Dictionary) -> String:
	var p := water_near(maxf(float(s.e.distance), 200.0), 900.0)
	if p == Vector3.INF: return "no water in view"
	s.p = p; s.jets = []; var side := Vector3(-ctx.fwd.y, 0, ctx.fwd.x)
	for k in 13: var f := CastFx.cloud({"color": Color(0.90, 0.93, 0.95), "size": 5.0, "grow": 5.0, "life": 3.6, "n": 46, "speed": Vector3(0, 24.0 + 14.0 * float(k % 3 == 0), 0), "spread": 2.5, "gravity": Vector3(0, -12.0, 0), "alpha": 0.6, "reach": 60.0}); add_child(f); s.nodes.append(f); s.jets.append([f, side * (k - 6) * 11.0])
	return ""
func _run_fountain(s: Dictionary, _d: float, _t: Array) -> bool:
	var k := 0
	for j: Array in s.jets: j[0].position = rel(s.p + j[1]); j[0].emitting = sin(s.t * 0.9 + k * 0.55) > -0.25; k += 1
	return ctx.now < float(s.e.t1)

# ---------------------------------------------------------------- the rest of the catalogue
## Horses beside the road, behind the fence, at our speed for a while.
func _open_run(s: Dictionary) -> String:
	if ctx.speed < 6.0: return "wait"
	s.side = 15.0 * float(s.e.side); s.s = 30.0; s.actor = _actor(s, way(30.0, s.side)[0], 0.0); return ""
func _run_run(s: Dictionary, delta: float, _t: Array) -> bool:
	var v := clampf(ctx.speed + 1.2 * sin(s.t * 0.25), 6.0, 13.0); s.s += (v - ctx.speed) * delta; s.x = float(s.get("x", 0.0)) + v / 9.0 * delta; var loop := fmod(s.x, s.actor.seconds); s.side += _slip(s, delta); var q := way(s.s, s.side); var d: Vector3 = q[1]
	# the recording runs along local +X at 9 m/s: that way is taken out again
	var r := Vector3(-d.z, 0, d.x); s.actor.rotation.y = atan2(-r.x, -r.z) + PI; var ahead = (s.actor.basis * Vector3.RIGHT).normalized(); s.actor.position = rel(q[0]) - ahead * loop * 9.0; s.actor.at(loop); return ctx.now < float(s.e.t1) and s.s > -30.0

## A morning ride: racing cyclists two by two at the kerb side of the lane towards us.
func _open_ride(s: Dictionary) -> String:
	var side := oncoming(150.0)
	if side == 0.0 or absf(side) > 10.0: return "wait"
	for k in 4: if not CastActor.ready_to_open("cyclist%d" % k): CastActor.prepare("cyclist%d" % k); return "wait"
	s.side = side + signf(side) * 0.5; s.s = 205.0; s.men = []
	for k in int(s.n): var a := CastActor.new(); add_child(a); a.open("cyclist%d" % ((k + int(s.e.seed)) % 4)); a.far_level = 24.0; s.nodes.append(a); s.men.append([a, floorf(k / 2.0) * 2.7 + (k % 2) * 0.5, (0.55 if k % 2 else -0.55), fposmod(k * 0.37, 1.3)])
	return ""
func _run_ride(s: Dictionary, delta: float, _t: Array) -> bool:
	var v := 8.6; s.s -= (v + ctx.speed) * delta; s.side += _slip(s, delta)
	for q: Array in s.men:
		var w := way(s.s + q[1], s.side + q[2]); var a: CastActor = q[0]; a.position = rel(w[0]); a.rotation.y = yaw_of(-w[1]); a.at(fmod(s.t * 1.5 + q[3], a.seconds))
	for k in 2: var w := way(s.s + 1.6 + k * 3.4, s.side); guests.append({"id": "ride%d" % k, "x": w[0].x, "y": w[0].y, "z": w[0].z, "yaw": yaw_of(-w[1]), "speed": v, "length": 3.4, "width": 1.7, "hazard": false, "ahead_m": s.s + k * 3.4})
	return s.s > -45.0 and s.t < 90.0

func _open_cable(s: Dictionary) -> String:
	s.a = "gondola"; var out := Vector3(ctx.look.x, 0, ctx.look.y).rotated(Vector3.UP, -float(s.e.bearing) * 0.3); var r := clampf(float(s.e.distance), 130.0, 700.0); s.actor = _actor(s, Vector3(ctx.x, ctx.y + r * 0.16 + 6.0, ctx.z) + out * r, yaw_of(out.rotated(Vector3.UP, 1.1 * float(s.e.side)))); s.actor.rotation.x = 0.22; s.actor.far_level = 1e5; s.actor.rotation_order = EULER_ORDER_YXZ; return ""
func _run_cable(s: Dictionary, _d: float, _t: Array) -> bool: s.actor.position = rel(s.p); s.actor.at(clampf(s.t * 0.7, 0.0, s.actor.seconds)); return s.t * 0.7 < s.actor.seconds and along(s.p) > -30.0

func _open_sparks(s: Dictionary) -> String:                       # needs one of the director's trains in view, raised above the street
	for a: Array in ctx.movers._on.values():
		if a[0].visible and String(a[0].info.name).begins_with("train") and far(a[0].position + Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2])) < 320.0: s.train = a[0]; break
	for n: Node3D in ctx.movers.trains.shown("metrorail"): if far(n.position + Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2])) < 320.0: s.train = n; break
	if not s.has("train"): return "no train in view"
	s.f = CastFx.cloud({"size": 0.16, "grow": 1.0, "life": 0.7, "n": 160, "speed": Vector3(0, 3.5, 2), "spread": 70.0, "gravity": Vector3(0, -9.8, 0), "alpha": 1.0, "glow": Color(3.0, 5.0, 9.0), "dot": true}); add_child(s.f); s.nodes.append(s.f); s.lamp = OmniLight3D.new(); s.lamp.omni_range = 30.0; s.lamp.light_color = Color(0.6, 0.8, 1.0); s.f.add_child(s.lamp); return ""
func _run_sparks(s: Dictionary, _d: float, _t: Array) -> bool:
	if not is_instance_valid(s.train): return false
	var on := fmod(s.t, 1.3) < 0.35 or fmod(s.t, 2.1) < 0.2; s.f.position = s.train.position + s.train.basis * Vector3(1.0, -0.2, 6.0); s.f.emitting = on; s.lamp.light_energy = 5.0 if on else 0.0; return s.t < 6.0

## Tubes of light along the roof edges, one after the other; or a sign that flickers.
func _open_neon(s: Dictionary) -> String:
	if ctx.night < 0.4: return "too light"
	var city := get_tree().root.find_child("NeonCity", true, false)      # the real signs of the fronts go dark and come back in a wave (Runtime/facades/godot/neon)
	if city and s.get("wave", false) and city.wave(Vector2(ctx.x, ctx.z)): s.city = true; return ""
	s.tubes = []; var tone := [Color(1.0, 0.10, 0.45), Color(0.05, 0.75, 1.0), Color(1.0, 0.32, 0.06), Color(0.25, 1.0, 0.45), Color(0.62, 0.22, 1.0)]
	for i in roofs(ctx.x, ctx.z, 180.0):
		var p := _ledges[i]; var f := along(p); var h: float = p.y - _ledge_a[i * 2 + 1]
		if f < 14.0 or f > 170.0 or h > 26.0 or absf(Vector2(p.x - ctx.x, p.z - ctx.z).dot(ctx.fwd.orthogonal())) > 44.0 or s.get("flicker", false) and not s.tubes.is_empty() and s.tubes.size() > 1: continue
		var yaw := _ledge_a[i * 2]; var out := Vector3(-sin(yaw), 0, -cos(yaw)); var right := Vector3(-out.z, 0, out.x)
		for row in 2:
			var m := MeshInstance3D.new(); var b := CapsuleMesh.new(); b.radius = 0.05; b.height = 7.0 - row * 1.6; b.radial_segments = 8; b.rings = 1; m.mesh = b; var mat := ShaderMaterial.new(); mat.shader = load("res://cast/shaders/tube.gdshader"); var c: Color = tone[(i + row) % 5]; mat.set_shader_parameter("tone", Vector3(c.r, c.g, c.b)); m.material_override = mat; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(m); s.nodes.append(m); m.basis = Basis(Vector3.UP, atan2(right.x, right.z)) * Basis(Vector3.RIGHT, PI / 2.0); s.tubes.append([m, p + out * 0.16 - Vector3(0, 0.55 + row * 0.38, 0), f, mat])
	if s.tubes.is_empty():
		return _neon_signs(s) ## hotel fronts are not loaded; signs along the street still come on
	return ""
func _neon_signs(s: Dictionary) -> String:
	s.signs = []; var cols := [Color(0.95, 0.28, 0.55), Color(0.15, 0.78, 0.82), Color(0.95, 0.55, 0.22), Color(0.48, 0.28, 0.82)]
	var side := 8.5 * (1.0 if float(s.e.get("side", 1)) >= 0.0 else -1.0)
	for i in 16: ## low enough to stay inside about 13 deg of sky
		var ahead := 28.0 + float(i) * 5.0; var y := 4.2 + float(i % 3) * 1.15; var q := way(ahead, side); var p: Vector3 = q[0] + Vector3(0, y, 0)
		var m := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = Vector3(0.28, 1.05, 2.2); m.mesh = b
		var mat := StandardMaterial3D.new(); mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; mat.albedo_color = cols[i % 4]; m.material_override = mat
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.rotation.y = yaw_of(q[1]); add_child(m); m.position = rel(p); s.nodes.append(m); s.signs.append(m)
	return ""
func _run_neon(s: Dictionary, _d: float, _t: Array) -> bool:
	if s.has("city"): return s.t < 12.0
	if not s.get("signs", []).is_empty():
		var n: int = s.signs.size()
		for i in n:
			var m: MeshInstance3D = s.signs[i]
			m.visible = true if s.get("flicker", false) else s.t > float(i) / maxf(float(n - 1), 1.0) * 7.0
			if s.get("flicker", false):
				m.modulate = Color(1, 1, 1) * (0.4 if fposmod(s.t * 5.0 + float(i), 1.0) < 0.08 else 1.0)
		return true
	var end := float(s.e.t1) - float(s.e.t0) + 6.0
	for q: Array in s.tubes:
		var a = s.t - float(q[2]) * 0.05; var e := smoothstep(0.0, 0.5, a) * (1.0 if a > 0.7 else 0.4 + 0.6 * float(fmod(a * 9.0, 1.0) > 0.45))
		if s.get("flicker", false): e = 1.0 if fposmod(sin(floorf(s.t * 11.0) * 12.99) * 43758.5, 1.0) > 0.35 else 0.06
		q[0].position = rel(q[1]); q[3].set_shader_parameter("power", 5.0 * e * smoothstep(end, end - 2.0, s.t))
	return s.t < end

## Low coupes with lamps on, engines running, at the mouth of a side street.
func _open_meet(s: Dictionary) -> String:
	var q := crossing(125.0, 240.0) if s.id == "car_meet" else crossing(40.0, 110.0)      # far enough that nobody sees them appear
	if q.is_empty(): return "wait"
	var d: Vector3 = q[1] * float(s.e.side); s.p = q[0] + d * 15.0; s.d = d; s.cars = []
	for t: Dictionary in ctx.traffic: if Vector2(t.x - s.p.x, t.z - s.p.z).length() < 16.0: return "wait"
	for k in int(s.n): var c := _car((["gt", "wedge", "roadster", "hyper"] if s.id == "car_meet" else ["gt", "classic", "roadster"])[k % (4 if s.id == "car_meet" else 3)] if s.n > 1 else "gt", int(s.e.seed) + k * 5); s.nodes.append(c); var off := d * (k * 6.0) + Vector3(-d.z, 0, d.x) * (2.6 + 0.8 * (k % 2)); s.cars.append([c, s.p + off, yaw_of(-d) + (0.5 if k % 2 else -0.3)])
	var f := CastFx.cloud({"color": Color(0.8, 0.8, 0.82), "size": 1.6, "grow": 4.0, "life": 3.0, "n": 26, "speed": Vector3(0, 0.5, 0), "spread": 50.0, "box": Vector3(1.5, 0.1, 1.5), "alpha": 0.2}); add_child(f); s.nodes.append(f); s.smoke = f; return ""
func _run_meet(s: Dictionary, delta: float, _t: Array) -> bool:
	var k := 0
	for c: Array in s.cars:
		c[0].position = rel(c[1]) + Vector3(0, 0.004 * sin(s.t * 60.0 + k), 0); c[0].rotation.y = c[2]; c[0].drive({"id": 900 + k * 7, "seed": k, "speed": 0.0, "night": ctx.night, "wetness": ctx.wetness, "lights": true}, delta)
		guests.append({"id": "meet%d" % k, "x": c[1].x, "y": c[1].y, "z": c[1].z, "yaw": c[2], "speed": 0.0, "length": 4.6, "width": 1.9, "hazard": true, "ahead_m": along(c[1])}); k += 1
	s.smoke.position = rel(s.cars[0][1]) + s.d * 2.6 + Vector3(0, 0.3, 0); return along(s.p) > -45.0 and s.t < 90.0

## Cabs nose to tail in the lane beside ours or the one towards us; then the knot comes loose.
func _open_queue(s: Dictionary) -> String:
	var on := oncoming(80.0)
	if on == 0.0 or not in_view(80.0) or not _clear(40.0, 130.0, on, ctx.traffic): return "wait"
	s.side = on; s.cars = []
	for k in 7: var c := _car(["taxi_yellow", "taxi_suv"][k % 2], k); s.nodes.append(c); var q := way(52.0 + k * 6.4, on); s.cars.append({"n": c, "s": 52.0 + k * 6.4, "v": 0.0, "id": 500 + k})
	return ""
func _run_queue(s: Dictionary, delta: float, _t: Array) -> bool:
	var alive := false; var k := 0
	for c: Dictionary in s.cars:
		c.v = move_toward(c.v, 11.0 if s.t > 7.0 + k * 1.1 else 0.0, 1.8 * delta); c.s -= (c.v + ctx.speed) * delta; c.side = float(c.get("side", s.side)) + _slip(c, delta); var q := way(c.s, c.side); var n: TrafficCar = c.n; n.position = rel(q[0]); n.rotation.y = yaw_of(-q[1]); n.drive({"id": c.id, "seed": k, "speed": c.v, "brake": 1.0 if c.v < 0.2 else 0.0, "night": ctx.night, "wetness": ctx.wetness}, delta); if c.s > -45.0: alive = true
		guests.append({"id": "cab%d" % k, "x": q[0].x, "y": q[0].y, "z": q[0].z, "yaw": yaw_of(-q[1]), "speed": c.v, "length": 4.9, "width": 1.9, "hazard": false, "ahead_m": c.s}); k += 1
	return alive and s.t < 90.0

## A cloud in the shape of a whale that slowly swims.
func _open_whale(s: Dictionary) -> String:
	s.p = Vector3(ctx.x, ctx.y, ctx.z) + Vector3(ctx.look.x, 0, ctx.look.y) * 5200.0 + Vector3(0, 950.0, 0); s.d = Vector3(-ctx.fwd.y, 0, ctx.fwd.x) * float(s.e.side); var m := MultiMeshInstance3D.new(); var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_colors = true; var q := QuadMesh.new(); var mat := StandardMaterial3D.new(); mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED; mat.billboard_keep_scale = true; mat.albedo_texture = CastFx.puff_texture(); mat.vertex_color_use_as_albedo = true; mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_VERTEX; mat.roughness = 1.0; q.material = mat; mm.mesh = q; mm.instance_count = 230; m.multimesh = mm; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.custom_aabb = AABB(Vector3.ONE * -2500.0, Vector3.ONE * 5000.0); add_child(m); s.nodes.append(m); s.m = m; return ""
func _run_whale(s: Dictionary, _d: float, _t: Array) -> bool:
	var up := Vector3.UP; var rise := smoothstep(0.0, 30.0, s.t) * smoothstep(float(s.e.t1), float(s.e.t1) - 30.0, ctx.now)
	for i in 230:
		var u := (i % 200) / 199.0; var r := 0.0; var y := 0.0; var x := 900.0 - u * 1900.0; var h := fposmod(sin(i * 12.9898) * 43758.5, 1.0); var g := fposmod(sin(i * 78.233) * 43758.5, 1.0)
		if i < 200: r = 230.0 * pow(sin(PI * pow(clampf(u * 0.97 + 0.03, 0.0, 1.0), 0.62)), 0.8); y = 90.0 * sin(u * 4.0 - s.t * 0.12) * u + (h - 0.5) * r * 1.5
		elif i < 215: x = -1000.0 - (i - 200) * 16.0; y = 90.0 * sin(4.0 - s.t * 0.12) + (i - 207) * 34.0; r = 70.0       # flukes
		else: x = 330.0 - (i - 215) * 22.0; y = -190.0 - (i - 215) * 16.0; r = 60.0                                        # fin
		var size := maxf(r * (0.9 + g * 0.5), 90.0); s.m.multimesh.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * size * 1.5), s.d * x + up * y)); s.m.multimesh.set_instance_color(i, Color(0.94, 0.95, 0.98, 0.34 * rise))
	s.m.position = rel(s.p + s.d * (s.t * 6.0 - 400.0)); return ctx.now < float(s.e.t1)

## A soft wave of light through the plants at the roadside.
func _open_pulse(s: Dictionary) -> String:
	if ctx.night < 0.4: return "too light"
	s.pts = CastFx.Points.new(420); add_child(s.pts); s.nodes.append(s.pts); s.at = []
	for i in 420: var side := (7.0 + 34.0 * fposmod(sin(i * 12.98) * 43758.5, 1.0)) * (1.0 if i % 2 else -1.0); var q := way(8.0 + fposmod(sin(i * 78.2) * 43758.5, 1.0) * 150.0, side); s.at.append(q[0] + Vector3(0, 0.2 + 3.2 * fposmod(sin(i * 37.7) * 43758.5, 1.0), 0))
	return ""
func _run_pulse(s: Dictionary, _d: float, _t: Array) -> bool:
	for i in 420: var p: Vector3 = s.at[i]; var a = s.t * 26.0 - far(p); var e := exp(-pow(fposmod(a, 90.0) - 20.0, 2.0) / 160.0) * float(a > 0.0); s.pts.put(i, rel(p), 0.22 + 0.5 * e, Color(0.15, 1.0, 0.62) * (0.15 + 3.0 * e) * smoothstep(20.0, 17.0, s.t))
	return s.t < 20.0

## Lamps of climbers on a slope: only where the ground beside the road really rises.
func _open_climb(s: Dictionary) -> String:
	for r in [160.0, 240.0, 340.0]:
		var side: float = r * 0.5 * float(s.e.side); var p: Vector3 = way(minf(r, 300.0), side)[0]; var h: Variant = ctx.ground.call(p)
		if h != null and float(h) - ctx.y > 40.0: s.p = Vector3(p.x, h, p.z); s.pts = CastFx.Points.new(5); add_child(s.pts); s.nodes.append(s.pts); return ""
	return "no rising ground known"
func _run_climb(s: Dictionary, _d: float, _t: Array) -> bool:
	for i in 5: s.pts.put(i, rel(s.p) + Vector3(sin(i * 2.1) * 5.0, i * 7.0 + s.t * 0.05, 1.0), 0.6, Color(1.0, 0.92, 0.75) * (2.0 + 2.0 * maxf(0.0, sin(s.t * 0.7 + i * 1.9))))
	return ctx.now < float(s.e.t1)

func _open_fall(s: Dictionary) -> String:                         # water torn off a fall, or running upward; the fall itself belongs to the place
	var falls: Array = SPOTS.get(ctx.slug, {}).get("falls", [])
	if falls.is_empty(): return "the place has no fall marked"
	var q: Array = falls[0]; s.p = Vector3(q[0], q[1], q[2]); s.f = CastFx.cloud({"color": Color(0.88, 0.92, 0.95), "size": 7.0, "grow": 4.0, "life": 5.0, "n": 120, "speed": Vector3(0, 16.0, 0), "spread": 12.0, "gravity": Vector3(ctx.wind.x * 0.5, -1.0, ctx.wind.y * 0.5), "alpha": 0.5, "reach": 90.0}); add_child(s.f); s.nodes.append(s.f); return ""
func _run_fall(s: Dictionary, _d: float, _t: Array) -> bool: s.f.position = rel(s.p); return ctx.now < float(s.e.t1)
