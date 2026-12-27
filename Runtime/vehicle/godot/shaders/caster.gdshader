shader_type spatial;
render_mode cull_disabled;
// Shadow caster of every car, person on a bike and wreck (shade.gd). One shader for all: a shader of its own for each kind of car had the graphics chip build new programs whenever a new kind came.
#include "res://vehicle/shaders/crush.gdshaderinc"
uniform float inset = 0.01;
void vertex() { damage(VERTEX, NORMAL, 0.0, vec2(0.0)); VERTEX -= NORMAL * inset; }
