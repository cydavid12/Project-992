// Terrazzo floors and steps: marble chips in tinted cement, brass strips every 1.2 m, worn where people walk.
shader_type spatial;
global uniform float p992_night; global uniform float p992_wetness;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
instance uniform vec4 flood = vec4(0.0);
instance uniform vec4 flood_geo = vec4(3.6, 3.2, 5.0, 0.0);
varying vec3 lp; varying vec3 ln;
void vertex() { lp = VERTEX; ln = NORMAL; }
float h21(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
void fragment() {
	vec2 m = abs(ln.y) > 0.5 ? lp.xz : vec2(lp.x + lp.z, lp.y); vec3 c = COLOR.rgb; float chips = 0.0; vec3 cc = vec3(0.0);
	for (int i = 0; i < 2; i++) {
		vec2 g = m * (i == 0 ? 55.0 : 120.0) + float(i) * 17.0; vec2 id = floor(g); vec2 f = fract(g) - 0.5; float h = h21(id);
		float d = length(f + (vec2(h21(id + 3.0), h21(id + 5.0)) - 0.5) * 0.5); float k = step(d, 0.18 + 0.2 * h) * step(0.45, h);
		cc = mix(cc, mix(vec3(0.85, 0.82, 0.75), mix(vec3(0.25, 0.22, 0.2), vec3(0.6, 0.35, 0.25), h21(id + 9.0)), step(0.7, h)), k); chips = max(chips, k);
	}
	c = mix(c, cc, chips * 0.75);
	vec2 s = abs(fract(m / 1.2) - 0.5) * 1.2; float brass = step(min(s.x, s.y), 0.004) * step(0.5, abs(ln.y));
	float wear = texture(noise_t, m * 0.11).r; c *= 0.8 + 0.25 * wear; c = mix(c, vec3(0.55, 0.42, 0.18), brass);
	ALBEDO = c; ROUGHNESS = mix(0.32, 0.6, wear) * (1.0 - 0.5 * p992_wetness); METALLIC = brass * 0.8; SPECULAR = 0.5;
	float low = smoothstep(flood_geo.x - 0.9, flood_geo.x + 0.1, lp.y);      // above the porch: the flood colour; below: warm cafe light
	EMISSION = c * mix(vec3(1.0, 0.74, 0.46) * 0.55 * step(0.01, flood.a), flood.rgb * flood.a, low) * p992_night * 3.5;
}
