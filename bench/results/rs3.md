# Bench report: rs3.jsonl

9 runs

## reverse_slope_1815 (3 seeds)
- PASS under artillery fire alone the battalion goes back behind the crest (>=70% hidden from the guns): 3/3 (need 70%)  [Waterloo: Wellington had the infantry move to the reverse slope and lie down (warfarehistorynetwork; erenow battlefield guide). Share ASSUMED]
  - Battalion under fire: down 9% (range 7%-11%), captured avg 0, routed 0/3
  - French foot battery: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - sync peak share 0.34, start IQR 1.5s, out of ranks at end 0

## conceal_crops_1815 (3 seeds)
- PASS under artillery fire it goes back into the tall crops and lies down out of sight (>=70% hidden): 3/3 (need 70%)  [Quatre Bras: tall crops and the Bossu wood made infantry hard targets for the French guns (weaponsandwarfare, 'Kellermann's attack'); crops over seven feet (Waterloo Association). Share ASSUMED]
  - Battalion under fire: down 5% (range 2%-7%), captured avg 0, routed 0/3
  - French foot battery: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - sync peak share 0.42, start IQR 1.3s, out of ranks at end 0

## artillery_open (3 seeds)
- FAIL officers lose about as the men do under artillery (ratio <=1.6): 0/3 (need 60%)  [Wikipedia Waterloo-campaign OOB: Wellington's battalions 16-18 June, officers 54.8% vs men 53.1% down; band ASSUMED]
  - Battalion under fire: down 10% (range 10%-11%), captured avg 0, routed 0/3
  - French foot battery: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - sync peak share 0.30, start IQR 1.7s, out of ranks at end 0

## Visual criteria (all scenes; not from sources)
- PASS battalions do not start moving all in the same second (peak share <=0.35): median 0.30
- PASS men take several seconds to set off (start spread IQR >=1.5 s): median 1.62