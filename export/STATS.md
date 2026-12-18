# Battle statistics file (`stats.json`, format `arrowhead-stats/2`)

Made by the simulation chat for the UI / live-statistics chat.

**Every run records statistics automatically**, from the first second to the last. When a run finishes (or stops
to save), `stats.json` and `stats_sides.csv` are written next to it. The format stays the same from battle to battle;
if it ever has to change, the `format` string changes and this document says how.

Positions are in **metres, x east, y south**. This is the same frame as the battle player and the audio events
(`onSound(type, x, y)`). `t` is seconds since the start of the battle file, and `clock` is local time `HH:MM:SS`.

**All counts are simulation results, not history.** Sourced historical figures are kept separately in
`references`, each with its source and URL.

## Top level
| key | what |
|---|---|
| `format` | `"arrowhead-stats/2"` |
| `battle` | `name`, `date` (YYYY-MM-DD), `start`/`end` (scenario clock), `era`, `sides` (2 entries: `name`, `colour`), `window` ([x0,y0,x1,y1] metres) |
| `places` | named places on the map: `name`, `x`, `y` |
| `references` | sourced figures: `what`, `value`, `source`, `url` |
| `notes` | caveats about this run (read these) |
| `units` | order of battle: `id`, `code`, `name`, `level` (army…regiment), `side`, `parent`, `commander`, `arm`, `strength` |
| `frames` | time series every `step_s` seconds (default 5; the run records every second) |
| `casualties` | **every casualty as it happened** (live ticker), columns in `casualty_fields` |
| `wounds` | the wound of each casualty that is a wound (where, which side, what hit him, how bad, a description, a projected outcome); `casualties[].wound` indexes it |
| `civilians` | townspeople and farm families (drawn gray): `total`, end `states` (calm, going to shelter, fleeing, in the cellar, killed), `killed` (t, x, y), and `series` over time (`series_fields`) - only when the battle has civilians |
| `wound_summary` | per side: wounds by body region, part, weapon and side of the body; limbs lost in action; projected amputations and deaths of wounds |
| `events` | what happened, when and where (orders, charges, breaks, colours, commanders…) |
| `highlights` | ranked notable moments to choose call-outs from |
| `checks` | the run compared with sourced figures (see below) |
| `camera` | scripted camera keys: `t`, `x`, `y`, `view_m` |

## Unit codes and man IDs
Every unit has a `code`: side letter, then corps, division, brigade, regiment, biggest to smallest, joined by `-`
(`U2-3-1-4` = Union, II Corps, 3rd Division, 1st Brigade, 4th regiment). Letters: U Union, C Confederate; at Quatre
Bras A Anglo-allied, F French. A number is the unit's historical designation where it had one, otherwise its place
in the order of battle; 0 = that level did not exist or had no number (the Confederate wings at Antietam were not
numbered corps). Headquarters codes stop at their own level (`U2-3` is French's division).
Every man has a unique ID built on his unit's code. Regiment `U2-3-1-4`:
| ID | who |
|---|---|
| `U2-3-1-4-037` | a man in the ranks (001, 002 …) |
| `U2-3-1-4-O1` | the colonel; `O2`, `O3` lieutenant-colonel and major; a captain who takes over the regiment keeps his company ID |
| `U2-3-1-4-A1` | captain of A company (companies lettered from the right, no J); `A2` … its lieutenants |
| `U2-3-1-4-AS1` | a sergeant of A company (file closer) |
| `U2-3-1-4-F1` | a colour bearer |
| `U2-3-R1` | a rider (aide/courier) of the division HQ; `U2-3-O1` the division commander |
| `U2-3-1-4-M1` | a musician (drummer, fifer, bugler, cornet, trumpeter, piper) |
| `U2-3-1-4-B1` | a bandsman (British 1815: works as a stretcher-bearer) |
| `U2-3-1-4-P1` | a pioneer (sapper in a French regiment) |
| `U2-3-1-4-G1` | colour guard (Civil War corporals, British colour sergeants, French 2nd/3rd eagle-bearers) |
| `U2-3-1-4-D1` | the surgeon; `D2` … assistant surgeons, hospital steward |
| `U1-0-0-2-V1` | a driver of one of a battery's limbers or caissons |
`men.json` (written next to `stats.json`, format `arrowhead-men/2`) lists every man in simulation order,
`[id, side, unit index, role, subrole]` with the name lists `roles` and `subroles`, so a position index from the
player can be turned into an ID and a job (`drummer`, `surgeon`, `driver` …). `casualties[]` rows carry the ID in the `man` column.

## `casualties[]` (one row per man, the moment it happens)
Columns (`casualty_fields`): `t`, `unit` (index into `units`), `kind`, `cause`, `x`, `y`, `by_unit` (index of the
unit that inflicted it, -1 if unknown), `side`, `role`, `man` (the man's ID), `wound` (index into `wounds`, -1 for
captured, recovered, unhorsed and evacuated rows).
- `kind` indexes `casualty_kinds`: killed, incapacitated (down, can't walk), stunned (gets up again), wounded
  (walking wounded), captured, died of wounds, recovered (a stunned man back on his feet), unhorsed (his horse was
  hit; the man is unhurt and, if a trooper, walks back out of the fight), evacuated (a wounded man has reached his
  regiment's dressing station - not a new casualty, so leave it out of loss totals).
- `cause` indexes `causes`: unknown, musket, rifle, lance, sabre, bayonet, roundshot, shell, canister, bled, trampled, sword (a point thrust; sabre = a cut)
  (bled out) and trampled. Artillery causes appear once guns are in the battle.
- `role` indexes `roles`: private, officer (field and company officers), courier, colour bearer, sergeant,
  musician, surgeon, stretcher-bearer, driver, pioneer, signalman (colour guard corporals count as sergeant; their
  job is in `men.json` `subrole`). Gunners are privates of a battery unit.
  "Officers down" for a call-out: rows with role officer; the ID says which (`-O1` the colonel, `-A1` a captain).

## `wounds[]` (one row per wound; `casualties[].wound` points here)
Columns (`wound_fields`): `part`, `side` (0 left, 1 right, -1 none), `weapon`, `severity`, `bone_broken`,
`penetrating` (through the chest or belly), `limb_lost` (carried away on the spot), `bruise` (a spent ball: stunned,
back on his feet), `wound_no` (1 for his first wound, 2 if hit again), `text`, `fate`, `fate_text`.
- `part`: skull, face, eye, jaw, neck, shoulder, chest, abdomen, back, hip, upper arm, elbow, forearm, hand, thigh,
  knee, lower leg, foot (`wound_regions`: head, neck, trunk, arm, leg).
- `weapon`: ball (musket or rifle), canister, case (shell fragments), shell, roundshot, sabre (cut), lance, bayonet, trampled, unknown, sword (thrust).
- `severity`: killed, down (can't walk), stunned, walking, died of wounds (a man who bled out later keeps his wound).
- `text`: ready to show, e.g. "lost his right arm to a roundshot", "a bullet through the left thigh, bone broken",
  "sabre cut to the head", "knocked down by a spent ball to the chest".
- `fate` / `fate_text` are **projected** (what the period's surgeons' records make likely - amputation, death of
  wounds days later, recovery), not known for any one man; say "likely" if you show them.
The parts are drawn from the recorded wounds of each era (Civil War: the Medical and Surgical History; 1815: French
regimental and officer records) given who was killed and who walked away; sources in research/wounds_sources.md.
`wound_summary.sides[i]`: `wounds`, `killed`, `by_region`, `killed_by_region`, `by_part`, `by_weapon`,
`by_side_of_body`, `limbs_lost_in_action`, `bones_broken`, `through_body`, `bruised`, `projected` (amputations,
died_of_wounds_later, recovered, returned_to_duty). Highlights of kind `wound`: officers and colour bearers badly hit,
and the first limb carried away on each side.

Ticker recipe: at playback time `t`, show the rows with `t` between the last update and now. Running totals by
kind and side can be summed from them, or read from `frames[].sides`. Runs made before the casualty stream existed
(the pinned Bloody Lane run) have rows worked out from the saved positions, accurate to 1 second, with cause
`unknown` and no `by_unit`.

## `frames[]`
- `t`, `clock`
- `sides` (2 entries): `fit`, `killed`, `wounded`, `stunned`, `captured`, `losses` (killed + wounded + captured),
  `out_of_ranks` (fit men straggling or carrying a wounded comrade), and in new runs `rounds` and `hits` (both
  cumulative).
- `units`: one row per regiment, columns as in `unit_fields`:
  `unit`, `fit`, `killed`, `wounded`, `captured`,
  `state` (WAIT, ADV advancing, FIRE firing in place, HOLD holding a wall/road, GIVE giving ground, RETIRE
  withdrawing, CHARGE, MELEE (cavalry), ROUT, RALLY),
  `cohesion` (steady / shaken / wavering / falling back / broken),
  `formation` (line, column, square, rally, rear_about), `x`, `y` (centre), `front` ([x1,y1,x2,y2], the line to
  draw), `officers_fit` (0-3), `out_of_ranks`, `morale` (0-1, mean of fit men), `fear` (0-1, mean suppression).
  To get brigade or division totals, add up their regiments (`units[].parent`).

## `events[]`
`t`, `clock`, `kind`, `unit`, `side`, `other` (a second unit named, e.g. a charge's target), `x`, `y`, `text`.
Kinds: order, courier, fire, charge, strike (cavalry contact: front, flank or rear), break, colour_lost,
commander_down, formation, morale, move, note.

## `highlights[]` (choosing what to show)
Ranked by `score` (0-1, a rough measure of how striking each moment is). Fields: `t`, `t_end` (for windows),
`clock`, `kind`, `score`, `title` (short), `detail` (one line), `side`, `units`, `x`, `y`, `values` (numbers behind
it). Kinds:
- `deadliest_minute`: the whole action and each side
- `unit_worst_minute`: the regiments that lost most in 60 seconds
- `unit_losses`: a regiment reaching 25% and 50% losses
- `milestone`: a side passing 100, 250, 500, 1,000… losses
- `first_blood`
- `officer_down`, `commander_down`, `colour_lost`, `break`
- `charge` and `strike`: with the enemy losses inflicted in the next minute
- `formation` (squares), `morale` (wavering, giving ground)
- `summary`: losses by cause, and rounds fired per hit

Use the score to shortlist, and choose by what the video needs at that moment. Any quote shown at a highlight
has to come from a real letter or memoir; the simulation does not supply quotes.

## `checks[]` (the run against history)
Sourced figures from the battle file compared with the run: `what`, `value` (history), `sim` (this run), `ratio`,
`covered` (whether the run reached the time the figure refers to), `source`, `url`. Example: Bloody Lane, Union
2,900 / Confederate 2,600 casualties for the whole mid-day phase. These are for checking the simulation before a
video; they are not for display unless you want to say how close it came.

## Mapping to the overlay mock-up
- Clock and date: `frames[i].clock`, `battle.date`.
- Loss bars: `frames[i].sides[k].losses`. A tick can mark the sourced total from `references`.
- Live ticker: `casualties` rows as they pass, or `highlights` for the big moments.
- Unit lines and minimap: `frames[i].units[*].front`, coloured by `battle.sides[side].colour`; the viewport comes
  from `camera` and the place name from the nearest `places` entry.
