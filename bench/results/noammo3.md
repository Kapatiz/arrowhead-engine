# Bench report: noammo3.jsonl

9 runs

## post_noammo_1815 (3 seeds)
- PASS with no ammunition coming, the garrison is driven out before the end: 3/3 (need 60%)  [La Haye Sainte: about 400 KGL held nearly five hours and fell between 18:00 and 18:30 when their ammunition ran out (erenow/Barbero; Wikipedia). Pass rate ASSUMED]
  - Light battalion (farm): down 38% (range 32%-46%), captured avg 125, routed 3/3
  - French 1st battalion: down 3% (range 3%-4%), captured avg 0, routed 0/3
  - French 2nd battalion: down 1% (range 1%-2%), captured avg 0, routed 0/3
  - sync peak share 0.42, start IQR 1.4s, ragged 0.92 m, rounds/casualty 382, first shot at 189 m, lines open fire at 69 m, out of ranks at end 0

## post_ammo_1815 (3 seeds)
- PASS a cart of cartridges reaches the garrison when it runs short: 3/3 (need 60%)  [Hougoumont: the north gate was kept open for ammunition (warhistory.org); a driver of the Royal Waggon Train took a tumbril of musket ammunition to the farm late in the day (ageofrevolution.org; Wikipedia). Pass rate ASSUMED]
- PASS with its ammunition made up it holds the farm 20 minutes after the first shot: 3/3 (need 60%)  [Hougoumont held all day, resupplied (Wikipedia; warfarehistorynetwork). Window ASSUMED]
  - Light battalion (farm): down 5% (range 4%-5%), captured avg 0, routed 0/3
  - French 1st battalion: down 11% (range 9%-12%), captured avg 0, routed 0/3
  - French 2nd battalion: down 4% (range 3%-4%), captured avg 0, routed 0/3
  - sync peak share 0.42, start IQR 1.4s, ragged 0.71 m, rounds/casualty 328, first shot at 189 m, lines open fire at 69 m, out of ranks at end 5

## flank_attack_1862 (3 seeds)
- FAIL struck in the flank while fighting to its front, the regiment gives way within 8 minutes of the flank fire: 1/3 (need 60%)  [Antietam, West Woods: Sedgwick's division, hit in the flank, lost 2,200 of 5,300 men in about twenty minutes and fell back (NPS; battlefields.org). Window ASSUMED]
- FAIL it loses men faster once the flank fire starts than before (rate x2 or more): 1/3 (need 60%)  [West Woods (NPS): torn by fire from three directions; du Picq / McQuie: the flank decides. Ratio ASSUMED]
  - Union regiment: down 5% (range 3%-9%), captured avg 9, routed 1/3
  - Confederate regiment: down 0% (range 0%-1%), captured avg 0, routed 0/3
  - Flanking regiment: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - sync peak share 0.22, start IQR 2.5s, ragged 1.03 m, rounds/casualty 212, first shot at 398 m, lines open fire at 96 m, out of ranks at end 0

## Visual criteria (all scenes; not from sources)
- FAIL battalions do not start moving all in the same second (peak share <=0.35): median 0.41
- FAIL men take several seconds to set off (start spread IQR >=1.5 s): median 1.44