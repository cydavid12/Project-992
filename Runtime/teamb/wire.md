# wire: nothing drives through anything
SOLIDS.md in Runtime/director says how it works. READY: see the last commit of fin/wire that names it.

**Kept from the earlier hand-in:** the swept boxes, crumple value, shake value, parked cars as boxes.
**Thrown out, why**
- Street solids were read from the MultiMeshes and bridge meshes when a tile entered: a read back from the graphics chip, a stall each time. Now `pack.gd` writes them into the tile.
- The lane corridor (up to 2400 pieces) was built again every 18 m, in one picture. Now lanes are asked for per 64 m block, once.
- Every trunk was checked and queued in one picture; now 300 microseconds per picture, nearest tile first.
- Solids that had left kept their number: tables grew all night. Now reused.
- Heights were ignored: trees under a bridge blocked it, and would have been removed. Now compared.
- Trunk radius was guessed from the height (a 12 m royal palm 27 cm, live oak 39 cm); now that of the built plant.
- A hit post was replaced by two grey cylinders for 8 s and then vanished; now the real post leans and stays so.
- The shake was sent to the renderer in every picture and parking gently would have thrown glass; both fixed.
- The smoothstep of the crumple shader had swapped limits (undefined in Metal); rewritten, wheels no longer bend.

**New:** house walls near roads, scanned hydrants, benches and planters, recorded crashes keep clear of trunks and posts.

**Cost**
- GPU, nothing hit: 0 texture reads, 0 passes, 0 triangles, 0 draw calls. One comparison per plant vertex, one per traffic-car vertex.
- GPU after a hit: 1 or 2 particle clouds of 8 to 52 small quads for 1 to 3 s. A leaning post draws what it drew before; the first touch of its MultiMesh copies that batch once (one short stall, only at a hit).
- Processor, own CPU time on this shared machine: a solid enters in 4 us, 7.5 us with the lane check; never more than about 0.3 ms per picture while a tile enters, a few comparisons otherwise. Sweeping 60 cars: 0.19 ms (test, quickest of 40, machine overloaded); in the drive only the 0 to 5 cars that change lane or park are swept.

**Files of others touched:** nature_field.gd, nature_world.gd, nature_lib.gd, 4 plant shaders; pack.gd (one line); events.gd (`_blocked`); parked.gd, cast.gd; traffic shaders and traffic.gd.
**Needs:** the city has to be PACKED with this pack.gd (not rebuilt); otherwise only trees and parked cars are solid.
