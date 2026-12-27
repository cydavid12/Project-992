// Far plants: one card with 16 compass views x 4 heights (0, 22, 45, 70 degrees), an octahedral-style atlas weighted toward the horizon because the camera drives on the ground.
uniform sampler2D tex_a : source_color, filter_linear_mipmap, repeat_disable; uniform sampler2D tex_n : filter_linear_mipmap, repeat_disable;     // colour, cover; object-space normal, occlusion
uniform sampler2D tex_s : hint_default_white, filter_linear_mipmap, repeat_disable; uniform float through = .5; varying vec4 v_open;          // how light gets through the crown to each point (as CUSTOM1 of the meshes), so that a far plant is shaded like a near one
uniform vec2 size = vec2(10.); uniform float mid = 5.; uniform vec2 lod_range; uniform vec2 lod_least = vec2(0.); uniform float rows = 4.; uniform float turn_mix = .3; instance uniform float field_q = 0.; instance uniform float field_now = 0.;       // rows: heights in the atlas (4: 0..70 degrees, 2: 0 and 23.3); turn_mix: half width of the zone where two views are mixed
varying flat float v_fade; varying flat vec2 v_fr; varying flat vec4 v_i; varying flat vec2 v_turn; varying flat float v_cut; uniform float thin = 0.; varying vec2 v_uv;          // thin 1: a crown of thin fronds (palms). In the small mips they fall below the cut before the trunk does, so it goes down with distance
void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz, cam = MAIN_CAM_INV_VIEW_MATRIX[3].xyz; float s = length(MODEL_MATRIX[1].xyz); vec3 c = root + vec3(0., mid * s, 0.); vec3 d = cam - c; float el = clamp(atan(d.y, length(d.xz)), 0., 1.2217 / 3. * (rows - 1.)); float yaw = atan(MODEL_MATRIX[0].z, MODEL_MATRIX[0].x);
	float az = atan(d.x, d.z) + yaw; v_fr = vec2(az / TAU * 16., el / 1.2217 * 3.); v_turn = vec2(cos(yaw), sin(yaw)); v_i = INSTANCE_CUSTOM; v_fade = n_fade(root, cam, lod_range, field_q, lod_least);
	if (field_now > 0.) { float k = v_i.z < 0. ? 1. - (field_now + v_i.z) / 1.5 : (field_now - v_i.z) / 1.5; k = clamp(k, 0., 1.); v_fade = v_fade < 0. ? -min(-v_fade, k) : min(v_fade, k); }          // a new tile's plants come in within 1.5 s, a dropped one's go (NatureField.APPEAR)
	vec3 f = normalize(d), r = normalize(cross(vec3(0., 1., 0.), f)), u = cross(f, r); float g = n_gust(root.xz), v = length(p992_wind) / 6.; vec3 p = c + (r * VERTEX.x * size.x * length(MODEL_MATRIX[0].xyz) / s + u * VERTEX.y * size.y) * s; p.xz += p992_wind / 6. * g * v * .0011 * pow(max(p.y - root.y, 0.), 2.);
	v_cut = 1. - thin * .30 * clamp((distance(root, cam) - 50.) / 200., 0., 1.);
	VERTEX = v_fade == 0. ? vec3(0.) : n_local(p - root, MODEL_MATRIX); v_uv = vec2(VERTEX.x * 0., 0.) + UV;
}
vec2 cell(vec2 uv, float a, float e) { return (vec2(mod(a, 16.), e) + clamp(uv, .012, .988)) / vec2(16., rows); }
void fragment() {
	if (n_hidden(v_fade, FRAGCOORD.xy)) discard; 
	// the four nearest views, blended without noise. Between two views the pictures do not match, so the cut goes down where they are mixed half and half
	float a0 = floor(v_fr.x), fa = smoothstep(.5 - turn_mix, .5 + turn_mix, v_fr.x - a0), e0 = min(floor(v_fr.y), rows - 2.), fe = smoothstep(.5 - turn_mix, .5 + turn_mix, v_fr.y - e0); vec2 gx = dFdx(v_uv) / vec2(16., rows) * .8, gy = dFdy(v_uv) / vec2(16., rows) * .8; vec4 a = vec4(0.), t = vec4(0.), o = vec4(0.);
	for (int i = 0; i < 4; i++) {
		float da = float(i & 1), de = float(i >> 1), w = mix(1. - fa, fa, da) * mix(1. - fe, fe, de); if (w < .01) continue;
		vec2 uv = cell(v_uv, a0 + da, e0 + de); vec4 q = textureGrad(tex_a, uv, gx, gy); a += vec4(q.rgb * (q.a + .01), q.a + .01) * w; t += textureLod(tex_n, uv, rows < 3. ? 0. : 1.) * (q.a + .01) * w; o += textureLod(tex_s, uv, rows < 3. ? 0. : 1.) * (q.a + .01) * w;
	}
	float cover = a.a - .01, cut = .5 - .14 * (1. - abs(2. * fa - 1.)) - .14 * (1. - abs(2. * fe - 1.)); cut *= v_cut; a.rgb /= a.a; t /= a.a; o = o / a.a * 2. - 1.; a.a = cover;
#ifdef N_A2C
	ALPHA = a.a + .5 - cut; ALPHA_SCISSOR_THRESHOLD = .25; ALPHA_ANTIALIASING_EDGE = .25; ALPHA_TEXTURE_COORDINATE = vec2(0.);
#else
	if (a.a < cut) discard;
#endif
	vec3 n = normalize(t.xyz * 2. - 1. + vec3(0., 1e-4, 0.)); n = vec3(v_turn.x * n.x - v_turn.y * n.z, n.y, v_turn.y * n.x + v_turn.x * n.z);
	vec3 c = a.rgb * mix(vec3(1.), vec3(1.13, 1.05, .98) / vec3(.88, .95, .90), v_i.x); c = mix(c, vec3(dot(c, vec3(.45, .5, .05))) * vec3(1.35, 1.08, .62), clamp(v_i.y * 1.3 - .3, 0., .85)); float sn = p992_snow * smoothstep(.15, .7, n.y + t.a * .35) * smoothstep(.25, .7, t.a); c = mix(c, vec3(.82, .86, .92), sn);
	o.xyz = vec3(v_turn.x * o.x - v_turn.y * o.z, o.y, v_turn.y * o.x + v_turn.x * o.z); v_open = vec4((VIEW_MATRIX * vec4(o.xyz, 0.)).xyz, o.w);
	ALBEDO = c * mix(1., .72, p992_wetness * .6); NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.)).xyz); ROUGHNESS = mix(.6, .22, p992_wetness * .7); SPECULAR = .35; AO = pow(t.a, 1.6); AO_LIGHT_AFFECT = 0.; float wood = smoothstep(.10, .03, length(o.xyz)) * smoothstep(.80, .92, o.w); BACKLIGHT = vec3(1., .98, .62) * through * (1. - wood) * (1. - sn);          // the bake writes "fully open, no slope" for trunks and branches: no light shines through those (far trunks glowed yellow)
}
#include "leaf_light.gdshaderinc"
