# Bench report: v8a.jsonl

15 runs

## firefight_1815 (3 seeds)
- PASS the lines open fire at short range (50-150 m): 3/3 (need 80%)  [short-range musketry (Wikipedia, Napoleonic tactics); band PLACEHOLDER]
- PASS hundreds of rounds per casualty (50-1000): 3/3 (need 80%)  [Vitoria: hundreds of rounds per casualty (militaryhistoryvisualized; Guibert ~1 in 500); close firefights at the low end]
- PASS decided by one side giving way, not mutual destruction (loser <=45% down): 3/3 (need 80%)  [Muir: morale decided infantry fights; threshold PLACEHOLDER]
  - British battalion: down 10% (range 8%-12%), captured avg 0, routed 0/3
  - French battalion: down 11% (range 9%-13%), captured avg 0, routed 0/3
  - sync peak share 0.41, start IQR 1.8s, ragged 0.46 m, rounds/casualty 74, first shot at 402 m, lines open fire at 80 m, out of ranks at end 0

## firefight_1862 (3 seeds)
- PASS firefight range about 100 yards (median 50-150 m): 3/3 (need 80%)  [Hess, Civil War Infantry Tactics: average combat range just under 100 yards]
- PASS long, indecisive firefight (>=5 min of firing): 3/3 (need 70%)  [Griffith, Battle Tactics of the Civil War: firefights that rarely achieved decisive results]
- FAIL officers more exposed than their men, about as Fox found (ratio 1.1-1.8): 0/3 (need 70%)  [Fox, Regimental Losses ch. IV: killed+wounded officers 27% vs men 21% at Gettysburg, 21.3% vs 17.9% at Shiloh; killed 1:16 vs 1:28 war-wide]
  - Union regiment: down 2% (range 1%-2%), captured avg 0, routed 0/3
  - Confederate regiment: down 2% (range 1%-2%), captured avg 0, routed 0/3
  - sync peak share 0.20, start IQR 2.6s, ragged 0.45 m, rounds/casualty 175, first shot at 357 m, lines open fire at 93 m, out of ranks at end 1

## line_cav_flank (3 seeds)
- PASS battalion caught in line is broken: 3/3 (need 70%)  [napoleonguide.com (troops caught in the open by horsemen usually suffered horrendous casualties); 69th at Quatre Bras]
- PASS heavy loss (>=20%): 3/3 (need 60%)  [69th at Quatre Bras ~28% of 533 (Wikipedia OOB) ; threshold PLACEHOLDER]
  - Battalion in line: down 23% (range 21%-29%), captured avg 16, routed 3/3
  - Cuirassiers: down 18% (range 16%-22%), captured avg 0, routed 0/3
  - sync peak share 0.37, start IQR 3.5s, ragged 0.47 m, rounds/casualty 14, lines open fire at nan m, out of ranks at end 5

## rear_about (3 seeds)
- PASS rear rank about mostly holds: 3/3 (need 60%)  [44th at Quatre Bras (one case; share PLACEHOLDER)]
- PASS loss moderate (5-35%): 3/3 (need 60%)  [44th: ~138 of 463 down over the whole day (Wikipedia OOB); band PLACEHOLDER]
  - Battalion in line: down 8% (range 5%-12%), captured avg 0, routed 0/3
  - Lancers: down 37% (range 35%-41%), captured avg 0, routed 0/3
  - sync peak share 0.53, start IQR 0.9s, ragged 0.56 m, rounds/casualty 23, lines open fire at nan m, out of ranks at end 0

## square_cav (3 seeds)
- PASS steady square holds: 3/3 (need 90%)  [Wikipedia, Battle of Garcia Hernandez: breaking a steady square was rare; Muir p.130: cavalry would not charge home on steady well-formed infantry]
- FAIL horses do not ride into the square (<=5 inside at once): 1/3 (need 80%)  [Muir p.130 (threshold PLACEHOLDER)]
- PASS infantry losses low (<=10%): 3/3 (need 80%)  [qualitative only; threshold PLACEHOLDER]
  - Veteran battalion (square): down 1% (range 1%-2%), captured avg 0, routed 0/3
  - Lancers: down 20% (range 16%-23%), captured avg 0, routed 0/3
  - sync peak share 0.09, start IQR 9.4s, ragged 0.43 m, rounds/casualty 25, lines open fire at nan m, out of ranks at end 0

## Visual criteria (all scenes; not from sources)
- PASS battalions do not start moving all in the same second (peak share <=0.35): median 0.25
- PASS men take several seconds to set off (start spread IQR >=1.5 s): median 2.50