export const meta = {
  name: 'p992-car-teardown',
  description: 'Measure 32 Porsche GT3 RS features from official photos, blind re-measure each, reconcile into build specs',
  phases: [
    { title: 'Measure', detail: 'one agent per car feature' },
    { title: 'Re-measure', detail: 'independent blind measurement and reconciliation' },
    { title: 'Coherence', detail: 'cross-feature consistency per view' },
  ],
}
const F = [
  ['side-silhouette','full side outline (roof, bonnet, tail, sill) as 60+ ordered [y,z] points at the centreline, perspective-corrected','direct_side,_BKOS0035'],
  ['rear-silhouette','rear outline: haunch, cabin taper, roof as ordered [x,z] points','direct_back,_BKOS0298'],
  ['front-silhouette','front outline: fenders, cabin, roof as ordered [x,z] points','direkte_front'],
  ['plan-view','estimated top-view outline and half-width along y (nose curvature, door tuck, haunch bulge)','4_front_high,3-4_front_low,3-4tel_Heck'],
  ['nose-bumper','nose shape, bumper apertures, lower black frame, bumper shut lines','direkte_front,3-4_front_low'],
  ['front-lid-nostrils','front lid outline and the two radiator outlets: outline, depth, inner vanes','4_front_high,direkte_front'],
  ['headlamps','headlamp outline, tilt, plane, bezel and internal module layout','3-4_front_low,4_front_high,direkte_front'],
  ['front-fender-louvres','louvre slots on top of the front fender: count, outline, angle, depth','direct_side,_AKOS5082'],
  ['front-arch-blades','blades ahead of and behind the front wheel and the cut-back fender','Blinker,_AKOS5082,direct_side'],
  ['doors','door shut lines, handle, window sill crease, rocker','direct_side'],
  ['greenhouse','side glass, quarter glass, pillars, windscreen rake, rear screen outline','direct_side,direct_back,direkte_front'],
  ['roof','roof double-bubble recess and roof fins: outline, height, position','Dachfinne,4_front_high,direct_side'],
  ['rear-haunch-intake','rear haunch surface and the side intake opening: outline, depth, lip','direct_side,_AKOS5087,3-4tel_Heck'],
  ['engine-lid-ducktail','engine lid, ducktail lip, intake grille area under the rear window','direct_back,_AKOS5287,3-4tel_Heck'],
  ['light-strip','rear light strip: outline, thickness, clusters, recess, PORSCHE letter sizes and spacing','_AKOS5287,direct_back'],
  ['rear-bumper','painted rear bumper lower edge, black valance, plate recess, reflectors','direct_back,Abgasanlage'],
  ['diffuser-exhaust','diffuser strakes (count, spacing, shape), twin tip diameter, spacing, surround','Abgasanlage,direct_back'],
  ['rear-arch-blades','rear arch cut-out, side blades and visible tyre behind the wheel','direct_side,3-4tel_Heck,direct_back'],
  ['wing-main','main wing element: span, chord, section, camber, height, sweep and centre dip','_AKOS5487,_AKOS5335,direct_back'],
  ['wing-flap','upper movable blade: chord, gap, overlap, hinge positions, actuators','_AKOS5335,_AKOS5487,direct_back'],
  ['swan-necks','swan-neck supports: side profile, thickness, x positions, foot location, double-leg geometry','_AKOS5487,direct_side,_AKOS5087'],
  ['end-plates','wing end plate outline, curvature, thickness, relation to wing','direct_side,_AKOS5487,_AKOS5335'],
  ['front-wheel','front wheel: spoke count, fork radius, widths, concavity, lip, centre lock','_AKOS5082,Blinker,direct_side'],
  ['rear-wheel','rear wheel: spoke count, fork radius, widths, concavity, lip, centre lock','_AKOS5087,direct_side'],
  ['tyres','tyre outline, sidewall height, shoulder radius, tread pattern, arch clearance','_AKOS5082,_AKOS5087,direct_side'],
  ['brakes','rotor diameter visible, drilling pattern, caliper size and clock position front and rear','_AKOS5082,_AKOS5087,direct_side'],
  ['splitter-skirts','front splitter profile and side skirts','direct_side,3-4_front_low,_AKOS5082'],
  ['side-graphic','GT3 RS side graphic: band extents and full letter outlines as polygons, knock-out logic','direct_side,_AKOS5082,_AKOS5087'],
  ['rear-badge-plate','rear GT3 RS badge outlines, plate size and position','direct_back,_AKOS5287'],
  ['mirrors','mirror cap outline from three views, stalk, glass, position','direct_side,direkte_front,direct_back'],
  ['cabin-visible','what is visible through each window: cage, seats, deck, wheel positions','direct_back,direkte_front,direct_side'],
  ['material-response','how paint, satin black, carbon, glass, rubber respond to light in the photos: highlight width, contrast, luminance ratios sampled in pixels','direct_side,3-4_front_low,_AKOS5287,Dachfinne'],
]
const RULES = `Project 992, root /home/user/project-992. Read Shared/CONTRACT.md first (coordinates, datum, photo location, solved side camera; other cameras are in Shared/ref_cameras.json if it exists by now).
You are a measurer, not a builder. NEVER run Blender, never edit existing files, never use git, never write outside your one named output file and your scratch folder. The photos are reference only: do not copy them into the repo.
Crop photos at full resolution (python3 with PIL/numpy/scipy is installed) and look at the crops. Extract edges numerically where possible. Correct for perspective depth: state the x (or y) plane assumed for each point. Give metres in car coordinates and an uncertainty for each value. Measurements beat memory; mark anything inferred as inferred. The photo car has red wheels and graphics; ours are black.`
const S1 = { type:'object', required:['file','key_dimensions','uncertain'], properties:{ file:{type:'string'}, key_dimensions:{type:'array',items:{type:'object',required:['name','value','unc_mm'],properties:{name:{type:'string'},value:{type:'string'},unc_mm:{type:'number'}}}}, uncertain:{type:'array',items:{type:'string'}} } }
const S2 = { type:'object', required:['file','max_disagreement_mm','corrected','open_questions'], properties:{ file:{type:'string'}, max_disagreement_mm:{type:'number'}, corrected:{type:'array',items:{type:'string'}}, open_questions:{type:'array',items:{type:'string'}} } }
const specs = await pipeline(F,
  ([id, what, photos]) => agent(`${RULES}
Feature: ${id}. Measure: ${what}. Main photos (filename prefixes): ${photos}.
Write Shared/measure/${id}.json with: feature, points/curves/dimensions in car coordinates with uncertainties, photo and pixel evidence for each, construction notes for a modeller (surface character, edge radii, depth), and 6-12 concrete visual acceptance checks that would expose a fake-looking version.`, { label: `measure:${id}`, phase: 'Measure', schema: S1 }),
  (m, [id, what, photos]) => agent(`${RULES}
Independently re-measure feature ${id}: ${what}. Photos: ${photos}. FIRST take your own measurements of the key dimensions named here without opening the existing file: ${m ? m.key_dimensions.map(k => k.name).join('; ') : 'choose the 8 most important'}. THEN open Shared/measure/${id}.json (create it if missing), compare, project its points back onto the photo crop to see whether they land on the real edges, and correct the file in place where the evidence shows it is wrong. This file is yours to edit. Add a "verification" block with both values and the disagreement in mm. Keep honest uncertainties; the JSON must parse.`, { label: `verify:${id}`, phase: 'Re-measure', schema: S2 }).then(v => ({ id, measured: m, verified: v })))
const ok = specs.filter(Boolean)
log(`${ok.filter(s => s.verified).length}/${F.length} features measured and re-checked`)
phase('Coherence')
const VIEWS = [
  ['side', 'side-silhouette, doors, greenhouse, roof, louvres, blades, haunch intake, wing parts, end plates, wheels, skirts, side graphic: do they join and align along y and z'],
  ['rear', 'rear-silhouette, light strip, engine lid, bumper, diffuser, wing, end plates, plate, cabin: do they join and align in x and z'],
  ['front-plan', 'front-silhouette, plan-view, nose, lid, headlamps, splitter, mirrors, front blades: do they join and align in x, y and z'],
]
const coherence = await parallel(VIEWS.map(([v, scope]) => () => agent(`${RULES}
All files in Shared/measure/ are now measured and re-checked. Check coherence for the ${v} view: ${scope}. Also compare with the overall datum (length 4.572, width 1.900, height 1.322, wheelbase 2.457). Load the numbers in Python and test shared boundaries for gaps and contradictions. Do not edit the feature files. Write Shared/measure/_coherence_${v}.json listing each conflict, the files involved, size in mm, and the value builders should use with the reason.`, { label: `coherence:${v}`, phase: 'Coherence', schema: { type:'object', required:['conflicts','summary'], properties:{ conflicts:{type:'array',items:{type:'string'}}, summary:{type:'string'} } } })))
return { features: ok.map(s => ({ id: s.id, verify: s.verified })), missing: F.map(f => f[0]).filter(id => !ok.some(s => s.id === id && s.verified)), coherence }