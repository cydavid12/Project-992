#[compute]
#version 450
// Current near walls and piers, from the depth map the sea already has. The shore solver sleeps in the bay, so nothing else bends the water
// around a pier. Jump flood (mode 1) finds the nearest land; mode 2 turns that into a current, an eddy in the lee, and a foam line.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D bed;
layout(set = 0, binding = 1, rgba16f) uniform restrict readonly image2D src;
layout(set = 0, binding = 2, rgba16f) uniform restrict writeonly image2D dst;
layout(push_constant, std430) uniform PC { vec4 rect; vec2 corner; vec2 tide; float level; float dx; int mode; int step; } pc;
vec2 world(ivec2 p) { return pc.corner + (vec2(p) + .5) * pc.dx; }
float bed_h(vec2 w) { return textureLod(bed, (w - pc.rect.xy) / pc.rect.zw, 0.0).r - pc.level; }
float bed_ex(vec2 w) { return textureLod(bed, (w - pc.rect.xy) / pc.rect.zw, 0.0).g; }
bool inside(vec2 w) { vec2 u = (w - pc.rect.xy) / pc.rect.zw; return all(greaterThanEqual(u, vec2(0.0))) && all(lessThanEqual(u, vec2(1.0))); }
bool land(vec2 w) { return inside(w) && bed_h(w) > -.05; }
void main() {
	ivec2 p = ivec2(gl_GlobalInvocationID.xy); ivec2 M = imageSize(dst); if (any(greaterThanEqual(p, M))) return; vec2 w = world(p);
	if (pc.mode == 0) { imageStore(dst, p, land(w) ? vec4(w, 0.0, 1.0) : vec4(w, 9000.0, 0.0)); return; }
	if (pc.mode == 1) {
		vec4 best = imageLoad(src, p); int s = pc.step;
		for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) { ivec2 q = p + ivec2(i, j) * s; if (any(lessThan(q, ivec2(0))) || any(greaterThanEqual(q, M))) continue; vec4 o = imageLoad(src, q); if (o.z > 8000.0) continue; float d = distance(w, o.xy); if (d < best.z) best = vec4(o.xy, d, 1.0); }
		imageStore(dst, p, best); return;
	}
	vec4 sd = imageLoad(src, p); float dist = sd.z; bool here = land(w); float ex = inside(w) ? bed_ex(w) : 0.0; vec2 n = dist > .4 && dist < 4000.0 ? normalize(sd.xy - w) : vec2(0.0, 1.0);
	float thick = 0.0;
	if (!here && dist < 50.0) { for (int i = 0; i < 6; i++) { float m = float(i * i + 2); if (land(sd.xy + n * m)) thick = m; else break; } }
	float pier = thick >= 2.0 && thick < 22.0 ? 1.0 : 0.0; float coast = thick >= 22.0 ? 1.0 : 0.0;
	vec2 tide = normalize(pc.tide + 1e-4); vec2 side = vec2(-tide.y, tide.x); vec2 tng = vec2(-n.y, n.x); if (dot(tng, tide) < 0.0) tng = -tng;
	float d0 = inside(w) ? max(-bed_h(w), 0.0) : 4.0; float dx = max(-bed_h(w + vec2(16.0, 0.0)), 0.0) - d0; float dz = max(-bed_h(w + vec2(0.0, 16.0)), 0.0) - d0; vec2 deep = vec2(dx, dz); vec2 chan = vec2(-deep.y, deep.x); if (dot(chan, tide) < 0.0) chan = -chan;
	vec2 flow = tide * .42 + chan * smoothstep(.2, 1.4, length(deep)) * .65; float nearw = smoothstep(46.0, 4.0, dist);
	flow = mix(flow, tng * (.7 + .35 * pier), nearw * max(coast, pier));
	vec2 from = w - sd.xy; float along = dot(from, tide); float lateral = dot(from, side);
	vec2 hub = sd.xy + tide * (8.0 + thick * .4);
	vec2 relL = w - (hub + side * 7.0); vec2 relR = w - (hub - side * 7.0); float eL = length(relL); float eR = length(relR);
	float eddy = pier * smoothstep(3.0, 9.0, eL) * smoothstep(30.0, 12.0, eL); float eddyR = pier * smoothstep(3.0, 9.0, eR) * smoothstep(30.0, 12.0, eR);
	flow += vec2(-relL.y, relL.x) / max(eL, .2) * eddy * .85 + vec2(relR.y, -relR.x) / max(eR, .2) * eddyR * .85;
	float shelter = 1.0 - smoothstep(.25, .8, ex); flow *= shelter * (here ? 0.0 : 1.0);
	float core = smoothstep(7.5, 4.2, dist) * smoothstep(2.6, 3.8, dist); float shear = pier * smoothstep(1.6, .4, abs(abs(lateral) - 2.2)) * smoothstep(2.0, 5.0, along) * smoothstep(12.0, 6.0, along);
	float foam = clamp((core * .76 + shear * .5) * shelter, 0.0, .8); float prox = (here ? 0.0 : smoothstep(16.0, 1.2, dist)) * shelter; // a few metres out: the coast mesh covers the first cell
	imageStore(dst, p, vec4(flow, foam, prox));
}
