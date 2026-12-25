// Far towers, one material. UV is metres (along the wall, up). Two reads: this array, and the hide map.
// No fog here: the air already in the picture is the haze. Alpha of the array is the glass, not transparency.
shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
global uniform float p992_night;
global uniform float p992_time;
global uniform float p992_lit_home;
global uniform float p992_lit_office;
uniform sampler2DArray facade : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D hide_map : filter_nearest, repeat_disable;
uniform vec2 hide_origin = vec2(0.0);
uniform float extra_refl = 0.15;
uniform vec3 sun_dir = vec3(0.0, 1.0, 0.0);
varying flat vec4 inst;      // style, seed, block: interpolated, the last digits differ from pixel to pixel and the hashes below turn that into speckle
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
	vec4 tex = vec4(0.55, 0.56, 0.58, 0.0);
	// fract breaks the hardware mip. Level comes from metres per pixel, so a far wall stays a material.
	if (style < 7.5) {
		float lod = clamp(0.5 * log2(max(dot(fwidth(UV), fwidth(UV)), 1e-4)) - 0.4, 0.0, 5.0);
		tex = textureLod(facade, vec3(tuv, style), lod);
	}
	vec3 alb = pow(max(tex.rgb, vec3(0.0)), vec3(2.2));
	float gmask = smoothstep(0.42, 0.62, tex.a);
	// one tower blue glass, the next green, so a row is not one tint
	vec3 gtint = vec3(0.62, 0.86, 1.45);
	if (p992_h(vec2(seed, 2.4)) > 0.5) gtint = vec3(0.50, 1.32, 0.68);
	alb *= mix(vec3(1.0), gtint, gmask);
	// pale walls go to one air colour. Mixing toward each texel's own luma left the window grid behind.
	float dist = length(VERTEX);
	float dist_h = smoothstep(700.0, 1900.0, dist);
	float luma = dot(alb, vec3(0.25, 0.65, 0.10));
	float pale = smoothstep(0.40, 0.62, luma);
	if (style > 0.5 && style < 4.5) pale = 1.0;
	float haze = dist_h * mix(0.12, 1.0, pale);
	float night = clamp(p992_night, 0.0, 1.0);
	float sun_up = sun_dir.y;
	// reversed smoothstep is undefined; this form is 1 while the sun is on the horizon and 0 at mid-morning
	float sil = 1.0 - smoothstep(-0.02, 0.26, sun_up);
	float dusk = sil * (1.0 - night);
	float dayf = smoothstep(0.02, 0.30, sun_up) * (1.0 - sil);
	// looking into the sun (Tuttle in the morning) the air blows the wall out and a dark grid stays. The bay looks the other way.
	vec3 to_frag = normalize(mat3(INV_VIEW_MATRIX) * (-VIEW));
	float into = clamp(dot(to_frag, normalize(sun_dir)), 0.0, 1.0);
	float blow = smoothstep(0.20, 0.70, into) * dayf;
	float flat_air = max(haze, blow);
	alb = mix(alb, vec3(0.74, 0.77, 0.80), flat_air);
	// a silhouette has no texture. Diffuse sun was painting the body orange, so the body is emission below.
	alb *= (1.0 - sil);
	// at night the facade texture is brighter than the sky and reads as a carpet of windows
	alb = mix(alb, vec3(0.040, 0.048, 0.068), night);
	vec3 Nw = normalize(mat3(INV_VIEW_MATRIX) * NORMAL);
	vec3 sun_h = vec3(sun_dir.x, 0.02, sun_dir.z);
	sun_h = sun_h / max(length(sun_h), 1e-3);
	float sun_face = clamp(dot(Nw, sun_h), 0.0, 1.0);
	// shade side against sun side. A bright coat on the facing glass is what flattened the day picture.
	alb *= mix(1.0, mix(0.55, 1.0, smoothstep(0.0, 0.5, sun_face)), dayf);
	bool lamp = style > 7.5 && style < 8.5;
	bool crown = style > 8.5;
	if (lamp) {
		ALBEDO = vec3(0.08, 0.012, 0.01); ROUGHNESS = 0.45; SPECULAR = 0.4;
		// short flash, different phase per mast, so the row does not pulse as one
		float phase = fract(p992_time * 0.35 + seed * 2.7);
		float blink = smoothstep(0.0, 0.04, phase) * (1.0 - smoothstep(0.18, 0.30, phase));
		EMISSION = vec3(1.0, 0.05, 0.02) * 4800.0 * max(night, dusk * 0.45) * blink;
	} else if (crown) {
		ALBEDO = vec3(0.28, 0.26, 0.24); ROUGHNESS = 0.5; SPECULAR = 0.3;
		float on = p992_h(vec2(seed, 15.0)) > 0.82 ? 1.0 : 0.0;
		float ck = p992_h(vec2(seed, 16.0));
		vec3 cc = vec3(1.0, 0.62, 0.22);
		if (ck > 0.34) cc = vec3(0.72, 0.84, 1.0);
		if (ck > 0.67) cc = vec3(0.45, 1.0, 0.55);
		EMISSION = cc * 180.0 * on * night * mix(1.0, 0.35, haze);
	} else {
		if (style > 0.5 && style < 1.5) {
			// the slab is geometry-flat; tip the normal so the soffit is not the same clay as the pier
			float fy = fract(UV.y / bay.y); float w = max(fwidth(UV.y / bay.y), 1e-3);
			vec3 upv = normalize(mat3(VIEW_MATRIX) * vec3(0.0, 1.0, 0.0));
			float under = smoothstep(0.76 - w, 0.80 + w, fy) * (1.0 - smoothstep(0.84 - w, 0.88 + w, fy));
			float slab = smoothstep(0.82 - w, 0.90 + w, fy);
			NORMAL = normalize(mix(mix(NORMAL, -upv, under * 0.55), upv, slab * 0.8));
		}
		ALBEDO = alb;
		float rough = mix(solid_r, 0.07, gmask * (1.0 - flat_air));
		ROUGHNESS = mix(rough, 0.86, max(flat_air, night * 0.92));
		SPECULAR = mix(0.32, 0.5, gmask) * (1.0 - max(flat_air, night * 0.88));
		METALLIC = 0.0;
		// office floors are long warm-white strips; flats are single squares. Mean lit share stays near 0.30.
		float office = 0.0;
		if (style < 0.5 || (style > 2.5 && style < 3.5)) office = 1.0;
		vec2 px = max(fwidth(UV), vec2(0.02));
		float tiny = smoothstep(0.35, 1.05, max(px.x / bay.x, px.y / bay.y));
		// far floors are a pixel tall and turn into a carpet; cluster them into strips and squares
		vec2 group = vec2(1.0, 1.0);
		if (tiny > 0.4) group = office > 0.5 ? vec2(1.0, 4.0) : vec2(4.0, 3.0);
		vec2 cell = floor(UV / (bay * group));
		float tower_h = p992_h(vec2(seed, 8.0));
		float share = 0.48;
		if (tower_h < 0.70) share = 0.24;
		if (tower_h < 0.28) share = 0.05;
		share *= mix(1.0, 0.30, dusk);
		float on = 0.0;
		if (office > 0.5) {
			if (p992_h(vec2(cell.y, seed)) < share) on = 1.0;
		} else if (p992_h(cell + vec2(seed * 0.17, 2.0)) < share) on = 1.0;
		float hue = p992_h(cell + vec2(3.0, seed));
		float pw = 0.32 + 0.68 * p992_h(cell + vec2(seed, 5.0));
		// night white-balance lifts blue, so the paint starts amber or the strips come out cold
		vec3 tint = mix(vec3(1.0, 0.55, 0.22), vec3(1.0, 0.70, 0.36), p992_h(vec2(cell.y, seed + 4.0)));
		float nits = mix(42.0, 78.0, pw);
		if (office < 0.5) {
			tint = vec3(1.0, 0.66, 0.32);
			if (hue > 0.38) tint = vec3(1.0, 0.42, 0.10);
			if (hue > 0.70) tint = vec3(0.80, 0.18, 0.04);
			nits = mix(16.0, 58.0, pw);
		}
		// dusk is metered for the orange sky (about EV 11 against a night EV 7)
		nits *= mix(1.0, 18.0, dusk);
		vec2 f = fract(UV / bay);
		float inset = min(min(f.x, 1.0 - f.x), min(f.y, 1.0 - f.y));
		float pane = max(gmask, smoothstep(0.05, 0.12, inset) * (style < 4.5 ? 1.0 : 0.0));
		// an office strip is the whole floor; a pane mask cuts it back into a grid
		float mask = office > 0.5 ? 1.0 : pane;
		float scol = floor(p992_h(vec2(seed, 12.0)) * 6.0);
		float along = abs(mod(UV.x + seed, bay.x * 7.0) - bay.x * scol);
		float stair_w = max(bay.x * 0.55, px.x * 2.0);
		float stair = 0.0;
		if (p992_h(vec2(seed, 13.0)) > 0.30) stair = 1.0 - smoothstep(stair_w * 0.15, stair_w * 0.8, along);
		// windows fade with the wall. A leftover grid on a white ghost is the Tuttle fault.
		float light_fade = mix(1.0, 0.08, flat_air);
		EMISSION = (tint * nits * on * mask + vec3(1.0, 0.62, 0.28) * mix(36.0, 55.0, dusk) * stair * pane) * light_fade * max(night, dusk);
		if (dusk > 0.04) {
			float ndv_d = clamp(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.0, 1.0);
			float rim = sun_face * sun_face * pow(clamp(1.0 - ndv_d, 0.0, 1.0), 1.4);
			EMISSION += vec3(0.32, 0.48, 0.90) * 260.0 * dusk;
			EMISSION += vec3(1.0, 0.30, 0.05) * rim * 2600.0 * dusk;
		}
		if (dayf > 0.02) {
			float ndv = clamp(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.0, 1.0);
			float fres = pow(clamp(1.0 - ndv, 0.0, 1.0), 5.0);
			vec3 Vw = normalize(mat3(INV_VIEW_MATRIX) * VIEW);
			vec3 R = reflect(-Vw, Nw);
			vec3 sky = mix(vec3(0.40, 0.66, 0.78), vec3(0.15, 0.38, 0.36), clamp(R.y * 0.5 + 0.4, 0.0, 1.0));
			if (p992_h(vec2(seed, 2.4)) > 0.5) sky = mix(sky, vec3(0.18, 0.50, 0.28), 0.65);
			float coat = (0.008 + 0.52 * fres) * extra_refl * 5.0;
			vec3 jit = vec3(p992_h(cell), p992_h(cell + 9.0), p992_h(cell + 4.0)) - 0.5;
			vec3 sunv = sun_dir + jit * 0.08;
			sunv = sunv / max(length(sunv), 1e-3);
			float glint = pow(clamp(dot(normalize(R), sunv), 0.0, 1.0), 64.0);
			EMISSION += gmask * (sky * 420.0 * coat + vec3(1.0, 0.96, 0.9) * glint * 1800.0) * dayf * (1.0 - haze);
		}
	}
}
