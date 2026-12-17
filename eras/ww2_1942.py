"""Era profile: Second World War infantry, 1942 (e.g. Stalingrad).  NOT YET BUILT - structure only.

The engine core (terrain, weather, command, crowd movement, combat loop) is shared. What changes for this era:
- LEVELS: army, corps, division, regiment, battalion, company, platoon, squad (squads of ~10, fireteams around an LMG).
- Formations: no shoulder-to-shoulder lines; squads move in bounds from cover to cover, one element firing while
  another moves (fire and movement). Behaviour module: sim/behavior_ww2.py (to write).
- Weapons: bolt-action rifles, SMGs, LMG/MMG with beaten zones and suppression as the main effect, grenades at
  close range, mortars and artillery as area fire, tanks and anti-tank guns as vehicles (vehicle module to write).
- Buildings: fought inside, floor by floor (terrain buildings become multi-level cells; rubble ground class 15).
- Command: radio and field telephone as well as runners (delays much shorter, but links can be cut).
- Weather: winter cold and snow (ground class 16, fatigue model), short daylight, night fighting.
Fill each value below from sources before use.
"""
NAME='ww2_1942'
LEVELS=['army','corps','division','regiment','battalion','company','platoon','squad']
BUILT=False
