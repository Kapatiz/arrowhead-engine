# Bench report: rt3.jsonl

3 runs

## post_retake_1815 (3 seeds)
- PASS when the garrison is driven out the reserve is sent to retake the post within 2 minutes: 3/3 (need 60%)  [Hougoumont: three companies of the Coldstream held in reserve behind the farm were sent at once against the French who had got in at the north gate (napoleon-series 'Hougoumont'; HistoryNet). Delay ASSUMED]
- PASS the post is taken back at least once: 2/3 (need 60%)  [Gemioncourt was lost, retaken and lost; Bossu Wood was cleared and retaken by the Guards (Wikipedia Quatre Bras; De Bas & Wommersom). Pass rate ASSUMED]
  - Militia battalion (farm): down 34% (range 2%-59%), captured avg 55, routed 3/3
  - Reserve battalion: down 4% (range 2%-5%), captured avg 7, routed 0/3
  - French 1st battalion: down 0% (range 0%-1%), captured avg 0, routed 2/3
  - French 2nd battalion: down 1% (range 1%-2%), captured avg 0, routed 2/3
  - French 3rd battalion: down 2% (range 0%-6%), captured avg 0, routed 0/3
  - sync peak share 0.39, start IQR 1.4s, ragged 1.33 m, rounds/casualty 1266, first shot at 257 m, lines open fire at 62 m, out of ranks at end 1

## Visual criteria (all scenes; not from sources)
- FAIL battalions do not start moving all in the same second (peak share <=0.35): median 0.39
- FAIL men take several seconds to set off (start spread IQR >=1.5 s): median 1.38