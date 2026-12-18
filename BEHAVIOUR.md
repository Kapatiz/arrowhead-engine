# How the men behave (engine notes)

This applies to every battle. A battle file only gives the ground, the units and the orders from history; everything
below comes out of the engine. Era files (`eras/*.py`) hold the numbers. A number with no source is marked
PLACEHOLDER and is tuned against the bench (`bench/`), not invented per battle.

## Layers, in the order they run each step (1/8 s)

1. **Orders travel** (`command/hierarchy.py`). Orders go by voice when officers are close and by courier
   otherwise. Couriers can be shot and the order re-sent. Orders are no longer instant at the start of a battle; a
   battle file can set `orders_in_force_at_start` if its opening orders were already known.
2. **Each battalion looks** (`sim/perception.py`). Every 2 s the battalion's mounted officers (eye about 2.5 m),
   its front rank and its skirmishers look for the enemy. Crops, hedges, smoke, dusk and fog cut what they see. What
   they see is kept as a contact: where, roughly how many, foot or horse, whether it is coming on, and whether it
   looks steady (readable within about 400 m). Neighbouring battalions pass contacts on, a few seconds late.
   Decisions use contacts, not the true enemy positions.
3. **Battalions act** (`sim/behavior_musket.py`, `sim/behavior_napoleonic.py`). Tasks from orders: advance, halt
   and fire, hold a wall or road, support, withdraw. Cavalry and squares are in the Napoleonic layer.
4. **Each man** (`sim/human.py`): fear, morale, his neighbours, stragglers and helpers (details below).
5. **Officers place themselves** (`sim/world.py`): behind the line normally, inside a square, between the two
   faced ranks when the rear rank turns about, and at the front by the colours when the battalion wavers.
6. **The word of command spreads** (`World._reaction`). A big change (start, stop, turn) reaches each man after
   the colonel's few seconds and the time for the word to travel down the line, plus the man's own moment. Men speed
   up and slow down gradually.
7. **Crowd movement** (C core), then **fire and melee**, then bleeding and recovery.

## A man's state of mind (`sim/human.py`)
- **Nerve**: fixed per man, spread around his battalion's experience.
- **Suppression**: fear from balls passing within about 3 m and from comrades hit within about 6 m. It fades in
  seconds. It is worse when the battalion cannot see who is firing at it. Frightened men shoot faster and wilder.
- **Morale**: worn down by sustained suppression and losses. Officers and the colours close by bring it back, and
  so does calm. Each man drifts towards the mood of the men around him. Seeing friends run hits hard. Seeing the
  enemy falter puts heart into men.
- **Out of the ranks**: the least steady men slip to the rear when the battalion is shaken; a file closer or
  officer nearby makes this rarer. They come back when it is steady again. A man who goes down may be carried
  off by one or two comrades, and some of them do not come back. Sourced: helping the wounded was a common way out
  of the line, and orders forbade it. Walking wounded go to the rear.
- **Shuffle**: men shift about slightly in the ranks; the line is never perfectly straight.

## A battalion's state of mind
steady → shaken → wavering → falling back → broken, with hysteresis (to move back up it has to be clearly better,
and stay better, for a while).
- **Shaken**: advances slower, will not charge.
- **Wavering**: an advance stops and fires where it stands. Men bunch on the colours and the less steady drift
  behind the front rank. The officers go forward. Cavalry can now ride it down: horses refuse a steady face but not a
  wavering one (Muir p.130).
- **Falling back**: gives ground slowly, still facing the enemy and still firing now and then. If the pressure
  eases it halts and fires again. If it goes too far, a capable colonel turns it into an orderly withdrawal;
  otherwise it breaks.
- **Broken**: the rout. Then it rallies behind cover.

## Officers (character in `traits`: competence, aggression, initiative)
- A cautious colonel halts and opens fire further out; a bold one closes in.
- A bold colonel of a steady battalion presses forward on an enemy line he sees faltering, then charges if it is
  still wavering.
- Crossing hedges, fences, walls, woods or mud breaks up the ranks. Once clear, and if not under fire, the colonel
  halts to dress them (Official Records; regimental histories).
- A battalion under fire with nothing to fire at lies down, unless horsemen are about (Gettysburg 1 July; Waterloo).
- A battalion with no orders still stands in its ranks and fires at an enemy that comes within range.
- Lines halt wherever they meet a formed enemy line they can make out, even through smoke by its flashes. Their
  skirmishers fall back on them as the lines close.

## Ground
- Speed, cover, concealment and disruption per ground class (`core/terrain.py`); slope by Tobler's function.
- Halted men under fire edge to the best cover within a few steps of their place, and further when the battalion
  wavers.

## The bench (`bench/`)
`python3 -m battlesim.bench.run_bench <tag> <seeds>` runs standard scenes (square against cavalry, line caught by
cavalry, rally square, rear rank about, line firefights 1815 and 1862, an attack on a wall) with several seeds, and
reports each against sourced targets (`bench/TARGETS.md`). Run it after any change to behaviour numbers.

## Leaders (sim/leaders.py, eras/leaders.py)
- Company officers and sergeants are men on the map, taken out of the regiment's strength (Fox: 1 officer to 28 men;
  Hardee: 10 companies, 5 sergeants each, scaled to strength). IDs `-A1` captain of A company, `-AS1` its sergeants.
- Posts from the drill books: captain in the front rank on the right of his company (Hardee; French 1791); Napoleonic
  lieutenant on the right of the second platoon (Steuben/1799 US regs by analogy); the rest file closers behind.
  In front only in a charge; into the front rank by the middle of the company when it wavers; between the ranks when
  the rear rank faces about; inside a square; with the men when they run. They stay standing when the men kneel.
- The word of command goes colonel -> officers and sergeants -> men, as far as a shout carries; firing close by
  shortens it (noise grid from muzzle flashes and gun shots). Unheard companies wait, follow the men beside them, or get
  the word again when the colonel sees they did not move. Napoleonic drums carry further. An order shouted between
  commanders that is not heard goes again by a rider (Rodes's report: a regiment "not hearing the command").
- Leadership a man feels = the best leader within reach (not a sum); it cuts fear's erosion of morale (up to 40%) and
  speeds recovery. When a leader falls the men who see it are shaken; the next officer, then the senior sergeant, takes
  over once he knows; with nobody left a steady old soldier steps up. All field officers down: the senior captain takes
  the regiment (Hardee seniority). Battle files can script known leader losses (`scripted_casualties`).
- Colonels watch the battalions beside them: one going back under orders is asked why; if its own order was misread the
  answer is usually taken for the whole brigade (Rodes: Lightfoot/Hobson). A shaken battalion may follow one going back.
- Decisions slow by 1/(1-0.25*h/24) with hours awake (Belenky 1994); battle files set `hours_awake` per side.
- Some shots pick out officers, colours and riders (sharpshooters above all) - fitted so officers' exposure matches Fox
  (ACW) and the Waterloo-campaign OOB (Napoleonic). Sources: research/leaders_sources.md.

## Roles: everyone who is not in the ranks (sim/roles.py, eras/roles.py)
Numbers by era and nation in `eras/roles.py`, each marked SOURCED / DERIVED / ASSUMED; sources in
`research/roles_sources.md`. Musicians, bandsmen, pioneers and the colour guard are taken out of the regiment's
strength (they were enlisted men of its companies); surgeons and drivers are added.
- **Musicians.** Civil War: two a company; once the regiment is under fire they go to the dressing station and work
  in pairs as stretcher-bearers. 1815 British: a drummer a company behind the colours (inside the square), a light
  company bugler behind the skirmishers, a piper with Highland regiments; the band (about ten) carries the wounded.
  French: two drummers a company inside the column (cornets in the voltigeurs), beating the charge. Cavalry: a
  trumpeter a squadron by the commander. Calls are sound events (`bugle`, `drum`) from the musician's position.
- **The wounded.** Each regiment's dressing station stands a few hundred yards back in the most sheltered spot
  (hidden from the enemy, low ground). Walking wounded go there, are dressed (bleeding halved, ASSUMED), wait 5-15
  minutes, then go on to the rear. Comrades who carry a man off carry him there. Stretcher pairs fetch men who are
  down behind the line or with no enemy infantry within 200 m; men down in front of the line lie where they fell.
- **Colour guard.** Civil War: eight corporals round the colours (Casey's layout); British: two colour sergeants;
  French: the 2nd and 3rd eagle-bearers. They take up a fallen colour first.
- **Pioneers.** Follow behind; when their regiment advances on a fence with no enemy within 250 m they go ahead and
  level it (the fence cells become open ground; cover and movement change with them).
- **Ammunition.** When a regiment's median cartridges fall to 12 the colonel sends two men a company back to the
  brigade's wagons; they return with boxes and hand them out. Men also take cartridges from fallen comrades.
- **Artillery train.** Each gun has its limber 6 yd behind the trail with the team facing the gun, and its
  caisson(s) 45 paces further back; teams of 4-8 horses with a driver to each pair. No. 5 runs rounds from the limber
  chest. When the ready chest is empty the next comes from the caisson (Civil War: the limbers change places); when
  the caissons are empty they go back to the train and return later. Balls through a team kill horses; a team below
  four horses or with no driver cannot move its gun. Crews who flee take the teams with them.
- **Horses.** Half the hits on a mounted man strike the horse (ASSUMED): a trooper whose horse is down walks back out
  of the fight (`unhorsed`), an officer goes on on foot, a team loses a horse. Dead horses lie where they fell.
- **Drawing.** Role men are drawn as men; drivers sit on drawn horses; limbers and caissons are small darkened
  rectangles with the pole and the horses in pairs ahead; dead horses dark ellipses.

## Tactics (sim/behavior_musket.py, sim/behavior_napoleonic.py, sim/artillery.py)
- **British line against a French column (1815).** The line holds its fire for the head of the formed column, not for
  the skirmishers in front of it; it fires when the column's head is within the held-fire range and in front of it,
  then charges with the bayonet (volley_doctrine, Oman/Bugeaud). The French keep their column until it halts
  (attack_in_column) and halt at column_halt_m to deploy or fire.
- **At the bayonet** one side gives way: the regiment charged breaks if it is already shaken or its men's morale is
  clearly below the chargers' (Muir; du Picq: no shock of infantry on infantry). The winners pursue about 80 m, then
  go back to their old line and re-form (Bugeaud via Oman). A charge that meets steady men is checked and the
  chargers fall back 10 m and fire.
- **Cover on the way in.** An attacking line that sees a wall, fence, bank or crest on its way, close to the enemy,
  stops behind it and fires from it (6th Wisconsin at the pike fence). It looks again as it gets closer if the best spot
  is at the edge of what it can see, and takes the exact spot (a wall's cover ends a pace behind it).
- **What the guns fire at.** Troops, not batteries, unless enemy guns have hit the battery in the last two minutes, and
  then no more than a third of its guns (Lippitt 1865; Wellington's order against counter-battery fire). Dense bodies
  first (columns and squares), skirmishers and a man or two alone last. A column beyond canister range gets roundshot,
  which ploughs it from head to rear (Lippitt). Smoothbores open fire only within their effective range; British guns
  use canister from 350 yards (Graves). No gun fires through or over its own men close in front of the muzzle.
- **Battle effectiveness of the guns.** About half the canister balls hit on the proving ground and trials proved
  optimistic in battle; a well-handled gun inflicted one or two casualties a round (Hughes, *Firepower*, via Graves).
  Canister balls and case fragments carry a battle factor (CANISTER_P, CASE_P, CASE_FAIL, ASSUMED to land in Hughes's band).
- **Gunners and enemy horse.** The guns fire on (the last rounds canister) until the horsemen are close - closer the
  shorter the run to the nearest square - then the crews and the battery's officers run into the squares, which open
  their files for them; with no square near they get under the carriages, where a horseman can rarely reach them. They
  run back and serve the guns again when the horsemen have gone (Waterloo Association; Warlord; Lippitt). Batteries
  never form square themselves.
- Bench scene `guns_squares_1815` checks all three (in the squares, back at the guns, few gunners lost).

## Psychology (sim/human.py, sim/perception.py; sources in research/psychology_sources.md)
- Fear by direction: a ball from the flank frightens 1.5x, from behind 2x (du Picq; McQuie 1987: envelopment was the
  commonest reason a force gave up).
- Enemy on the flank or rear: a formed enemy body seen beyond a battalion's flank, or behind it, wears its men down
  every second it is there ("enemy on its flank" in the log). Squares are exempt.
- Waiting under fire is worse than firing back: men who have not fired in the last 20 s wear down 1.3x as fast, men
  who are firing 0.85x (du Picq: the rear ranks, spectators, broke first; Dollard: fear greatest just before action).
- Artillery frightens beyond what it hits: a roundshot bounding past within ~3 m, a shell or case bursting close.
- Surprise: formed enemy first seen within 80 m jolts the whole battalion (du Picq).
- A frightened man fires high (du Picq), so a shaken line hits less.

## Wounds (sim/wounds.py, export/stats.py; sources in research/wounds_sources.md)
Every casualty gets a wound: part of the body (skull ... foot), side, weapon, how bad (killed, down, stunned, walking,
died of wounds), and flags (bone broken, through the chest or belly, limb carried away, bruise from a spent ball).
The engine still decides who is killed and who walks; the part is drawn given that outcome from the recorded wounds of
the era (Civil War: the Medical and Surgical History - the killed mostly in the head and trunk, the wounded mostly in
the limbs; 1815: French officer and 100e de ligne records). Kneeling men and men behind walls are hit less in the legs.
The wound sets how fast a downed man bleeds (normalised so the battle's overall bleeding is unchanged). The export
adds a description ("lost his right arm to a roundshot") and a projected fate from the period's surgical records
(amputation, death of wounds later, recovery), flagged as projected.

## Individual weapons (sources in research/weapons_sources.md)
- Each man counts the rounds he has fired. Rifle-muskets and smoothbores of 1862 and the Baker rifle of 1815 load
  slower once fouled (after 15 rounds); the 1815 musket's loose ball does not.
- 1815 flints wear: misfires stay near one in ten for the first ten strikes and climb after; a man whose worn flint fails
  stops for half a minute to fix a new one. Over a flint's life the misfires average the British 1834 figure, 1 in 6.5.
- The Baker rifle has its own accuracy (better at 200 yd, useful to 300) and loads at two-thirds the musket's rate; a
  battalion's 'rifles' share in the battle file arms that many men with it. Rifles and muskets are sent to the audio
  engine as 'rifle' and 'musket' by the weapon's name.
- French heavy cavalry and dragoons thrust with the point, the rest cut: a thrust kills more often and strikes the body.
- A man struck down by a cannon shot shakes the men beside him more than one hit by a ball (x1.23).
- Bodies: a shell bursting on a man throws him a metre or so up and one to three metres away; a roundshot knocks the men
  it strikes down along its line. The web player shows the body in the air with its shadow; the GIF draws the arc.

## Woods (sim/behavior_musket.py; bench wood_fight_1815)
- A battalion whose objective lies in a wood does not stand in the open firing at the trees: it goes in, a third of
  its men as skirmishers first, and halts where it meets the defenders among the trees (WOOD_HALT_M 40 m, ASSUMED).
  Woods were fought for in skirmish order by small groups; Jerome's skirmishers went into the Hougoumont wood first.
- A ball passing a man behind a wall, a bank or among the trees frightens him less than one in the open (COVER_FEAR:
  at full cover the fright is halved, ASSUMED; target cover is listed among the variables of suppression in the 1979
  Fire Suppression Symposium, DTIC ADA081134, without a figure). With it a battalion holding a wood holds off twice
  its number for a first attack, as the Nassauers held the Bossu Wood for two hours.

## Riders falling (sim/world.py _fall_from_horse)
- A rider struck down, or whose horse is shot under him, keeps the horse's speed as he leaves the saddle: he falls
  from about 1.5 m and slides and rolls along the ground until friction stops him (physics; seat height and friction
  ASSUMED). At a gallop that is about 3 m in the air and 2-3 m along the ground; at a walk he slumps where he is.

## Farms and walled posts (bench farm_fight_1815)
- A farm or garden wall prepared for defence (ground 'loopholed wall'): about 6 ft with loopholes and firing steps
  (Hougoumont); men behind it are covered but for the loophole (15% of balls get through, ASSUMED) and can look and
  fire through it.
- A solid wall or barricade blocks sight and fire across it when it stands more than a few metres from both the man
  firing and his target (the wall he fires over and the one in front of his target are handled as cover). Before,
  men outside a farm could shoot men across the yard straight through the far wall.
- A line held along walls that turn through a right angle or more (two or three sides of a farm) is an all-round
  defence: each man faces out over his own stretch of wall; an enemy beyond the 'flank' or fire over the far wall
  does not count as being turned; the garrison does not give ground a few paces behind its wall - it holds or falls.
- A wall is manned at the usual file spacing; men beyond what its length takes stand back 8-16 m as a reserve inside.
- Near misses frighten in proportion to how exposed a man is (COVER_FEAR 1.0, ASSUMED: was 0.5 for the woods): a
  man fully behind a loopholed wall feels about a seventh of the fright of one in the open.
- A wall, house or barricade further off between the firer and a man also takes the fright out of a ball passing
  him (SOLID_FEAR 0.15, the loophole share, ASSUMED): before, the men on the inside of a farm's south wall were
  frightened by balls fired from beyond its east wall that could never come near them.

## Defending a post (command/doctrine_musket.py _post_reserve; bench post_reserve_1815, post_retake_1815, farm_keep_1815)
- A brigade holding a post keeps a battalion back (HOLD params reserve=[...]). The brigadier feeds it into the post once
  the post is attacked in earnest (its men firing two minutes, POST_FEED_MIN, ASSUMED) or sooner if the garrison is
  shaken or has lost 15% (ASSUMED). Hougoumont was fed again and again while the attacks went on; La Haye Sainte got
  several hundred men. params feed=False keeps the reserve out.
- If the garrison is driven out, he sends the reserve to retake the post at once. A brigadier who can see the post
  himself (within 400 m, ASSUMED) acts on what he sees, not on a report. The reserve goes straight in to charging
  distance and in with the bayonet without waiting for the men inside to waver (ATTACK params storm=True): the
  Coldstream reserve companies at Hougoumont's north gate; Gemioncourt and the Bossu Wood retaken.
- Men who have just carried a post are in disorder among the yards and buildings: for two minutes (POST_DISORDER_S,
  ASSUMED) a bayonet charge throws them out whatever their mood.
- A battalion that drives a garrison out of a post goes in and holds it from the inside (La Haye Sainte, taken about
  18:30, was held by the French), rather than going back to its old line.
- A post with an inner line (HOLD params inner=[...]: a barricade across the yard, the buildings) is not given up
  when its outer wall can no longer be held: the battalion, wavering on the outer line, goes back behind the inner
  one and holds there (Rorke's Drift: the withdrawal to the biscuit-box wall about 18:00, Chard; La Haye Sainte and
  Hougoumont: orchard and garden given up, the buildings held). When to go back is ASSUMED.
- Couriers: a rider held up by the ranks or a wall short of the colonel hands the order over after 8 s within 40 m
  (ASSUMED). Before, a courier could sit behind a battalion inside a farm for seven minutes.
- Ammunition for a post: a brigade holding a post with carts (HOLD params ammo_carts=N) sends one forward when the
  garrison's median pouch is down to 6 rounds (POST_AMMO_LOW, ASSUMED), at most one every 5 minutes; it fills each
  man's pouch by 30 rounds (ASSUMED). Hougoumont: the north gate kept open for ammunition; a Royal Waggon Train driver
  took a tumbril of musket ammunition down to the farm. Shown as a rider; the cart itself is not drawn.
- A battalion whose men are mostly out of rounds gives way to a charge whatever its mood, and attackers within
  charging distance of a line whose fire has died away for a minute (men out of rounds) go in with the bayonet:
  La Haye Sainte fell about 18:30 when its ammunition was gone (Baring: 'we must have ammunition').
- A unit's own ammunition parties (sim/roles.py) can be switched off (spec ammo_supply=False) for a garrison with no
  wagons to send to.

## Cover depth (core/terrain.py cover_factor)
- Cover is looked for out to 5 m in front of a man (was 3.5 m): the second rank 4 m behind a 6 ft wall is as hidden
  from a firer 40 m off as the man at the wall. Before, the second rank of a farm garrison stood in full view, drew
  the fire and the fright, and the garrison broke in about 15 minutes with 5% losses.
