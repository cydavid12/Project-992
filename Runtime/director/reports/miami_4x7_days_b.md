# miami_4x7_days_b

| |miami|miami|miami|miami|
|---|---|---|---|---|
|simulated hours|16.8|16.8|16.8|16.8|
|real minutes|36.2|37.3|36.4|37.8|
|km driven|404|386|392|406|
|Porsche touching a vehicle|0|0|0|0|
|Porsche over red|0|0|0|0|
|other cars over red|0|1|1|0|
|other vehicles touching (pairs)|4|1|2|3|
| of these, drawn at too little height above each other (city)|1|0|1|2|
|inside the camera's reach (250 m ahead, 60 m behind): driving|0|0|0|0|
|inside the camera's reach: too little height|0|0|0|0|
|cars appearing within 250 m|0|0|0|0|
|last safeguard stepped in|0|0|0|0|
|a vehicle in the camera's space: times|21|19|27|19|
|the same, seconds: Porsche standing / driving|0 / 21|0 / 18|0 / 22|0 / 19|
|nearer than 11 m (high ones 14 m) behind it: times|35|24|20|26|
|the same, seconds: standing / driving|913 / 55|684 / 44|607 / 20|690 / 55|
|car into people on a crossing|0|0|0|0|
|Porsche braking over 4.5 m/s2|0|1|0|1|
|hardest braking m/s2|3.8|6.1|4.0|8.5|
|Porsche longest stand s|121|230|95|111|
|Porsche stood 4 min|0|0|0|0|
|others stood 4 min|0|0|0|0|
|cars appearing in view|0|0|0|0|
|cars vanishing in view|0|1|0|0|
|routes without a way|0|0|0|0|
|weather steps not allowed|0|0|0|0|
|rain or snow from open sky s|0|0|0|0|
|snow above 4 C s|0|0|0|0|
|weather jumps|0|0|0|0|
|1 km stretches driven|4968|4761|4833|4954|
|same stretch again, same visit %|44.4|42.5|41.9|44.8|
|same stretch as the day before %|37.2|35.8|35.8|33.6|
|different stretches %|12.7|15.0|14.6|13.6|
|script memory first, last MB|62, 65|62, 66|62, 65|62, 65|

Events in 67 h: common 1175 (62 %), uncommon 613 (33 %), rare 92 (5 %), legendary 4 (0 %); 20 different ones of 132; one per 128 s. Most frequent: aircraft_lights 267, bird_flock 264, recovery_truck 247, seaplane 228, lowrider 151.

Weather, share of time: miami: clear 45 %, broken-cloud 29 %, overcast 26 %; miami: clear 51 %, rain 32 %, broken-cloud 17 %; miami: clear 49 %, rain 22 %, broken-cloud 21 %, overcast 8 %; miami: broken-cloud 58 %, clear 26 %, overcast 15 %, rain 1 %

New traffic version (`traffic=next`), commit 2c35f7c, seeds 140 to 143, Miami on the measured bridge heights. It contains the fix for the rare red light (see `../HANDOVER.md`). Contacts and red lights are measured by the test itself.
Not the final proof: two brakes over 4.5 m/s2 (6.1 and 8.5). Cause found: a long vehicle ahead braked hard because of the Porsche that had just moved in behind it. A correction is written (`../next_untested.patch`) but not tested.

Before (seeds 62 to 65, 67 h, old version): 121 pairs touching, 60 of them roads drawn at too little height; within the camera's reach 19 and 29; 26 cars appearing in view, 5 within 250 m; 14 brakes over 4.5 m/s2, worst 9.5; 17 safeguard steps; 2 stands over 4 minutes. Those runs used the old road heights, so the drop in pairs at too little height is partly the new bridges.
Camera space before (default version, seed 112, 16.8 h, new heights): 203 times, 5,162 s standing and 655 s driving; nearer than 11 or 14 m: 327 times, 5,379 s and 1,625 s.
Earlier rounds of the new version: seeds 120 to 123 failed (one stand of 29 minutes, 2 hard brakes); seeds 130 to 133 clean (0 contacts, red lights, hard brakes, safeguard steps; 13 pairs, 3 within the camera's reach; longest stand 230 s), but run before the red light fix.
"In the camera's space": a vehicle within a box 2.0 m long, 1.6 m wide and 2.2 m high round the camera, 6.6 m behind the middle of the Porsche.
