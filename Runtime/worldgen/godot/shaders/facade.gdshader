#include common
render_mode diffuse_burley;
// Far walls. UV window cells (bays, floors), UV2 window size as a share of the cell, CUSTOM0 (sill share, kind, seed, cell width + 100 * storey height * 10)
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D n_t : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D g_t : source_color, filter_linear_mipmap, repeat_enable;
uniform float size = 2.4;
uniform float room_nits = 36.0;
uniform float base_z = 0.0;
varying vec3 w;
varying flat vec4 cu;
#include wallfn
#include roomfn
void vertex() { w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin; cu = CUSTOM0; CUSTOM0_v = vec4(CUSTOM0.z, 0.0, 0.0, 0.0); }
void fragment() {
	vec3 n = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz), v = normalize((INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz);
	vec3 T = normalize(cross(vec3(0.0, 1.0, 0.0), n));
	vec3 d = vec3(dot(v, T), v.y, max(-dot(v, n), 0.05));
	float fh = floor(cu.w / 100.0) / 10.0, cw = cu.w - floor(cu.w / 100.0) * 100.0;
	vec2 cell = vec2(cw, fh), id = floor(UV), f = fract(UV);
	vec2 aa = clamp(fwidth(UV), vec2(1e-5), vec2(1.0));
	float kind = cu.y, k0 = floor(kind + 0.001);
	bool tower = k0 == 5.0, open = k0 == 4.0;
	vec2 lo = vec2(0.5 - UV2.x * 0.5, cu.x), hi = vec2(0.5 + UV2.x * 0.5, cu.x + UV2.y);
	vec2 in2 = smoothstep(lo - aa * 0.5, lo + aa * 0.5, f) * (1.0 - smoothstep(hi - aa * 0.5, hi + aa * 0.5, f));
	float m = in2.x * in2.y;
	float cover = UV2.x * UV2.y;
	float far = smoothstep(0.35, 1.1, max(aa.x, aa.y));
	m = mix(m, cover, far);
	vec3 c = vec3(0.0); float r = 1.0;
	wall_colour(UV * cell, n, w, 0.0, 0.0, COLOR, c, r);
	// round every opening: shade in the corner of wall and frame, dirt washed down from the ends of the sill, chipped render
	vec2 wp = UV * cell; float ppm = max(aa.x * cw, aa.y * fh), near = 1.0 - smoothstep(0.05, 0.25, ppm);
	vec2 off = max(max(lo - f, f - hi), vec2(0.0)) * cell; float de = length(off), below = (lo.y - f.y) * fh;
	if (near > 0.0 && !tower) {
		float run = texture(noise_t, vec2(wp.x / 0.8, wp.y / 9.0)).g, ends = smoothstep(0.35, 0.0, min(abs(f.x - lo.x), abs(f.x - hi.x)) * cw);
		c *= 1.0 - near * 0.22 * exp(-de * 16.0);
		c *= mix(vec3(1.0), vec3(0.58, 0.55, 0.49), near * step(0.0, below) * exp(-below * 2.0) * smoothstep(1.0, 0.4, below / max(lo.y * fh, 0.01)) * smoothstep(0.10, 0.0, off.x) * smoothstep(0.50, 0.85, run + 0.25 * ends) * (0.10 + 0.45 * COLOR.a));
		wall_wear(de, wp, COLOR.a * near, ppm, c, r);
	}
	float seed = floor(cu.z) * 13.0 + id.x * 3.0 + id.y * 57.0 + fract(cu.z) * 100.0;
	vec2 p = (f - lo) * cell; vec2 ws = (hi - lo) * cell;
	vec3 glow = vec3(0.0), g = vec3(0.0);
	float rd = tower ? 0.05 : 0.17;
	vec2 pin = p + d.xy / d.z * rd;                                   // the pane lies behind the wall: reveal and shadow by parallax
	float ins = step(0.0, pin.x) * step(pin.x, ws.x) * step(0.0, pin.y) * step(pin.y, ws.y);
	float side = 0.7;
	float s1 = hash(vec2(seed, 2.0));
	float evening = smoothstep(0.05, 0.6, p992_night);
	bool shop = k0 == 2.0;
	float lit = step(s1, shop ? p992_lit_shop : tower ? p992_lit_office : p992_lit_home);
	vec3 cur = mix(vec3(0.80, 0.76, 0.66), vec3(0.62, 0.66, 0.68), hash(vec2(seed, 8.0)));
	if (open) { g = vec3(0.035); glow = vec3(1.0, 0.85, 0.6) * 0.05 * evening; }
	else if (k0 == 3.0) { g = vec3(0.55) * (0.85 + 0.15 * step(0.5, fract(p.y * 5.0))); }
	else if (shop) { float n = mod(id.x, 3.0); vec3 q = shop_room(vec2(pin.x + n * cw + 0.2, pin.y + cu.x * fh), d, cw * 3.0, int(hash(vec2(floor(id.x / 3.0), floor(cu.z))) * 11.0), max(aa.x * cw, aa.y * fh)); g = q * 0.36; glow = q * vec3(1.0, 0.76, 0.50) * 130.0 / 110.0 * mix(0.06, 1.0, step(hash(vec2(floor(id.x / 3.0), floor(cu.z) + 5.0)), p992_lit_shop)); }
	else g = behind(pin + vec2(side, cu.x * fh), d, vec3(ws.x + 2.0 * side, fh - 0.3, tower ? 8.0 : shop ? 6.0 : 4.2), side, side + ws.x, seed, tower ? 4.0 : 1.0, cur, lit, glow);
	if (tower) { float q = floor(fract(kind) * 10.0 + 0.5); g *= q < 0.5 ? vec3(0.45, 0.62, 0.66) : q < 1.5 ? vec3(0.42, 0.55, 0.70) : vec3(0.5); }
	// frame and one mullion
	vec2 e = min(pin, ws - pin); float fw = tower ? 0.05 : 0.065;
	float px = max(aa.x * cw, aa.y * fh);
	float fr = 1.0 - smoothstep(fw, fw + px, min(e.x, e.y));
	if (!tower && !open) fr = max(fr, 1.0 - smoothstep(fw * 0.5, fw * 0.5 + px, abs(pin.x - ws.x * 0.5)));
	fr *= 1.0 - far;
	vec3 frame = tower ? vec3(0.10) : vec3(0.74);
	g = mix(g, frame, open ? 0.0 : fr);
	glow *= 1.0 - fr;
	float shade = mix(1.0, 0.55, smoothstep(0.35, 0.0, ws.y - pin.y) * (1.0 - far));
	g *= shade;
	g = mix(c * 0.55, g, max(ins, far));
	float glass = m * max(ins, far) * (1.0 - fr) * float(!open && k0 != 3.0);
	ALBEDO = mix(c, g, m);
	EMISSION = glow * m * (shop ? 110.0 : room_nits);
	EMISSION = any(isnan(EMISSION)) ? vec3(0.0) : clamp(EMISSION, vec3(0.0), vec3(1500.0));
	ROUGHNESS = mix(r, 0.05, glass);
	SPECULAR = mix(0.5, (tower ? 1.0 : 0.62) * mirror(reflect(v, n), w), glass);
	METALLIC = tower ? 0.25 * glass : 0.0;
	if (m < 0.99) { vec3 sm = normalize(NORMAL); NORMAL = normalize(mix(bump(wall_waves(sm, VERTEX, wp, ppm, COLOR.a), VERTEX, wp / size, texture(n_t, wp / size).xyz, 0.7 * near), sm, m)); }
}
#include bounce
