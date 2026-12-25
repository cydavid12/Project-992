shader_type spatial;
// Fine water, powder snow or dust thrown up by a tyre: soft puffs, lit from both sides, fading where they meet the road.
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled, diffuse_lambert_wrap, specular_disabled;
uniform vec4 tint : source_color = vec4(0.8);
uniform float thick = 0.1;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
varying float seed;
float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float n2(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
void vertex() {
	seed = float(INSTANCE_ID) * 1.37; mat4 m = mat4(normalize(INV_VIEW_MATRIX[0]), normalize(INV_VIEW_MATRIX[1]), normalize(INV_VIEW_MATRIX[2]), MODEL_MATRIX[3]); float s = length(MODEL_MATRIX[0].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * m * mat4(vec4(s, 0, 0, 0), vec4(0, s, 0, 0), vec4(0, 0, s, 0), vec4(0, 0, 0, 1));
}
void fragment() {
	vec2 q = UV * 2.0 - 1.0; float d = length(q); float n = n2(UV * 3.0 + seed) * 0.6 + n2(UV * 9.0 + seed * 2.0) * 0.4; float a = smoothstep(1.0, 0.1, d + (n - 0.5) * 0.9);
	vec4 p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, texture(depth_tex, SCREEN_UV).r, 1.0); float gap = VERTEX.z - p.z / p.w;
	ALBEDO = tint.rgb; ROUGHNESS = 1.0; NORMAL = normalize(vec3(q * 0.6, 1.0)); BACKLIGHT = tint.rgb * 0.5; ALPHA = a * COLOR.a * thick * smoothstep(0.0, 0.25, gap);
}
