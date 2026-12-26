class_name CastFx extends RefCounted
## Smoke, spray, sparks, points of light, beams, ribbons. Brightness is in picture values, as the app's own lamps.
static var _puff: Texture2D
static var _dot: Texture2D

static func puff_texture() -> Texture2D:
	if _puff: return _puff
	var n := FastNoiseLite.new(); n.frequency = 0.035; n.fractal_octaves = 4; n.seed = 7; var im := Image.create_empty(128, 128, true, Image.FORMAT_RGBA8)
	for y in 128:
		for x in 128:
			var d := Vector2(x - 63.5, y - 63.5).length() / 63.5; var a := clampf((1.0 - d) * 1.7 + n.get_noise_2d(x, y) * 0.75 - 0.15, 0.0, 1.0) * smoothstep(1.0, 0.75, d); im.set_pixel(x, y, Color(1, 1, 1, a * a * (3.0 - 2.0 * a)))
	im.generate_mipmaps(); _puff = ImageTexture.create_from_image(im); return _puff

static func dot_texture() -> Texture2D:
	if _dot: return _dot
	var im := Image.create_empty(32, 32, true, Image.FORMAT_RGBA8)
	for y in 32:
		for x in 32: var d := Vector2(x - 15.5, y - 15.5).length() / 15.5; im.set_pixel(x, y, Color(1, 1, 1, exp(-d * d * 5.0) * smoothstep(1.0, 0.8, d)))
	im.generate_mipmaps(); _dot = ImageTexture.create_from_image(im); return _dot

## o: color, size, grow, life, n, speed (Vector3 direction * m/s), spread (deg), gravity, box (Vector3), drag, alpha, glow, once, local
static func cloud(o: Dictionary) -> GPUParticles3D:
	var p := GPUParticles3D.new(); var m := ParticleProcessMaterial.new(); var v: Vector3 = o.get("speed", Vector3.UP); p.amount = int(o.get("n", 24)); p.lifetime = float(o.get("life", 3.0)); p.one_shot = bool(o.get("once", false)); p.explosiveness = 0.85 if p.one_shot else 0.0; p.local_coords = bool(o.get("local", false)); p.fixed_fps = 30; p.interpolate = true
	m.direction = v.normalized(); m.initial_velocity_min = v.length() * 0.7; m.initial_velocity_max = v.length() * 1.2; m.spread = float(o.get("spread", 15.0)); m.gravity = o.get("gravity", Vector3.ZERO); m.damping_min = float(o.get("drag", 0.0)); m.damping_max = m.damping_min * 1.4; var box: Vector3 = o.get("box", Vector3.ZERO)
	if box != Vector3.ZERO: m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX; m.emission_box_extents = box
	m.angle_min = -180.0; m.angle_max = 180.0; m.angular_velocity_min = -12.0; m.angular_velocity_max = 12.0
	var c := Curve.new(); c.add_point(Vector2(0, 1.0 / float(o.get("grow", 3.0)))); c.add_point(Vector2(0.35, 0.65)); c.add_point(Vector2(1, 1)); var ct := CurveTexture.new(); ct.curve = c; m.scale_curve = ct; m.scale_min = 0.7; m.scale_max = 1.2
	var al := float(o.get("alpha", 0.5)); var g := Gradient.new(); g.set_color(0, Color(1, 1, 1, 0.0)); g.set_color(1, Color(1, 1, 1, 0.0)); g.add_point(0.08, Color(1, 1, 1, al)); g.add_point(0.45, Color(1, 1, 1, al * 0.7)); var gt := GradientTexture1D.new(); gt.gradient = g; m.color_ramp = gt; p.process_material = m
	var q := QuadMesh.new(); q.size = Vector2.ONE * float(o.get("size", 2.0)); var s := StandardMaterial3D.new(); s.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; s.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES; s.vertex_color_use_as_albedo = true; s.albedo_color = o.get("color", Color(0.8, 0.8, 0.8)); s.albedo_texture = puff_texture(); s.roughness = 1.0; s.specular_mode = BaseMaterial3D.SPECULAR_DISABLED; s.diffuse_mode = BaseMaterial3D.DIFFUSE_LAMBERT_WRAP; s.proximity_fade_enabled = true; s.proximity_fade_distance = 0.6
	if o.has("glow"): s.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; s.blend_mode = BaseMaterial3D.BLEND_MODE_ADD; s.albedo_color = o.glow; s.albedo_texture = dot_texture() if o.get("dot", false) else puff_texture()
	q.material = s; p.draw_pass_1 = q; p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; var r := float(o.get("reach", 30.0)); p.visibility_aabb = AABB(Vector3.ONE * -r, Vector3.ONE * r * 2.0); return p

## Points that a function moves: MultiMesh of glowing sprites. put(i, position, size, colour)
class Points extends MultiMeshInstance3D:
	func _init(n: int, additive := true) -> void:
		multimesh = MultiMesh.new(); multimesh.transform_format = MultiMesh.TRANSFORM_3D; multimesh.use_colors = true; var q := QuadMesh.new(); q.size = Vector2.ONE; multimesh.mesh = q; multimesh.instance_count = n; cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; var s := ShaderMaterial.new(); s.shader = load("res://cast/shaders/points.gdshader"); s.set_shader_parameter("dot", CastFx.dot_texture()); material_override = s; custom_aabb = AABB(Vector3.ONE * -9000.0, Vector3.ONE * 18000.0); if not additive: pass
	static var watch := false; var kept := {}       # tests without a graphics device: the engine forgets what it is told there
	func put(i: int, p: Vector3, size: float, c: Color) -> void:
		if watch: kept[i] = [p, size, c]
		multimesh.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * size), p)); multimesh.set_instance_color(i, c)

## A soft beam of light in air: cone from the origin along -Z
static func beam(length: float, r0: float, r1: float, c: Color) -> MeshInstance3D:
	var m := MeshInstance3D.new(); var cy := CylinderMesh.new(); cy.height = length; cy.bottom_radius = r0; cy.top_radius = r1; cy.radial_segments = 24; cy.rings = 1; cy.cap_top = false; cy.cap_bottom = false; m.mesh = cy; var s := ShaderMaterial.new(); s.shader = load("res://cast/shaders/beam.gdshader"); s.set_shader_parameter("tint", c); m.material_override = s; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; var up := MeshInstance3D.new(); up.mesh = null
	m.rotation.x = -PI / 2.0; m.position.z = -length * 0.5; up.add_child(m); return up
