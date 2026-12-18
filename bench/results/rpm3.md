# Bench report: rpm3.jsonl

12 runs

## firefight_1815 (3 seeds)
- PASS two regiments in a firefight hit about one to four men a minute between them (0.8-4 while it lasts): 3/3 (need 60%)  [Griffith, Battle Tactics of the Civil War: 1.65 casualties a minute for two 400-man regiments in the open at the opening range (eras/weapons_1862.py [GRIF]); via Grossman, On Killing: a regiment firing at an exposed regiment hit one or two men a minute. Band spans the two readings]
- PASS the lines open fire at short range (50-150 m): 3/3 (need 80%)  [short-range musketry (Wikipedia, Napoleonic tactics); band PLACEHOLDER]
- PASS hundreds of rounds per casualty (50-1000): 3/3 (need 80%)  [Vitoria: hundreds of rounds per casualty (militaryhistoryvisualized; Guibert ~1 in 500); close firefights at the low end]
- FAIL officers about as exposed as their men or up to 1.7 times (ratio 0.6-1.7): 1/3 (need 70%)  [Wikipedia Waterloo-campaign OOB, 12 British battalions 16-19 June: ratio 0.57-1.35, median 1.05; Peninsular War, British officers vs men killed+wounded per average strength: ratio 1.6 (napoleon-series 'British Casualties, Peninsular War'); 27th at Waterloo 1.6 (royal-irish.com). Band = the span of the sourced ratios]
- PASS decided by one side giving way, not mutual destruction (loser <=45% down): 3/3 (need 80%)  [Muir: morale decided infantry fights; threshold PLACEHOLDER]
  - British battalion: down 3% (range 2%-3%), captured avg 0, routed 0/3
  - French battalion: down 4% (range 3%-4%), captured avg 0, routed 0/3
  - sync peak share 0.37, start IQR 1.6s, ragged 0.69 m, rounds/casualty 274, first shot at 98 m, lines open fire at 97 m, out of ranks at end 1

## column_vs_line_1815 (3 seeds)
- PASS the column is checked and driven back: 3/3 (need 60%)  [Picton at Quatre Bras: volley into the deploying mass, then the charge (Siborne's account); Waterloo, d'Erlon's columns recoiled (projecthougoumont; napoleonguide). Share ASSUMED]
- PASS the line charges after its fire: 3/3 (need 50%)  [Picton's 'Charge!' after the volley (Siborne); share ASSUMED]
- PASS the column loses more than the line (x1.5): 3/3 (need 60%)  [the line overlapped the column and more muskets bore on it (projecthougoumont); ratio ASSUMED]
  - British battalion: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - French battalion (column): down 9% (range 2%-20%), captured avg 44, routed 3/3
  - sync peak share 0.39, start IQR 1.3s, ragged 1.91 m, rounds/casualty 238, first shot at 421 m, lines open fire at 62 m, out of ranks at end 0

## line_cav_flank (3 seeds)
- PASS battalion caught in line is broken: 3/3 (need 70%)  [napoleonguide.com (troops caught in the open by horsemen usually suffered horrendous casualties); 69th at Quatre Bras]
- PASS heavy loss (>=20%): 2/3 (need 60%)  [69th at Quatre Bras ~28% of 533 (Wikipedia OOB) ; threshold PLACEHOLDER]
  - Battalion in line: down 26% (range 20%-32%), captured avg 26, routed 3/3
  - Cuirassiers: down 13% (range 12%-15%), captured avg 0, routed 0/3
  - sync peak share 0.41, start IQR 1.4s, ragged 0.48 m, no hits, lines open fire at nan m, out of ranks at end 2

## wood_fight_1815 (3 seeds)
- PASS a battalion holding a wood is not driven out by twice its number within 15 minutes of the first shot: 3/3 (need 60%)  [Bossu Wood: the Nassauers held the wood from about 14:00 until Jerome cleared it after 16:15 (napoleon-series ch. 3; Wikipedia). Hougoumont copse: lost to the first attack of a whole division (weaponsandwarfare). Window and odds ASSUMED]
- PASS the fight among the trees is at short range (attackers' median shot under 60 m): 3/3 (need 60%)  [woods were fought for in skirmish order by small groups (thenapoleonicwars.net, Waterloo and Ligny examples - weak); Jerome sent his skirmishers into the Hougoumont wood (napoleon-series). Range ASSUMED]
  - Nassau battalion (wood): down 2% (range 1%-2%), captured avg 0, routed 0/3
  - French 1st battalion: down 2% (range 1%-2%), captured avg 0, routed 0/3
  - French 2nd battalion: down 1% (range 1%-2%), captured avg 0, routed 0/3
  - sync peak share 0.38, start IQR 1.5s, ragged 0.64 m, rounds/casualty 889, first shot at 213 m, lines open fire at 103 m, out of ranks at end 1

## Visual criteria (all scenes; not from sources)
- FAIL battalions do not start moving all in the same second (peak share <=0.35): median 0.38
- FAIL men take several seconds to set off (start spread IQR >=1.5 s): median 1.42