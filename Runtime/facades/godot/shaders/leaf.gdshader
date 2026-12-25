// Clipped hedges and pot plants as a few nested shells of small leaves. COLOR.a = shell (1 outermost).
shader_type spatial;
render_mode cull_disabled;
global uniform float p992_night; global uniform float p992_time; global uniform vec2 p992_wind;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
instance uniform vec4 flood = vec4(0.0);
instance uniform vec4 flood_geo = vec4(3.6, 3.2, 5.0, 0.0);
varying vec3 lp;
float h31(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
void vertex() { lp = VERTEX; VERTEX += NORMAL * sin(p992_time * 1.9 + VERTEX.x * 2.0 + VERTEX.y * 3.0) * 0.006 * (1.0 + length(p992_wind) * 0.3) * COLOR.a; }
void fragment() {
	vec3 g = lp * 42.0; vec3 id = floor(g); float h = h31(id); vec3 f = fract(g) - 0.5;
	float big = texture(noise_t, lp.xy * 0.6 + lp.zz * 0.5).r;
	if (h < COLOR.a * 0.72 - 0.12 + (0.5 - big) * 0.25 || length(f.xy + f.z * 0.3) > 0.62) discard;
	vec3 c = COLOR.rgb * (0.55 + 0.9 * h31(id + 3.0)) * mix(0.45, 1.0, COLOR.a) * (0.75 + 0.5 * big);
	c = mix(c, vec3(0.32, 0.27, 0.1), step(0.94, h31(id + 7.0)));
	ALBEDO = c; ROUGHNESS = 0.55; SPECULAR = 0.35; BACKLIGHT = c * 0.6; NORMAL = normalize(NORMAL + (vec3(h31(id + 1.0), h31(id + 2.0), 0.5) - 0.5) * 0.9);
	float low = smoothstep(flood_geo.x - 0.9, flood_geo.x + 0.1, lp.y);      // above the porch: the flood colour; below: warm cafe light
	EMISSION = c * mix(vec3(1.0, 0.74, 0.46) * 0.55 * step(0.01, flood.a), flood.rgb * flood.a, low) * p992_night * 2.5;
}
