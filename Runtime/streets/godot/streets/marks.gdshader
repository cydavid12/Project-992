shader_type spatial;
render_mode diffuse_burley;
// Coplanar overlays: the same road shading plus one mark. Pulled to the camera along the view ray, so nothing shifts and nothing flickers.
#include "road.gdshaderinc"
uniform sampler2D glyph_tex : hint_default_black, filter_linear_mipmap_anisotropic;
uniform sampler2DArray decal_ah : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2DArray decal_nra : hint_default_white, filter_linear_mipmap_anisotropic;
uniform sampler2DArray pave_ah : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray pave_nra : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 paver_albedo : source_color = vec3(0.52, 0.30, 0.25);
uniform int paver_layer = 5; uniform float paver_size = 1.9;
varying vec4 mk; varying flat vec4 mt;     // CUSTOM0 = mark metres (across, along), size; CUSTOM1 = kind, variant, parameter, seed
void vertex() { ROAD_VERTEX mk = CUSTOM0; mt = CUSTOM1;
	vec4 v = MODELVIEW_MATRIX * vec4(VERTEX, 1.); v.xyz *= 1. - .0012 - .0004 * fract(CUSTOM1.w * 7.);
	POSITION = PROJECTION_MATRIX * v; }
vec3 pcol(int i) { return i == 1 ? paint_yellow : i == 2 ? paint_green : i == 3 ? vec3(.05, .16, .42) : i == 4 ? vec3(.02) : i == 5 ? vec3(.50, .07, .05) : paint_white; }
float box(vec2 d, vec2 f) { vec2 a = clamp(d / f + .5, 0., 1.); return a.x * a.y; }
void fragment() {
	int kind = int(mt.x + .5), var = int(mt.y + .5); vec2 m = mk.xy, sz = mk.zw, f = max(fwidth(m), vec2(.002)); vec2 ed = min(m, sz - m);
	float pm = 0.; vec3 pc = pcol(var); float bare = 0.;
	if (kind == 1) pm = box(ed, f);
	else if (kind == 2) { vec2 q = m / sz; int g = int(mt.z + .5); vec2 a = (vec2(float(g % 4), float(g / 4)) + vec2(q.x, 1. - q.y)) / 4.;
		float d = (texture(glyph_tex, a).r - .5) * .5; pm = smoothstep(-1., 1., d / max(length(f) * .8, .012)); }
	else if (kind == 3) { float per = mt.z, r = abs(mod(m.x, per) - per * .5); pm = mix(clamp((per * .25 - r) / f.x + .5, 0., 1.), .5, smoothstep(.4, 1., f.x / per)) * clamp(ed.y / f.y + .5, 0., 1.);
		if (fract(mt.w * 3.) > .33) pm = max(pm, clamp((.3 - ed.y) / f.y + .5, 0., 1.) * clamp(ed.y / f.y + .5, 0., 1.)); bare = 1.; }
	else if (kind == 7) { float per = mt.z, r = abs(mod(m.x + abs(m.y) + 0., per) - per * .5); pm = clamp((.15 - r) / length(f) + .5, 0., 1.) * box(ed, f); }
	Road R = road_surface(UV, UV2, COLOR.b, pm, pc, bare, length(VERTEX), vec4(0.), normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.)).xyz)); float porous = R.porous;
	if (kind == 4) { // reinstated trench or patch: newer, darker, finer, sealed and slightly sunken rim
		float wob = (vnoise(wpos.xz * 9.) - .5) * .05, d0 = min(ed.x, ed.y), d = d0 + wob; Scan S = scan(road_ah, road_nra, 0., wpos.xz / 2., .4);
		vec3 c = albedo * mix(.42, .85, mt.z) * mix(vec3(1.), S.c, .8) * (.9 + .2 * vnoise(wpos.xz * .8)); float in_ = smoothstep(0., .02 + f.x, d);
		R.alb = mix(R.alb, c, in_); R.rough = mix(R.rough, mix(.8, S.r, .6), in_); R.n = mix(R.n, S.n, in_);
		float rim = (1. - smoothstep(.02, .035 + f.x, abs(d - .035))) * step(.3, fract(mt.w * 5.)); R.alb = mix(R.alb, vec3(.03), rim * .9); R.rough = mix(R.rough, .48, rim);
		R.alb *= 1. - .4 * (1. - smoothstep(.0, .015 + f.x, abs(d))); R.low += .08 * in_;
		vec2 px = dFdx(wpos.xz), py = dFdy(wpos.xz); float det = px.x * py.y - px.y * py.x, df = depth_fade(length(VERTEX), wpos.xz); // the wall of the cut faces the camera side
		vec2 gw = depth_grad(vec2(dFdx(d0), dFdy(d0)), px, py, det); R.n += vec2(-gw.x, gw.y) * .6 * df * (1. - smoothstep(.0, .05, d0)); R.h = min(R.h, mix(1., .35, 1. - smoothstep(.0, .04, d0))); }
	else if (kind == 5) { // iron cover in a collar of new asphalt. The cover's own height shifts the sample; the colour stays texture().
		vec2 q = m / sz; float r = length(q - .5) * 2.; bool rect = mt.z > .5; if (rect) r = max(abs(q.x - .5), abs(q.y - .5)) * 2.; r += (vnoise(wpos.xz * 22.) - .5) * .05;
		float inn = .72; vec2 cuv = (q - .5) / inn + .5, c0 = cuv, px = dFdx(wpos.xz), py = dFdy(wpos.xz), cu = dFdx(c0), cv = dFdy(c0); float det = px.x * py.y - px.y * py.x, df = depth_fade(length(VERTEX), wpos.xz);
		if (df > .03) {
			vec2 dir = depth_dir(normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.)).xyz)); float amp = .006 * df;
			if (dot(dir, dir) > 1e-8) {
				float h0 = textureLod(decal_ah, vec3(c0, float(var)), 0.).a, t = 0., pt = 0., ph = h0;
				if (h0 < .985) {
					for (int i = 1; i <= 4; i++) {
						float ti = float(i) * .25; vec2 uu = depth_uv(dir * (amp * ti), px, py, cu, cv, det, c0); float hs = textureLod(decal_ah, vec3(uu, float(var)), 0.).a;
						if (ti >= 1. - hs) { t = depth_sec(pt, ph, ti, hs); break; }
						pt = ti; ph = hs; t = ti;
					}
					cuv = depth_uv(dir * (amp * t), px, py, cu, cv, det, c0);
				}
			}
		}
		vec4 a = texture(decal_ah, vec3(cuv, float(var))), nn = texture(decal_nra, vec3(cuv, float(var)));
		R.alb = mix(R.alb, albedo * .30 * (.8 + .4 * R.h), (1. - smoothstep(.93, 1., r)) * .8);
		float k = 1. - smoothstep(inn - .03, inn, r); R.alb = mix(R.alb, a.rgb / .18 * vec3(.105, .10, .095), k); R.rough = mix(R.rough, nn.b * .7 + .08, k); R.n = mix(R.n, nn.rg * 2. - 1., k); R.spec = mix(R.spec, .8, k);
		float ring = 1. - smoothstep(.0, .035, abs(r - inn)); R.alb *= 1. - .75 * ring; R.porous *= 1. - k; R.h = mix(min(R.h, mix(1., .3, ring)), a.a, k);
		vec2 gw = depth_grad(vec2(dFdx(ring), dFdy(ring)), px, py, det); R.n += vec2(gw.x, -gw.y) * .02 * df; }
	else if (kind == 6) { float t = m.y / sz.y, side = abs(m.x - sz.x * .5) - sz.x * .5 + .11; float a = (1. - smoothstep(.06, .115, abs(side))) * smoothstep(0., .25, t) * smoothstep(1., .55, t) * (.55 + .45 * vnoise(vec2(m.x * 60., m.y * 1.5)));
		R.alb *= 1. - .62 * a * mt.z; R.rough -= .15 * a; }
	else if (kind == 8) { vec2 q = (m / sz - .5) * 2.; float r = length(q) + (vnoise(wpos.xz * 3.5) - .5) * .7; float a = (1. - smoothstep(.35, .95, r)) * mt.z; R.alb *= 1. - .6 * a; R.rough -= .22 * a; }
	else if (kind == 9) { Scan S = scan(pave_ah, pave_nra, float(paver_layer), wpos.xz / paver_size, .3); float in_ = clamp(ed.y / f.y + .5, 0., 1.);
		vec3 c = paver_albedo * S.c * (.8 + .4 * vnoise(wpos.xz * .6)) * (1. - .25 * R.cleared); R.alb = mix(R.alb, c, in_); R.n = mix(R.n, S.n, in_); R.rough = mix(R.rough, S.r, in_); R.h = mix(R.h, S.h, in_);
		float b = clamp((.3 - ed.y) / f.y + .5, 0., 1.) * in_; R.alb = mix(R.alb, paint_white * (.75 + .2 * vnoise(wpos.xz * 5.)), b * .85); }
	weather(R.alb, R.rough, R.spec, R.n, R.ao, R.h, R.low, R.porous, wpos.xz, p992_time, R.cleared);
	ALBEDO = R.alb; ROUGHNESS = clamp(R.rough, .04, 1.); SPECULAR = R.spec; AO = R.ao; AO_LIGHT_AFFECT = .35;
	vec3 gn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz); NORMAL = normalize((VIEW_MATRIX * vec4(normalize(gn + normalize(vec3(R.n.x, 1.6, -R.n.y)) * vec3(1., 0., 1.)), 0.)).xyz);
}
