# Individual weapons and what they did to soldiers

## Muskets and rifles
- Flintlock misfires about 2 in 13 rounds; the percussion cap reduced misfires "to almost nil" (Woolwich trials, quoted
  at civilwartalk 'Flintlock vs. Percussion misfire rate'); French 1777 musket about 1 in 6 (eras/napoleonic_1815.py).
  -> MISFIRE 1815 1/6 dry, 1860s 0.01 dry (rain values PLACEHOLDER).
- Flints dulled after about 30-50 shots and fouling made ramming harder after a few rounds (historyrise 'The role of
  the weapon at Waterloo'); replica rifle-muskets became hard to ram after about 20 rounds (civilwartalk 'Misfire rate',
  first-hand, anecdotal). -> not modelled yet (backlog).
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
  (Napoleonic)'). -> not yet distinguished in the wound tables (backlog).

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
