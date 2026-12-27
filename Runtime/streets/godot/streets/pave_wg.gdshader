shader_type spatial;
render_mode diffuse_burley;
// The same surfaces on the meshes of rt/worldgen: one material per surface. Pavement: UV2 = (distance to the kerb, 1) in the row beside it with UV = (along, across), (9 or 0, 0) with UV in the street grid elsewhere.
// Kerb and gutter: UV = (along, across), UV2 = (metres from the middle of a street drain, 9 none, 20 inside it; height of the kerb as a share of the full one, 0 not known, 3 a tactile plate on a ramp). A kerb with a blue vertex colour under 0.5 is painted yellow.
uniform int surface = 1;
#define SURF (surface == 0 && UV2.y > 2.5 ? 3 : surface)
#define KERB_DIST (surface == 1 && UV2.y > .5 ? UV2.x : 9.)
#define PAINT (COLOR.b < .5 ? 1 : 0)
#define SEED 0.
#define KIND (surface == 1 ? step(.5, UV2.y) : 0.)
#define HOLE (surface == 0 || surface == 6 ? UV2 : vec2(9., 0.))
#define FINE (surface == 1 ? step(COLOR.g, .5) : 0.)      // pale, scrubbed slabs of a rich street (district file: "plazas"): a green vertex colour under 0.5
#include "pave.gdshaderinc"
void vertex() { wpos = WORLD_POS; wn0 = normalize((MODEL_MATRIX * vec4(NORMAL, 0.)).xyz); }
