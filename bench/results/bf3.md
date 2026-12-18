# Bench report: bf3.jsonl

12 runs

## firefight_1815 (3 seeds)
- PASS a regiment's fire hits about one or two men a minute (0.5-3 on each side while the firefight lasts): 2/3 (need 60%)  [Griffith (Battle Tactics of the Civil War, via Grossman, On Killing): a Napoleonic or Civil War regiment of 200-1,000 men firing at an exposed enemy regiment hit only one or two men a minute; firefights went on until exhaustion or nightfall. Band around his figure ASSUMED]
- PASS the lines open fire at short range (50-150 m): 3/3 (need 80%)  [short-range musketry (Wikipedia, Napoleonic tactics); band PLACEHOLDER]
- PASS hundreds of rounds per casualty (50-1000): 3/3 (need 80%)  [Vitoria: hundreds of rounds per casualty (militaryhistoryvisualized; Guibert ~1 in 500); close firefights at the low end]
- FAIL officers about as exposed as their men or up to 1.7 times (ratio 0.6-1.7): 2/3 (need 70%)  [Wikipedia Waterloo-campaign OOB, 12 British battalions 16-19 June: ratio 0.57-1.35, median 1.05; Peninsular War, British officers vs men killed+wounded per average strength: ratio 1.6 (napoleon-series 'British Casualties, Peninsular War'); 27th at Waterloo 1.6 (royal-irish.com). Band = the span of the sourced ratios]
- PASS decided by one side giving way, not mutual destruction (loser <=45% down): 3/3 (need 80%)  [Muir: morale decided infantry fights; threshold PLACEHOLDER]
  - British battalion: down 4% (range 3%-5%), captured avg 0, routed 1/3
  - French battalion: down 5% (range 4%-5%), captured avg 0, routed 2/3
  - sync peak share 0.44, start IQR 1.2s, ragged 0.88 m, rounds/casualty 274, first shot at 100 m, lines open fire at 97 m, out of ranks at end 7

## column_vs_line_1815 (3 seeds)
- PASS the column is checked and driven back: 3/3 (need 60%)  [Picton at Quatre Bras: volley into the deploying mass, then the charge (Siborne's account); Waterloo, d'Erlon's columns recoiled (projecthougoumont; napoleonguide). Share ASSUMED]
- PASS the line charges after its fire: 3/3 (need 50%)  [Picton's 'Charge!' after the volley (Siborne); share ASSUMED]
- PASS the column loses more than the line (x1.5): 3/3 (need 60%)  [the line overlapped the column and more muskets bore on it (projecthougoumont); ratio ASSUMED]
  - British battalion: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - French battalion (column): down 4% (range 2%-7%), captured avg 21, routed 3/3
  - sync peak share 0.38, start IQR 1.3s, ragged 1.86 m, rounds/casualty 201, first shot at 425 m, lines open fire at 64 m, out of ranks at end 0

## line_cav_flank (3 seeds)
- PASS battalion caught in line is broken: 3/3 (need 70%)  [napoleonguide.com (troops caught in the open by horsemen usually suffered horrendous casualties); 69th at Quatre Bras]
- PASS heavy loss (>=20%): 3/3 (need 60%)  [69th at Quatre Bras ~28% of 533 (Wikipedia OOB) ; threshold PLACEHOLDER]
  - Battalion in line: down 23% (range 21%-26%), captured avg 26, routed 3/3
  - Cuirassiers: down 10% (range 8%-12%), captured avg 0, routed 0/3
  - sync peak share 0.36, start IQR 1.2s, ragged 0.48 m, rounds/casualty 68, lines open fire at nan m, out of ranks at end 1

## cav_reserve_1815 (3 seeds)
- PASS a fresh reserve beats blown, scattered horse (the blown regiment gives way first): 3/3 (need 70%)  [Waterloo: the Union Brigade, horses blown and men scattered, overwhelmed by a countercharge of fresh French lancers and cuirassiers (warfarehistorynetwork; Warlord; history-hit). Pass rate ASSUMED]
- PASS the losers of the cavalry fight lose more men than the winners: 3/3 (need 70%)  [du Picq: the losses fall in the flight; Union Brigade losses at Waterloo. Direction sourced, margin not]
  - Heavy dragoons (blown): down 49% (range 32%-60%), captured avg 0, routed 0/3
  - Lancers (fresh): down 6% (range 0%-18%), captured avg 0, routed 0/3
  - 

## Visual criteria (all scenes; not from sources)
- FAIL battalions do not start moving all in the same second (peak share <=0.35): median 0.40
- FAIL men take several seconds to set off (start spread IQR >=1.5 s): median 1.19