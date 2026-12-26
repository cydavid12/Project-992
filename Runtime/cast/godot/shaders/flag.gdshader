shader_type spatial;
render_mode cull_disabled, diffuse_burley;
uniform vec4 a : source_color = vec4(1.0); uniform vec4 b : source_color = vec4(1.0); uniform int kind = 0; uniform float phase = 0.0;
global uniform vec2 p992_wind; global uniform float p992_flap;      // 0..TAU, already grown with the wind (main.gd). TIME * wind raced after an hour: every small change of wind was multiplied by 3600
void vertex() {
	float w = length(p992_wind); float lift = clamp(w / 7.0, 0.05, 1.0); float x = VERTEX.x; float t = p992_flap + phase;
	vec2 dir = w > 0.2 ? p992_wind / w : vec2(1.0, 0.0); float wave = (sin(x * 5.0 - t * 2.0 + VERTEX.y * 1.4) * 0.09 + sin(x * 9.0 - t * 3.0) * 0.03) * smoothstep(0.0, 0.5, x) * (0.4 + lift);
	float droop = (1.0 - lift) * x * 0.75; vec2 flat_ = dir * x * (0.35 + 0.65 * lift) + vec2(-dir.y, dir.x) * wave;
	VERTEX = vec3(flat_.x, VERTEX.y - droop - x * x * 0.08 * (1.0 - lift), flat_.y); NORMAL = normalize(vec3(-dir.y, 0.15, dir.x) + vec3(dir.x, 0.0, dir.y) * cos(x * 5.0 - t * 2.0) * 0.45);
}
void fragment() {
	float k = kind == 0 ? step(0.33, UV.y) * step(UV.y, 0.66) : kind == 1 ? step(0.5, UV.x + (UV.y - 0.5) * 0.4) : step(length((UV - vec2(0.5)) * vec2(1.55, 1.0)), 0.27);
	ALBEDO = mix(a.rgb, b.rgb, k); ROUGHNESS = 0.85; BACKLIGHT = ALBEDO * 0.4; if (!FRONT_FACING) NORMAL = -NORMAL;
}
