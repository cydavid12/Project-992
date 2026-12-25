// Wing, rotor, cloth, litter, steam, moths. p and n share a space with hinge and axis.
// wing = (side, span, chord, anim). pose < 0 plays; 0 glide, 1 downstroke, 2 folded upstroke (stills).

void life_spin(inout vec3 p, inout vec3 n, vec3 hinge, vec3 axis, float ang) {
	float len = length(axis);
	if (len < 1e-4 || abs(ang) < 1e-4) return;
	vec3 ax = axis / len;
	float c = cos(ang); float s = sin(ang);
	vec3 d = p - hinge;
	p = hinge + d * c + cross(ax, d) * s + ax * dot(ax, d) * (1.0 - c);
	n = n * c + cross(ax, n) * s + ax * dot(ax, n) * (1.0 - c);
}

void life_move(inout vec3 p, inout vec3 n, vec3 hinge, vec3 axis, vec4 wing, float phase, float pose, vec2 wind, inout float fade) {
	float anim = wing.w;
	float side = wing.x;
	float span = clamp(wing.y, 0.0, 1.0);
	if (anim < 0.5) return;
	if (anim < 3.5) {
		// 1 gull, 2 pelican, 3 frigate. A short flap, then a glide; the hand folds on the upstroke.
		float hz = anim < 1.5 ? 3.05 : (anim < 2.5 ? 1.85 : 1.35);
		float amp = anim < 1.5 ? 0.95 : (anim < 2.5 ? 1.15 : 0.40);
		float dih = anim < 1.5 ? 0.18 : (anim < 2.5 ? 0.30 : 0.05);
		float duty = anim < 2.5 ? 0.24 : 0.08;
		float rate = anim < 1.5 ? 0.16 : (anim < 2.5 ? 0.10 : 0.06);
		float gate = 1.0 - smoothstep(duty, duty + 0.11, fract(TIME * rate + phase));
		float stroke = sin(TIME * hz + phase);
		if (pose >= 0.0) {
			float mode = floor(pose + 0.5);
			gate = mode < 0.5 ? 0.0 : 1.0;
			stroke = mode < 0.5 ? 0.0 : (mode < 1.5 ? -0.9 : 0.92);
		}
		float ang = mix(dih, stroke * amp * (0.22 + 0.78 * span), gate) * side;
		ang += smoothstep(0.15, 0.95, stroke) * smoothstep(0.40, 0.88, span) * gate * 0.7 * side;
		p += normalize(axis + vec3(1e-5)) * span * span * max(stroke, 0.0) * gate * 0.07;
		life_spin(p, n, hinge, axis, ang);
		return;
	}
	if (anim < 4.45) {
		float stroke = sin(TIME * 6.2 + phase);
		if (pose >= 0.0) {
			float mode = floor(pose + 0.5);
			stroke = mode < 0.5 ? 0.0 : (mode < 1.5 ? -0.85 : 0.9);
		}
		life_spin(p, n, hinge, axis, stroke * (0.32 + 1.05 * span) * side);
		return;
	}
	if (anim < 4.95) {
		// Folded, the way a pigeon stands. The axis points along the tail.
		p += normalize(axis + vec3(1e-5)) * span * 0.16;
		life_spin(p, n, hinge, axis, side * (1.0 + 0.45 * span));
		return;
	}
	if (anim < 5.5) {
		life_spin(p, n, hinge, axis, pose >= 0.0 ? 0.6 : TIME * 28.0 + phase);
		return;
	}
	if (anim < 6.25) {
		float a = sin(TIME * 1.35 + phase);
		life_spin(p, n, hinge, axis, a * 0.4 * side);
		p.y += a * 0.16 * (0.4 + span);
		return;
	}
	if (anim < 6.75) {
		vec3 sway = normalize(cross(normalize(axis + vec3(1e-5)), vec3(0.0, 1.0, 0.0)) + vec3(1e-4, 0.0, 0.0));
		p += sway * sin(TIME * 1.7 + span * 7.5 + phase) * 0.28 * span;
		p.y -= span * span * 0.12;
		return;
	}
	if (anim < 7.5) {
		vec2 w = length(wind) > 0.25 ? wind : vec2(2.6, 0.7);
		float a = TIME * (1.5 + fract(phase * 1.7)) + span * 3.0;
		p += vec3(w.x, 0.12 * sin(a * 0.7), w.y) * (0.18 * sin(a));
		life_spin(p, n, hinge, axis, a);
		return;
	}
	if (anim < 8.5) {
		float rise = fract(TIME * 0.16 + phase + span);
		p += vec3(sin(TIME * 0.6 + phase) * rise * 0.16, rise * 2.5, cos(TIME * 0.45 + phase) * rise * 0.1);
		fade = (1.0 - smoothstep(0.55, 1.0, rise)) * (0.45 + 0.55 * (1.0 - span));
		return;
	}
	float a = TIME * (2.4 + span * 1.6) + phase;
	float rad = 0.18 + span * 0.7;
	p += vec3(cos(a) * rad, sin(a * 2.0) * 0.06, sin(a * 0.85) * rad);
}
