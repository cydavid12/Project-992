#[compute]
#version 450
// Walls, piers and rock slopes near the eye, from the depth map. Jump flood (mode 1) finds the nearest land; mode 2 writes the direction to it (x, z), as long as the share of
// a wave that this shore throws back (1 a sheet wall, about .25 a rock slope or beach; halfway between two walls it passes through 0), its distance in metres, and the torn water behind
// piers where the tide runs past them.
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D bed;
layout(set = 0, binding = 1, rgba16f) uniform restrict readonly image2D src;
layout(set = 0, binding = 2, rgba16f) uniform restrict writeonly image2D dst;
layout(set = 0, binding = 3) uniform sampler2D open_map;
layout(push_constant, std430) uniform PC { vec4 rect; vec2 corner; vec2 tide; float level; float dx; int mode; int step; } pc;
vec2 world(ivec2 p) { return pc.corner + (vec2(p) + .5) * pc.dx; }
float bed_h(vec2 w) { return textureLod(bed, (w - pc.rect.xy) / pc.rect.zw, 0.0).r - pc.level; }
float bed_ex(vec2 w) { return textureLod(open_map, (w - pc.rect.xy) / pc.rect.zw, 0.0).g; }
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
	vec4 sd = imageLoad(src, p); float dist = sd.z; bool here = land(w); if (here || dist > 200.0 || !inside(w)) { imageStore(dst, p, vec4(0.0, 0.0, here ? 0.0 : 200.0, 0.0)); return; }
	vec2 to = sd.xy - w, n = to / max(dist, .01); float ex = bed_ex(w), thick = 22.0;
	for (int i = 1; i <= 6; i++) if (!land(sd.xy + n * float(i * i + 1))) { thick = float(i * i + 1); break; }
	float pier = 1.0 - smoothstep(8.0, 20.0, thick); vec2 tide = normalize(pc.tide + 1e-4), from = -to; float along = dot(from, tide), lateral = abs(dot(from, vec2(-tide.y, tide.x)));
	float steep = smoothstep(.45, 1.1, (bed_h(sd.xy + n) - bed_h(sd.xy - n * 3.0)) / 4.0), half_w = 1.5 + thick * .3;                                     // metres of rise in 4 m
	float lee = pier * smoothstep(0.0, 3.0, along) * smoothstep(30.0, 8.0, along) * smoothstep(half_w + .16 * along, half_w * .3, abs(lateral - half_w * .6 - .05 * along));
	imageStore(dst, p, vec4(n * mix(.22, 1.0, steep) * (1.0 - smoothstep(.25, .8, ex)), dist, lee * .62 * (1.0 - ex)));
}
