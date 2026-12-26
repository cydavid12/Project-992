// Grass near the camera. Cells of the same scatter are placed by nature_cover.gd; every tuft asks the tile's mask whether it may stand.
uniform sampler2D mask : filter_linear, repeat_disable; uniform sampler2D height_map : filter_nearest, repeat_disable; uniform vec4 tile_rect; uniform float tile_y = 0.; uniform float height_step = 2.;
uniform vec4 want = vec4(1., 0., 0., 0.);          // which mask channel feeds this layer: x lawn, y fallen leaves, z wild, w = grows along hard edges
uniform vec3 col_old : source_color; uniform vec3 col_mid : source_color; uniform vec3 col_new : source_color; uniform vec3 col_dry : source_color = vec3(.62, .52, .33); uniform float dry = .1; uniform float through = .5; uniform float rough = .6; uniform float lawn_wear = 1.; uniform vec2 lod_range; uniform bool ends = false; uniform float height = .1;
varying flat float v_fade; varying flat vec4 v_i; varying vec3 v_soft;
float h_at(vec2 p) { vec2 q = p / height_step; ivec2 i = ivec2(floor(q)), s = textureSize(height_map, 0) - 1; vec2 f = q - floor(q); float a = texelFetch(height_map, clamp(i, ivec2(0), s), 0).r, b = texelFetch(height_map, clamp(i + ivec2(1, 0), ivec2(0), s), 0).r, c = texelFetch(height_map, clamp(i + ivec2(0, 1), ivec2(0), s), 0).r, d = texelFetch(height_map, clamp(i + ivec2(1, 1), ivec2(0), s), 0).r; return mix(mix(a, b, f.x), mix(c, d, f.x), f.y); }
void vertex() {
	// Two tufts in three do not stand (another level draws them, no lawn here, too dense): they leave as soon as that is known, cheapest question first. What is left is worked out only for those that are seen.
	vec3 root = MODEL_MATRIX[3].xyz; vec2 w = root.xz + p992_origin.xz, l = w - tile_rect.xy; vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz; v_fade = 1.; v_i = vec4(0.); v_soft = NORMAL; float shrink = 1.;
#ifndef N_SOLID
	if (ends) shrink = max(n_sink(root, eye, lod_range.y, nature_reach), .001); else { bool gone; v_fade = n_fade(root, eye, lod_range, nature_reach, vec2(0.), gone); }          // grass that stands still keeps its buffer: its last place is never asked for
#endif
	vec4 m = v_fade == 0. ? vec4(0.) : textureLod(mask, l / tile_rect.zw, 0.); vec2 q = mod(w, 4096.); float edge = m.g * 4., k = n_hash(q * 7.3), k2 = n_hash(q * 3.1 + 5.), den = 0.;
	if (m.r + m.b > 0.) {
		if (want.x * m.r > 0.) den += want.x * m.r * (1. - n_bare(q, edge) * lawn_wear * .97) * smoothstep(.0, .04, edge);
		den += want.z * m.b;
		if (want.y > 0. && m.r + m.b >= .3) den += want.y * (.10 + .75 * m.a) * smoothstep(.35, .65, n_noise(q / 2.7 + 12.));
		if (want.w * m.r > 0.) den += want.w * m.r * smoothstep(.22, .05, edge) * smoothstep(.35, .7, n_noise(q / .9 + 30.));
	}
	if (k >= den) { v_fade = 0.; VERTEX = vec3(0.); } else {
	float dr = n_dry(q) * lawn_wear, s = (.62 + .55 * k2) * mix(1., .72, dr * want.x) * (.75 + .5 * n_noise(q / 1.9)) * shrink;
	v_i = vec4(k, k2, dr, n_noise(q / 9.7 + 4.));
	vec3 p = (MODEL_MATRIX * vec4(VERTEX * s, 1.)).xyz; p.y += tile_y + h_at(l) - root.y; float g = n_gust(root.xz), v = length(p992_wind) / 6.; float b = COLOR.b * .2 * s;          // blades lean with the gust that passes over the field
	p.xz += (p992_wind / max(length(p992_wind), .01)) * b * v * g * 2.4; p.x += b * .8 * min(v, 1.5) * sin(p992_time * 8. + k * 40.); p.y -= b * v * g * .5; v_soft = normalize(mix(NORMAL, vec3(0., 1., 0.), .72)); if (PROJECTION_MATRIX[3][3] == 0.) p += n_widen(vec4(CUSTOM0.xyz, CUSTOM0.w * sqrt(s)), UV.x, p, mat3(MODEL_MATRIX) * NORMAL, MODEL_MATRIX, eye, abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y * .5); VERTEX = n_local(p - root, MODEL_MATRIX);
	}
}
void fragment() {
#ifndef N_SOLID
	if (n_hidden(v_fade, FRAGCOORD.xy)) discard;
#endif
	float t = clamp(COLOR.r + (v_i.x - .5) * .5, 0., 1.); vec3 c = t < .5 ? mix(col_old, col_mid, t * 2.) : mix(col_mid, col_new, t * 2. - 1.);
	c = mix(c, col_dry * (.8 + .5 * v_i.y), clamp(v_i.z * .75 * step(v_i.y, .8) * (1. - want.y) + smoothstep(1. - dry * 2. * v_i.x, 1.05, UV.y), 0., .9)); c *= mix(.70, 1.26, smoothstep(.2, .8, v_i.w)); c = n_turf(c); float ao = COLOR.g; float sn = p992_snow * smoothstep(.2, .8, ao); c = mix(c, vec3(.84, .88, .94), sn);
	ALBEDO = c * mix(.62, 1., ao) * mix(1., .75, p992_wetness); NORMAL = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(v_soft, 0.)).xyz); ROUGHNESS = mix(rough, .3, p992_wetness * .7); SPECULAR = .25; AO = ao; AO_LIGHT_AFFECT = .35; BACKLIGHT = c * vec3(1.1, 1.2, .5) * through * ao;
}
