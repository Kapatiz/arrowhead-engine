# Bench report: v9a.jsonl

15 runs

## firefight_1815 (3 seeds)
- PASS the lines open fire at short range (50-150 m): 3/3 (need 80%)  [short-range musketry (Wikipedia, Napoleonic tactics); band PLACEHOLDER]
- PASS hundreds of rounds per casualty (50-1000): 3/3 (need 80%)  [Vitoria: hundreds of rounds per casualty (militaryhistoryvisualized; Guibert ~1 in 500); close firefights at the low end]
- FAIL officers about as exposed as their men (ratio 0.6-1.4): 0/3 (need 70%)  [Wikipedia Waterloo-campaign OOB, 12 British battalions 16-19 June: officers 54.8% vs men 53.1% down, ratio 0.57-1.35, median 1.05]
- PASS decided by one side giving way, not mutual destruction (loser <=45% down): 3/3 (need 80%)  [Muir: morale decided infantry fights; threshold PLACEHOLDER]
  - British battalion: down 16% (range 13%-18%), captured avg 0, routed 0/3
  - French battalion: down 16% (range 15%-18%), captured avg 0, routed 1/3
  - sync peak share 0.53, start IQR 0.9s, ragged 0.77 m, rounds/casualty 78, first shot at 403 m, lines open fire at 80 m, out of ranks at end 6

## firefight_1862 (3 seeds)
- PASS firefight range about 100 yards (median 50-150 m): 3/3 (need 80%)  [Hess, Civil War Infantry Tactics: average combat range just under 100 yards]
- PASS long, indecisive firefight (>=5 min of firing): 3/3 (need 70%)  [Griffith, Battle Tactics of the Civil War: firefights that rarely achieved decisive results]
- PASS officers more exposed than their men, about as Fox found (ratio 1.1-1.8): 3/3 (need 70%)  [Fox, Regimental Losses ch. IV: killed+wounded officers 27% vs men 21% at Gettysburg, 21.3% vs 17.9% at Shiloh; killed 1:16 vs 1:28 war-wide]
  - Union regiment: down 2% (range 1%-3%), captured avg 0, routed 0/3
  - Confederate regiment: down 2% (range 1%-2%), captured avg 0, routed 0/3
  - sync peak share 0.21, start IQR 2.6s, ragged 0.45 m, rounds/casualty 218, first shot at 364 m, lines open fire at 93 m, out of ranks at end 0

## assault_wall_1862 (3 seeds)
- PASS attackers stop and fire instead of closing: 3/3 (need 70%)  [Griffith; Buechler, Civil War History 1961: bayonet seldom used; threshold PLACEHOLDER]
- FAIL defenders behind the wall lose far less (ratio <=0.5): 2/3 (need 70%)  [cover; ratio PLACEHOLDER]
  - Regiment at the wall: down 1% (range 0%-1%), captured avg 0, routed 0/3
  - Attacking regiment 1: down 1% (range 1%-2%), captured avg 0, routed 0/3
  - Attacking regiment 2: down 2% (range 1%-3%), captured avg 0, routed 0/3
  - sync peak share 0.21, start IQR 2.5s, ragged 0.47 m, rounds/casualty 270, first shot at 376 m, lines open fire at 135 m, out of ranks at end 0

## lane_misread (3 seeds)
- FAIL the regiment beside the one that misread goes back too (Hobson asked, was told yes): 1/3 (need 60%)  [Rodes, O.R. 19/1 p.1037-38 (share of runs ASSUMED)]
- PASS the whole brigade can leave the road (>=80% of men), as Rodes reports: 1/3 (need 30%)  [Rodes: not more than 40 men stayed. One documented case: the sim should reproduce it in some runs, not force it (share ASSUMED)]
  - Union regiment 1: down 1% (range 1%-1%), captured avg 0, routed 0/3
  - Union regiment 2: down 1% (range 1%-1%), captured avg 0, routed 0/3
  - Union regiment 3: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - Flanking regiment: down 1% (range 0%-3%), captured avg 0, routed 0/3
  - 26th Alabama: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - 12th Alabama: down 2% (range 1%-3%), captured avg 0, routed 0/3
  - 3rd Alabama: down 1% (range 0%-2%), captured avg 0, routed 0/3
  - 5th Alabama: down 2% (range 1%-3%), captured avg 0, routed 0/3
  - 6th Alabama: down 6% (range 4%-7%), captured avg 3, routed 0/3
  - sync peak share 0.52, start IQR 1.3s, ragged 0.45 m, rounds/casualty 223, first shot at 194 m, lines open fire at 96 m, out of ranks at end 0

## lane_hold (3 seeds)
- PASS without the misreading the brigade mostly stays (<=40% go back): 3/3 (need 70%)  [the Confederates held the Sunken Road for about three hours before the collapse (NPS); threshold ASSUMED]
  - Union regiment 1: down 1% (range 0%-2%), captured avg 0, routed 0/3
  - Union regiment 2: down 1% (range 0%-2%), captured avg 0, routed 0/3
  - Union regiment 3: down 0% (range 0%-1%), captured avg 0, routed 0/3
  - Flanking regiment: down 3% (range 1%-5%), captured avg 0, routed 0/3
  - 26th Alabama: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - 12th Alabama: down 0% (range 0%-1%), captured avg 0, routed 0/3
  - 3rd Alabama: down 2% (range 1%-2%), captured avg 0, routed 0/3
  - 5th Alabama: down 1% (range 0%-2%), captured avg 0, routed 0/3
  - 6th Alabama: down 12% (range 7%-19%), captured avg 9, routed 0/3
  - sync peak share 0.52, start IQR 1.3s, ragged 0.45 m, rounds/casualty 181, first shot at 194 m, lines open fire at 96 m, out of ranks at end 0

## Visual criteria (all scenes; not from sources)
- FAIL battalions do not start moving all in the same second (peak share <=0.35): median 0.42
- FAIL men take several seconds to set off (start spread IQR >=1.5 s): median 1.38