// Terrazzo floors and steps: marble chips in tinted cement, brass strips every 1.2 m, worn where people walk.
shader_type spatial;
#include "res://shaders/wet.gdshaderinc"
global uniform float p992_night; global uniform float p992_wetness;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
instance uniform vec4 flood : instance_index(0) = vec4(0.0);
instance uniform vec4 flood_geo : instance_index(1) = vec4(3.6, 3.2, 5.0, 0.0);
instance uniform vec4 cover : instance_index(2) = vec4(0.0);          // porch roof height, porch depth, its two ends along the front: what lies under it gets less sky
float cover_ao(vec3 p, vec4 cv) {
	if (cv.x <= 0.0) return 1.0;
	float inx = smoothstep(cv.z - 0.3, cv.z + 0.3, p.x) * smoothstep(cv.w + 0.3, cv.w - 0.3, p.x);
	float porch = smoothstep(cv.x + 0.05, cv.x - 0.25, p.y) * smoothstep(cv.y + 0.6, cv.y - 2.0, p.z) * step(-0.3, p.z) * inx;
	float awn = smoothstep(cv.x - 0.7, cv.x - 1.1, p.y) * smoothstep(cv.y + 3.0, cv.y + 1.5, p.z) * step(cv.y, p.z) * inx * 0.35;
	return 1.0 - 0.8 * porch - awn;
}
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
	float r = mix(0.32, 0.6, wear), sp = 0.5, dry_in = cover_ao(lp, cover); wet_ground(c, r, sp, p992_wet.y, p992_wet.w * 0.8, 0.35, clamp(wear * 1.5 - 0.25, 0.0, 1.0), 0.0, clamp(dry_in * 1.25 - 0.25, 0.0, 1.0), m);
	ALBEDO = c; AO = dry_in; AO_LIGHT_AFFECT = 0.3; ROUGHNESS = r; METALLIC = brass * 0.8; SPECULAR = sp;
	float low = smoothstep(flood_geo.x - 0.9, flood_geo.x + 0.1, lp.y);      // above the porch: the flood colour; below: warm cafe light
	EMISSION = c * mix(vec3(1.0, 0.74, 0.46) * 0.55 * step(0.01, flood.a), flood.rgb * flood.a, low) * p992_night * 3.5;
}
