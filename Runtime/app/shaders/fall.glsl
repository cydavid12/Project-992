#[vertex]
#version 450
// Everything that falls or is thrown up by falling water, drawn after the shutter blur (core/fall_effect.gd says why). No vertex buffers: an instance finds its
// place from its number and the time. kind 0 streaks, 1 streaks far off (one stands for a bundle), 2 splashes, 3 spray and mist torn up by tyres, 4 low veil,
// 5 swathes 16 to 75 m off (a card of many streaks: what shows under a lamp down the street), 6 showers kilometres away over bay and sea, 7 drops from the rims of awnings.
layout(push_constant, std430) uniform K { int kind; int first; int count; int pad; } k;
struct Lamp { vec4 at; vec4 col; vec4 dir; };          // at: xyz from the camera, cosine of the half cone (-2: all round).  col: candela as picture units.  dir: axis, w flatness (<0: narrow beam)
struct Car { vec4 at; vec4 fwd; vec4 vel; vec4 size; };  // at: from the camera, w height.  fwd: w speed.  vel: w how much it throws up.  size: half width, rear axle, length, tail lamps (cd)
layout(set = 0, binding = 0, std140) uniform U {
	mat4 view; mat4 proj; mat4 back;
	vec4 size;      // picture px, exposure s, frame seed
	vec4 eye;       // camera in the world wrapped to 3072 m, w time
	vec4 drift;     // metres blown so far, wrapped too (x, z), y height of the road under the camera's focus, w snow 0..1
	vec4 wind;      // air m/s, w rain 0..1
	vec4 cam_v;     // camera m/s, w wetness
	vec4 ahead;     // unit vector the camera looks along, flattened; w gust 0..2
	vec4 road;      // plane under the car: normal, w = d (from the camera)
	vec4 amb;       // picture value of a white card in the open; w film amount
	vec4 look;      // white balance, w film stops
	vec4 veil;      // strength of ground mist per metre, its height m, how far it has wafted, metres per lump
	vec4 light_n;   // lamps used, cars used, colour strength, -
	Lamp lamp[16]; Car car[12]; vec4 shower[8]; vec4 edge[24];      // edge: one end from the camera, length; then its direction, how fast it drips 0..1. showers: from the camera x, height of their foot, z, half width; then lean of the top in m, height, strength, seed
} u;
layout(set = 0, binding = 1) uniform sampler2D depth_t;
layout(location = 0) out vec2 uv;
layout(location = 1) out vec4 tone;          // colour, opacity
layout(location = 2) out vec4 more;          // seed, age 0..1, distance m, lens-shaped extra
const vec2 CORNER[6] = vec2[](vec2(0, 0), vec2(1, 0), vec2(1, 1), vec2(0, 0), vec2(1, 1), vec2(0, 1));

uint pcg(uint v) { v = v * 747796405u + 2891336453u; v = ((v >> ((v >> 28u) + 4u)) ^ v) * 277803737u; return (v >> 22u) ^ v; }
vec4 rnd(uint a, uint b) { uint h = pcg(a ^ pcg(b * 7919u + 17u)); vec4 r; r.x = float(h >> 8u); h = pcg(h); r.y = float(h >> 8u); h = pcg(h); r.z = float(h >> 8u); h = pcg(h); r.w = float(h >> 8u); return r / 16777216.0; }

float table(float e, vec3 a, vec3 b) {
	if (e < -2.0) return mix(a.x, a.y, clamp((e + 4.0) * 0.5, 0.0, 1.0));
	if (e < 0.0) return mix(a.y, a.z, (e + 2.0) * 0.5);
	if (e < 1.5) return mix(a.z, b.x, e / 1.5);
	if (e < 3.0) return mix(b.x, b.y, (e - 1.5) / 1.5);
	return mix(b.y, b.z, clamp((e - 3.0) * 0.5, 0.0, 1.0));
}
vec3 film(vec3 x) {      // what light/shaders/lens.glsl did to the picture this is drawn on
	x *= u.look.rgb * exp2(u.look.w);
	float Y = max(dot(x, vec3(0.2126, 0.7152, 0.0722)), 1e-7), hi = max(x.r, max(x.g, x.b)), lo = min(x.r, min(x.g, x.b)), s = clamp((hi - lo) / max(hi, 1e-7), 0.0, 1.0);
	float e = log2(Y / 0.18), col = 1.0 + u.amb.w * table(e, vec3(-0.3, 0.2, 0.15), vec3(0.7, 1.3, 1.0)) * pow(1.0 - s, 0.55);
	x = max(Y + (x - Y) * col, vec3(0.0)) * exp2(u.amb.w * table(e, vec3(0.0), vec3(0.1, 0.65, 0.6)));
	Y = dot(x, vec3(0.2126, 0.7152, 0.0722)); x = max(Y + (x - Y) * u.light_n.z, vec3(0.0)); hi = max(x.r, max(x.g, x.b));
	return hi > 3.0 ? x * (3.0 + 9.0 * (1.0 - exp((3.0 - hi) / 9.0))) / hi : x;
}
// Light of the lamps on water in the air at p (from the camera). A drop is clear: nearly all the light goes on through it, bent by a few degrees. A lamp behind the rain makes it blaze, a lamp beside it or
// behind the camera (our own beams) shows little: a fifth of a white card.
vec3 lamps(vec3 p, float onward) {
	vec3 sum = vec3(0.0); vec3 see = normalize(p);
	for (int i = 0; i < int(u.light_n.x); i++) {
		vec3 d = p - u.lamp[i].at.xyz; float r2 = max(dot(d, d), 0.04); vec3 L = d / sqrt(r2); float c = dot(L, u.lamp[i].dir.xyz), cone = u.lamp[i].at.w, shape = 1.0;
		if (cone > -1.5) { if (c <= cone) continue; float rim = max(1.0 - c, 0.0) / max(1.0 - cone, 1e-4); shape = u.lamp[i].dir.w < 0.0 ? exp(-rim * 6.0) : 1.0 - pow(rim, u.lamp[i].dir.w); }
		float f = max(dot(-L, see), 0.0); f *= f; f *= f; float g = f * f; g *= g;
		sum += u.lamp[i].col.rgb * shape / r2 * mix(1.0, 0.20 + 1.6 * f + 3.0 * g, onward);
	}
	return sum / 3.14159;
}
float seen(vec2 st) { return texelFetch(depth_t, clamp(ivec2(st * u.size.xy), ivec2(0), ivec2(u.size.xy) - 1), 0).r; }
vec3 solid(vec2 st) { vec4 w = u.back * vec4(st * 2.0 - 1.0, max(seen(st), 1e-7), 1.0); return w.xyz / w.w; }      // the surface behind a point of the picture, from the camera
void hide() { gl_Position = vec4(2.0, 2.0, 0.5, 1.0); uv = vec2(0.0); tone = vec4(0.0); more = vec4(0.0); }
void put(vec4 c) { gl_Position = vec4(c.xy / c.w, 0.5, 1.0); }

void streak(uint id, bool far) {
	vec4 a = rnd(id, 1u), b = rnd(id, 2u); vec3 box = far ? vec3(40.0, 12.0, 40.0) : vec3(10.0, 5.0, 10.0); float rain = u.wind.w, snow = u.drift.w;
	float mm = mix(0.5, 1.1 + 2.6 * rain, b.x * b.x * b.x * b.x) + 0.30 * rain; float fall_ = mix(9.65 - 10.3 * exp(-0.6 * mm), 1.0 + 0.7 * b.y, snow);      // speed a drop of this size ends at (Atlas)
	// Eddies: neighbours lean together, so the rain comes in swathes and not as a comb.
	vec3 v = vec3(u.wind.x, -fall_, u.wind.z); vec3 from = vec3(u.drift.x, -mod(fall_ * u.eye.w, box.y), u.drift.y) + a.xyz * box;
	vec3 off = vec3(u.ahead.x, 0.12, u.ahead.z) * box.x * (far ? 0.42 : 0.40); vec3 p = mod(from - vec3(u.eye.xyz) - off + box * 0.5, box) - box * 0.5 + off;
	if (snow > 0.5) p += vec3(sin(u.eye.w * 1.7 + a.x * 40.0), 0.0, cos(u.eye.w * 1.3 + a.y * 40.0)) * 0.12;
	vec2 eddy = vec2(sin(from.x * 0.7 + from.z * 0.31 + u.eye.w * 0.9), sin(from.z * 0.61 - from.x * 0.4 + u.eye.w * 0.7)) * (0.35 + 0.5 * u.ahead.w) * (b.w * 0.6 + 0.4);
	// rain is seen as with 1/100 s: short fine lines, not rods
	v.xz += eddy; vec3 rel = v - u.cam_v.xyz; float shut = u.size.z; vec3 q = p - rel * shut;
	vec4 A = u.view * vec4(p, 1.0), B = u.view * vec4(q, 1.0); float near = 0.35; if (-A.z < near || -B.z < near) { hide(); return; }
	float d = length(p); vec4 ca = u.proj * A, cb = u.proj * B; vec2 sa = ca.xy / ca.w * u.size.xy * 0.5, sb = cb.xy / cb.w * u.size.xy * 0.5, line = sb - sa; float len = max(length(line), 1e-3); vec2 along = line / len, across = vec2(-along.y, along.x);
	if (min(ca.x / ca.w, cb.x / cb.w) > 1.02 || max(ca.x / ca.w, cb.x / cb.w) < -1.02 || min(ca.y / ca.w, cb.y / cb.w) > 1.02 || max(ca.y / ca.w, cb.y / cb.w) < -1.02) { hide(); return; }      // most of the box lies beside the picture: no lamp is asked for it
	float f = abs(u.proj[1][1]) * u.size.y * 0.5; float px = mix(mm, 5.0 + 6.0 * b.x, snow) * 0.001 * f / -A.z; float wide = clamp(px, 1.0, snow > 0.5 ? 40.0 : 1.7);      // never thinner than the picture can hold: thinner lines break into dots, so they get fainter instead
	float bundle = far ? 9.0 : 1.35; float cover_ = snow > 0.5 ? 0.85 : clamp(6.0 * mm * 0.001 / max(length(rel) * shut, 0.02), 0.05, 0.42); float alpha = cover_ * min(px / wide, 1.0) * bundle * (snow > 0.5 ? 1.0 : 1.8);
	alpha *= far ? smoothstep(24.0, 15.0, d) * smoothstep(5.0, 9.0, d) : smoothstep(7.5, 4.5, d) * smoothstep(0.9, 2.8, d); alpha = min(alpha, far ? 0.22 : snow > 0.5 ? 0.9 : 0.30);      // a drop right before the lens is far out of focus: no line at all
	if (snow > 0.5) { along = vec2(1.0, 0.0); across = vec2(0.0, 1.0); sb = sa; len = 0.0; }
	vec2 c = CORNER[gl_VertexIndex]; float half_ = wide * (snow > 0.5 ? 0.9 : 1.25); vec2 s = mix(sa, sb, c.x) + along * (c.x * 2.0 - 1.0) * half_ + across * (c.y * 2.0 - 1.0) * half_;
	uv = vec2(snow > 0.5 ? c.x * 2.0 - 1.0 : (c.x - 0.5) * (len + 2.0 * half_), c.y * 2.0 - 1.0); more = vec4(snow, (len + 2.0 * half_) * 0.5, min(-A.z, -B.z), half_);
	vec3 lit = u.amb.rgb * (0.85 + 0.5 * b.z) + lamps(mix(p, q, 0.5), 1.0) * 1.3; tone = vec4(film(lit), alpha); put(vec4(s / (u.size.xy * 0.5), 0.0, 1.0));
}

// A splash stands where a drop has just hit: on the road plane, or on a car, then moved onto whatever the depth picture really shows there. A crown is 3 to 10 mm across and clear water: from the chase
// camera a point of light smaller than a pixel, so it is drawn a pixel and a half wide and fainter by what it lacks. On a car every fifth is no crown but the fine dust of many: a flat breath of mist.
void splash(uint id) {
	vec4 s = rnd(id, 3u); float life = 0.11 + 0.10 * s.w, t = u.eye.w / life + s.z * 97.0, n = floor(t), age = t - n; vec4 r = rnd(id, uint(int(n) & 65535) + 100u); vec3 p; float reach = 0.35; int cars = int(u.light_n.y);
	bool on_car = int(id) < k.count / 9 && cars > 0, dust = on_car && id % 5u == 0u; if (on_car) {
		Car c = u.car[int(id) < k.count / 18 ? 0 : int(s.x * float(cars)) % cars]; vec3 f = c.fwd.xyz, side = normalize(cross(f, vec3(0, 1, 0)));
		p = c.at.xyz + side * (r.x * 2.0 - 1.0) * c.size.x * 0.86 - f * (r.y - 0.5) * c.size.z * 0.94 + vec3(0.0, c.at.w * mix(0.62, 1.0, smoothstep(0.42, 0.18, abs(r.y - 0.52))), 0.0); reach = 0.55;
	} else {
		float B = 16.0; vec2 w = r.xy * B, off = u.ahead.xz * B * 0.40, q = mod(w - u.eye.xz - off + B * 0.5, B) - B * 0.5 + off; p = vec3(q.x, 0.0, q.y); p.y = -(dot(u.road.xz, p.xz) + u.road.w) / max(u.road.y, 0.3);
	}
	vec4 V = u.view * vec4(p, 1.0); if (-V.z < 0.6) { hide(); return; } vec4 c4 = u.proj * V; vec2 st = c4.xy / c4.w * 0.5 + 0.5; if (st.x < 0.0 || st.y < 0.0 || st.x > 1.0 || st.y > 1.0) { hide(); return; }
	vec3 h = solid(st); float over = h.y - p.y; if (reach > 0.5 ? distance(h, p) > reach * (1.0 + 0.02 * length(p)) + 0.02 * length(p) : over < -0.4 || over > 2.4 || length(h) > 17.0) { hide(); return; }      // whatever lies level there gets its drops: road, kerb, the roof of a parked car, a table
	vec2 e = 2.0 / u.size.xy; vec3 hx = solid(st + vec2(e.x, 0.0)) - h, hy = solid(st + vec2(0.0, e.y)) - h; vec3 nrm = cross(hx, hy); nrm *= sign(-dot(nrm, h)); if (nrm.y < 0.45 * length(nrm)) { hide(); return; }      // only on what lies level enough
	if (over > 0.25) on_car = true;      // aimed at the road, but a car stands in between: it bursts there and is as small as the others there
	p = h; float d = length(p), big = (on_car ? 0.0017 + 0.0021 * r.z * r.z : 0.0035 + 0.0085 * r.z * r.z * r.z) * (0.7 + 0.6 * u.wind.w), f = abs(u.proj[1][1]) * u.size.y * 0.5, hpx = big * f / d, show = max(hpx, on_car ? 0.60 : 0.85);
	vec2 c = CORNER[gl_VertexIndex]; V = u.view * vec4(p, 1.0); c4 = u.proj * V; vec2 at = c4.xy / c4.w; float up = sign(u.proj[1][1]); vec2 ext = dust ? vec2(0.10 + 0.10 * r.z, 0.016 + 0.016 * age) * f / max(d, 0.1) : vec2(show * 1.25, show); at += vec2((c.x * 2.0 - 1.0) * ext.x, up * (c.y * 2.6 - 0.25) * ext.y) / (u.size.xy * 0.5);
	uv = vec2(c.x * 2.0 - 1.0, c.y * 1.3 - 0.125); more = vec4(r.w, age, d - 0.03, dust ? -1.0 : hpx); vec3 lit = u.amb.rgb + lamps(p, 0.92) * 1.2;
	float thin = min(hpx / show, 1.0), glint = on_car ? (s.y > 0.96 ? 0.40 : 0.16) : s.y > 0.90 ? 2.4 : 0.8;      // few stand so that a lamp shines through them to the eye. On a car they stand 4 to 7 m away on dark carbon and glass, where clear water shows what is behind it: as light as a white card they were flakes of snow; and the upscaler makes 5 even pixels of every point of one that stands still for three pictures
	tone = vec4(film(lit), (dust ? 0.085 : min((on_car ? 1.0 : 0.6) * thin * glint, 0.8)) * smoothstep(17.0, 9.0, d) * smoothstep(0.02, 0.3, u.cam_v.w)); put(vec4(at, 0.0, 1.0));
}

// Water torn up by a moving car. Most of it is mist: a low grey-white sheet from the rear tyres and the diffuser, wider than high, that hangs in the slipstream, spreads and drifts off. Close to the
// tyres fly fine drops, drawn as short threads along their way. A card is only as strong as one breath of mist; the many together make the cloud, so no card shows as a ball.
void spray(uint id) {
	int cars = int(u.light_n.y); int per = k.count / max(cars, 1); int ci = min(int(id) / max(per, 1), cars - 1); Car c = u.car[ci]; vec4 s = rnd(id, 5u); float power = c.vel.w; if (power < 0.02 || cars == 0) { hide(); return; }
	bool fine = s.x > 0.30; float speed = c.fwd.w, life = fine ? mix(0.18, 1.25, s.w * s.w) : mix(0.10, 0.26, s.w), way = speed * life, far = ci == 0 ? 8.0 : 30.0; if (way > far * 1.6) { hide(); return; }      // slow cards serve at low speed, quick ones at high speed: behind the Porsche the rest would only pass the camera
	float t = u.eye.w / life + s.z * 61.0, n = floor(t), age = t - n, a = age * life; vec4 r = rnd(id, uint(int(n) & 65535) + 300u);
	vec3 f = c.fwd.xyz, side = normalize(cross(f, vec3(0, 1, 0))); float lr = fract(s.x * 57.0) < 0.5 ? -1.0 : 1.0; bool front = s.y < 0.16, middle = fine && s.y > 0.62;      // middle: what the diffuser draws up under the whole width
	vec3 at = c.at.xyz - f * (front ? -c.size.y * 0.95 : middle ? c.size.z * 0.48 : c.size.y + 0.32) + side * (middle ? (r.x - 0.5) * 1.5 * c.size.x : lr * (c.size.x - 0.16 + (r.x - 0.5) * 0.26)) + vec3(0.0, middle ? 0.16 + 0.08 * r.y : 0.04 + 0.12 * r.y, 0.0); at -= c.vel.xyz * a;      // where the car was when it threw this
	float keep = (1.0 - exp(-2.6 * a)) / 2.6; at += c.vel.xyz * (fine ? 0.30 + 0.34 * r.z : 0.12 + 0.35 * r.z) * keep; float v = min(speed, 34.0), lift = (front ? 0.5 : 1.0) * v * (fine ? 0.020 + 0.055 * r.w * r.w : 0.03 + 0.10 * r.w); at.y += lift * keep - (fine ? 0.10 : 3.5) * a * a; at += side * lr * (r.y - 0.2) * (fine ? 1.3 : 0.8) * keep * (front ? 1.8 : 1.0);
	at += vec3(u.wind.x, 0.0, u.wind.z) * a * a / (a + 0.7) * 0.7 + vec3(sin(a * 5.0 + r.x * 6.3), 0.3 * sin(a * 6.0 + r.w * 6.3), cos(a * 4.3 + r.y * 6.3)) * 0.10 * a;
	float d = length(at); vec4 V = u.view * vec4(at, 1.0); if (-V.z < 0.8) { hide(); return; }
	vec2 q = CORNER[gl_VertexIndex] * 2.0 - 1.0, o, half_; more.x = s.z * 37.0 + float(int(n) & 255);
	if (fine) { float rad = 0.16 + (0.46 + 0.26 * r.z) * sqrt(age) * min(speed / 14.0, 1.25); half_ = vec2(1.55, 0.62) * rad; o = q * half_; }      // wider than high
	else { vec3 go = c.vel.xyz * (0.12 + 0.35 * r.z) * exp(-2.6 * a) + vec3(0.0, lift - 7.0 * a, 0.0) - u.cam_v.xyz; vec3 w = mat3(u.view) * go; vec2 ax = normalize(w.xy - V.xy / V.z * w.z + vec2(1e-3, 0.0)); half_ = vec2(0.17 + 0.10 * r.y, 0.085); o = ax * q.x * half_.x + vec2(-ax.y, ax.x) * q.y * half_.y; }
	V.xy += o; put(u.proj * V); uv = q; more.yzw = vec3(age, -V.z, fine ? 1.0 : -1.0);
	float high = at.y - c.at.y, alpha = power * smoothstep(0.0, 0.14, age) * (1.0 - age) * smoothstep(1.6, 4.2, d) * smoothstep(75.0, 40.0, d) * (front ? 0.7 : 1.0) * (fine ? 0.11 + 0.04 * min(speed / 30.0, 1.0) : 0.26) * smoothstep(far * 1.6, far, way); if (ci == 0) alpha *= smoothstep(1.05, 0.45, high);      // the car itself stays clear of it
	vec3 lit = u.amb.rgb * mix(0.55, 0.88, smoothstep(0.05, 0.8, high)) + lamps(at, 0.8) * 0.8; vec3 back_ = at - (c.at.xyz - f * c.size.z * 0.5 + vec3(0.0, 0.72, 0.0)); float behind = dot(back_, -f);
	float wide_ = max(abs(dot(back_, side)) - c.size.x * 0.8, 0.0), r2 = behind * behind + wide_ * wide_ + back_.y * back_.y + 0.16; if (behind > -0.05) { float red = 0.045 * c.size.w * exp(-behind * 1.1) / r2 * (0.4 + 0.6 * clamp(behind / sqrt(r2), 0.0, 1.0)); lit += vec3(1.0, 0.02, 0.015) * red / (1.0 + 7.0 * red); }      // mist throws back a few hundredths of the light, and only close to the lamp: braking made two red balls of it
	tone = vec4(film(lit), alpha);
}
// A card of rain farther off. It falls and drifts like the drops, so it has the depth of its place, and it is lit where it hangs: bright under a lamp, dark between two.
void swathe(uint id) {
	vec4 a = rnd(id, 7u), b = rnd(id, 8u); vec3 box = vec3(104.0, 24.0, 104.0); float fall_ = 7.6 + 1.6 * b.x;
	vec3 from = vec3(u.drift.x, -mod(fall_ * u.eye.w, box.y), u.drift.y) + a.xyz * box; vec3 off = vec3(u.ahead.x * box.x * 0.40, 6.0, u.ahead.z * box.x * 0.40);
	vec3 p = mod(from - u.eye.xyz - off + box * 0.5, box) - box * 0.5 + off; float d = length(p); vec3 v = vec3(u.wind.x, -fall_, u.wind.z) - u.cam_v.xyz;
	vec4 V = u.view * vec4(p, 1.0); if (-V.z < 12.0) { hide(); return; } vec3 way = mat3(u.view) * v; vec2 ax = normalize(way.xy - V.xy / V.z * way.z + vec2(0.0, -1e-3));      // the way it goes over the picture: far ahead nearly its own fall, at the sides drawn out by our speed
	 float f = abs(u.proj[1][1]) * u.size.y * 0.5, wide = 1.1 + 0.9 * b.y, tall = 2.2 + 1.8 * b.z;
	vec2 q = CORNER[gl_VertexIndex] * 2.0 - 1.0; V.xy += ax * q.y * tall + vec2(-ax.y, ax.x) * q.x * wide; put(u.proj * V); uv = q; more = vec4(b.w * 311.0, clamp(wide * 2.0 * f / -V.z / 3.4, 4.0, 60.0), -V.z, tall);
	vec3 lit = u.amb.rgb * 0.95 + lamps(p, 0.85) * 1.5; tone = vec4(film(lit), 0.075 * smoothstep(0.12, 0.8, u.wind.w) * (0.55 + 0.45 * u.ahead.w) * smoothstep(13.0, 24.0, d) * smoothstep(78.0, 45.0, d));
}
// Drops that leave a rim one after another, always at the same places, and fall faster and faster.
void drip(uint id) {
	vec4 A = u.edge[id / 40u * 2u], B = u.edge[id / 40u * 2u + 1u], s = rnd(id, 11u); if (B.w < 0.02 || s.w > 0.25 + 0.75 * B.w) { hide(); return; }
	float every = mix(3.0, 0.75, B.w) * (0.7 + 0.6 * s.y), age = fract(u.eye.w / every + s.z * 41.0) * every; if (age > 0.95) { hide(); return; } float old = max(age - u.size.z * 1.3, 0.0);
	vec3 at = A.xyz + B.xyz * floor(s.x * A.w / 0.09) * 0.09 + vec3(u.wind.x, 0.0, u.wind.z) * 0.12 * age * age, p = at - vec3(0.0, 4.9 * age * age, 0.0), q = at - vec3(0.0, 4.9 * old * old, 0.0) + u.cam_v.xyz * (age - old);
	vec4 a = u.view * vec4(p, 1.0), b = u.view * vec4(q, 1.0); if (-a.z < 0.8 || -b.z < 0.8) { hide(); return; } vec4 ca = u.proj * a, cb = u.proj * b; vec2 sa = ca.xy / ca.w * u.size.xy * 0.5, sb = cb.xy / cb.w * u.size.xy * 0.5, line = sb - sa; float len = length(line);
	vec2 along = len > 0.5 ? line / len : vec2(0.0, 1.0), across = vec2(-along.y, along.x); float px = 0.0055 * abs(u.proj[1][1]) * u.size.y * 0.5 / -a.z, wide = max(px, 1.6), d = length(p), half_ = wide * 1.2;
	vec2 c = CORNER[gl_VertexIndex], o = mix(sa, sb, c.x) + along * (c.x * 2.0 - 1.0) * half_ + across * (c.y * 2.0 - 1.0) * half_; uv = vec2((c.x - 0.5) * (len + 2.0 * half_), c.y * 2.0 - 1.0); more = vec4(0.0, (len + 2.0 * half_) * 0.5, -a.z, half_);
	tone = vec4(film(u.amb.rgb * 1.2 + lamps(p, 1.0) * 1.6), 0.75 * min(px / wide * 1.6, 1.0) * smoothstep(28.0, 18.0, d)); put(vec4(o / (u.size.xy * 0.5), 0.0, 1.0));
}
// A shower far off: a slanting grey shaft from the cloud down to the water, soft at the sides, denser at its foot.
void shower(uint id) {
	vec4 a = u.shower[id * 2u], b = u.shower[id * 2u + 1u]; if (b.z < 0.004) { hide(); return; } vec2 c = CORNER[gl_VertexIndex]; vec2 side = normalize(vec2(-a.z, a.x)); vec3 p = vec3(a.x, a.y + b.y * c.y, a.z); p.xz += side * ((c.x * 2.0 - 1.0) * a.w + b.x * c.y);
	put(u.proj * (u.view * vec4(p, 1.0))); uv = vec2(c.x * 2.0 - 1.0, c.y); more = vec4(b.w, 0.0, length(a.xz) * 0.92, 0.0); float d = length(a.xz);
	tone = vec4(film(u.amb.rgb * mix(vec3(0.36, 0.40, 0.46), vec3(0.60, 0.64, 0.68), smoothstep(3000.0, 11000.0, d))), b.z);
}
void main() {
	uint id = uint(gl_InstanceIndex + k.first);
	if (k.kind < 2) streak(id + (k.kind == 1 ? 50000u : 0u), k.kind == 1); else if (k.kind == 2) splash(id); else if (k.kind == 3) spray(id); else if (k.kind == 5) swathe(id); else if (k.kind == 6) shower(id); else if (k.kind == 7) drip(id);
	else { vec2 c = vec2(gl_VertexIndex == 1 ? 3.0 : -1.0, gl_VertexIndex == 2 ? 3.0 : -1.0); gl_Position = vec4(gl_VertexIndex > 2 ? vec2(2.0) : c, 0.5, 1.0); uv = c * 0.5 + 0.5; more = vec4(0.0);
		vec3 lit = u.amb.rgb * 0.9; tone = vec4(lit, 1.0); }
}

#[fragment]
#version 450
layout(push_constant, std430) uniform K { int kind; int first; int count; int pad; } k;
struct Lamp { vec4 at; vec4 col; vec4 dir; };
struct Car { vec4 at; vec4 fwd; vec4 vel; vec4 size; };
layout(set = 0, binding = 0, std140) uniform U {
	mat4 view; mat4 proj; mat4 back; vec4 size; vec4 eye; vec4 drift; vec4 wind; vec4 cam_v; vec4 ahead; vec4 road; vec4 amb; vec4 look; vec4 veil; vec4 light_n; Lamp lamp[16]; Car car[12]; vec4 shower[8]; vec4 edge[24];
} u;
layout(set = 0, binding = 1) uniform sampler2D depth_t;
layout(location = 0) in vec2 uv;
layout(location = 1) in vec4 tone;
layout(location = 2) in vec4 more;
layout(location = 0) out vec4 frag;
layout(set = 0, binding = 2) uniform sampler2D noise_t;      // 64 x 64 random points: one read instead of four hashes
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); return textureLod(noise_t, (i + f * f * (3. - 2. * f) + .5) / 64., 0.).r; }
void main() {
	frag = vec4(0.0); if (k.kind != 4 && tone.a < 0.003) discard; float z = max(texelFetch(depth_t, ivec2(gl_FragCoord.xy), 0).r, 1e-7);
	if (k.kind == 4) { vec4 w = u.back * vec4(gl_FragCoord.xy / u.size.xy * 2.0 - 1.0, z, 1.0); vec3 rel = w.xyz / w.w;      // a layer of mist between the road and veil.y above it, thicker in lumps that waft along; the ray is cut to the layer and read at three places
		float len = length(rel); vec3 V = rel / len; float h0 = u.road.w, hv = dot(u.road.xyz, V), top = u.veil.y; float t0 = 0.0, t1 = min(len, 160.0);
		if (h0 > top) { if (hv >= -1e-4) return; t0 = (top - h0) / hv; } else if (hv > 1e-4) t1 = min(t1, (top - h0) / hv); if (t1 <= t0) return;
		float sum = 0.0; for (int i = 0; i < 3; i++) { float t = mix(t0, t1, (float(i) + 0.5) / 3.0); vec3 p = V * t; float h = clamp((h0 + dot(u.road.xyz, p)) / top, 0.0, 1.0); vec2 q = (p.xz + u.eye.xz - u.drift.xy * 0.6) / u.veil.w;
			float n = noise(q + vec2(h * 0.8 - u.veil.z, 0.0)) * 0.65 + noise(q * 2.7 + vec2(0.0, h * 2.0 - u.veil.z * 2.0)) * 0.35; sum += (1.0 - h) * (1.0 - h) * smoothstep(0.30, 0.80, n); }
		float a = 1.0 - exp(-sum / 3.0 * (t1 - t0) * u.veil.x); a = min(a, 0.75) * smoothstep(1.0, 6.0, t1); frag = vec4(tone.rgb * a, a * 0.5); return;
	}
	float gap = u.proj[3][2] / (z + u.proj[2][2]) - more.z; if (gap < 0.0) discard;      // depth of the picture along the view, without a matrix
	float a;
	if (k.kind < 2 || k.kind == 7) { if (more.x > 0.5) a = smoothstep(1.0, 0.35, length(uv)); else { float across = 1.0 - uv.y * uv.y, end = clamp((more.y - abs(uv.x)) / max(more.y * 0.7, 2.0), 0.0, 1.0); a = across * end * end * (3.0 - 2.0 * end); } }
	else if (k.kind == 5) { float across = 1.0 - uv.x * uv.x, up = 1.0 - uv.y * uv.y; float n = noise(vec2(uv.x * more.y + more.x, uv.y * more.w * 0.55 + more.x)), m = noise(vec2(uv.x * 1.7 - more.x, uv.y * 1.1)); a = smoothstep(0.50, 0.92, n) * (0.4 + 0.9 * m) * across * up * smoothstep(0.0, 2.0, gap); }
	else if (k.kind == 6) { float n = noise(vec2(uv.x * 3.1 + more.x, uv.y * 0.5)) * 0.65 + noise(vec2(uv.x * 11.0 + more.x * 3.0 + uv.y * 0.8, uv.y * 1.2)) * 0.35, x = abs(uv.x) + (n - 0.5) * 0.55; a = smoothstep(1.0, 0.25, x) * (0.65 + 0.6 * n) * smoothstep(1.0, 0.72, uv.y) * mix(1.0, 0.72, uv.y); }
	else if (k.kind == 2) {      // a small crown: a ring of drops thrown up and out, over a thin foot of water
		float t = more.y, s = more.x; if (more.w < 0.0) { float x = 1.0 - uv.x * uv.x, y = 1.0 - clamp((uv.y + 0.125) / 1.3, 0.0, 1.0); a = x * x * y * y * smoothstep(0.0, 0.3, t) * (1.0 - t); } else if (more.w < 2.2) a = smoothstep(1.0, 0.2, length(vec2(uv.x, (uv.y - 0.25) * 1.6))) * (1.0 - t) * 0.8; else {
			a = 0.0; float soft = 0.9 / more.w; for (int i = 0; i < 7; i++) { float q = float(i) * 0.898 + s * 6.28, sp = 0.65 + 0.35 * fract(s * 91.0 + float(i) * 0.618); vec2 c = vec2(cos(q) * (0.16 + 0.80 * t * sp), max((3.4 * t - 3.3 * t * t) * sp * 0.9 + sin(q) * 0.05, 0.0)); vec2 e = uv - c; float r = 0.10 * (1.1 - 0.7 * t) + soft * 0.4; a += smoothstep(r + soft, r - soft * 0.5, length(e * vec2(1.0, 0.72))) * 0.85; }
			a += smoothstep(0.24 + 0.5 * t, 0.0, abs(uv.x)) * smoothstep(0.26, 0.0, abs(uv.y - 0.03)) * (1.0 - t); a = min(a, 1.0) * (1.0 - t * t); }
	} else {
		float r = 1.0 - dot(uv, uv); if (r <= 0.0) discard;
		if (more.w > 0.0) { float n = noise(uv * vec2(2.2, 1.7) + more.x) * 0.6 + noise(uv * vec2(6.0, 4.6) + more.x * 1.7 + vec2(0.0, more.y * 2.0)) * 0.4; a = r * r * (0.12 + 2.0 * n * n) * smoothstep(0.0, 0.45, gap); }      // falls off to nothing long before the edge of the card
		else a = r * smoothstep(0.66, 0.95, noise(vec2(uv.x * 2.0 + more.x, uv.y * 15.0 + more.x * 3.0))) * smoothstep(0.0, 0.10, gap); }      // threads of single drops
	a = clamp(a * tone.a, 0.0, 1.0); frag = vec4(tone.rgb * a, a);
}
