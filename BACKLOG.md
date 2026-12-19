# Standing improvement backlog (auto-jobs)

Rule: whenever a task is finished and nothing new has been asked, take the top open item, do it, test it on the
bench (`python3 -m battlesim.bench.run_bench <tag> 3 [scenes]` from /home/claude), and tick it off here with the
date and the result. Every change needs a source (SOURCED / DERIVED / ASSUMED labels, links in research/*.md).
Never touch the audio engine (battle-audio.js, drums, narration): write an "AUDIO:" note instead.
Run the full bench at least once per batch; a change that turns a PASS into a FAIL is fixed or reverted.

## Open (top first)
G. (DONE 2026-12-18, v30 49 PASS / 6 FAIL) Attacks on a walled post stall: with the lower 1815 fire rate and the 5 m cover window the attackers
   halt ~40 m off, the garrison crouches behind its loopholed walls holding its fire, and both sides sit there quiet
   for many minutes (post_retake seed 0: nobody driven out in 25 min). Historically posts were assaulted - gates
   forced, walls climbed (Hougoumont's north gate, Legros; La Haye Sainte's barn) - and the assaults usually failed
   bloodily against a garrison with cartridges. Needs: attackers whose objective is a post go in after a short fire
   (sourced timing), and the garrison fires steadily rather than holding for a volley that never comes. The two
   post test scenes were made weaker (farm_keep 200 green; post_retake 200 green with 3 rounds) so the condition each
   tests still happens (v29 + pk3: both pass).
   Done: attackers firing at a held post for 5 min go in with the bayonet (up to 4 rushes; ordinary attacks 2); a rush
   is decided when it reaches the wall (it used to press there up to 90 s); a walled garrison gives way only if
   wavering, dry or just in; the shock of a charge is scaled by the defender's cover like fire fright. as3: all post
   checks pass, farm loss ratio 2/3.
F. (2026-12-18) Musketry lethality, both eras, against Griffith's 1-2 men hit a minute per regiment (new check in
   firefight_1815/1862) and hundreds of rounds per hit. 1815 hit 5-8 a minute at 1% a shot: BATTLE_FACTOR 0.03 ->
   0.009 (~0.3% a shot). 1862 sits at 0.2-1.2 a minute (3/6) - at or under the low end; Rosecrans 145 shots a
   casualty (0.7%) vs the model's ~0.5%, so if anything the 1860s rate of fire is low. Not changed yet.
   Later: eras/weapons_1862.py already fits the 1860s to Rosecrans and Griffith's 1.65 casualties a minute for two
   400-man regiments; the check now uses that (0.8-4 a minute between two regiments). 1815 was 4+ a minute at ~1 round
   a man a minute: RPM_BASE/CLOSE halved to 1.0/1.25 (drill 2-3, NPS; sustained battle rate lower, as fitted for 1862).
S2. (2026-12-19) Scale, 36k men in combat (/tmp/perf2-style test, 30 battalions a side firing): 0.221 -> 0.119 s a step.
   Combat built a k-d tree of all enemies per holding battalion and of all men per side per call - now one per call;
   30-neighbour target search only for the men who fire this step (nearest enemy alone for the rest); pass-on balls,
   leader influence (sparse leader-man pair matrix) and officer placement output vectorised - leader changes checked
   identical to the old code on a saved state; unit centres cached within a step; unbalanced k-d trees (faster to build).
   v33 48/7: the shifts against v32 are run-to-run chance - firefight_1815 officer ratio over 12 seeds old 1.75, new
   1.69, and seeds 6-11 alone 1.70 vs 1.72. BATTLESIM_WORKERS=-1 threads the big queries (no gain on this 2-core box).
S. (2026-12-18) Speed: the same 120 s of the post_reserve fight went from 34.7 s to 16.1 s. The C crowd step cleared a
   grid of 0.44 m cells over the whole map (7 million cells, 7 ms a step) - cells are now at least 2 m (0.5 ms); the
   officers' placement called np.percentile four times per company per step; morale contagion and near-miss fear were
   per-man Python loops; leader influence used np.isin per leader. Results differ from before only by float order.
   Checked: flank_attack_1862 on 12 seeds, old code 8/12 and 6/12, new 7/12 and 6/12 - borderline before the
   speed-up. Later: W.pos is a live view of the crowd's position array (was a fresh np.stack on every read) and
   officers re-aimed at their posts every other step - REVERTED: v31 fell to 44/11 (wood hold 0/3, start sync, officer
   exposure); _place every step is load-bearing (succession, posture, word of command). Idle step with the view only:
   36k 0.116 -> 0.108 s.
Q. PARKED 2026-12-17 ("disregard quatre bras"): Quatre Bras prerequisites, partly done.
   Done: arrivals during the battle (World._stage/_arrive: node arrive=dict(t, road, via, gap_s); tested on the QB map);
   positions research appended to battles/quatre_bras/TIMELINE.md; attacks on a wood go in (into_wood, WOOD_HALT_M 40,
   skirmishers first); bench scenes wood_fight_1815 and farm_fight_1815 added to SCENES (no TARGETS yet).
   Wood defence DONE 2026-12-17: COVER_FEAR 0.5 on (bench v19 36/6, no regressions; wood_fight_1815 2/3 hold, 3/3
   shots at ~41 m). farm_fight_1815: the militia broke from the yard wall
   in about 8 minutes with few losses and the French walked in - farm defence needs work (loopholed walls, buildings
   as strongpoints). Not started: speed-up of the step, the three open bench failures.
P. PARKED 2026-12-17 at Kenny's request ("disregard. quatre bras focus"): Rorke's Drift and Isandlwana (1879).
   Done so far: research/rorkes_drift_sources.md; eras/zulu_1879.py (Martini-Henry battle hit rates and rates of fire
   after Knight/Whitehouse, Zulu firearms, assegai kill share from Rorke's Drift); sim/behavior_zulu.py (draft ibutho
   behaviour: approach, rush at 50 yd, recoil to cover, come on again; close fight spear vs bayonet - NOT yet working:
   in the first test the ibutho was still run by the musket layer); ground codes 17 barricade, 18 bush; bench scene
   zulu_wall_1879 (not in SCENES). Next when resumed: fix skip() for impi units, tune on zulu_wall_1879, then the
   Rorke's Drift map and battle file, then Isandlwana research.
A. (DONE 2026-12-18, bench v23 46/7 + wall6 rerun; merged) Ammunition for posts: brigade carts (post_ammo_1815), dry garrisons
   overrun (post_noammo_1815), attackers go in when the fire dies, cover window 5 m. Open: sim/roles.py ammunition
   parties hand out rounds after 900 s even if the men never got back (a timeout, not a delivery) - decide whether a
   party that does not return should bring nothing. DONE 2026-12-18: it brings nothing (log line says so).
   v23 vs v22: farm_fight losses now about 1:4 in the garrison's favour (was ~1:2). assault_wall_1862 fell to 2/3 by
   one seed (defenders 2 down vs attackers 4 - single-digit counts, noise; the real issue is item 1, too few 1862
   casualties). cover_hold 4/6 on a 6-seed rerun. farm_keep garrison made green (a veteran one is no longer shaken
   on the wall with the 5 m cover window); 6/6 and 6/6.
D. (DONE 2026-12-18, bench v21 45 PASS / 5 FAIL, merged to main) Defence tactics: farm defence (loopholed walls,
   all-round posts, far walls block fire and fright), brigade reserve fed into a post / sent to retake it with the
   bayonet, attackers occupy a post they carry, falling back to an inner line, blocked couriers hand over the order.
   Benches: post3 4/4 checks 3/3; keep3 2/2 checks 3/3. lane_hold fell to 1/3 in v21 but 5/6 on a rerun with the
   same seeds. FIXED 2026-12-18: commanders' think-step used Python's per-process string hash(un.id); now crc32, and a
   seed gives the same battle in every process (checked: lane_hold seed 1, two hash seeds, 780 s identical). Open: a garrison's own inner reserve rushing intruders man by man
   (Hougoumont north gate) is covered only at battalion level; the farm loss ratio check is 1/3 (defenders' fire at
   40 m is ~0.9% a shot - check BATTLE_FACTOR at close range against a source).
0. (DONE 2026-12-17, research/weapons_sources.md) Individual weapons: fouling, flint wear, Baker rifle curve and rate,
   thrust vs cut, fear by weapon, bodies thrown by shells. Left open: carbines and pistols (researched, not modelled -
   no casualty figures; 0c), THRUST_X and the fouling slow-down are ASSUMED until a count is found.
0c. Cavalry carbines/pistols: flankers skirmishing, a halted body firing at a charge. Only if a fight's outcome needs it.
0b. (CHECKED 2026-12-17) Dust: only qualitative sources found (research/dust_sources.md) - behaviour matches them (dry roads, columns traced at a distance, rain lays it, cavalry clouds); all amounts stay ASSUMED until a measurement is found.
1. NOTE 2026-12-18: 'the average engaged soldier fired ca. 20 rounds in a battle' (civilwartalk, weak) and Hess: most
   combat at just under 100 yards - over a battle of hours that is ~0.2-0.3 rounds a man a minute, so the low 1860s
   rate may be right on average; the 1862 wall checks are noisy because a 15-minute scene gives single-digit losses.
   Lengthen those scenes or run 6+ seeds before refitting anything.
1a. (DONE 2026-12-17: men behind walls crouch and rise to fire, assault_wall 3/3) assault_wall_1862: defenders behind the wall do not lose far less than attackers (0/3). Diagnosis 2026-12-17:
   only ~14 casualties among ~1,000 men in 15 min at ~95 m; about 300 rounds per casualty is plausible, so the fault is
   the RATE of fire (~0.3 rounds a man a minute). Find sourced 1860s battle rates (Hess, Griffith: rounds carried and
   expended per engagement) and refit; firefight_1862 shows the same low losses. Then recheck the wall ratio.
2. lane_misread: works as designed but is a coin toss - the neighbour asks (ask_p 0.85) and takes the answer to mean
   everyone (scope_error_p 0.8): ~0.68 a run, so 3 seeds pass only ~3 times in 4 (2026-12-17: seed 0 whole brigade
   went back, seed 1 the 5th asked and held). Options: run this scene with 10 seeds, or find a source for how often
   such confusion spread. Also check the 6th is still 'beside' the 5th when it looks (|dv.h|<=60 m).
3. Officer exposure: firefight_1815 ratio 0/3 (1.4-2.0, target 0.6-1.4), firefight_1862 2/3, artillery_open 1/3
   (officers 33% down vs men 17%). Tried 2026-12-17: lowering 1815 skirmishers' aim at officers (AIM_CONSP_SKIRM 0.08)
   changed nothing - the ratios were identical, so the officers' extra exposure comes from somewhere else (where they
   stand - in front or behind the line, standing while men kneel/lie - or near-miss accounting). Find it before fitting.
   Found 2026-12-17: company officers stand in the FRONT rank (1815 drill: captain and lieutenant), and front-rank men
   are ~3x as exposed as rear-rank men (firefight_1815: 0.126 vs 0.043), so officers ~ front rank ~2x the average man.
   Open question: is a rear rank really screened 3:1 by the front rank against unaimed musketry? Needs a source (rank
   losses in a line). Also the check's source (Waterloo campaign officers 54.8% vs men 53.1%) covers three days of all
   causes, mostly artillery - not a pure musketry firefight; consider moving the check to a mixed-fire scene.
4. (DONE 2026-12-18, rs3 3/3) reverse_slope_1815: the battalion went back behind the crest and lay down, then stood
   up again once the balls stopped reaching it (posture followed live suppression only) and was seen again. Now a
   battalion that lay down stays down while in WAIT (lying flag, and 2 minutes after the last fire). Side effect:
   artillery_open officers/men ratio rose to 1.7-2.4 (0/3; was 0.6-1.8, 2/3) - men prone, officers kneeling. The
   check's source is all-cause, three days (see item 3); a sourced figure for officers under a cannonade is needed.
5. (DONE 2026-12-17) Cavalry vs cavalry, reserve countercharge of blown horse (cav_reserve_1815).
6. (DONE 2026-12-17) Skirmish screen in front of HOLD positions.
7. (DONE 2026-12-17) Slightly wounded steady men stay in the ranks (~1 in 10 walking wounded; anchor: 13th NC, 15 of 150 back within two days - forum source, weak). Firefights unchanged on the bench (t20).
8. (CHECKED 2026-12-17) Fought-out units: already modelled as 'spent' (low ammunition, 35% losses, 45/60 min engaged) -> relieved by the next brigade; O.R. accounts support ammunition-driven relief and return (research/weapons_sources.md). Thresholds still ASSUMED - a source for typical minutes engaged before relief would firm them up.
9. Rerun and render demo GIFs: demo_roles, demo_cover_wall, demo_cover_crops, demo_guns_squares.
10. Quatre Bras battle file (parked), Bloody Lane fixes (parked), WWII tables.

## Done
- 2026-12-17 Cavalry vs cavalry (wind, meeting, reserve countercharge; cav_reserve 3/3 and 2/3); melee target bug fixed (own troopers filled the nearest slots); rear_about exempt from the turned-flank drain (rear_about 3/3, line_cav_flank 3/3, square_cav 3/3 after fixes). Full bench v17 before fixes: 31/9.
- 2026-12-17 Skirmish screen in front of units holding a wall/road (HOLD); civilians (gray; cellar or flee; demo_civilians). Civilians now in the web player (gray, hidden in cellars) and stats.json; stray balls reach people inside houses at a tenth of the open rate.
- 2026-12-17 Full bench v16: 31 PASS / 7 FAIL (v15: 27/9). Fails: officer exposure (1815 0/3, 1862 2/3, artillery_open 1/3), lane_misread neighbour 1/3 and whole brigade 0/3, cover_hold ratio 1/3 (few casualties, noisy), sync peak median 0.35 (limit).
- 2026-12-17 Weapons: kill chance by weapon (ordnance x3, edged x0.23, BJMH); Minie bullets break more bones; sources in research/weapons_sources.md (not yet in a full bench).
- 2026-12-17 Tactics: volley-and-charge, attack in column, bayonet decision and pursuit, cover on the approach,
  artillery doctrine and battle effectiveness, gunners into squares (guns_squares_1815 3/3), flank attack scene (2/3, 2/3).
- 2026-12-17 Psychology: fear by direction of fire, enemy on the flank, waiting vs firing, artillery near misses, surprise.
- 2026-12-17 Wounds in the statistics (sim/wounds.py, export/STATS.md).
- 2026-12-17 Prisoners only when the chargers reach a man (column_vs_line lost 78% as prisoners before).
