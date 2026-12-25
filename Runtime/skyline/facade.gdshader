// Far towers, one material. UV is metres (along the wall, up). Two reads: this array, and the hide map.
// No fog here: the air already in the picture is the haze. Alpha of the array is the glass, not transparency.
shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
global uniform float p992_night;
global uniform float p992_lit_home;
global uniform float p992_lit_office;
uniform sampler2DArray facade : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D hide_map : filter_nearest, repeat_disable;
uniform vec2 hide_origin = vec2(0.0);
uniform float extra_refl = 0.15;
uniform vec3 sun_dir = vec3(0.0, 1.0, 0.0);
varying vec4 inst;
float p992_h(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
void vertex() { inst = CUSTOM0; }
void fragment() {
	ivec2 ih = ivec2(inst.zw - hide_origin);
	ivec2 hs = textureSize(hide_map, 0);
	float fade = 0.0;
	if (ih.x >= 0 && ih.y >= 0 && ih.x < hs.x && ih.y < hs.y) fade = texelFetch(hide_map, ih, 0).r;
	// fully gone once the near tile owns the block; a short dither while it is going
	if (fade > fract(sin(dot(floor(FRAGCOORD.xy), vec2(12.9898, 78.233))) * 43758.5453)) discard;
	float style = inst.x;
	float seed = inst.y;
	vec2 span = vec2(14.4, 7.8); vec2 bay = vec2(1.8, 3.9); float solid_r = 0.34;
	if (style < 0.5) { span = vec2(14.4, 7.8); bay = vec2(1.8, 3.9); solid_r = 0.32; }
	else if (style < 1.5) { span = vec2(14.4, 6.2); bay = vec2(3.6, 3.1); solid_r = 0.72; }
	else if (style < 2.5) { span = vec2(16.0, 7.2); bay = vec2(4.0, 3.6); solid_r = 0.86; }
	else if (style < 3.5) { span = vec2(12.8, 7.6); bay = vec2(3.2, 3.8); solid_r = 0.48; }
	else if (style < 4.5) { span = vec2(12.0, 9.0); bay = vec2(6.0, 4.5); solid_r = 0.78; }
	else if (style < 5.5) { span = vec2(6.0, 3.2); bay = vec2(6.0, 3.2); solid_r = 0.55; }
	else { span = vec2(5.0, 5.0); bay = vec2(5.0, 5.0); solid_r = style < 6.5 ? 0.92 : 0.4; }
	// slab sits at the bottom of the PNG; UV.y grows up the wall, and v grows down the image, so no 1-v flip
	vec2 tuv = fract(UV / span);
	vec4 tex = vec4(0.72, 0.70, 0.66, 0.0);
	// fract breaks the hardware mip. Level comes from metres per pixel, so a far wall stays a material.
	if (style < 7.5) {
		float lod = clamp(0.5 * log2(max(dot(fwidth(UV), fwidth(UV)), 1e-4)) - 0.4, 0.0, 5.0);
		tex = textureLod(facade, vec3(tuv, style), lod);
	}
	vec3 alb = pow(max(tex.rgb, vec3(0.0)), vec3(2.2));
	float gmask = smoothstep(0.42, 0.62, tex.a);
	bool lamp = style > 7.5 && style < 8.5;
	bool crown = style > 8.5;
	if (lamp) {
		ALBEDO = vec3(0.10, 0.015, 0.012); ROUGHNESS = 0.4; SPECULAR = 0.5;
		EMISSION = vec3(1.0, 0.045, 0.02) * 6000.0 * p992_night;
	} else if (crown) {
		ALBEDO = vec3(0.62, 0.58, 0.50); ROUGHNESS = 0.45; SPECULAR = 0.35;
		EMISSION = vec3(1.0, 0.72, 0.38) * 220.0 * p992_night;
	} else {
		if (style > 0.5 && style < 1.5) {
			// the slab is geometry-flat; tip the normal so the soffit is not the same clay as the pier
			float fy = fract(UV.y / bay.y); float w = max(fwidth(fy), 1e-3);
			vec3 upv = normalize(mat3(VIEW_MATRIX) * vec3(0.0, 1.0, 0.0));
			float under = smoothstep(0.76 - w, 0.80 + w, fy) * (1.0 - smoothstep(0.84 - w, 0.88 + w, fy));
			float slab = smoothstep(0.82 - w, 0.90 + w, fy);
			NORMAL = normalize(mix(mix(NORMAL, -upv, under * 0.55), upv, slab * 0.8));
		}
		ALBEDO = alb;
	ROUGHNESS = mix(solid_r, 0.055, gmask);
	SPECULAR = mix(0.35, 0.5, gmask);
	METALLIC = 0.0;
	vec2 cell = floor(UV / bay);
	// blocks of floors and columns, not a pane checker. Far pixels keep the block, or the wall becomes one glow.
	float cols = 3.0 + floor(p992_h(vec2(seed, 1.7)) * 5.0);
	float rows = 3.0 + floor(p992_h(vec2(seed, 4.2)) * 6.0);
	vec2 grp = floor(cell / vec2(cols, rows));
	float gh = p992_h(grp + vec2(seed, seed * 0.37));
	float fh = p992_h(vec2(cell.y, seed));
	float wh = p992_h(cell + vec2(seed * 0.13, 2.0));
	float share = 0.16 + 0.24 * p992_h(vec2(seed, 8.0));
	float grp_on = step(1.0 - share, gh);
	float on = step(1.0 - share * 0.85, gh * 0.62 + fh * 0.24 + wh * 0.14);
	float px = fwidth(UV.x);
	on = mix(on, grp_on, smoothstep(bay.x * 0.35, bay.x * 1.6, px));
	float warm = step(0.38, p992_h(grp + vec2(3.0, seed)));
	vec3 tint = mix(vec3(0.62, 0.78, 1.0), vec3(1.0, 0.48, 0.16), warm);
	float nits = mix(240.0, 460.0, warm);
	float office = 1.0 - smoothstep(0.2, 1.4, style);
	float lit = mix(p992_lit_home, p992_lit_office, office);
	EMISSION = tint * nits * on * gmask * p992_night * mix(0.55, 1.0, clamp(lit, 0.0, 1.0));
	vec3 Nw = normalize(mat3(INV_VIEW_MATRIX) * NORMAL);
	vec3 Vw = normalize(mat3(INV_VIEW_MATRIX) * VIEW);
	vec3 R = reflect(-Vw, Nw);
	float fres = pow(clamp(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), 0.0, 1.0), 5.0);
	vec3 sky = mix(vec3(0.50, 0.66, 0.68), vec3(0.20, 0.38, 0.55), clamp(R.y * 0.55 + 0.35, 0.0, 1.0));
	vec3 jit = vec3(p992_h(cell + seed), p992_h(cell + 9.0), p992_h(cell + 4.0)) - 0.5;
	float glint = pow(clamp(dot(normalize(R), normalize(sun_dir + jit * 0.09)), 0.0, 1.0), 180.0);
	// head-on glass still mirrors the sky (about 200 nits); grazing rises. extra_refl 0.15 is the authored amount
	float coat = (0.10 + 0.50 * fres) * extra_refl * 8.0;
	// at night the coat must not wash the lamps out; by day it is the sky in the glass
	EMISSION += gmask * (sky * 1800.0 * coat * (1.0 - 0.92 * p992_night) + vec3(1.0, 0.96, 0.88) * glint * 9000.0 * (1.0 - p992_night));
	}
}
