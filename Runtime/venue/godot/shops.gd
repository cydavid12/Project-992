extends Node3D
## Hero shops of the place: rooms with goods behind real glass where pack/cut_tiles.gd has opened the house walls (<world>/<slug>/shops.json).
## A room is drawn within 170 m (the distance at which the house itself has real openings), its goods within 55 m; both load on worker threads.
const DIR := "res://venue/assets/stores/"
const ROOM := 168.0
const GOODS := 55.0
const OPEN := {"konbini": [0, 24], "newsstand": [6, 22], "deli": [6, 26], "diner": [6, 26], "pizza": [11, 27], "ramen": [11, 26], "arcade": [10, 25], "theatre": [15, 24], "hotel": [0, 24], "bar": [7, 25], "dcafe": [8, 26], "nightpharmacy": [0, 24], "fuel": [0, 24], "metro": [5, 25], "bakery": [6, 19],
	"icecream": [11, 25], "gelateria": [11, 25], "ventanita": [7, 24], "surf": [9, 21], "harbourcafe": [8, 21], "bookshop": [10, 22]}      # others 9 to 21; past 24 = after midnight
var main: Node3D
var venue: Node3D
var cat := {}
var shops: Array = []
var _slug := ""
var _mesh := {}
var _asked := {}
var _lamps: Array[OmniLight3D] = []
var _tick := 0

func _ready() -> void:
	if FileAccess.file_exists(DIR + "catalogue.json"): cat = JSON.parse_string(FileAccess.get_file_as_string(DIR + "catalogue.json")).shops
	for i in 6:
		var l := OmniLight3D.new(); l.omni_range = 9.0; l.shadow_enabled = false; l.visible = false; add_child(l); _lamps.append(l)

func _list() -> void:
	for s: Dictionary in shops: _drop(s)
	shops = []; _slug = main.slug; var src: Object = main.tiles.source
	if src == null or not src is WorldSource or cat.is_empty(): return
	var p: String = src.dir.path_join("shops.json")
	if FileAccess.file_exists(p): shops = JSON.parse_string(FileAccess.get_file_as_string(p)).shops.filter(func(s: Dictionary) -> bool: return cat.has(s.kind))

func _want(n: String) -> Mesh:
	if _mesh.has(n): return _mesh[n]
	var p := DIR + n + ".res"
	if not _asked.has(n): _asked[n] = true; if ResourceLoader.exists(p): ResourceLoader.load_threaded_request(p) 
	else: _mesh[n] = null
	if ResourceLoader.exists(p) and ResourceLoader.load_threaded_get_status(p) == ResourceLoader.THREAD_LOAD_LOADED: _mesh[n] = ResourceLoader.load_threaded_get(p); return _mesh[n]
	return null

func _drop(s: Dictionary) -> void:
	for k: String in ["room", "goods"]: if s.get(k) != null: s[k].queue_free(); s[k] = null

func _put(s: Dictionary, part: String) -> bool:
	var m := _want("%s_%s" % [s.kind, part]); if m == null: return false
	var i := MeshInstance3D.new(); i.mesh = m; i.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; i.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if part == "room" else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	i.set_instance_shader_parameter("lux", float(cat[s.kind].lux)); add_child(i); s[part] = i; return true

## 1 while open, a safety lamp's worth after hours. Neighbours do not close in the same minute.
func lit(s: Dictionary, hour: float) -> float:
	var o: Array = OPEN.get(s.kind, [9, 21]); var h := hour + 0.4 * sin(float(s.x) * 3.1); if h < 5.0 and h + 24.0 < o[1]: h += 24.0
	return 1.0 if o[1] - o[0] >= 24 else lerpf(0.05, 1.0, smoothstep(o[0], o[0] + 0.02, h) * (1.0 - smoothstep(o[1] - 0.02, o[1], h)))

func frame(e: Dictionary, _w: Dictionary, _delta: float) -> void:
	if _slug != main.slug or (shops.is_empty() and _tick % 60 == 0): _list()
	_tick += 1; if shops.is_empty(): return
	var hour: float = main._clock().second_of_day / 3600.0; var added := false; var near := []; var dim := snappedf(lerpf(1.0, 0.45, main.rig.night), 0.05)      # shops turn down after dark, and the camera opens up
	for s: Dictionary in shops:
		var d := Vector2(s.x - e.x, s.z - e.z).length()
		if d < ROOM and s.get("room") == null and not added: added = _put(s, "room")
		elif d < GOODS and s.get("room") != null and s.get("goods") == null and cat[s.kind].goods_tris > 0 and not added: added = _put(s, "goods")
		elif d > ROOM * 1.12: _drop(s)
		elif d > GOODS * 1.25 and s.get("goods") != null: s.goods.queue_free(); s.goods = null
		if s.get("room") == null: continue
		var t: Transform3D = main.pose({"x": s.x, "y": s.y, "z": s.z, "yaw": s.yaw}); var k := lit(s, hour); s.lit = k
		for part: String in ["room", "goods"]: if s.get(part) != null: s[part].transform = t; if s.get("_l") != k * dim: s[part].set_instance_shader_parameter("lit", k * dim)
		s._l = k * dim if s.get("goods") != null or cat[s.kind].goods_tris == 0 else -1.0
		if d < 60.0: near.append([d, s, t])
	# Light that falls out on the pavement, for the six nearest open shops; it only shows once the street is dark.
	near.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	for i in _lamps.size():
		var l := _lamps[i]; l.visible = i < near.size() and main.rig.night > 0.05 and near[i][1].lit > 0.5
		if not l.visible: continue
		var c: Dictionary = cat[near[i][1].kind]; l.transform = near[i][2] * Transform3D(Basis(), Vector3(0, 2.1, 0.9)); l.light_color = Color(c.tone[0], c.tone[1], c.tone[2]).linear_to_srgb() if c.tone.max() <= 1.0 else (Color(c.tone[0], c.tone[1], c.tone[2]) / c.tone.max()).linear_to_srgb()
		l.light_intensity_lumens = float(c.lux) * 4.2 * smoothstep(60.0, 40.0, near[i][0]) * main.rig.night
