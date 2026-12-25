shader_type spatial;
render_mode cull_back;
// Linings, rock, tiles, metal and road of World/tunnel_build.py (surface(), solid(), road_light()) as one shader. COLOR.rgb: lamp light baked per
// vertex (root of E / 6, E = 1 on the road between lamps). UV: metres along and up the wall. UV2: height above the walkway, metres inside the mouth.
#include "warp.gdshaderinc"
instance uniform vec3 outside = vec3(0.0);        // luminance of the world before the mouth, nits
instance uniform vec4 lanes = vec4(2.0, 0.0, 3.3, 0.0);     // lanes right of the divider, left of it, lane width, 1 = yellow divider
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D d_t : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D macro_t : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform int kind = 0;              // 0 lining, 1 solid, 2 road, 3 lens
uniform bool outdoor = false;
uniform vec2 size = vec2(10.0, 5.0);
uniform vec3 solid : source_color = vec3(0.5);
uniform float rough = 0.6;
uniform float metal = 0.0;
uniform float dirt = 0.3;
uniform float tint = 1.0;
uniform float warm = 0.0;
uniform float cloud = 0.38;
uniform float splash = 0.5;
uniform float soot = 0.34;
uniform float runs = 0.35;
uniform float damp = 0.5;
uniform float wetrough = 0.30;
uniform float bump = 0.005;
uniform float rust = 0.0;
uniform vec3 glow = vec3(0.0);     // nits: signs, lit windows, lenses
global uniform float p992_wetness;
global uniform float p992_snow;
global uniform float p992_night;
uniform float lux = 170.0;         // light on the road between the lamps
varying vec2 at;                   // height above the walkway, metres inside
varying float real_x;

void vertex() {
	at = UV2; warp(VERTEX); lpos = VERTEX; real_x = VERTEX.x;
}
float line(float x, float w) { float a = fwidth(x) + 1e-4; return clamp((w * 0.5 - abs(x)) / a + 0.5, 0.0, 1.0); }

void fragment() {
	if (lpos.x < clip.x || lpos.x > clip.y) discard;
	vec3 col; float ro = rough; float me = metal; vec3 slope = vec3(0.0); float open = outdoor ? 1.0 : 0.0;
	vec3 mac = texture(macro_t, vec2(UV.x / 40.0, UV.y / 10.0)).rgb;
	vec3 glowing = glow;
	if (kind == 3) { col = vec3(0.7); ro = 0.3; glowing *= shape.w; }
	else if (kind == 1) {
		float m = texture(macro_t, UV * vec2(0.11, 0.37)).r;
		float f = smoothstep(0.45, 0.85, m) * dirt;
		col = mix(solid, solid * 0.35 + 0.02, f); ro = mix(rough, min(rough + 0.3, 0.95), f);
	} else if (kind == 2) {
		vec2 q = vec2(real_x, lpos.z);
		vec4 d = texture(d_t, q / size); mac = texture(macro_t, vec2(q.y / 40.0, q.x / 10.0)).rgb; float along = texture(macro_t, vec2(q.x / 9.0, q.y / 70.0)).g;
		float n = lanes.x + lanes.y; float edge = n * lanes.z * 0.5; float lx = (real_x + edge) / lanes.z;
		float inlane = abs(fract(lx) - 0.5) * lanes.z; float on = step(0.0, lx) * step(lx, n);
		float wear = on * smoothstep(0.55, 0.0, abs(inlane - 0.78)); float oil = on * smoothstep(0.5, 0.0, inlane) * 0.6;
		col = mix(vec3(0.150, 0.147, 0.142), texture(a_t, q / size).rgb, 0.55) * mix(0.44, 0.58, mac.r) * mix(1.12, 0.72, wear) * mix(1.0, 0.62, oil) * mix(0.8, 1.2, along);
		ro = mix(d.r, 0.52, wear) - 0.10 * oil - 0.10 * along; slope = vec3(d.b - 0.5, d.a - 0.5, 0.0) * 80.0 * 0.004;
		// Paint: edge lines all the way; lane lines and the double line between directions stop where the two roads join.
		float lost = smoothstep(0.62, 0.40, 0.5 * wear + (mac.g - 0.5) * 0.8 + d.g * 0.25);
		float dd = BORE + lpos.z; float w = width_at(dd); float keep = smoothstep(62.0, 70.0, dd);
		float k = round(lx); float dash = step(fract(lpos.z / 12.2), 3.05 / 12.2);
		bool two = lanes.y > 0.5 && lanes.x > 0.5 && abs(k - lanes.y) < 0.1;
		float white = max(line(abs(real_x) - (w - 0.85), 0.13), (k > 0.5 && k < n - 0.5 && !two) ? line((lx - k) * lanes.z, 0.11) * dash * keep : 0.0);
		float yellow = two ? line(abs((lx - k) * lanes.z) - 0.13, 0.11) * keep : 0.0;
		col = mix(col, mix(vec3(0.62, 0.61, 0.58), vec3(0.58, 0.36, 0.05), step(0.01, yellow) * lanes.w) * mix(0.7, 1.0, mac.r), max(white, yellow) * lost); ro = mix(ro, 0.55, max(white, yellow));
		// Rain and snow carried in by tyres (tunnel_build._carried)
		float rag = mac.b - 0.5; float zone = smoothstep(11.0, 1.0, at.y + rag * 14.0); float track = wear * smoothstep(74.0, 4.0, at.y + rag * 46.0);
		float wet = max(p992_wetness, p992_snow * 0.85) * max(zone * 0.9, track);
		col *= mix(1.0, 0.46, wet); ro = mix(ro, 0.13, wet); slope *= 1.0 - 0.8 * wet;
		float slush = p992_snow * mix(1.0, 0.1, wear) * smoothstep(20.0, 3.0, at.y + rag * 34.0);
		col = mix(col, mix(vec3(0.30, 0.305, 0.32), vec3(0.78, 0.81, 0.85), smoothstep(9.0, 0.0, at.y + rag * 16.0)), slush); ro = mix(ro, 0.5, slush);
		open = at.y < 0.0 ? 1.0 : 0.0;
	} else {
		vec4 d = texture(d_t, UV / size); col = texture(a_t, UV / size).rgb * tint * vec3(1.0 + warm, 1.0, 1.0 - warm);
		col *= mix(1.0 - cloud, 1.0 + cloud, mac.r);
		float g = clamp(smoothstep(1.3, 0.05, at.x + mac.r * 0.7 - 0.35) * splash + smoothstep(2.0, 5.6, at.x) * soot + smoothstep(0.50, 0.80, mac.g) * runs, 0.0, 1.0);
		col = mix(col, col * vec3(0.17, 0.15, 0.13), g); ro = metal > 0.0 ? d.r + g * 0.25 : mix(d.r, 0.8, g * 0.7);
		if (outdoor) { float w = p992_wetness * mix(0.45, 1.0, mac.b); col *= mix(1.0, 0.52, w); ro = mix(ro, 0.30, w * 0.8); }
		if (rust > 0.0) { float r = smoothstep(0.60, 0.74, mac.b * 0.7 + mac.g * 0.3); col = mix(col, vec3(0.115, 0.045, 0.022), r * 0.85); ro = mix(ro, 0.8, r); me = mix(me, 0.05, r); }
		float thr = 1.0 - 0.62 * damp; float dm = smoothstep(thr, thr + 0.13, mac.b * 0.82 + mac.g * 0.25 + (1.0 - d.g) * 0.10);
		col *= mix(1.0, 0.48, dm); ro = mix(ro, wetrough, dm);
		slope = vec3(d.b - 0.5, d.a - 0.5, 0.0) * 80.0 * bump;
		if (outdoor) { float up = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).y; float lie = smoothstep(0.30, 0.62, up + mac.r * 0.35 + d.g * 0.25 - 0.30) * min(p992_snow * 1.6, 1.0); col = mix(col, vec3(0.80, 0.83, 0.87), lie); ro = mix(ro, 0.62, lie); }
	}
	// Relief without stored tangents: directions of growing u and v from the picture itself.
	if (kind == 0 || kind == 2) {
		vec2 uv = kind == 2 ? vec2(real_x, lpos.z) : UV; vec3 dp1 = dFdx(VERTEX), dp2 = dFdy(VERTEX); vec2 d1 = dFdx(uv), d2 = dFdy(uv);
		float det = d1.x * d2.y - d1.y * d2.x; float far = 1.0 - smoothstep(12.0, 60.0, -VERTEX.z);
		if (abs(det) > 1e-12) { vec3 tu = (dp1 * d2.y - dp2 * d1.y) / det, tv = (dp2 * d1.x - dp1 * d2.x) / det; NORMAL = normalize(NORMAL - far * clamp(slope.x, -1.2, 1.2) * normalize(tu) - far * clamp(slope.y, -1.2, 1.2) * normalize(tv)); }
	}
	ALBEDO = clamp(col, 0.0, 0.95); ROUGHNESS = clamp(ro, 0.05, 1.0); METALLIC = me; SPECULAR = 0.45;
	vec3 e = COLOR.rgb * COLOR.rgb * 6.0 * lux * shape.w;
	if (open < 0.5) {
		// Light that falls in at the mouth, by the share of the view it fills from here.
		float x = max(at.y, 0.0); e *= 1.0 + 14.0 * smoothstep(300.0, 5000.0, outside.g) * exp(-x / 22.0);       // brighter lamps at the mouth by day, as eyes need them
		e += outside * 3.14159 * 0.5 * (1.0 - x / sqrt(x * x + 34.0));
		AO = 0.0; AO_LIGHT_AFFECT = 0.0; METALLIC = 0.0; SPECULAR = 0.0;        // no sky to mirror under the hill; lamps and beams are handled in light()
	}
	EMISSION = glowing + (ALBEDO * (1.0 - 0.6 * me)) * e / 3.14159;
}
void light() {
	float n_l = max(dot(NORMAL, LIGHT), 0.0); vec3 h = normalize(LIGHT + VIEW); float n_h = max(dot(NORMAL, h), 0.0);
	float shade = ATTENUATION;
	if (LIGHT_IS_DIRECTIONAL && !outdoor) shade *= smoothstep(22.0, 10.0, at.y);          // the sun never shines through the hill
	float a = ROUGHNESS * ROUGHNESS; float q = n_h * n_h * (a * a - 1.0) + 1.0; float n_v = max(dot(NORMAL, VIEW), 0.02);
	float ggx = a * a / (3.14159 * q * q) * 0.25 / mix(n_l * n_v, 1.0, 0.25 + a * 0.5);
	DIFFUSE_LIGHT += LIGHT_COLOR * shade * n_l / 3.14159;
	SPECULAR_LIGHT += LIGHT_COLOR * shade * n_l * min(ggx, 24.0) * vec3(0.04) * SPECULAR_AMOUNT;
}
