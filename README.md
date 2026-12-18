# battlesim: a battle engine for many-soldier historical battles

One engine; many battles. A battle is a data package (map, armies with their full chain of command, the
historical top-level orders, weather). How a period fought lives in an era profile. Everything else is shared.

```
battlesim/
  core/        crowd movement (C), terrain, weather and light, smoke, geometry
  command/     chain of command, orders, couriers, reports, succession; doctrine per era
  eras/        era profiles: drill, weapons, morale, command timings (musket_1860s built; ww2_1942 outlined)
  sim/         world loop, regiment behaviour and combat per era, runner with checkpoints
  render/      time-lapse GIF renderer (triangles / dots, posture, officers, smoke, captions from the command log)
  battles/     one folder per battle: battle.py (spec) + map data
```

## How a battle runs
1. **Historical orders** from the battle file are issued at their times (only army/corps level; each with a source).
2. **Command**: an order travels from the issuer's commander to the receiver's commander - by voice when close,
   otherwise by a mounted courier who rides across the map and can be shot (order lost, re-sent later). The
   receiver needs staff time before acting. Some orders can be misunderstood (e.g. "throw back the flank" heard
   as "withdraw"). Commanders know only what they see and what reports have reached them. When a commander
   falls, the next officer takes over after a delay and the unit's morale drops.
3. **Doctrine** (per era) turns orders into orders for the level below: a division attacks in successive brigade
   lines and sends the next line in when the front one reports itself spent; a brigade places its regiments side
   by side across the objective; a supporting division feeds brigades into the thinnest stretch of the line.
4. **Regiment behaviour** (per era) carries out the task: march in column, deploy into line, skirmishers out,
   halt where the enemy can be seen, keep firing lanes clear, close up on the colors, follow the ground, kneel to
   fire, wait lying down in support, retire behind the ridge into reserve, rout, rally on the colors behind cover,
   charge a wavering enemy, bend a threatened flank back, and (colonels with initiative) move onto an enemy flank.
5. **Terrain and weather** shape all of it: slope (Tobler), ground type (speed, cover, concealment, formation
   disruption; rain turns fields to mud), sight lines over the real ground (lidar), fog/haze/dusk/night visibility
   from the sun's position, wind carrying the smoke, heat speeding fatigue.
6. **Combat**: aimed fire with era weapon tables, sight and smoke, no firing through friends, posture and cover,
   near-miss suppression, wounds (killed / incapacitated / knocked out / walking wounded), surrender.

## Writing a new battle
`battles/<name>/battle.py` defines `spec()` returning:
- `map`: window (x0,y0,x1,y1 m), `H` height grid (1 m), `G` ground-class grid (ids in core/terrain.py),
  building polygons, background image for rendering.
- `weather`: lat, lon, date, keyframes (`fog_vis`, `rain`, `cloud`, `wind`, `temp_c`), initial ground wetness, snow.
- `forces`: one list per side of nested units: army/corps -> division -> brigade -> regiment, each with id, name,
  commander, optional traits (aggression, initiative, competence); regiments with strength, position, facing,
  experience, weapons mix, rounds, starting formation.
- `orders`: historical top-level orders `{t, kind, to, objective, target, params, note, source}`.
- `rear`, `fire_intensity`, `camera`.

Values marked PLACEHOLDER in the code are estimates awaiting a source.

## Status (Dec 2026)
- Built: musket era (1860s), Bloody Lane battle package.
- Next: artillery batteries and cavalry; Napoleonic profile (Waterloo); WWII profile (squads, fire-and-movement,
  machine guns, buildings, vehicles, radio/telephone command) for Stalingrad.

## Building the crowd core
`gcc -O3 -shared -fPIC -o core/libcrowd.so core/core.c -lm` (no -march=native, so the library runs on any x86-64).
