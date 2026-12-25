shader_type spatial;
render_mode blend_add, depth_draw_never, cull_back, specular_disabled, ambient_light_disabled, shadows_disabled;
// Light a lit panel throws on the pavement, without a lamp: one flat quad, folded away by day. CUSTOM0: 0, width, depth, brightest spot in cd/m2. UV.y = 0 at the panel.
global uniform float p992_night; global uniform float p992_wetness;
varying flat vec4 k;
void vertex() { k = CUSTOM0; if (p992_night < 0.05) VERTEX = vec3(0.0); }
void fragment() { vec2 p = vec2((UV.x - 0.5) * k.y, UV.y * k.z); float d = 0.35 + p.y; float e = pow(0.35 / d, 0.9) * exp(-p.x * p.x / (0.25 + 0.9 * d * d)) * smoothstep(1.0, 0.45, UV.y) * smoothstep(0.5, 0.3, abs(UV.x - 0.5)) * smoothstep(0.0, 0.03, UV.y);
	ALBEDO = vec3(0.0); ROUGHNESS = 1.0; SPECULAR = 0.0; METALLIC = 0.0; ALPHA = 1.0; EMISSION = COLOR.rgb * k.w * e * smoothstep(0.05, 0.6, p992_night) * (1.0 - 0.4 * p992_wetness); }
void light() { DIFFUSE_LIGHT += vec3(0.0); }
