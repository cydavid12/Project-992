shader_type spatial;
// Every opaque part. KIND: 0 plain (textures decide), 1 paint, 2 exposed carbon, 3 tyre, 4 ceramic disc.
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
#include "surface.gdshaderinc"
#include "neon_light.gdshaderinc"
global uniform vec3 p992_origin;
uniform int kind = 0;
uniform sampler2D t_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_disable;
uniform bool has_normal = false;
uniform float silver = 1.0;
uniform float coat = 0.9;               // the lacquer of the paint
uniform float coat_soft = 0.12;         // its reflections are read this soft: a probe has one point per third of a degree, sharper than that its points show as steps
uniform int mirror_id = -1;            // numbers of the few materials that need a rule of their own
uniform int latch_id = -1;
uniform int script_id = -1;
uniform int side_id = -1;
uniform int black_id = -1; uniform int lip_id = -1;
uniform float side_glow = 0.0;
uniform vec3 paint_color = vec3(0.585, 0.665, 0.730);      // linear, measured from the baked Cycles paint
uniform float contact_y = -10.0;       // height of the road in the hub's space; a loaded tyre flattens there
uniform float disc_heat = 0.0;
uniform float nits = 1.0;
uniform float tail_glow = 0.0;         // light of the tail bar on the panels beside it, cd/m2 on white
uniform float own_body = 1.0;          // how much of the car's own body stands in the way of reflections that point into it (0: none, as before)
varying flat float v_first;
varying vec3 v_free;                    // towards the free side of this corner's sky, along the surface (export/pack.py lean())
varying vec3 v_nc; varying vec3 v_nd;      // light of the signs at this corner (neon_light.gdshaderinc)

void vertex() {
	v_pos = VERTEX; v_nrm = NORMAL; v_id = clamp(int(COLOR.r * 255.0 + 0.5), 0, 95);
	v_first = before_picture(VIEWPORT_SIZE.x); vec3 nc, nd; p992_neon_near((MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz + p992_origin, nc, nd); v_nc = nc; v_nd = nd; v_free = TANGENT * UV2.x + BINORMAL * UV2.y;
	if (kind == 3) {
		vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; float low = contact_y + 0.0005 - w.y;
		if (low > 0.0 && low < 0.05) { w.y += low; float side = sign(VERTEX.x); vec3 ax = normalize(MODEL_MATRIX[0].xyz); w += ax * side * low * 0.35 * smoothstep(0.06, 0.13, abs(VERTEX.x)); VERTEX = (inverse(MODEL_MATRIX) * vec4(w, 1.0)).xyz; }
	}
}

// 2x2 twill, tows `tow` metres wide, laid from above on level parts and from the side on upright ones. Returns lean (xyz) and tone (w).
vec4 twill(vec3 p, vec3 n, float tow, float px, vec3 view, out float show, out vec3 along_dir) {
	vec3 a = abs(n); vec2 uv; vec3 U, V;
	if (a.y > 0.42) { uv = p.xz; U = vec3(1, 0, 0); V = vec3(0, 0, 1); } else if (a.x > a.z) { uv = p.zy; U = vec3(0, 0, 1); V = vec3(0, 1, 0); } else { uv = p.xy; U = vec3(1, 0, 0); V = vec3(0, 1, 0); }
	uv += (vec2(vnoise(p * 5.0), vnoise(p * 5.0 + 9.0)) - 0.5) * 0.003; uv /= tow; vec2 c = floor(uv); show = smoothstep(2.4, 4.4, 4.0 * tow / max(px, 1e-6));      // the pattern repeats every four tows: gone before that falls under two and a half pixels, so it never beats against them
	float pp = mod(uv.y + c.x, 4.0), qq = mod(uv.x + c.y, 4.0); bool warp = pp < 2.0;
	float cross_ = (warp ? uv.x - c.x : uv.y - c.y) - 0.5; float along = warp ? pp - 1.0 : qq - 3.0; vec3 F = warp ? V : U, X = warp ? U : V; along_dir = F;
	float d = dot(normalize(F - n * dot(F, n)), view); float gap = max(smoothstep(0.34, 0.52, abs(cross_)), 0.8 * smoothstep(0.7, 1.0, abs(along)));
	float tone = (1.0 - 1.6 * d * d) * mix(1.0, mix(0.6, 1.4, vnoise(vec3(cross_ * 11.0, along * 0.3, c.x * 7.3 + c.y * 3.1))), shows(0.0004, px)) * mix(1.0, 0.30, gap * shows(0.0012, px));
	return vec4((X * cross_ + F * pow(abs(along), 3.0) * sign(along) * 0.8) * 0.24 * show, mix(0.78 * 0.9, tone, show));
}

void fragment() {
	if (v_first > 0.5) { ROUGHNESS = 1.0; }          // rough here: no screen-space reflections, and none of the work below is done twice
	else {
	vec3 view = normalize((inverse(mat3(MODEL_MATRIX)) * mat3(INV_VIEW_MATRIX)) * VIEW); vec3 n = normalize(v_nrm); float px = max(length(dFdx(v_pos)), length(dFdy(v_pos)));
	vec4 orm = texture(t_orm, UV); Skin s; s.color = texture(t_color, UV).rgb; s.ao = orm.r; s.rough = orm.g; s.metal = orm.b; s.coat = 0.0; s.coat_rough = 0.1; s.lean = vec3(0.0); s.coat_lean = vec3(0.0); s.dry = 1.0; s.bead = 0.0; s.bead_lean = vec3(0.0); s.fuzz = 0.0;
	if (kind == 1) s.color = paint_color * vec3(0.90, 0.888, 0.887) * mix(0.965, 1.035, fbm(v_pos * 2.2));
	float facing = clamp(abs(dot(n, view)), 0.0, 1.0); float spec = 0.5; float aniso = 0.0; vec3 adir = vec3(1, 0, 0);
	if (kind == 1) {
		// Flakes lie flat: the base darkens and cools as the view leaves the normal. Two sizes of flake lean and sparkle while they are larger than a pixel;
		// beyond that their spread is roughness, so tone does not jump with distance.
		float f1 = shows(0.00055, px), f2 = shows(0.0003, px); vec3 a = h33(floor(v_pos * 1800.0)) - 0.5, b = h33(floor(v_pos * 3300.0) + 17.0) - 0.5;
		float cloud_on = shows(0.006, px); vec3 cl = vec3(vnoise(v_pos * 330.0), vnoise(v_pos * 330.0 + 5.0), vnoise(v_pos * 330.0 + 11.0)) - 0.5;
		s.lean = a * 0.20 * f1 + b * 0.15 * f2 + cl * 0.045 * cloud_on;
		s.color *= mix(vec3(1.0), vec3(0.573, 0.602, 0.630), pow(1.0 - facing, 1.7)) * mix(1.0, mix(0.82, 1.16, a.y + 0.5), f1);
		// The flake layer is satin and carries the colour; over it lies lacquer, which mirrors 4 % seen straight on and everything at a flat angle, as on any car. (0.36 hid the splinters in its reflections; they came from the reduced body's normals, export/gloss.py.)
		s.color *= silver; s.rough = mix(0.52, 0.48, f1); s.metal = 0.78; s.coat = coat; s.coat_rough = 0.02; spec = 0.4;
	} else if (kind == 2) {
		float show; vec4 t = twill(v_pos, n, 0.003, px, view, show, adir);
		// Farther off the same cloth in tows of 7 mm: from the chase camera the real one is finer than the picture, and the wing's plates looked like painted metal.
		if (show < 0.99) { float far_; vec3 dir2; vec4 t2 = twill(v_pos, n, 0.007, px, view, far_, dir2); far_ *= 0.75; t = mix(t2 * vec4(vec3(1.0), 0.75) + vec4(0.0, 0.0, 0.0, 0.25 * 0.70), t, show); if (show < 0.5) adir = dir2; show = max(show, far_); }
 bool matte = s.rough > 0.0 && v_id == 1;
		s.color = vec3(0.95, 0.985, 1.03) * 0.085 * t.w; s.lean = t.xyz; s.rough = mix(0.50, 0.40, show); s.metal = 0.62; s.coat = matte ? 0.75 : 0.85; s.coat_rough = matte ? 0.33 : 0.045; aniso = 0.7 * show;
	} else if (kind == 3) {
		float g = shows(0.0015, px); s.lean = (h33(floor(v_pos * 900.0)) - 0.5) * 0.22 * g; spec = 0.36;
	} else if (kind == 4) {
		float r = length(v_pos.yz); float ring = vnoise(vec3(r * 900.0, 0.0, 0.0)); s.lean = vec3(0.0, v_pos.yz / max(r, 1e-4)) * (ring - 0.5) * 0.10 * shows(0.002, px); s.metal = 0.65; adir = normalize(vec3(0.0, -v_pos.z, v_pos.y + 1e-6)); aniso = 0.5;
	} else {
		s.lean = (h33(floor(v_pos * 1000.0)) - 0.5) * 0.10 * shows(0.0012, px) * smoothstep(0.25, 0.5, s.rough);
		if (s.rough < 0.40 && s.metal < 0.5) { s.coat = 0.5; s.coat_rough = max(s.rough * 0.7, 0.06); }
	}
	if (kind == 0 && v_id == mirror_id) {
		// Door mirrors are domed: the upper half shows the sky line behind the camera, the lower half the road. Dark at the rim, where the housing shades the glass.
		s.color = vec3(0.50, 0.56, 0.62); s.metal = 1.0; s.rough = 0.05; s.coat = 0.0; s.ao = 1.0;
		if (abs(v_pos.x) > 0.5) { vec2 q = vec2((abs(v_pos.x) - 0.917) * sign(v_pos.x) / 0.086, (v_pos.y - 0.909) / 0.0605); s.lean = vec3(q.x * 0.07, 0.05 + q.y * 0.12, 0.0); s.color *= mix(0.22, 1.0, smoothstep(1.0, 0.84, length(vec2(pow(abs(q.x), 1.6), pow(abs(q.y), 1.6))))); }
	} else if (kind == 0 && v_id == script_id) { s.color = vec3(0.20, 0.204, 0.212); s.metal = 0.45; s.rough = 0.42; s.coat = 0.0; s.ao = max(s.ao, 0.75); }
	else if (kind == 0 && v_id == latch_id) s.color *= 1.8;
	else if (kind == 0 && v_id == lip_id) {        // the two exhaust outlets, titanium burnt dull: lit as true circles, whatever corners the reduced mesh has
		vec2 r = v_pos.xy - vec2(sign(v_pos.x) * 0.0605, 0.277); vec2 out_ = normalize(r + vec2(1e-6)) * sign(dot(r, n.xy) + 1e-6); s.lean = vec3(out_ * length(n.xy), n.z) - n;
		s.color = vec3(0.21, 0.19, 0.175) * mix(0.85, 1.1, vnoise(v_pos * 160.0)); s.metal = 0.9; s.rough = 0.42; s.coat = 0.0; }
	weather(s, COLOR, v_pos, n, px);
	mat3 to_view = mat3(VIEW_MATRIX) * mat3(MODEL_MATRIX); vec3 base = NORMAL;
	if (has_normal) { vec3 t = texture(t_normal, UV).xyz * 2.0 - 1.0; base = normalize(TANGENT * t.x + BINORMAL * t.y + NORMAL * t.z); }
	vec3 bent = normalize(base + to_view * s.lean);
	NORMAL = bent;
	// The engine takes the coat's normal from the mesh. Where a drop stands, the drop itself is therefore drawn in place of the coat: clear water with its own tilt over a darker base.
	if (s.bead > 0.0) { NORMAL = normalize(bent + to_view * s.bead_lean * s.bead); s.coat *= 1.0 - s.bead; s.rough = mix(s.rough, 0.06, s.bead); s.metal *= 1.0 - 0.65 * s.bead; spec = mix(spec, 0.5, s.bead); aniso *= 1.0 - s.bead; }
	s.coat *= 1.0 - 0.45 * s.fuzz;
	if (aniso > 0.0) { vec3 t = to_view * adir; t = normalize(t - NORMAL * dot(t, NORMAL)); TANGENT = t; BINORMAL = cross(NORMAL, t); ANISOTROPY = aniso; }
	// The engine draws every clear coat almost mirror-sharp, whatever its roughness. Satin lacquer and water on grain therefore become a smoother base instead.
	float soft = smoothstep(0.08, 0.20, s.coat_rough) * s.coat; s.rough = mix(s.rough, min(s.rough, max(s.coat_rough, 0.22)), soft * 0.6); s.coat *= 1.0 - smoothstep(0.08, 0.20, s.coat_rough);
	// The engine dims only soft light by occlusion. Reflections in arches, ducts and behind spokes must go dark too, more so when rough.
	float open_ = clamp(pow(facing + s.ao, exp2(-16.0 * s.rough - 1.0)) - 1.0 + s.ao, 0.0, 1.0); open_ = mix(kind == 2 ? 0.30 : 0.04, 1.0, smoothstep(0.0, 0.55, open_));
	// A reflection that points at the car itself (walls of the plate's recess, arches, ducts) meets dark plastic, not the bright horizon beyond the car.
	open_ *= 1.0 - own_body * (kind == 1 ? 0.6 : 0.75) * smoothstep(kind == 1 ? 0.2 : 0.06, kind == 1 ? 0.5 : 0.36, -dot(reflect(-view, n), v_free));
	s.color *= mix(1.0, open_, s.metal); spec *= open_; s.coat *= open_;
	ALBEDO = s.color; ROUGHNESS = clamp(s.rough, 0.03, 1.0); METALLIC = s.metal; SPECULAR = spec; AO = s.ao; AO_LIGHT_AFFECT = 0.15;
	CLEARCOAT = s.coat; CLEARCOAT_ROUGHNESS = kind == 1 ? max(s.coat_rough, coat_soft) : s.coat_rough;
	// The dark webs between the rows of the light bar are thinner than a pixel from the chase camera: lit red like their surroundings, or the bar breaks into dashes.
	if (kind == 0 && v_id == side_id) EMISSION = vec3(1.0, 0.012, 0.010) * side_glow * smoothstep(0.0004, 0.0012, px);
	if (kind == 0 && v_id == black_id && tail_glow > 0.0 && v_pos.z > 0.55) { float x2 = v_pos.x * v_pos.x, v = abs(v_pos.y - 0.781 + 0.012 * x2 + 0.060 * x2 * x2); EMISSION += vec3(1.0, 0.006, 0.012) * tail_glow * (20.0 * exp(-v / 0.005) + 2.5 * exp(-v / 0.02)); }      // the dark panel round the bar is a lens too: the light fades out in it
	if (tail_glow > 0.0 && kind < 2 && v_pos.z > 0.55) {          // the tail bar as a line of light: the bumper that stands out below it catches some of it
		vec3 to = vec3(clamp(v_pos.x, -0.69, 0.69), 0.776, 0.93) - v_pos; to.z -= 0.64 * min(v_pos.x * v_pos.x, 0.48); float d = max(length(to), 0.015); to /= d;
		EMISSION += vec3(1.0, 0.008, 0.02) * tail_glow * s.color * s.ao * 0.3 * pow(max(dot(n, to), 0.0) * max(-to.z, 0.0), 1.5) / (d + 0.03);
	}
	if (kind == 4) EMISSION = vec3(1.0, 0.16, 0.02) * disc_heat * disc_heat * 3.0 * nits;
	if (p992_neon_at.w > 0.004) { vec3 at = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz; EMISSION += s.ao * p992_neon_body(v_nc, v_nd, normalize(mat3(INV_VIEW_MATRIX) * NORMAL), normalize(at - CAMERA_POSITION_WORLD), ALBEDO, s.coat); }      // colour of signs and lit fronts
	}
}
