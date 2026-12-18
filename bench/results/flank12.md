# Bench report: flank12.jsonl

12 runs

## flank_attack_1862 (12 seeds)
- FAIL struck in the flank while fighting to its front, the regiment gives way within 8 minutes of the flank fire: 7/12 (need 60%)  [Antietam, West Woods: Sedgwick's division, hit in the flank, lost 2,200 of 5,300 men in about twenty minutes and fell back (NPS; battlefields.org). Window ASSUMED]
- FAIL it loses men faster once the flank fire starts than before (rate x2 or more): 6/12 (need 60%)  [West Woods (NPS): torn by fire from three directions; du Picq / McQuie: the flank decides. Ratio ASSUMED]
  - Union regiment: down 7% (range 2%-14%), captured avg 16, routed 8/12
  - Confederate regiment: down 0% (range 0%-1%), captured avg 0, routed 0/12
  - Flanking regiment: down 0% (range 0%-1%), captured avg 0, routed 0/12
  - sync peak share 0.22, start IQR 2.5s, ragged 1.04 m, rounds/casualty 199, first shot at 397 m, lines open fire at 95 m, out of ranks at end 1

## Visual criteria (all scenes; not from sources)
- PASS battalions do not start moving all in the same second (peak share <=0.35): median 0.22
- PASS men take several seconds to set off (start spread IQR >=1.5 s): median 2.50