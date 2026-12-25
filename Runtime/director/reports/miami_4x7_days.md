# miami_4x7_days

| |miami|miami|miami|miami|
|---|---|---|---|---|
|simulated hours|16.8|16.8|16.8|16.8|
|real minutes|25.7|26.5|26.1|26.3|
|km driven|398|402|392|402|
|Porsche touching a vehicle|0|0|0|0|
|Porsche over red|0|0|0|0|
|other cars over red|1|0|0|0|
|other vehicles touching (pairs)|27|37|30|27|
|car into people on a crossing|0|0|0|0|
|Porsche braking over 4.5 m/s2|1|4|5|4|
|hardest braking m/s2|6.0|9.2|9.5|8.4|
|Porsche longest stand s|102|404|230|486|
|Porsche stood 4 min|0|1|0|1|
|others stood 4 min|0|1|0|1|
|cars appearing in view|5|7|7|7|
|cars vanishing in view|0|0|0|0|
|routes without a way|0|0|0|0|
|weather steps not allowed|0|0|0|0|
|rain or snow from open sky s|0|0|0|0|
|snow above 4 C s|0|0|0|0|
|weather jumps|0|0|0|0|
|1 km stretches driven|4861|4927|4833|4966|
|same stretch again, same visit %|44.2|45.2|43.6|43.5|
|same stretch as the day before %|33.9|35.9|35.1|34.3|
|different stretches %|14.4|12.5|15.2|14.6|
|script memory first, last MB|61, 61|61, 61|61, 61|61, 61|

Events in 67 h: common 1224 (64 %), uncommon 594 (31 %), rare 97 (5 %), legendary 4 (0 %); 21 different ones of 132; one per 126 s. Most frequent: aircraft_lights 263, bird_flock 263, seaplane 252, recovery_truck 239, police_passes_on_call 153.

Weather, share of time: miami: broken-cloud 35 %, overcast 28 %, clear 17 %, heavy-rain 9 %, mist 7 %, rain 4 %; miami: broken-cloud 52 %, clear 42 %, overcast 6 %; miami: clear 44 %, broken-cloud 29 %, overcast 19 %, rain 8 %; miami: broken-cloud 50 %, overcast 30 %, clear 21 %

Four times seven days of Miami's 144 minutes, seeds 62 to 65, starting 25 December, code f6fc590. Contacts and red lights are measured by the test itself, not taken from the simulation.
The last check before a touch (`_never_touch`) had to step in 17 times; without it some of these might have been contacts. It stops a car at once, which can look like a jolt.
Both long stands (404 s and 486 s) were in the queue at the same light: SE 2nd Avenue, km 10.8, where the drive's lane crosses its neighbour's.
