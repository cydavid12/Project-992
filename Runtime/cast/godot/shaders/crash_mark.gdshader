shader_type spatial;
// What an accident leaves on the road: rubber in the wheel tracks (UV2.x = 0) and coolant and oil running out (UV2.x = 1). UV = across, along (m); COLOR.r = when, COLOR.g = how much.
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
uniform float now = 0.0;
uniform float wet = 0.0;
varying float when_;
varying float much;
varying float kind;
float h12(vec2 p) { vec3 q = fract(p.xyx * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float noise2(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h12(i), h12(i + vec2(1, 0)), f.x), mix(h12(i + vec2(0, 1)), h12(i + vec2(1, 1)), f.x), f.y); }
void vertex() {
	when_ = COLOR.r * 64.0; much = COLOR.g; kind = UV2.x;
	vec4 v = MODELVIEW_MATRIX * vec4(VERTEX, 1.0); float l = length(v.xyz); v.xyz *= 1.0 - min(0.5, 0.012 * l) / l; POSITION = PROJECTION_MATRIX * v;      // drawn a little nearer: the road is never as flat as its middle line
}
void fragment() {
	float a; vec3 c = vec3(0.012); float r = 0.75;
	if (kind < 0.5) { float x = UV.x * 2.0 - 1.0; float ribs = 0.72 + 0.28 * smoothstep(0.25, 0.6, abs(sin(UV.x * 15.7))); a = step(when_, now) * much * smoothstep(1.0, 0.72, abs(x)) * mix(0.8, 1.15, abs(x)) * ribs * (0.62 + 0.5 * noise2(vec2(UV.x * 9.0, UV.y * 1.7)) - 0.25 * noise2(UV.yx * vec2(38.0, 60.0))) * (1.0 - 0.85 * wet); }
	else { vec2 q = UV; float grow = 1.0 - exp(-max(now - when_, 0.0) / 14.0); float d = length(q) + 0.38 * (noise2(q * 3.1 + when_) - 0.5) + 0.14 * (noise2(q * 9.0) - 0.5); a = much * smoothstep(grow, grow - 0.10, d) * step(when_, now); c = vec3(0.010, 0.011, 0.010); r = 0.08; }
	ALBEDO = c; ROUGHNESS = r; SPECULAR = 0.5; NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz); ALPHA = clamp(a, 0.0, 0.92);
}
