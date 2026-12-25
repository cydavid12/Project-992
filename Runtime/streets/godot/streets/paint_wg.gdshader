shader_type spatial;
render_mode diffuse_burley, blend_mix, depth_draw_never;
// Paint polygons of rt/worldgen: COLOR.rgb = paint (grey: road white, yellow: road yellow, any other colour as given, linear), COLOR.a = 1 - wear. Same stone grain and cracks as the road beneath, so the paint sits in the surface.
#include "surface.gdshaderinc"
uniform float paint_wear : hint_range(0, 1) = 0.2; uniform int layer_a = 5; uniform vec4 layer_size = vec4(1.8, 2., 3., 2.5); uniform float spots = .5;
uniform vec3 paint_white : source_color = vec3(0.95, 0.95, 0.93); uniform vec3 paint_yellow : source_color = vec3(0.90, 0.58, 0.05);
uniform float relief = 1.0; // the road material's relief; the sheet has to move with the stones
uniform float cracks : hint_range(0, 1) = 0.4;
varying vec3 wpos;
// Same stone height as the road's layer_a, and the same crack gate, so the paint is on the raised grain and missing once the ray falls into the cut.
float paint_h(vec2 p, float pick, float slow, float mid, float w2) {
	float h = scan_h(road_ah, float(layer_a), p / layer_size.x, pick), wr = textureLod(wear_tex, p / 16., 0.).r;
	return min(h, mix(1., .12, max(wr, w2 * .8) * smoothstep(1. - cracks * 1.1, 1.05 - cracks * .7, mix(slow, mid, .4))));
}
void vertex() { wpos = WORLD_POS; vec4 v = MODELVIEW_MATRIX * vec4(VERTEX, 1.); v.xyz *= .9988; POSITION = PROJECTION_MATRIX * v; }
void fragment() {
	vec2 p0 = wpos.xz; float d = length(VERTEX), slow = vnoise(p0 * .11), mid = vnoise(p0 * .55 + 31.), pick = vnoise(p0 * .23 + 5.), fade = depth_fade(d, p0); vec2 p = p0;
	if (fade > .03) {
		vec2 dir = depth_dir(normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.)).xyz)); float amp = .008 * relief * fade;
		if (dot(dir, dir) > 1e-8) {
			float w2 = textureLod(wear_tex, p0.yx / 21.7 + .31, 0.).r, h0 = paint_h(p0, pick, slow, mid, w2), t = 0., pt = 0., ph = h0;
			if (h0 < .985) {
				for (int i = 1; i <= 4; i++) {
					float ti = float(i) * .25, hs = paint_h(p0 + dir * (amp * ti), pick, slow, mid, w2);
					if (ti >= 1. - hs) { t = depth_sec(pt, ph, ti, hs); break; }
					pt = ti; ph = hs; t = ti;
				}
			}
			p = p0 + dir * (amp * t);
		}
	}
	Scan S = scan(road_ah, road_nra, float(layer_a), p / layer_size.x, pick); vec4 W = texture(wear_tex, p / 16.), W2 = texture(wear_tex, p.yx / 21.7 + .31);
	float wr = clamp(paint_wear + (1. - COLOR.a) * .8, 0., 1.) * (.6 + .7 * slow), keep = smoothstep(wr * 1.15 - .22, wr * 1.15 + .12, .35 * (1. - S.h) + .5 * vnoise(p * 7.) + .4 * vnoise(p * 31.) + .2);
	keep = mix(keep, 1. - wr * .45, smoothstep(12., 45., d)) * (1. - .7 * max(W.r, W2.r));
	float hi = max(COLOR.r, max(COLOR.g, COLOR.b)), lo = min(COLOR.r, min(COLOR.g, COLOR.b)); bool grey = lo > hi * .7, yellow = !grey && COLOR.r == hi && COLOR.g > hi * .5; vec3 col = grey ? paint_white : yellow ? paint_yellow : COLOR.rgb;
	if (!grey && !yellow) keep = mix(keep, 1., .6) * (1. - .42 * wr);      // coloured areas fade evenly under tyres and dust, they flake less than lines
	vec3 c = col * mix(vec3(1.), S.c, .3) * (1. - .4 * max(W.a, W2.a) * spots) * (.74 + .30 * vnoise(p * .55)) * (1. - .22 * smoothstep(.45, .8, vnoise(p * vec2(1.7, 2.1) + 40.)));
	float r = .62, sp = .5, ao = 1.; vec2 n = S.n * .4; weather(c, r, sp, n, ao, S.h, 0., .2, p, p992_time, .6);
	ALBEDO = c; ROUGHNESS = r; SPECULAR = sp; ALPHA = keep; vec3 gn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz); NORMAL = normalize((VIEW_MATRIX * vec4(normalize(gn * 1.6 + vec3(n.x, 0., -n.y)), 0.)).xyz);
}
