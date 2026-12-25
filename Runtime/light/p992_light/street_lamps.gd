class_name P992StreetLamps
extends Node3D
## Thousands of street lamps cheaply. The nearest ones are real spot lights at real lumens; farther out each lamp is only its light pool on the
## ground and its glowing head, two instanced meshes. The two cross-fade by distance, so nothing pops.
## add_group(id, transforms, kind): one call per world tile. A transform sits at the lamp head, -Y down, local +Z towards the road.

const KIND := {   # lumens, kelvin, cone half angle, height the pool is drawn for, head size m
	"led": {"lm": 11000.0, "k": 4000.0, "cone": 68.0, "height": 9.5, "head": Vector2(0.24, 0.55)},
	"led_warm": {"lm": 6500.0, "k": 3000.0, "cone": 68.0, "height": 9.0, "head": Vector2(0.24, 0.55)},
	"led_cool": {"lm": 10000.0, "k": 5000.0, "cone": 68.0, "height": 9.0, "head": Vector2(0.24, 0.55)},
	"sodium_soft": {"lm": 7000.0, "k": 2200.0, "cone": 68.0, "height": 8.0, "head": Vector2(0.26, 0.45)},
	"sodium": {"lm": 14000.0, "k": 2050.0, "cone": 66.0, "height": 9.5, "head": Vector2(0.28, 0.6)},
	"path": {"lm": 1300.0, "k": 3000.0, "cone": 74.0, "height": 4.5, "head": Vector2(0.3, 0.3)},
}
@export var real_lights := 28          ## spot lights in use at most
@export var shadowed := 2              ## of these, with shadows (nearest first)
@export var real_range := 170.0        ## metres; real lights fade out here and pools fade in
@export var far_range := 1400.0
@export var road_albedo := 0.11        ## of the ground the pools are drawn on
var level := 1.0                       ## 0 off .. 1 on (P992Light.lamp_level)

var _groups := {}
var _pool: Array[SpotLight3D] = []
var _shader: Shader = preload("lamp_far.gdshader")
var _tick := 0
var _rig: P992Light

func _ready() -> void:
	for i in real_lights:
		var l := SpotLight3D.new()
		l.spot_range = 42.0; l.spot_attenuation = 2.0; l.spot_angle_attenuation = 0.55; l.light_size = 0.0   # a size here makes grainy soft shadows; shadow_blur softens them quietly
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
		q.size = Vector2(k.height * 5.0, k.height * 4.2) if part == 0 else Vector2.ONE * 2.6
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
		m.set_shader_parameter("nits", road_albedo / PI * (k.lm / PI) / (k.height * k.height) if part == 0 else clampf(k.lm * 0.012, 12.0, 90.0))
		m.set_shader_parameter("near_m", real_range * 0.75 if part == 0 else 0.0)
		m.set_shader_parameter("near_full_m", real_range if part == 0 else 0.1)
		m.set_shader_parameter("far_m", far_range)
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
	var far := 1.0 if rig.physical else rig.kcd_to_picture() / 1000.0   # nits, or picture values when the project has no physical units
	var eye := camera.global_position
	var fwd := -camera.global_basis.z
	var dt := minf(get_process_delta_time(), 0.1)
	for id in _groups:
		var g: Dictionary = _groups[id]
		var want := 1.0 if level > g.turn else 0.0
		g.on = want if g.on < 0.0 else move_toward(g.on, want, dt / (45.0 if g.kind.k < 2500.0 else 1.2))
		g.node.visible = g.on > 0.0
		for n in g.node.get_children(): n.material_override.set_shader_parameter("level", far * g.on)
	_tick -= 1
	if _tick > 0 and level > 0.0:
		for l in _pool: _fade(l, eye)
		return
	_tick = 6
	var near := []
	if level > 0.0:
		for id in _groups:
			var g: Dictionary = _groups[id]
			if g.on <= 0.0: continue
			for t: Transform3D in g.at:
				var d := t.origin.distance_to(eye)
				if d > real_range: continue
				# Lamps behind the camera matter only while their pool reaches the picture.
				if d > 45.0 and (t.origin - eye).dot(fwd) < 0.0: continue
				near.append([d, t, g])
	near.sort_custom(func(a, b): return a[0] < b[0])
	for i in _pool.size():
		var l := _pool[i]
		l.visible = i < near.size()
		if not l.visible: continue
		var g: Dictionary = near[i][2]
		l.global_transform = near[i][1] * Transform3D(Basis(Vector3.RIGHT, -PI / 2), Vector3.DOWN * 0.35)   # under the fitting, which would otherwise ring the road with its own shadow
		l.light_color = Color(g.color.r, g.color.g, g.color.b).linear_to_srgb()
		l.spot_angle = g.kind.cone
		l.set_meta("lm", g.kind.lm * g.on)
		_fade(l, eye)
	# More lamps in range than lights: say so once instead of dropping them in silence.
	if near.size() > _pool.size() and not has_meta("told"):
		set_meta("told", true)
		push_warning("P992StreetLamps: %d lamps within %d m but only %d lights; lower real_range or raise real_lights" % [near.size(), int(real_range), _pool.size()])

func _fade(l: SpotLight3D, eye: Vector3) -> void:
	if not l.visible: return
	var k := (1.0 - smoothstep(real_range * 0.75, real_range, l.global_position.distance_to(eye)))
	_rig.set_candela(l, l.get_meta("lm") / PI * k)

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
