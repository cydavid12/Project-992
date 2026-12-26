class_name P992StreetLamps
extends Node3D
## Thousands of street lamps cheaply. The nearest ones are real spot lights at real lumens; farther out each lamp is only its light pool on the
## ground and its glowing head, two instanced meshes. The two cross-fade by distance, so nothing pops.
## add_group(id, transforms, kind): one call per world tile. A transform sits at the lamp head, -Y down, local +Z towards the road.

# Every lumen of the fitting reaches the street: beam() turns lumens into candela for the shape 1 - rim^flat inside the cone. `flat` 2.4 is close to
# an even glowing panel (LED heads, class II or III optics); 4 to 8 with a wide cone is a post-top globe, which throws its light sideways.
# reach: metres to where the light has fallen to one or two hundredths of what lies under the lamp. Every pixel within it pays for the lamp, and a cone
# wider than 60 degrees is sorted into the screen as a whole ball of this radius, so 42 m for all made each street pixel compute 7 to 12 lamps.
const KIND := {   # lumens, kelvin, cone half angle, height the pool is drawn for, reach, head size m
	"led": {"lm": 11000.0, "k": 4000.0, "cone": 72.0, "flat": 2.4, "height": 9.5, "reach": 34.0, "head": Vector2(0.24, 0.55)},
	"led_warm": {"lm": 6500.0, "k": 3000.0, "cone": 72.0, "flat": 2.4, "height": 9.0, "reach": 32.0, "head": Vector2(0.24, 0.55)},
	"led_cool": {"lm": 10000.0, "k": 5000.0, "cone": 72.0, "flat": 2.4, "height": 9.0, "reach": 34.0, "head": Vector2(0.24, 0.55)},
	"sodium_soft": {"lm": 7000.0, "k": 2200.0, "cone": 72.0, "flat": 2.4, "height": 8.0, "reach": 30.0, "head": Vector2(0.26, 0.45)},
	"sodium": {"lm": 14000.0, "k": 2050.0, "cone": 70.0, "flat": 2.4, "height": 9.5, "reach": 34.0, "head": Vector2(0.28, 0.6)},
	"post_top": {"lm": 6500.0, "k": 3000.0, "cone": 82.0, "flat": 8.0, "height": 3.75, "reach": 24.0, "head": Vector2(0.3, 0.3)},   # 65 W LED globe of a town street, about 100 lm/W
	"path": {"lm": 1300.0, "k": 3000.0, "cone": 80.0, "flat": 4.0, "height": 4.5, "reach": 17.0, "head": Vector2(0.3, 0.3)},
}
@export var real_lights := 28          ## spot lights in use at most
@export var shadowed := 2              ## of these, with shadows (nearest first)
@export var real_range := 170.0        ## metres; real lights fade out here and pools fade in
@export var far_range := 1400.0
@export var road_albedo := 0.11        ## of the ground the pools are drawn on
const POOL := 7.0                      ## width of a drawn pool in lamp heights
var level := 1.0                       ## 0 off .. 1 on (P992Light.lamp_level)

var _groups := {}
var _pool: Array[SpotLight3D] = []
var _shader: Shader = preload("lamp_far.gdshader")
var _tick := 0
var _reach := 0.0                     # metres the real lights cover now: real_range, or less where the lamps are more than the lights
var _reach_to := 0.0
var _shadow_reach := 1.0              # distance of the nearest lamp without a shadow: shadows fade out up to there, so none switches on or off in sight
var _rig: P992Light
var soft_quality := 2                 # positional filter, the app preset's "soft". Balanced is 2. The engine widens the kernel by this, and the bias below is divided back out.
const _FILTER_R := [1.0, 1.5, 2.0, 2.0, 3.0, 4.0]   # shadow filter quality 0..5, same radii the renderer uses
const _SUB_N := [0, 1, 4, 16, 64, 256, 1024]         # Viewport quadrant subdiv enum -> how many shadows share that quadrant

func _ready() -> void:
	for i in real_lights:
		var l := SpotLight3D.new()
		l.spot_attenuation = 2.0; l.light_size = 0.0   # a size here makes grainy soft shadows; shadow_blur softens them quietly
		l.shadow_enabled = i < shadowed; l.shadow_blur = 1.4; l.visible = false
		l.light_volumetric_fog_energy = 1.0
		add_child(l); _pool.append(l)

## height: of the lamp heads above the ground, metres; 0 = usual for the kind.
func add_group(id: Variant, lamps: Array[Transform3D], kind := "led", height := 0.0) -> void:
	remove_group(id)
	var k: Dictionary = KIND[kind].duplicate()
	if height > 0.5: k.height = height
	var g := Node3D.new()
	var col := kelvin(k.k)
	for part in 2:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		var q := QuadMesh.new()
		q.orientation = PlaneMesh.FACE_Y
		q.size = Vector2.ONE * k.height * POOL if part == 0 else Vector2.ONE * 2.6
		mm.mesh = q
		mm.instance_count = lamps.size()
		for i in lamps.size():
			var t := lamps[i]
			mm.set_instance_transform(i, t.translated(Vector3.DOWN * (k.height - 0.03)) if part == 0 else t)
		var n := MultiMeshInstance3D.new()
		n.multimesh = mm
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		n.layers = P992Light.LAYER_EYE   # not in probes: the lamp's light is already counted
		var m := ShaderMaterial.new()
		m.shader = _shader
		m.set_shader_parameter("head", part == 1)
		m.set_shader_parameter("color", Vector3(col.r, col.g, col.b))
		# Pool: luminance right under the lamp = albedo / pi * candela / height^2. Head: the halo that air and lens put round the glass; the glass itself belongs to the post.
		m.set_shader_parameter("nits", road_albedo / PI * beam(k) / (k.height * k.height) if part == 0 else clampf(k.lm * 0.012, 12.0, 90.0))
		m.set_shader_parameter("near_m", real_range * 0.75 if part == 0 else 0.0)
		m.set_shader_parameter("near_full_m", real_range if part == 0 else 0.1)
		m.set_shader_parameter("far_m", far_range)
		m.set_shader_parameter("beam", Vector4(cos(deg_to_rad(k.cone)), k.flat, POOL * 0.5, k.reach / k.height))
		n.material_override = m
		g.add_child(n)
	add_child(g)
	# Every circuit has its own light sensor, so districts come on one after another at dusk.
	var turn := 0.25 + 0.5 * (absi(hash(Vector3i(lamps[0].origin / 60.0))) % 1000) / 1000.0 if lamps.size() > 0 else 0.5
	_groups[id] = {"node": g, "at": lamps, "kind": k, "color": col, "turn": turn, "on": -1.0}

## Furniture of rt/streets with a lamp on it: where the light leaves the post (its own space, -Z over the road) and its glass.
const POST := {"lamp_cobra": [Vector3(0, 9.55, -2.95)], "lamp_led": [Vector3(0, 9.0, -2.2)], "lamp_double": [Vector3(0, 11.1, -2.7), Vector3(0, 11.1, 2.7)], "lamp_black": [Vector3(0, 8.6, -2.15)],
	"lamp_ny": [Vector3(0, 9.2, -2.75)], "signal_mast_lamp": [Vector3(0, 9.5, -2.7)], "lamp_acorn": [Vector3(0, 3.75, 0)], "lamp_lantern": [Vector3(0, 3.9, 0)]}

## Finds the posts a tile brought along (MultiMeshInstance3D named after the asset) and lights them.
func adopt(n: MultiMeshInstance3D, city: Dictionary) -> bool:
	var key := ""
	var called := String(n.name).trim_prefix("st_").trim_prefix("f_")   # tiles of worldgen: f_lamp_led_0_1_0, street kit: lamp_led_..., packed: st_lamp_led_...
	for k in POST: if called.begins_with(k) and key.length() < k.length(): key = k
	if key == "" or String(n.name).contains("pane") or n.multimesh == null: return false
	var at: Array[Transform3D] = []
	for i in n.multimesh.instance_count:
		var t := n.global_transform * n.multimesh.get_instance_transform(i)
		for h: Vector3 in POST[key]: at.append(Transform3D(t.basis.orthonormalized().rotated(Vector3.UP, 0.0), t * h))
	add_group(n.get_instance_id(), at, city.get("lamps", {}).get(key, "led"), POST[key][0].y)
	return true

## The app announces lamps by a fixed kind, with the post's name (lamp_acorn_heads) or the height of its heads. Both tell the post, and the city's
## table then decides the lamp in it. "" = unknown post.
static func post_of(called: String, height: float) -> String:
	for k: String in POST: if called.begins_with(k + "_") or absf(POST[k][0].y - height) < 0.03: return k
	return ""

func remove_group(id: Variant) -> void:
	if _groups.has(id):
		_groups[id].node.queue_free()
		_groups.erase(id)

func shift(d: Vector3) -> void:
	for id in _groups:
		_groups[id].node.position += d
		for i in _groups[id].at.size(): _groups[id].at[i].origin += d
	_tick = 0

func update(camera: Camera3D, lamp_level: float, rig: P992Light) -> void:
	level = lamp_level
	_rig = rig
	var far: float = rig.kcd_to_picture() / 1000.0   # nits to picture values: the drawn pools and halos are unshaded, the engine does not expose them
	var eye := camera.global_position
	var dt := minf(get_process_delta_time(), 0.1)
	_reach = _reach_to if _reach == 0.0 else move_toward(_reach, _reach_to, 25.0 * dt)
	for id in _groups:
		var g: Dictionary = _groups[id]
		var want := 1.0 if level > g.turn else 0.0
		g.on = want if g.on < 0.0 else move_toward(g.on, want, dt / (45.0 if g.kind.k < 2500.0 else 1.2))
		g.node.visible = g.on > 0.0
		g.cd = beam(g.kind) * g.on
		var told := Vector2(far * g.on, _reach)   # written only when it changes: each write uploads the material again, for hundreds of groups a frame
		if g.get("told") == told: continue
		g.told = told
		for n in g.node.get_children(): n.material_override.set_shader_parameter("level", told.x)
		var pool: ShaderMaterial = g.node.get_child(0).material_override
		pool.set_shader_parameter("near_m", _reach * 0.75); pool.set_shader_parameter("near_full_m", maxf(_reach, 0.1))
	_tick -= 1
	_shadow_reach = real_range
	for i in range(shadowed, _pool.size()): if _pool[i].visible: _shadow_reach = minf(_shadow_reach, _pool[i].global_position.distance_to(eye))
	for i in mini(shadowed, _pool.size()): if _pool[i].visible and _pool[i].global_position.distance_to(eye) > _shadow_reach: _tick = 0   # another lamp is nearer now: the shadows move on while they are faded out
	if _tick > 0 and level > 0.0:
		for l in _pool: _fade(l, eye)
		return
	_tick = 6
	var near := []
	if level > 0.0:
		var planes := camera.get_frustum()
		for id in _groups:
			var g: Dictionary = _groups[id]
			if g.on <= 0.0: continue
			var over: float = g.kind.reach + 8.0   # 8 m: what the picture may turn towards until the next choice
			for t: Transform3D in g.at:
				var d := t.origin.distance_to(eye)
				if d > real_range: continue
				if not reaches(planes, t.origin, over): continue
				near.append([d, t, g])
	near.sort_custom(func(a, b): return a[0] < b[0])
	# More lamps in range than lights: the drawn pools take over nearer, so no lamp is left without its light.
	_reach_to = real_range if near.size() <= _pool.size() else maxf(near[_pool.size()][0], 40.0)
	if _reach == 0.0: _reach = _reach_to
	_shadow_reach = maxf(near[shadowed][1].origin.distance_to(eye + Vector3.UP * 0.35), 1.0) if near.size() > shadowed else real_range   # the light hangs 0.35 m under its head
	for i in _pool.size():
		var l := _pool[i]
		l.visible = i < near.size()
		if not l.visible: continue
		var g: Dictionary = near[i][2]
		l.global_transform = near[i][1] * Transform3D(Basis(Vector3.RIGHT, -PI / 2), Vector3.DOWN * 0.35)   # under the fitting, which would otherwise ring the road with its own shadow
		l.light_color = Color(g.color.r, g.color.g, g.color.b).linear_to_srgb()
		l.spot_angle = g.kind.cone; l.spot_range = g.kind.reach
		l.spot_angle_attenuation = 1.0 / g.kind.flat   # the engine uses the inverse as its exponent
		l.set_meta("group", g)
		_fade(l, eye)

## Can light within r metres of p fall into the picture? planes: Camera3D.get_frustum(), which look outwards. Lamps that cannot take no light from the pool.
static func reaches(planes: Array, p: Vector3, r: float) -> bool:
	for i in planes.size(): if i != 1 and (planes[i] as Plane).distance_to(p) > r: return false      # 1 is the far plane
	return true

var _share := {}
## How far the real lamp is on now (it hands over to its drawn pool with distance).
func share(l: SpotLight3D) -> float: return _share.get(l, 0.0)
func _fade(l: SpotLight3D, eye: Vector3) -> void:
	if not l.visible: return
	var k := (1.0 - smoothstep(_reach * 0.75, _reach, l.global_position.distance_to(eye))); _share[l] = k
	_rig.set_candela(l, l.get_meta("group").cd * k)   # every frame: taken at the tick only, a street that comes on brightened in steps
	if l.shadow_enabled: l.shadow_opacity = 1.0 - smoothstep(_shadow_reach * 0.7, _shadow_reach, l.global_position.distance_to(eye))
	_fit(l)

## Largest shadow slot in pixels. few_lamps sets every quadrant to one shadow, so this is atlas/2. The nearest lamp is given the largest slot.
static func slot_px(vp: Viewport) -> int:
	var best := 1; var atlas := vp.positional_shadow_atlas_size
	for q in 4:
		var s: int = _SUB_N[clampi(vp.get_positional_shadow_atlas_quadrant_subdiv(q), 0, 6)]
		best = maxi(best, int(float(atlas) / 2.0 / float(maxi(s, 1))))
	return best

## shadow_bias, shadow_normal_bias. The engine compares near / z with near = 0.025 m and adds shadow_bias / 100 x blur x filter radius to it, so a
## bias of 0.1 at 9.5 m reached 5 m up: nothing lower than that threw a shadow in lamp light. Here the bias is asked for in metres of height.
## That needs the 32-bit atlas (core/shadow_plan.gd): in 16 bits one step at 9.5 m is 5.5 cm, which was the stripes on paint.
static func shadow_fit(cone: float, height: float, px: int, blur: float, quality: int) -> Vector2:
	var dist := clampf(height, 2.2, 18.0); var ang := deg_to_rad(clampf(cone, 20.0, 82.0))
	var texel := 2.0 * dist * tan(ang) / float(maxi(px, 32))      # metres of ground a shadow pixel covers
	var soft := maxf(blur * _FILTER_R[clampi(quality, 0, 5)], 1.0)
	var lift := clampf(0.35 * texel * soft, 0.02, 0.30)           # metres
	return Vector2(100.0 * 0.025 * lift / (dist * dist) / soft, clampf(texel * soft * 0.5 / (dist * 10.0 / float(maxi(px, 32))), 0.6, 6.0))

func _fit(l: SpotLight3D) -> void:
	if not l.visible or not l.has_meta("group"): return
	var k: Dictionary = l.get_meta("group").kind
	var f := shadow_fit(float(k.cone), float(k.height), slot_px(get_viewport()), l.shadow_blur, soft_quality)
	if not is_equal_approx(l.shadow_bias, f.x): l.shadow_bias = f.x
	if not is_equal_approx(l.shadow_normal_bias, f.y): l.shadow_normal_bias = f.y

func _fit_all() -> void:
	for l in _pool: _fit(l)

## Candela straight down of a lamp whose whole light leaves through its cone.
static func beam(k: Dictionary) -> float:
	return k.lm / (TAU * (1.0 - cos(deg_to_rad(k.cone))) * k.flat / (k.flat + 1.0))

## Brightness of the lamp's own glass, from its light and its size: frosted globes give their light off all round, LED heads through a small flat window.
static func glass_nits(post: String, kind: String) -> float:
	var k: Dictionary = KIND[kind]; var globe := post.contains("lamp_acorn") or post.contains("lamp_lantern")
	return k.lm / (PI * (0.5 if globe else k.head.x * k.head.y))

## Linear colour of a glowing body, brightest channel 1.
static func kelvin(k: float) -> Color:
	var g := P992Light.white_gains(k)
	var c := Vector3(1.0 / g.x, 1.0 / g.y, maxf(1.0 / g.z, 0.0))
	c /= maxf(c.x, maxf(c.y, c.z))
	return Color(c.x, c.y, c.z)
