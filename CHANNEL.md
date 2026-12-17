# Arrowhead Protocol: production foundation

## The standard every video meets
1. **Real and checkable.** Every unit, strength, order and time comes from sources, kept with their links.
   Disputed points are shown as disputed. Every run is compared with sourced casualty figures before it goes out.
2. **Behaviour that looks human.** Men hesitate, bunch, waver, give ground, carry the wounded off, straggle,
   rally on the colours. This comes from the engine's rules, the same for every battle, not from hand animation.
3. **Statistics worth showing.** Every casualty is recorded with time, place, cause and who inflicted it. Notable
   moments are ranked so you can choose what to put on screen.
4. **One engine, any battle, any era.** A new battle is a research dossier and a battle file. The rules don't
   change from battle to battle.

## Who does what
| Chat | Owns | Gets from the simulation |
|---|---|---|
| Simulation (this chat) | research dossier, map, battle file, runs, the visuals (GIFs, player), data for the others | - |
| Audio | everything you hear | `onSound(type, x, y)` events, battle phases |
| UI | overlays: clock, loss bars, minimap, live ticker, call-outs, quotes | `stats.json` (format in `export/STATS.md`) |

Shared conventions: positions in metres, x east, y south; time `t` in seconds from the start of the battle file
plus a `clock`. Formats carry a version string; if one changes, the version changes and the other chats are told.

## What each battle package contains (`battles/<name>/`)
- **Research**: `TIMELINE.md` (sourced times and positions), the order of battle with strengths and losses
  (`oob.py`), the disputed points, and the sources with links. Anything not yet sourced is marked PLACEHOLDER.
- **Map**: ground height from official elevation data (e.g. the Wallonia 1 m model for Quatre Bras), ground
  types from period maps, and named places.
- **`battle.py`**: forces from the order of battle; the orders from history at army/corps level (brigades and
  battalions then act by doctrine); camera; `STATS_META` (side names and colours, places, sourced references,
  checks against history).
- **Incident tests**: the battle's famous moments as small scenes run first (Quatre Bras: the 42nd's rally square,
  the 44th's rear rank, the 69th caught in line).

## The pipeline for one episode
1. **Pick the battle**: a reason and two or three incidents worth seeing.
2. **Research dossier**: order of battle, timeline, positions, disputes, all with sources.
3. **Map**: elevation, ground types, places.
4. **Battle file**: forces, historical orders, camera, statistics metadata.
5. **Bench gate**: `python3 -m battlesim.bench.run_bench <tag> 3` must pass. These are standard scenes with sourced
   outcomes (square against cavalry, line struck in the flank, firefights 1815 and 1862, an attack on a wall).
6. **Incident tests**: the famous moments behave as the sources describe, across several random seeds.
7. **Full run**: statistics, casualties and sound events are recorded automatically.
8. **Review**: history checks (run against sourced figures), the highlights list, and the GIF. Then iterate.
9. **Hand-off**: player data and sound events go to the Audio chat; `stats.json` goes to the UI chat; renders
   stay here.
10. **Publish.**

## Engine status (17 Dec 2026)
Done:
- Orders carried by courier and voice.
- What each battalion can see (crops, smoke, ridges, dusk).
- The people layer: fear, morale, mood spreading between men, stragglers, men carrying the wounded, shuffling in
  the ranks.
- Graded battalion states (steady, shaken, wavering, falling back, broken).
- Colonels with character.
- Halting to dress ranks after obstacles, seeking cover, lying down under fire.
- Cavalry against squares, lines and rear ranks faced about.
- Napoleonic formations.
- A behaviour bench with sourced targets.
- Statistics, casualty stream and highlights for every run.

Next:
1. **Artillery in the battle loop**, drawn as rectangles. Every battle needs it.
2. **Quatre Bras**: full battle file from the order of battle and timeline already gathered.
3. **Bloody Lane**: fix the one-sided firefight. The history check shows it: by 10:44 the Union had 1,905
   losses, Confederates 188, against 2,900 and 2,600 for the whole action.
4. **Later**: the WW2 era (weapons, buildings and rubble, squads) for Stalingrad.

## Rules that keep it honest
- Facts come from sources, with links. Tuned numbers are labelled PLACEHOLDER and checked on the bench.
- Disputed history is narrated as disputed (e.g. whether the Prince of Orange's order caused the 69th's loss).
- Quotes on screen come only from real letters and memoirs.
- Simulation results are never presented as historical figures; they are shown next to the sourced ones.
