shader_type spatial;
render_mode cull_back, diffuse_burley;
// Outside a change of level: no discard, so the graphics chip can drop hidden parts before shading them.
#define N_SOLID
#include "nature.gdshaderinc"
#include "bark_body.gdshaderinc"
