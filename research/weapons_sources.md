# Individual weapons and what they did to soldiers

## Muskets and rifles
- Flintlock misfires about 2 in 13 rounds; the percussion cap reduced misfires "to almost nil" (Woolwich trials, quoted
  at civilwartalk 'Flintlock vs. Percussion misfire rate'); French 1777 musket about 1 in 6 (eras/napoleonic_1815.py).
  -> MISFIRE 1815 1/6 dry, 1860s 0.01 dry (rain values PLACEHOLDER).
- Flints dulled after about 30-50 shots and fouling made ramming harder after a few rounds (historyrise 'The role of
  the weapon at Waterloo'); replica rifle-muskets became hard to ram after about 20 rounds (civilwartalk 'Misfire rate',
  first-hand, anecdotal). -> modelled 2026-12-17, see 'Fouling' and 'Flints' below.
- Fastest confirmed Civil War rate in an engagement: one round per 30 s (Hess, The Rifle Musket in Civil War Combat,
  p.103, via soldierstudies.org); Cockrell's Missouri Brigade at Kennesaw: 60 rounds a man in an hour (civilwartalk).
  The engine's sustained 0.3 rounds a minute is calibrated on Griffith (1.65 casualties a minute for two 400-man
  regiments) and Rose (~145 rounds a hit); eras/weapons_1862.py.
- The conical Minie bullet usually shattered a bone it struck; round balls were deflected by bone, lodged, or took a
  winding path (Wikipedia 'Minie ball'; surgeon Deering Roberts via Bollet 2002, encyclopedia.com 'Battlefield
  Wounds'). In the war 76% of gunshot wounds were from .58 Minie bullets, 12% from .69 round balls (ibid.).
  -> sim/wounds.py MINIE_FRACT: more broken bones from 1860s rifle bullets (factor ASSUMED).

## Edged weapons
- Per wound, ordnance about three times as lethal as firearms; edged weapons a little under a quarter (BJMH, French
  officers 1808-14, https://ojs.gold.ac.uk/index.php/bjmh/article/download/1572/1686/1910).
  -> sim/behavior_musket.py wound(): killed share x3 for roundshot, shell, canister; x0.23 for sabre, lance, bayonet.
- Sabre wounds, even on the head, usually healed quickly; Colonel Chipault of the 4th Cuirassiers took 52 sabre cuts at
  Heilsberg (Larrey's records via hroarr, 'The use of the saber in the army of Napoleon IV'); sabre wounds were easier
  to treat and caused fewer deaths than gunshot (Acta Periodica Duellatorum, 2016).
- French heavy cavalry swords were made for the thrust, light cavalry sabres for the cut (historyofwar 'Sabre
  (Napoleonic)'). -> modelled 2026-12-17, see 'Point and edge' below.

## Running out: ammunition, relief and being 'fought out' (checks eras SPENT; command/doctrine_musket.py)
- Regiments were relieved in turn as each exhausted its ammunition; some refilled their boxes and went back, once even a
  third time (O.R. series I vol. XI/2, Peninsular campaign, via civilwar.com).
- An Antietam regiment stayed at a fence about half an hour until its ammunition was nearly gone, advanced again, then
  withdrew to get ammunition and reorganize; many men had left the field carrying wounded to the rear; about four hours
  in action (O.R. series I vol. XIX/1, via civilwar.com).
- A North Carolina regiment, its ammunition exhausted, was relieved and marched a mile to the rear for ammunition and
  water, rested half an hour and came back into support (N.C. regimental histories, ECU digital collections).
-> The engine already does this: a unit reports itself spent on low rounds (SPENT ammo 8/10), losses 35%, or time
   engaged (45/60 min) and the division sends the next brigade to relieve it. Ammunition and relief are sourced in kind;
   the thresholds are ASSUMED.

## Fouling (eras FOUL, FOUL_HALF; sim/behavior_musket.py _weapon_rate)
- 1855 Springfield trials: after fifteen shots the bore was coated with hard residue that had to be softened with oil or
  water before the next would load (Benton, via Babits, 'Fouled muskets revisited', Civil War News Feb 2017).
- Men drove the rammer against a fence or tree to seat the ball: 2nd R.I. at First Manassas, 1st Ga. in the Seven Days,
  5th N.J. at Second Manassas; Dawes, 6th Wis., at Sharpsburg: 'It takes hard pounding to get the bullets down, and our
  firing is becoming slow' (ibid.).
- The musket ball was made much smaller than the bore so it went down a dirty barrel; rifles were 'steadily more
  difficult to load' as they fouled (Wikipedia 'Musket', 'Rifled musket').
-> 1862 rifle-musket and smoothbore, 1815 Baker rifle: loading slows after 15 rounds (SOURCED onset), halving 25 rounds
   later (ASSUMED). 1815 musket: no fouling slow-down. Rounds fired are counted per man (W.nfired).

## Flints (eras/napoleonic_1815.py FLINT; _misfire)
- British issue one new flint to each 20 rounds; American manuals reckoned a flint lasted about 50 shots (Wikipedia
  'Flintlock mechanism'). The flint grew unreliable after about 10 shots and few worked past 30 (Shooting UK, 'The gun
  that defeated Napoleon'). The British in 1834 estimated one misfire in 6.5 shots all told (via civilwartalk).
-> misfire 0.097 for the first 10 strikes of a flint, rising to 0.35 at 20 (mean 1/6.5 SOURCED, shape DERIVED, top
   ASSUMED); a man whose flint has struck 20 times and fails fixes a new one (30 s ASSUMED). Rain doubles it (PLACEHOLDER
   as before). Percussion caps (1862) keep the flat 1%.

## Baker rifle (eras/napoleonic_1815.py TRIAL_BY_WEAPON, RPM_FACTOR; 'rifles' share in a battle file)
- Baker: 32 of 34 hits on a man-shaped target at 100 yd, 22 of 24 at 200 yd; sighted for 100 and 200 yd, 'could be used
  with effect up to 300 yards' (Willoughby Verner via American Rifleman 'The Baker Rifle at Waterloo'). Woolwich, Feb
  1800: 11 of 12 shots into a 6 ft circle at 300 yd (Wikipedia 'Baker rifle', citing Verner 1899). Board of Ordnance:
  effective range about 150 yd for the rifle, under 100 for the musket (Blumberg, Warfare History Network).
- A trained soldier fired three rounds a minute with the musket, a rifleman about two (Wikipedia 'Rifled musket');
  Baker averaged two a minute (henrykrank 'A brief history of the Baker rifle').
-> curve = Baker's scores x0.7 (ordinary vs well-handled ratio of the 1855 rifle-musket trials) DERIVED; 300 yd held at
   the musket's figure; nil beyond 400 yd ASSUMED. Loading x2/3 DERIVED. Before this the 1815 era used the musket curve
   for every weapon, and the sound label sent 1815 muskets as 'rifle' (fixed: by weapon name).

## Point and edge (sim/behavior_napoleonic.py _blade; wounds 'sword'; behavior_musket THRUST_X)
- French heavy cavalry swords made for the thrust, light cavalry sabres for the cut (historyofwar 'Sabre (Napoleonic)';
  PBS 'Weapons of the Grande Armee'); the British 1796 patterns were cutting blades (hroarr 'Napoleonic flame war').
- De Brack: 'Thrust, thrust as much as you can; you will throw to the ground all you touch'; the thrust is harder to make
  and can sprain the wrist or lose the sword; a cut from a curved blade 'much easier to survive' (Gevaert, Acta Periodica
  Duellatorum 2016). No counts of deaths by thrust and by cut were found (Larrey's cases are single cases).
-> French cuirassiers, carabiniers and dragoons thrust ('sword'), everyone else cuts ('sabre'); a battle file can set
   blade='thrust'/'cut'. A thrust kills twice as often as a cut (THRUST_X ASSUMED) and falls on the body and face
   (parts ASSUMED); cuts keep the BJMH head/arm shares.

## Fear by weapon (behavior_musket ART_FEAR; human.comrade_hit)
- Fear-to-casualty ratios (Goldhamer, RAND RM-733, Korea, POW interviews): air 1.22, artillery 0.91, infantry weapons
  0.74 (via DTIC AD0632254 Table 10). WWII (Janis in The American Soldier vol. II): most frightening 88 mm 48%, dive
  bomber 20%, mortar 13%, horizontal bomber 12%, light MG 7%; rifle fire none. Spanish Civil War (Dollard, Fear in
  Battle): bomb fragments 36%, mortar 22%, artillery 18%, bayonet or knife 16% (ibid.). Canister was the round most
  feared by Civil War infantry (civilwarmed 'We bury our dead').
-> a man struck down by roundshot, shell or canister frightens the men beside him 0.91/0.74 = 1.23 times as much as one
   hit by a ball (DERIVED; Korea is the nearest war with a ratio). Kept for the WWII tables: the 1942 survey figures.
   Edged weapons: feared out of all proportion (Dollard) but no ratio to their casualties - not given a factor.

## Carbines and pistols (researched, not modelled)
- The carbine was a shortened musket, its short barrel cutting range and accuracy; some armies armed only a few
  flankers per squadron with it (Russian: 16 a squadron); at Eylau chasseurs a cheval met a charge with a carbine volley
  at 6 yd (historyofwar 'Carbine, Napoleonic'). The Paget carbine (16 in barrel, 1808) was easy to load mounted but
  short-ranged (militaryheritage); the 1842 Victoria carbine was 'woefully inaccurate past 50 yards' (historynet).
  Cavalry that waited to receive a charge with fire was ridden through (allthingsliberty 'Swords before pistols').
-> Not modelled: mounted fire was a skirmishing sideshow with no casualty figures to fit. The one effect that decides
   fights - a halted body of horse meeting a charge loses - is already in _horse_meet (-0.4 for halted). Backlog.

## Bodies thrown (sim/artillery.py _throw; World.throw; player and renderer)
- A shell 'caught a Virginia gunner between the shoulder blades and flung his lifeless body three feet into the air'
  (Fredericksburg; Taylor 2015 via civilwarmed 'Supposed to be dead'). A near burst: 'I was whirled about in the air like
  a feather, thrown to the ground on my hands and knees' - he lived (Vicksburg 1863, Wells diary, Civil War Monitor
  'Narrow escapes'). A shell bursting about ten feet off: a man hit in the hip 'went up into the air like a bird' (letter,
  oocities 'Effects of artillery fire'). A magazine explosion threw bodies hundreds of feet (Fort Lyon 1863, Emerging
  Civil War) - a magazine, not a field shell; not modelled.
- Roundshot: one shot killed a captain and 25 men of the 40th at Waterloo (paperspast 1916). A 6-pdr ball is 2.8 kg at
  439 m/s at the muzzle (Wikipedia 'M1841 6-pounder'). Going through a file it gives each man a small share of its
  momentum: a quarter of 2.8 x 300 to a 70 kg man is about 3 m/s - knocked down along the shot's line, not thrown up.
-> shell bursting within 3 m (ASSUMED) of a man it strikes down: thrown away from the burst 1-3 m, up to 0.9 m high
   (SOURCED height, spread ASSUMED); roundshot: knocked 0.2-1 m along the shot (DERIVED). Canister, case and musket
   balls: no throw.

## Defending posts (for the defence tactics, Dec 2026)
- Hougoumont: three companies of the 2nd Coldstream, held in reserve behind the farm, were sent against the French who
  had got round to the north gate; the gate was closed and the men who got in killed (napoleon-series 'Hougoumont';
  HistoryNet). The north gate was kept open for reinforcements, supplies and ammunition (warhistory.org Coldstream).
  Reinforced through the day (Adam's and H. Halkett's brigades).
- La Haye Sainte: about 400 KGL held nearly five hours, reinforced by up to 800 men; fell between 18:00 and 18:30 when
  the ammunition ran out (erenow/Barbero; Wikipedia); then held by the French.
- Gemioncourt (Quatre Bras): held by the 5th Dutch militia, lost, retaken and lost (Wikipedia citing De Bas &
  Wommersom). Bossu Wood cleared by Jerome and retaken by the Guards.
- Rorke's Drift: about 18:00 the defenders drew back from the hospital end behind the biscuit-box barricade across the
  yard (Chard's report; Wikipedia).
- Ammunition: at Hougoumont a driver of the Royal Waggon Train (probably Pte Joshua Brewer) took a tumbril of musket
  ammunition to the farm late in the day (account quoted at ageofrevolution.org; Wikipedia 'Hougoumont'); the Waterloo
  Uncovered digs suggest the route along the hollow way was mostly under cover. La Haye Sainte: Baring's men, out of
  rifle ammunition, told him they would stand by him but must have ammunition (Baring's account); the farm fell.
