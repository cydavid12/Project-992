#include common
render_mode cull_disabled;      // awnings and boards are single sheets: from behind they were not there
#include bounce
// Shop fronts (Runtime/venue/fronts.py): painted metal, tiles, stone, wood, canvas, printed boards, light boxes, lamps. One material, so one draw call for all fronts of a tile.
uniform sampler2D a_t : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
global uniform float p992_hour;
varying flat vec4 cu; varying vec3 up;
bool open_now(float packed) { float o = floor(packed / 1000.0 + 0.001) * 0.1, c = mod(packed + 0.5, 1000.0) * 0.1; if (c < 0.2) return false; if (c - o > 23.8) return true; float h = p992_hour; if (h < 5.0 && h + 24.0 < c) h += 24.0; return h > o && h < c; }
void vertex() { cu = CUSTOM0; up = NORMAL; }
void fragment() {
	int k = int(cu.x + 0.5); vec3 c = COLOR.rgb; float ro = COLOR.a; float me = 0.0; vec2 q = UV; float near = 1.0 - smoothstep(12.0, 30.0, -VERTEX.z); vec3 glow = vec3(0.0); vec2 tilt = vec2(0.0);
	vec4 n4 = texture(noise_t, (k >= 6 && k != 10 ? VERTEX.xy * 0.0 + UV * 9.0 : q * 0.31) + cu.w * 0.037);
	if (k == 0) { c *= mix(0.86, 1.03, n4.r); ro += (n4.g - 0.5) * 0.16; }
	else if (k == 1 || k == 2 || k == 3) {        // tiles 10 cm, bricks of glazed tile, stone slabs
		vec2 s = k == 1 ? vec2(0.10) : k == 2 ? vec2(0.20, 0.075) : vec2(0.61, 0.40); vec2 g = q / s; if (k == 2) g.x += 0.5 * mod(floor(g.y), 2.0); vec2 f = fract(g), w = fwidth(g); vec2 e = min(f, 1.0 - f) * s; float j = k == 3 ? 0.0015 : 0.0022; vec2 wp = w * s;
		float gr = (1.0 - smoothstep(j, j + max(max(wp.x, wp.y), 0.001), min(e.x, e.y))) * clamp(j * 3.0 / max(max(wp.x, wp.y), 1e-4), 0.0, 1.0);
		float v = hash(floor(g) + cu.w); c *= mix(0.86, 1.08, v) * (k == 3 ? mix(0.8, 1.1, n4.g) : 1.0); c = mix(c, vec3(0.30, 0.28, 0.25) * (0.4 + c), gr * 0.8); ro = mix(ro + 0.12 * n4.r, 0.9, gr); tilt = (vec2(v, hash(floor(g) + 7.0)) - 0.5) * (k == 3 ? 0.01 : 0.05);
	}
	else if (k == 4) { float b = q.x / 0.09, f = abs(fract(b) - 0.5), w = fwidth(b); float gap = smoothstep(0.5 - 0.09 - w, 0.5 - 0.05, f) * clamp(0.2 / max(w, 1e-3), 0.0, 1.0); float g = texture(noise_t, vec2(q.x * 3.0 + floor(b) * 0.31, q.y * 0.12)).g; c *= mix(0.62, 1.25, g) * mix(0.85, 1.12, hash(vec2(floor(b), cu.w))) * (1.0 - 0.8 * gap); ro += 0.2 * (g - 0.5); }
	else if (k == 5) {                             // canvas: stripes, seams, sun-bleached above, darker when wet; scallops are drawn as shade, not cut
		float st = mod(cu.y, 2.0); float b = q.x / 0.36, w = clamp(fwidth(b), 0.0, 1.0); if (st > 0.5) c = mix(c, vec3(0.72, 0.69, 0.61), mix(step(0.5, fract(b)), 0.5, w));
		float seam = (1.0 - smoothstep(0.0, 0.012 + fwidth(q.x), abs(fract(q.x / 1.4 + 0.5) - 0.5) * 1.4)) * near; c *= (1.0 - 0.25 * seam) * mix(0.70, 1.04, n4.a) * mix(1.0, 1.12, clamp(up.y, 0.0, 1.0) * n4.r); c = mix(c, c * 0.55, p992_wetness); ro = mix(ro, 0.55, p992_wetness); tilt = (n4.rg - 0.5) * 0.10; if (open_now(cu.z)) glow = c * vec3(1.0, 0.74, 0.46) * smoothstep(0.3, -0.6, up.y) * 26.0 * p992_night;      // the lit window below shines on the inside of the canvas
	}
	else if (k == 9) { c = vec3(0.7); glow = COLOR.rgb * (open_now(cu.z) ? 1.0 : 0.0) * smoothstep(0.05, 0.5, p992_night) * 2600.0; }
	else if (k == 10) { c *= mix(0.6, 1.2, n4.b); }
	else {                                         // 6 painted board, 7 light box, 8 and 11 paper
		c = texture(a_t, UV).rgb; bool on = open_now(cu.z) || (k == 7 && fract(cu.w * 0.37) > 0.55); c = mix(c, c * mix(vec3(0.75, 0.72, 0.66), vec3(1.0), n4.r), 0.6);
		if (k == 7) { glow = c * vec3(1.0, 0.90, 0.76) * (on ? 1.0 : 0.0) * mix(60.0, 170.0, p992_night); c *= 0.75; } else c *= 0.9;
	}
	// dirt that rain leaves at the foot of everything, and dust on what looks up
	ALBEDO = c; ROUGHNESS = clamp(mix(ro, ro * 0.6, p992_wetness * step(0.5, up.y)), 0.05, 1.0); METALLIC = me; SPECULAR = 0.5; EMISSION = glow;
	vec3 T = normalize(cross(NORMAL, abs(up.y) > 0.9 ? VIEW_MATRIX[0].xyz : VIEW_MATRIX[1].xyz)); NORMAL = normalize(NORMAL + (T * tilt.x + cross(NORMAL, T) * tilt.y) * near);
}
