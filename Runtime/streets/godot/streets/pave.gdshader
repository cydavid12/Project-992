shader_type spatial;
render_mode diffuse_burley;
// Kerbs, pavements, medians, walls of cast concrete of rt/streets' own meshes. UV = (s, across from the kerb), UV2 = (distance to kerb, seed), COLOR = (surface/255, tint 0..1, paint/255, 0)
varying flat vec4 code;
#define SURF int(code.x)
#define KERB_DIST UV2.x
#define PAINT int(code.z)
#define SEED UV2.y
#define KIND 0.
#define HOLE vec2(9., 0.)
#include "pave.gdshaderinc"
void vertex() { wpos = WORLD_POS; wn0 = normalize((MODEL_MATRIX * vec4(NORMAL, 0.)).xyz); code = floor(COLOR * 255. + .5); }
