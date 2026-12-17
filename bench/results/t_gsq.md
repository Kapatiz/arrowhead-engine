# Bench report: t_gsq.jsonl

9 runs

## guns_squares_1815 (3 seeds)
- PASS the gunners are in the squares (or under the carriages) while the horsemen are among the guns (>=70%): 3/3 (need 70%)  [Waterloo: the guns fired canister as the cavalry approached, then the gunners retired into the squares (Waterloo Association); Lippitt 1865: refuge under the carriages. Share ASSUMED]
- PASS they come back and fire again after the horsemen go off: 3/3 (need 60%)  [Waterloo: the gunners returned to their guns between the charges (Waterloo Association; Warlord). Pass rate PLACEHOLDER]
- PASS few gunners are cut down (<=15% of the crews down): 3/3 (need 60%)  [Waterloo: the French horsemen could not hurt the gunners sheltering in the squares and did not spike or carry off the guns (Waterloo Association). Band ASSUMED]
  - Left square: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - Right square: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - British foot battery: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - Cuirassiers: down 68% (range 63%-74%), captured avg 0, routed 0/3
  - sync peak share 0.13, start IQR 8.6s, ragged 0.43 m, rounds/casualty 40, lines open fire at nan m, out of ranks at end 0

## artillery_open (3 seeds)
- PASS officers lose about as the men do under artillery (ratio <=1.6): 3/3 (need 60%)  [Wikipedia Waterloo-campaign OOB: Wellington's battalions 16-18 June, officers 54.8% vs men 53.1% down; band ASSUMED]
  - Battalion under fire: down 16% (range 16%-16%), captured avg 0, routed 0/3
  - French foot battery: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - sync peak share 0.30, start IQR 1.7s, out of ranks at end 1

## artillery_column (3 seeds)
  - Battalion under fire: down 46% (range 43%-48%), captured avg 0, routed 0/3
  - French foot battery: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - sync peak share 0.31, start IQR 1.6s, out of ranks at end 3

## Visual criteria (all scenes; not from sources)
- PASS battalions do not start moving all in the same second (peak share <=0.35): median 0.30
- PASS men take several seconds to set off (start spread IQR >=1.5 s): median 1.75