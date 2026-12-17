# Bench report: base1.jsonl

28 runs

## square_cav (4 seeds)
- PASS steady square holds: 4/4 (need 90%)  [Wikipedia, Battle of Garcia Hernandez: breaking a steady square was rare; Muir p.130: cavalry would not charge home on steady well-formed infantry]
- FAIL horses do not ride into the square (<=5 inside at once): 3/4 (need 80%)  [Muir p.130 (threshold PLACEHOLDER)]
- PASS infantry losses low (<=10%): 4/4 (need 80%)  [qualitative only; threshold PLACEHOLDER]
  - Veteran battalion (square): down 3% (range 2%-5%), captured avg 0, routed 0/4
  - Lancers: down 26% (range 24%-28%), captured avg 0, routed 0/4
  - sync peak share 0.19, start IQR 3.2s, ragged 0.29 m, rounds/casualty 21

## line_cav_flank (4 seeds)
- FAIL battalion caught in line is broken: 0/4 (need 70%)  [napoleonguide.com (troops caught in the open by horsemen usually suffered horrendous casualties); 69th at Quatre Bras]
- FAIL heavy loss (>=20%): 0/4 (need 60%)  [69th at Quatre Bras ~28% of 533 (Wikipedia OOB) ; threshold PLACEHOLDER]
  - Battalion in line: down 4% (range 2%-5%), captured avg 0, routed 0/4
  - Cuirassiers: down 31% (range 27%-34%), captured avg 0, routed 0/4
  - sync peak share 0.35, start IQR 1.6s, ragged 0.41 m, rounds/casualty 21

## rally_cav (4 seeds)
- PASS rally square mostly survives: 4/4 (need 60%)  [42nd at Quatre Bras (one case; share PLACEHOLDER)]
- PASS horsemen pay for getting close (>=30 down): 4/4 (need 60%)  [42nd: lancers inside bayoneted or taken (threshold PLACEHOLDER)]
  - Highland battalion in rye: down 2% (range 1%-3%), captured avg 0, routed 0/4
  - Lancers: down 21% (range 18%-24%), captured avg 0, routed 0/4
  - sync peak share 0.35, start IQR 1.5s, ragged 0.41 m, rounds/casualty 36

## rear_about (4 seeds)
- FAIL rear rank about mostly holds: 0/4 (need 60%)  [44th at Quatre Bras (one case; share PLACEHOLDER)]
- FAIL loss moderate (5-35%): 0/4 (need 60%)  [44th: ~138 of 463 down over the whole day (Wikipedia OOB); band PLACEHOLDER]
  - Battalion in line: down 97% (range 96%-99%), captured avg 239, routed 4/4
  - Lancers: down 19% (range 15%-21%), captured avg 0, routed 0/4
  - sync peak share 0.78, start IQR 0.4s, ragged 0.32 m, rounds/casualty 18

## firefight_1815 (4 seeds)
- FAIL fire opens at short range (50-150 m): 0/4 (need 80%)  [short-range musketry (Wikipedia, Napoleonic tactics); band PLACEHOLDER]
- FAIL hundreds of rounds per casualty (50-1000): 1/4 (need 80%)  [Vitoria: hundreds of rounds per casualty (militaryhistoryvisualized; Guibert ~1 in 500); close firefights at the low end]
- PASS decided by one side giving way, not mutual destruction (loser <=45% down): 4/4 (need 80%)  [Muir: morale decided infantry fights; threshold PLACEHOLDER]
  - British battalion: down 1% (range 0%-1%), captured avg 0, routed 0/4
  - French battalion: down 1% (range 0%-2%), captured avg 0, routed 0/4
  - sync peak share 0.94, start IQR 0.1s, ragged 3.15 m, rounds/casualty 46, first shot at 421 m

## firefight_1862 (4 seeds)
- FAIL firefight range about 100 yards (median 50-150 m): 0/4 (need 80%)  [Hess, Civil War Infantry Tactics: average combat range just under 100 yards]
- PASS long, indecisive firefight (>=5 min of firing): 4/4 (need 70%)  [Griffith, Battle Tactics of the Civil War: firefights that rarely achieved decisive results]
  - Union regiment: down 0% (range 0%-0%), captured avg 0, routed 0/4
  - Confederate regiment: down 0% (range 0%-0%), captured avg 0, routed 0/4
  - sync peak share 0.99, start IQR 0.0s, ragged 1.93 m, rounds/casualty 91, first shot at 416 m

## assault_wall_1862 (4 seeds)
- PASS attackers stop and fire instead of closing: 4/4 (need 70%)  [Griffith; Buechler, Civil War History 1961: bayonet seldom used; threshold PLACEHOLDER]
- PASS defenders behind the wall lose far less (ratio <=0.5): 3/4 (need 70%)  [cover; ratio PLACEHOLDER]
  - Regiment at the wall: down 1% (range 0%-1%), captured avg 0, routed 0/4
  - Attacking regiment 1: down 1% (range 0%-2%), captured avg 0, routed 0/4
  - Attacking regiment 2: down 2% (range 0%-2%), captured avg 0, routed 0/4
  - sync peak share 1.00, start IQR 0.0s, ragged 0.31 m, rounds/casualty 277, first shot at 376 m

## Visual criteria (all scenes; not from sources)
- FAIL battalions do not start moving all in the same second (peak share <=0.35): median 0.98
- FAIL men take several seconds to set off (start spread IQR >=1.5 s): median 0.00