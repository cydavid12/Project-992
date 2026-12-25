shader_type spatial;
render_mode diffuse_burley;
#include "nature.gdshaderinc"
#include "ground.gdshaderinc"
// Flat or gently sloping ground of one kind. World-planar; needs no UVs. mask (optional, one texel grid per tile): R lawn, G metres to a hard edge / 4, B wild growth, A litter below trees
uniform int base = 0; uniform int worn = 1; uniform int soil = 2; uniform vec3 tiles = vec3(1.6, 2., 1.8); uniform float wear = 1.; uniform float litter = .25;
uniform bool has_mask = false; uniform sampler2D mask : filter_linear, repeat_disable, hint_default_white; uniform vec4 tile_rect = vec4(0., 0., 256., 256.);   // corner x, z and size, in moving-origin coordinates + p992_origin
uniform sampler2D litter_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable, hint_default_transparent;
varying vec3 v_w;
void vertex() { v_w = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz; }
void fragment() {
	vec2 w = mod(v_w.xz + p992_origin.xz, 4096.); vec4 m = has_mask ? texture(mask, (v_w.xz + p992_origin.xz - tile_rect.xy) / tile_rect.zw) : vec4(1., 1., 0., .3); float d = length(VERTEX); float edge = m.g * 4.;
	float bed = smoothstep(.012, .03, m.r) * smoothstep(.62, .40, m.r + (n_noise(w / .34 + 14.) - .5) * .5) * step(m.b, .1);          // planted soil inside the lawn (cover_mask.py BED), with an uneven rim
	float bare = max(n_bare(w, edge) * wear, bed), dry = n_dry(w) * wear; Lay a = g_layer(base, w / tiles.x, 0.); if (dry > .01) a = g_mix(a, g_layer(worn, w / tiles.y, 3.), dry * .55); if (bare > .01) a = g_mix(a, g_layer(soil, w / tiles.z, 7.), bare);
	vec3 c = a.c; float big = n_noise(w / 31.) * .5 + n_noise(w / 9.7 + 4.) * .3 + n_noise(w / 2.6 + 8.) * .2; c *= mix(.66, 1.30, smoothstep(.2, .8, big)); c = mix(c, c * vec3(1.32, 1.08, .72), smoothstep(.45, .8, n_noise(w / 6.1 + 90.) * .6 + n_noise(w / 1.3 + 33.) * .4) * .55 * wear); c *= mix(vec3(1.06, 1., .90), vec3(.94, 1., 1.02), n_noise(w / 17. + 60.));
	vec4 lf = texture(litter_a, w / 1.9); float ld = smoothstep(.62, .40, n_noise(w / 2.3 + 77.) * .7 + n_hash(floor(w / 1.9 * 24.)) * .3 - m.a * .45 * step(.01, litter)) * step(.5, lf.a) * step(.001, litter) * step(n_hash(floor(w * 9.)), litter * (.10 + m.a)); c = mix(c, lf.rgb * .8, ld);
	vec2 nn = mix(a.n, vec2(0.), smoothstep(20., 90., d)); vec3 n = normalize(vec3(nn.x, 1.6, -nn.y)); vec3 gn = (INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz; NORMAL = normalize((VIEW_MATRIX * vec4(normalize(vec3(n.x + gn.x, max(gn.y, .05) * n.y, n.z + gn.z)), 0.)).xyz);
	float sn = p992_snow * smoothstep(.0, .35, p992_snow + a.h * .3 - .25); c = mix(c, vec3(.84, .88, .94), sn); ALBEDO = c * mix(1., .62, p992_wetness * (1. - sn)); ROUGHNESS = mix(a.r, .35, p992_wetness * .8); SPECULAR = .3; AO = mix(a.ao, 1., .3); AO_LIGHT_AFFECT = .25;
}
