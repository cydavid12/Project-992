// Far plants: one card with 16 compass views x 4 heights (0, 22, 45, 70 degrees), an octahedral-style atlas weighted toward the horizon because the camera drives on the ground.
uniform sampler2D tex_a : source_color, filter_linear_mipmap, repeat_disable; uniform sampler2D tex_n : filter_linear_mipmap, repeat_disable;     // colour, cover; object-space normal, occlusion
uniform vec2 size = vec2(10.); uniform float mid = 5.; uniform vec2 lod_range;
varying flat float v_fade; varying flat vec2 v_fr; varying flat vec4 v_i; varying flat vec2 v_turn; varying vec2 v_uv;
void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz, cam = MAIN_CAM_INV_VIEW_MATRIX[3].xyz; float s = length(MODEL_MATRIX[1].xyz); vec3 c = root + vec3(0., mid * s, 0.); vec3 d = cam - c; float el = clamp(atan(d.y, length(d.xz)), 0., 1.22); float yaw = atan(MODEL_MATRIX[0].z, MODEL_MATRIX[0].x);
	float az = atan(d.x, d.z) + yaw; v_fr = vec2(az / TAU * 16., el / 1.2217 * 3.); v_turn = vec2(cos(yaw), sin(yaw)); v_i = INSTANCE_CUSTOM; v_fade = n_fade(root, cam, lod_range);
	vec3 f = normalize(d), r = normalize(cross(vec3(0., 1., 0.), f)), u = cross(f, r); float g = n_gust(root.xz), v = length(p992_wind) / 6.; vec3 p = c + (r * VERTEX.x * size.x + u * VERTEX.y * size.y) * s; p.xz += p992_wind / 6. * g * v * .0011 * pow(max(p.y - root.y, 0.), 2.);
	VERTEX = v_fade == 0. ? vec3(0.) : (inverse(MODEL_MATRIX) * vec4(p, 1.)).xyz; v_uv = vec2(VERTEX.x * 0., 0.) + UV;
}
vec2 cell(vec2 uv, float a, float e) { return (vec2(mod(a, 16.), e) + clamp(uv, .012, .988)) / vec2(16., 4.); }
void fragment() {
	if (n_hidden(v_fade, FRAGCOORD.xy)) discard; float h = n_noise_t(FRAGCOORD.xy, TIME), h2 = fract(h * 7.31);
	float a0 = floor(v_fr.x), fa = v_fr.x - a0, e0 = min(floor(v_fr.y), 2.), fe = v_fr.y - e0; vec2 uv = cell(v_uv, a0 + step(h2, fa), e0 + step(fract(h * 3.7), fe));      // neighbouring views mixed by dither, resolved by temporal AA
	vec4 a = textureGrad(tex_a, uv, dFdx(v_uv) / vec2(16., 4.) * .6, dFdy(v_uv) / vec2(16., 4.) * .6); 
#ifdef N_A2C
	ALPHA = a.a; ALPHA_SCISSOR_THRESHOLD = .25; ALPHA_ANTIALIASING_EDGE = .25; ALPHA_TEXTURE_COORDINATE = vec2(0.);
#else
	if (n_cover(a.a, .62) <= h * .96 + .02) discard;
#endif
	vec4 t = textureLod(tex_n, uv, 1.); vec3 n = normalize(t.xyz * 2. - 1.); n = vec3(v_turn.x * n.x - v_turn.y * n.z, n.y, v_turn.y * n.x + v_turn.x * n.z);
	vec3 c = a.rgb * mix(vec3(.88, .95, .90), vec3(1.13, 1.05, .98), v_i.x); c = mix(c, vec3(dot(c, vec3(.45, .5, .05))) * vec3(1.35, 1.08, .62), clamp(v_i.y * 1.3 - .3, 0., .85)); float sn = p992_snow * smoothstep(.15, .7, n.y + t.a * .35) * smoothstep(.25, .7, t.a); c = mix(c, vec3(.82, .86, .92), sn);
	ALBEDO = c; NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.)).xyz); ROUGHNESS = .7; SPECULAR = .2; AO = t.a; AO_LIGHT_AFFECT = .35; BACKLIGHT = c * vec3(1.1, 1.2, .55) * .35 * t.a;
}
