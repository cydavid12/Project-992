extends MeshInstance3D
## STAND-IN for Runtime/ocean: a flat sheet with moving ripples. Not finished content.
func _ready() -> void:
	var p := PlaneMesh.new(); p.size = Vector2(16000, 16000); mesh = p
	var s := Shader.new(); s.code = """shader_type spatial;
global uniform vec3 p992_origin; global uniform float p992_time; uniform sampler2D n : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic; varying vec3 w;
void vertex(){ w=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz+p992_origin; }
void fragment(){ vec2 u=w.xz; vec3 a=texture(n,u*.045+p992_time*vec2(.012,.02)).xyz+texture(n,u*.013-p992_time*vec2(.006,.002)).xyz-1.0;
 ALBEDO=vec3(.004,.018,.024); ROUGHNESS=.09; SPECULAR=.35; NORMAL_MAP=a*.5+.5; NORMAL_MAP_DEPTH=.35; }"""
	var m := ShaderMaterial.new(); m.shader = s; var t := NoiseTexture2D.new(); t.seamless = true; t.as_normal_map = true; t.bump_strength = 3.0; t.generate_mipmaps = true
	var f := FastNoiseLite.new(); f.frequency = 0.012; t.noise = f; m.set_shader_parameter("n", t); material_override = m
func set_state(s: Dictionary) -> void:
	var c: Vector3 = s.camera; position = Vector3(c.x, float(s.level) - float(s.origin_y), c.z)
