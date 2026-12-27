// Painted stucco: one scanned plaster, never clean. COLOR = paint (alpha < 1: rust in the streaks), UV = metres along and up the wall,
// UV2.x = metres below the nearest ledge, sill or parapet, UV2.y = metres above the wall's foot.
shader_type spatial;
global uniform float p992_night; global uniform float p992_wetness;
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D g_t : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
instance uniform vec4 flood : instance_index(0) = vec4(0.0);          // colour of the night flood light, alpha = strength
instance uniform vec4 flood_geo : instance_index(1) = vec4(3.6, 3.2, 5.0, 0.0);   // lamp height, spacing, reach
const float NIGHT = 10.0;      // cd/m2 on white stucco at the middle of a pool; the rig's night exposure puts white near 14
instance uniform vec4 cover : instance_index(2) = vec4(0.0);          // porch roof height, porch depth, its two ends along the front: what lies under it gets less sky
#include "sign_light.gdshaderinc"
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
	vec2 m = UV; float drip = UV2.x; float foot = UV2.y; float up = ln.y;
	vec4 nz = texture(noise_t, m * 0.021 + lp.zz * 0.013); vec4 nz2 = texture(noise_t, m * 0.137 + 0.37);
	// two readings of the plaster take turns in patches: only where the patches meet are both read
	float sw = smoothstep(0.42, 0.58, nz.g); vec3 tex = vec3(0.0), nm = vec3(0.0);
	if (sw < 1.0) { tex = texture(a_t, m * 0.5).rgb * (1.0 - sw); nm = texture(n_t, m * 0.5).rgb * (1.0 - sw); }
	if (sw > 0.0) { tex += texture(a_t, m.yx * 0.31 + 0.4).rgb * sw; nm += texture(n_t, m.yx * 0.31 + 0.4).rgb * sw; }
	tex /= 0.40;
	vec3 c = COLOR.rgb;
	float lum = dot(c, vec3(0.3, 0.6, 0.1));
	// paint chalks and fades in large uneven fields, stronger high up
	float fade = smoothstep(0.45, 0.85, nz.r + foot * 0.012) * 0.3;
	c = mix(c, mix(vec3(lum), c, 0.6) * 1.04 + 0.015, fade);
	tex = mix(vec3(1.0), tex, 0.66);      // 0.45 left a wall across the street one flat tone, 0.75 made a kept hotel look derelict
	// patch repairs: fresh, slightly different paint in rough rectangles
	vec2 pg = m / vec2(2.9, 1.9) + vec2(nz2.r, nz2.g) * 0.08; vec2 pi = floor(pg), pf = fract(pg); float ph = h21(pi + 7.3);
	float rect = step(0.9, ph) * smoothstep(0.0, 0.04, min(min(pf.x - 0.12 * ph, 0.95 - pf.x), min(pf.y - 0.2, 0.9 - 0.3 * ph - pf.y)));
	c = mix(c, c * (0.9 + 0.2 * h21(pi)) + (h21(pi + 2.0) - 0.5) * 0.03, rect);
	float chipn = texture(noise_t, m * 0.47 + 0.21).a * 0.6 + texture(noise_t, m * 1.9).r * 0.4;
	float chip = smoothstep(0.75, 0.77, chipn) * clamp(smoothstep(1.4, 0.0, foot) + exp(-drip / 0.12) + 0.06, 0.0, 1.0) * (1.0 - rect);      // render knocked off: foot of the wall and edges first tex = mix(tex, vec3(1.0), rect * 0.5);
	// hairline cracks
	float cr = texture(noise_t, m * 0.09 + 0.11).b; float cwid = max(fwidth(cr) * 1.5, 0.006); float crack = smoothstep(cwid, 0.0, abs(cr - 0.5)) * (0.006 / cwid) * step(0.55, nz.b) * (1.0 - rect);      // fades with distance instead of sparkling
	// what one sees of a sunlit front across the street: hand-wide clouds of the trowel and the grooves between fields of plaster, a storey high and five metres wide. No further reading
	c *= 1.0 + 0.16 * (nz2.r - 0.5) + 0.12 * (nz.r - 0.5);
	vec2 mpx = max(fwidth(m), vec2(1e-4));      // each direction by itself, or a groove seen along the wall smears to a band
	if (up < 0.5) { vec2 soft = max(mpx * 0.75, vec2(0.012)), off = abs(fract(vec2(m.x / 5.2 + 0.37, foot / 3.3) + 0.5) - 0.5) * vec2(5.2, 3.3);
		vec2 gr = (1.0 - smoothstep(vec2(0.012), vec2(0.012) + soft, off)) * (0.012 / soft + 0.15) * (1.0 - smoothstep(vec2(0.05), vec2(0.11), mpx)); c *= 1.0 - 0.42 * clamp(max(gr.x, gr.y), 0.0, 1.0) * step(0.5, foot); }
	c *= tex; c *= 1.0 - crack * 0.45; c = mix(c, vec3(0.36, 0.34, 0.3) * tex * tex, chip);
	// streaks under every edge that sheds water: grey grime, rust under metal
	float sn = texture(noise_t, vec2(m.x * 0.9, m.y * 0.035)).g; float sn2 = texture(noise_t, vec2(m.x * 3.1 + 0.3, m.y * 0.02)).r;
	float reach = exp(-drip / (0.22 + 1.1 * sn2 * sn2)); float st = (smoothstep(0.56, 0.78, sn) * 0.6 + smoothstep(0.6, 0.85, sn2) * 0.45) * reach;
	float line = exp(-drip / 0.05) * 0.35; float rust = step(COLOR.a, 0.9);
	vec3 grime = mix(vec3(0.30, 0.27, 0.23), vec3(0.42, 0.19, 0.07), rust);
	c = mix(c, c * grime * 1.6, clamp(st * (0.62 + 0.7 * rust) + line, 0.0, 0.85));
	float below = max(drip, 0.0), above = max(foot, 0.0), ao = (1.0 - 0.50 * exp(-below * 5.0) - 0.14 * exp(-below * 0.9)) * (1.0 - 0.38 * exp(-above * 3.2) - 0.14 * exp(-above * 0.55));      // sky lost under a ledge and at the pavement; dims what the engine's own occlusion does not reach
	// foot of the wall: splash dirt and green-black algae, uneven
	float al = smoothstep(0.9 + nz2.b * 0.8, 0.0, foot) * smoothstep(0.35, 0.7, nz.b + nz2.r * 0.5);
	c = mix(c, c * vec3(0.33, 0.37, 0.24), al * 0.8); c *= mix(0.72, 1.0, smoothstep(0.0, 0.25 + nz2.g * 0.3, foot));
	// tops of ledges collect dirt and algae
	float topd = smoothstep(0.5, 0.9, up); if (topd > 0.0) c = mix(c, c * texture(g_t, lp.xz * 0.7).rgb / 0.40 * vec3(0.55, 0.55, 0.47), topd * (0.5 + 0.4 * nz2.r));
	c *= mix(1.0, 0.6, p992_wetness * (0.4 + 0.6 * topd));
	ALBEDO = c * mix(1.0, 0.88, smoothstep(0.50, 0.95, max(COLOR.r, max(COLOR.g, COLOR.b)))) * mix(1.0, ao, 0.35); AO = ao * cover_ao(lp, cover); AO_LIGHT_AFFECT = 0.3; ROUGHNESS = clamp(mix(0.78, 0.55, p992_wetness * 0.6) - rect * 0.10 + (nz2.g - 0.5) * 0.4 + (nz.r - 0.5) * 0.2 + chip * 0.3, 0.45, 1.0); float seen = smoothstep(0.05, 0.45, dot(NORMAL, VIEW)); SPECULAR = 0.3 * seen;
	NORMAL_MAP = nm; NORMAL_MAP_DEPTH = 0.65 * (1.0 - rect * 0.5) * seen + chip * 0.2 * seen;      // at a flat angle a bumped normal turns away from the eye, and the engine then mirrors the whole sky in that pixel: bright blue dots
	// night: the hotel's own colour thrown up the front by lamps at flood_geo.x, pools with dark between them
	EMISSION = vec3(0.0);
	if (p992_night > 0.0) {
	float dh = lp.y - flood_geo.x; float sp = flood_geo.y; float dx = (fract(m.x / sp) - 0.5) * sp;
	float pool = exp(-dx * dx / pow(0.32 + 0.3 * max(dh, 0.0), 2.0)) / (1.0 + pow(max(dh, 0.0) / flood_geo.z, 2.0)) * smoothstep(-0.3, 0.25, dh);
	float amb = 0.04 * exp(-abs(dh) / (flood_geo.z * 1.6));
	float front = clamp(smoothstep(0.15, 0.75, ln.z) + smoothstep(-0.3, -0.8, up) * 0.6, 0.0, 1.0);      // only the street front is flooded
	float low = smoothstep(flood_geo.x - 0.9, flood_geo.x + 0.1, lp.y);
	vec3 warm = vec3(1.0, 0.74, 0.46) * (1.0 - low) * 0.2 * (0.5 + 1.0 * nz2.r) * smoothstep(-0.6, 0.3, ln.z) * step(0.01, flood.a) * (0.3 + 1.5 * exp(-dx * dx * 0.9)) * exp(min(dh + 0.6, 0.0) * 0.38);      // porch and cafe lamps below: pools under each lamp, dark between them and towards the floor
	float under = mix(1.0, 2.2, smoothstep(-0.3, -0.8, up)) * mix(1.0, 0.25, topd);
	vec3 fcol = mix(flood.rgb, vec3(dot(flood.rgb, vec3(0.33)) + 0.22), 0.32);      // paler than the lamp's gel
	float ledge = 1.0 - 0.7 * smoothstep(1.5, 2.2, drip) * step(drip, 8.5) * step(up, 0.3);      // the wall just above a ledge lies in its shadow
	EMISSION = c * (fcol * flood.a * (pool * under * ledge + amb) * front * low + warm * 1.5) * p992_night * NIGHT;
		if (p992_night > 0.15) EMISSION += c * sign_light(lp, normalize(ln)) * smoothstep(0.15, 0.65, p992_night);
	}
}
