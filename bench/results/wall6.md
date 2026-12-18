# Bench report: wall6.jsonl

18 runs

## cover_hold_1862 (6 seeds)
- PASS the regiment takes post along the wall in front of its line (>=70% of men in cover): 6/6 (need 70%)  [Fredericksburg: Confederate infantry in the sunken road behind the stone wall (NPS); Hardee: take advantage of any cover. Share ASSUMED]
- PASS behind the wall it loses far less than the attackers (ratio <=0.35): 4/6 (need 60%)  [Fredericksburg, Marye's Heights: about 8,000 Union vs 1,000-1,500 Confederate casualties (battlefields.org; NPS). Band ASSUMED (no artillery here)]
  - Regiment told to hold: down 1% (range 0%-1%), captured avg 0, routed 0/6
  - Attacking regiment: down 2% (range 1%-3%), captured avg 0, routed 0/6
  - sync peak share 0.24, start IQR 2.3s, ragged 0.49 m, rounds/casualty 231, first shot at 383 m, lines open fire at 94 m, out of ranks at end 0

## cover_attack_wall_1862 (6 seeds)
- PASS the attackers stop at the wall on their way and fire from it (>=50% in cover): 6/6 (need 50%)  [Gettysburg 1 July: the 6th Wisconsin paused at the fence along the pike and fired. Share ASSUMED]
  - Regiment in the open: down 0% (range 0%-1%), captured avg 0, routed 0/6
  - Attacking regiment: down 1% (range 0%-1%), captured avg 0, routed 0/6
  - sync peak share 0.36, start IQR 1.6s, ragged 0.46 m, rounds/casualty 499, first shot at 395 m, lines open fire at 126 m, out of ranks at end 0

## farm_keep_1815 (6 seeds)
- PASS pressed on its outer wall, the garrison goes back behind the inner barricade: 6/6 (need 60%)  [Rorke's Drift: about 18:00 the defenders drew back from the hospital end behind the biscuit-box wall across the yard (Chard's report; Wikipedia). Pass rate ASSUMED]
- PASS with its inner line it still holds the farm 25 minutes after the first shot (alone, against three battalions): 6/6 (need 60%)  [Rorke's Drift held from the inner line until the Zulus drew off; La Haye Sainte and Hougoumont gave up orchard and garden and held the buildings (Wikipedia; napoleon-series). Window ASSUMED]
  - Militia battalion (farm): down 2% (range 1%-4%), captured avg 0, routed 0/6
  - French 1st battalion: down 2% (range 1%-4%), captured avg 0, routed 0/6
  - French 2nd battalion: down 1% (range 0%-1%), captured avg 0, routed 0/6
  - French 3rd battalion: down 1% (range 1%-2%), captured avg 0, routed 0/6
  - sync peak share 0.35, start IQR 1.8s, ragged 1.38 m, rounds/casualty 374, first shot at 197 m, lines open fire at 67 m, out of ranks at end 0

## Visual criteria (all scenes; not from sources)
- PASS battalions do not start moving all in the same second (peak share <=0.35): median 0.29
- PASS men take several seconds to set off (start spread IQR >=1.5 s): median 1.88