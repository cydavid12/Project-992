// Far towers, one material for all. UV is metres (along the wall, up). One picture read by day, a second one after dark; the hide map is read per corner, not per pixel.
// Nothing is discarded: a pixel that may be thrown away costs the Mac its hidden-surface step for the whole mesh. No haze here either: the air of the light rig lies over the picture.
// Far away every pattern is its own true mean (levels made from linear light), so nothing sparkles while driving.
shader_type spatial;
render_mode cull_back, specular_disabled, shadows_disabled;
global uniform float p992_night;
global uniform float p992_time;
global uniform float p992_wetness;
global uniform float p992_lit_home;
global uniform float p992_lit_office;
uniform sampler2DArray facade : filter_linear_mipmap_anisotropic, repeat_enable;   // linear colour, alpha = share of glass
uniform sampler2DArray rooms : filter_linear_mipmap_anisotropic, repeat_enable;    // four sets of lit rooms
uniform sampler2D hide_map : filter_nearest, repeat_disable;
uniform vec2 hide_origin = vec2(0.0);
uniform vec3 sun_dir = vec3(0.0, 1.0, 0.0);
varying flat vec3 paint;       // tint of the walls
varying flat vec4 lit;         // how far each set of rooms is on
varying flat vec4 crown;       // light on the top floors: colour, strength
varying flat vec3 coat;        // what the glass throws back, by kind of coating
varying flat vec4 kind;        // picture, height of the top, seed, office
varying vec2 open_sky;         // share of the sky seen, how far the sun stands above the houses opposite (sine)
varying vec2 card;
varying float over;            // metres above the ground
// Kinds of glass, the order of known.py: steel, sea green, bronze, blue, teal, silver, rose gold, black.
const vec3 COATS[8] = { vec3(0.13, 0.18, 0.215), vec3(0.10, 0.185, 0.175), vec3(0.15, 0.13, 0.105), vec3(0.085, 0.185, 0.29), vec3(0.07, 0.21, 0.23), vec3(0.28, 0.33, 0.365), vec3(0.24, 0.15, 0.095), vec3(0.04, 0.05, 0.06) };
// Light on a crown: warm, white, blue, magenta, teal, amber.
const vec3 GELS[6] = { vec3(1.0, 0.72, 0.42), vec3(0.86, 0.94, 1.0), vec3(0.22, 0.45, 1.0), vec3(0.95, 0.14, 0.70), vec3(0.08, 0.85, 0.80), vec3(1.0, 0.52, 0.16) };
vec3 wheel(float t) { return 0.52 + 0.48 * cos(6.28318 * (t + vec3(0.0, 0.33, 0.67))); }     // pink, blue, green, gold, one after the other
float h1(float a, float b) { return fract(sin(a * 12.9898 + b * 78.233) * 43758.5453); }

void vertex() {
	float layer = mod(CUSTOM0.x, 16.0), seed = CUSTOM0.y, night = clamp(p992_night, 0.0, 1.0);
	float tx = floor(CUSTOM0.z / 1024.0); vec2 tile = vec2(tx, CUSTOM0.z - tx * 1024.0) - 512.0;
	ivec2 ih = ivec2(tile - hide_origin), hs = textureSize(hide_map, 0);
	vec4 held = any(lessThan(ih, ivec2(0))) || any(greaterThanEqual(ih, hs)) ? vec4(0.0) : texelFetch(hide_map, ih, 0);      // green: also the towers younger than the map
	float gone = any(lessThan(ih, ivec2(0))) || any(greaterThanEqual(ih, hs)) ? 0.0 : held.r;
	kind = vec4(layer, CUSTOM0.w, seed, layer < 1.5 || (layer > 5.5 && layer < 7.5) ? 1.0 : 0.0);
	int code = int(COLOR.a * 255.0 + 0.5), mood = code % 16; bool young = code > 127; coat = COATS[(code % 128) / 16];
	if (young) gone = held.g; paint = COLOR.rgb * 1.5; lit = vec4(0.0); crown = vec4(0.0); open_sky = vec2(1.0); card = UV; over = VERTEX.y - 1.4;
	vec3 at = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz; float d = length(at), pixel = 2.0 * d / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	if (layer > 13.5) {        // light or mast: a card toward the eye, never thinner than a pixel, so it neither flickers nor crawls
		vec3 side = normalize(cross(at, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz)), rise = normalize(cross(side, at));
		if (layer < 14.5) {
			float k = floor((UV.x + 1.0) / 4.0 + 0.25); card.x = UV.x - 4.0 * k; float s = max(0.35, pixel * 1.15);   // half size
			float beat = k > 0.5 && k < 1.5 ? 0.15 + 0.85 * pow(max(sin(p992_time * 3.1416 + seed), 0.0), 2.0) : 1.0;               // 30 flashes a minute, each house in its own time
			vec3 c = k > 1.5 ? mix(vec3(1.0, 0.62, 0.30), vec3(1.0, 0.86, 0.70), step(0.5, h1(seed, 4.0))) : vec3(1.0, 0.045, 0.02);
			crown = vec4(c, CUSTOM0.w * beat * smoothstep(0.35, 0.8, night) / (s * s * 1.6));                            // strength over its size: cd/m2
			if (night < 0.35) gone = 1.0;
			VERTEX = (INV_VIEW_MATRIX * vec4(at + (side * card.x + rise * card.y) * s, 1.0)).xyz; VERTEX = (inverse(MODEL_MATRIX) * vec4(VERTEX, 1.0)).xyz;
		} else {
			float s = max(CUSTOM0.w * 0.5, pixel * 0.4); if (d > 4500.0) gone = 1.0;
			VERTEX = (inverse(MODEL_MATRIX) * INV_VIEW_MATRIX * vec4(at + side * UV.x * s, 1.0)).xyz; NORMAL = normalize((INV_VIEW_MATRIX * vec4(-at, 0.0)).xyz);
		}
	} else {
		float share = (kind.w > 0.5 ? p992_lit_office : p992_lit_home) * mix(0.45, 1.35, h1(seed, 8.0)) * (h1(seed, 9.0) < 0.12 ? 0.25 : 1.0);
		if (mood == 11) share *= 0.12;          // a building site
		if (layer < 8.5 || layer > 11.5) lit = vec4(smoothstep(0.0, 0.12, share), smoothstep(0.08, 0.32, share), smoothstep(0.26, 0.55, share), smoothstep(0.48, 0.85, share)) * smoothstep(0.02, 0.5, night);
		if (mood > 0 && mood < 7) crown = vec4(GELS[mood - 1], 1.0);
		else if (mood == 7) crown = vec4(1.0, 0.66, 0.34, -0.38); else if (mood == 8) crown = vec4(0.72, 0.86, 1.0, -1.0);
		else if (mood == 9) crown = vec4(pow(wheel(p992_time / 180.0), vec3(1.9)), -0.75); else if (mood == 12) crown = vec4(pow(wheel(p992_time / 240.0 + 0.1), vec3(1.7)), -0.32); else if (mood == 10) crown = vec4(0.10, 0.35, 1.0, 3.0);
		crown.a *= smoothstep(0.2, 0.7, night);
		// Houses opposite, in eight directions from north clockwise, as angles above the horizon.
		float hz[8] = { CUSTOM1.x, CUSTOM1.y, CUSTOM1.z, CUSTOM1.w, CUSTOM2.x, CUSTOM2.y, CUSTOM2.z, CUSTOM2.w }; float see = 0.0, all = 0.0;
		for (int i = 0; i < 8; i++) { float t = float(i) * 0.785398; float w = max(dot(NORMAL.xz, vec2(sin(t), -cos(t))), 0.0); float c = cos(hz[i] * 1.5708); see += w * c * c; all += w; }
		float az = mod(atan(sun_dir.x, -sun_dir.z) / 0.785398 + 8.0, 8.0); int i0 = int(az) % 8; float block = mix(hz[i0], hz[(i0 + 1) % 8], fract(az)) * 1.5708;
		open_sky = vec2(all > 0.01 ? 0.3 + 0.7 * see / all : 0.65,      /* walls opposite give light back */  sun_dir.y - sin(block));
		VERTEX.xz -= NORMAL.xz * 3.0 * gone;                     // while the real street loads, the far copy draws back inside it, then it is gone
	}
	if (gone > 0.985) VERTEX = vec3(0.0, -900.0, 0.0);
}

void fragment() {
	float night = clamp(p992_night, 0.0, 1.0), layer = kind.x;
	SPECULAR = 0.5; METALLIC = 0.0;
	if (layer > 13.5) {
		ROUGHNESS = 0.8; ALBEDO = layer < 14.5 ? vec3(0.02) : vec3(0.32); if (layer < 14.5) EMISSION = crown.rgb * crown.a * smoothstep(1.05, 0.35, length(card)) * 1.6;
	} else {
		vec4 t = texture(facade, vec3(UV / 64.0, layer), 0.8);      // the engine sharpens every picture by the render scale (0.58: 0.8 of a level) and leaves the rest to the upscaler; a grid of windows only crawls
		 float g = t.a, seed = kind.z, up = max(fwidth(over), 0.05);
		vec3 wall = t.rgb * mix(paint, vec3(1.0), g);
		// One storey of plant part of the way up a tall house, a plain band under the roof.
		float belt = kind.y > 120.0 && (layer < 7.5 || layer > 11.5) && h1(seed, 22.0) < 0.3 ? kind.y * mix(0.42, 0.66, h1(seed, 21.0)) : -99.0;
		float dark = (smoothstep(-up, up, over - belt) - smoothstep(-up, up, over - belt - 4.0)) * 0.6, rim = layer < 7.5 || layer > 11.5 ? smoothstep(-up, up, over - kind.y + 1.3) : 0.0;
		wall = mix(mix(wall, vec3(0.085), dark), 0.60 * paint, rim); g *= (1.0 - dark) * (1.0 - rim);
		// Tower glass is coated: it throws back a sixth of the sky, tinted, and lets little out. Colour and metal are chosen so that the mean of wall and glass comes out right.
		vec3 sheen = coat * g * mix(1.0, 0.35, night);      // eyes used to the dark see a night sky in the glass too bright and too blue
		ALBEDO = wall * mix(1.0, 0.78, p992_wetness * (1.0 - g)) + sheen; METALLIC = dot(sheen, vec3(0.34)) / max(dot(ALBEDO, vec3(0.34)), 1e-3);
		ROUGHNESS = mix(0.85, 0.16, g); AO = open_sky.x; AO_LIGHT_AFFECT = 0.0;
		// After dark: rooms by floor and flat, the lamps of the street on the lowest floors, light on the crown.
		if (night > 0.02) {
			vec2 cell = kind.w > 0.5 ? vec2(2.0, 4.0) : vec2(4.0, 3.2); vec4 r = texture(rooms, vec3(UV / (cell * 128.0) + vec2(h1(seed, 31.0), floor(h1(seed, 32.0) * 128.0) / 128.0), kind.w), 1.3) * lit;
			vec3 warm = kind.w > 0.5 ? r.x * vec3(1.0, 0.70, 0.42) + r.y * vec3(1.0, 0.78, 0.52) + r.z * vec3(0.95, 0.80, 0.64) + r.w * vec3(1.0, 0.62, 0.32) : r.x * vec3(1.0, 0.50, 0.18) + r.y * vec3(1.0, 0.42, 0.12) + r.z * vec3(1.0, 0.62, 0.32) + r.w * vec3(0.95, 0.72, 0.50);
			float glass = layer > 11.5 ? 0.62 * g : layer < 1.5 ? 0.35 + 0.65 * g : clamp(g * 1.9, 0.0, 1.0);
			EMISSION = warm * (kind.w > 0.5 ? 42.0 : 66.0) * glass * (1.0 - dark);
			EMISSION += wall * night * vec3(1.0, 0.70, 0.42) * (1.0 + 14.0 * exp(-over / 18.0));      // glow of the lit city, strongest above the street
			if (crown.a > 2.0 * smoothstep(0.2, 0.7, night) + 0.01) {      // lamps in the glass from foot to crown: slow waves of blue, violet and white running up, brightest at the top
				float run = sin(over * 0.055 - p992_time * 0.7 + UV.x * 0.02), top = smoothstep(0.55, 1.0, over / kind.y); vec3 hue = mix(vec3(0.05, 0.25, 1.0), wheel(over / 260.0 - p992_time / 40.0), 0.5 + 0.5 * sin(p992_time * 0.09 + over * 0.012));
				EMISSION += hue * night * (6.0 + 85.0 * top * top) * (0.45 + 0.55 * run * run) * (1.0 - 0.6 * g);
			} else if (crown.a > 0.0) { float from_top = kind.y - over, line = clamp(0.8 / up, 0.0, 1.0) * (1.0 - smoothstep(0.0, 1.2 + up, abs(from_top - 0.6))); EMISSION += crown.rgb * crown.a * (120.0 * line + (wall + 0.05) * 60.0 * exp(-max(from_top, 0.0) / 7.0)); }
			else if (crown.a < 0.0) EMISSION += crown.rgb * -crown.a * (wall + 0.03) * 55.0 * (0.35 + 0.65 * smoothstep(20.0, 45.0, over + 30.0 * step(kind.y, 100.0)));
		}
	}
}

// Sun and moon only (no lamp reaches this far): the sun counts where the houses opposite leave it free; on glass it flashes back.
void light() {
	float nl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0), free = LIGHT_IS_DIRECTIONAL && sun_dir.y > -0.05 ? smoothstep(-0.02, 0.03, open_sky.y) : 1.0;
	vec3 come = LIGHT_COLOR * ATTENUATION * free * nl / PI;
	DIFFUSE_LIGHT += come;
	if (METALLIC > 0.02) {
		vec3 h = normalize(LIGHT + VIEW); float a = ROUGHNESS * ROUGHNESS, nh = clamp(dot(NORMAL, h), 0.0, 1.0), q = nh * nh * (a * a - 1.0) + 1.0, nv = max(abs(dot(NORMAL, VIEW)), 0.05), f = pow(1.0 - clamp(dot(VIEW, h), 0.0, 1.0), 5.0);
		SPECULAR_LIGHT += come * PI * (a * a / (PI * q * q)) * mix(ALBEDO * METALLIC, vec3(1.0), f) / (4.0 * mix(nv * max(nl, 0.05), 1.0, a));
	}
}
