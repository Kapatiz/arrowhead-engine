# Bench report: post3.jsonl

6 runs

## post_reserve_1815 (3 seeds)
- PASS the brigadier feeds his reserve into the post before the garrison gives way: 3/3 (need 60%)  [Hougoumont was reinforced again and again while the attacks went on - the Coldstream, then Adam's and H. Halkett's men (napoleon-series 'Hougoumont'; warhistory.org); La Haye Sainte got several hundred more men (erenow, Barbero). Pass rate ASSUMED]
- PASS the reinforced post holds 25 minutes after the first shot against three battalions: 3/3 (need 60%)  [Hougoumont held all day against the better part of two divisions, fed with fresh companies (warfarehistorynetwork). Window and odds ASSUMED]
  - Light battalion (farm): down 16% (range 13%-19%), captured avg 0, routed 1/3
  - Reserve battalion: down 0% (range 0%-0%), captured avg 0, routed 1/3
  - French 1st battalion: down 3% (range 3%-5%), captured avg 0, routed 1/3
  - French 2nd battalion: down 1% (range 0%-2%), captured avg 0, routed 0/3
  - French 3rd battalion: down 2% (range 2%-3%), captured avg 0, routed 1/3
  - sync peak share 0.35, start IQR 1.6s, ragged 0.53 m, rounds/casualty 448, first shot at 281 m, lines open fire at 62 m, out of ranks at end 1

## post_retake_1815 (3 seeds)
- PASS when the garrison is driven out the reserve is sent to retake the post within 2 minutes: 3/3 (need 60%)  [Hougoumont: three companies of the Coldstream held in reserve behind the farm were sent at once against the French who had got in at the north gate (napoleon-series 'Hougoumont'; HistoryNet). Delay ASSUMED]
- PASS the post is taken back at least once: 3/3 (need 60%)  [Gemioncourt was lost, retaken and lost; Bossu Wood was cleared and retaken by the Guards (Wikipedia Quatre Bras; De Bas & Wommersom). Pass rate ASSUMED]
  - Militia battalion (farm): down 85% (range 82%-88%), captured avg 138, routed 3/3
  - Reserve battalion: down 28% (range 2%-77%), captured avg 114, routed 1/3
  - French 1st battalion: down 21% (range 14%-30%), captured avg 87, routed 3/3
  - French 2nd battalion: down 13% (range 12%-15%), captured avg 60, routed 3/3
  - French 3rd battalion: down 0% (range 0%-1%), captured avg 0, routed 1/3
  - sync peak share 0.48, start IQR 1.0s, ragged 1.63 m, rounds/casualty 275, first shot at 252 m, lines open fire at 64 m, out of ranks at end 0

## Visual criteria (all scenes; not from sources)
- FAIL battalions do not start moving all in the same second (peak share <=0.35): median 0.47
- FAIL men take several seconds to set off (start spread IQR >=1.5 s): median 1.03