# Bench report: pk3.jsonl

3 runs

## post_retake_1815 (3 seeds)
- PASS when the garrison is driven out the reserve is sent to retake the post within 2 minutes: 3/3 (need 60%)  [Hougoumont: three companies of the Coldstream held in reserve behind the farm were sent at once against the French who had got in at the north gate (napoleon-series 'Hougoumont'; HistoryNet). Delay ASSUMED]
- PASS the post is taken back at least once: 2/3 (need 60%)  [Gemioncourt was lost, retaken and lost; Bossu Wood was cleared and retaken by the Guards (Wikipedia Quatre Bras; De Bas & Wommersom). Pass rate ASSUMED]
  - Militia battalion (farm): down 36% (range 2%-56%), captured avg 59, routed 2/3
  - Reserve battalion: down 1% (range 0%-2%), captured avg 3, routed 0/3
  - French 1st battalion: down 0% (range 0%-0%), captured avg 0, routed 2/3
  - French 2nd battalion: down 0% (range 0%-0%), captured avg 0, routed 2/3
  - French 3rd battalion: down 0% (range 0%-0%), captured avg 0, routed 2/3
  - sync peak share 0.36, start IQR 1.8s, ragged 1.53 m, rounds/casualty 1512, first shot at 252 m, lines open fire at 62 m, out of ranks at end 0

## Visual criteria (all scenes; not from sources)
- FAIL battalions do not start moving all in the same second (peak share <=0.35): median 0.36
- PASS men take several seconds to set off (start spread IQR >=1.5 s): median 1.75