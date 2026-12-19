# Bench report: rv3.jsonl

9 runs

## wood_fight_1815 (3 seeds)
- PASS a battalion holding a wood is not driven out by twice its number within 15 minutes of the first shot: 3/3 (need 60%)  [Bossu Wood: the Nassauers held the wood from about 14:00 until Jerome cleared it after 16:15 (napoleon-series ch. 3; Wikipedia). Hougoumont copse: lost to the first attack of a whole division (weaponsandwarfare). Window and odds ASSUMED]
- PASS the fight among the trees is at short range (attackers' median shot under 60 m): 3/3 (need 60%)  [woods were fought for in skirmish order by small groups (thenapoleonicwars.net, Waterloo and Ligny examples - weak); Jerome sent his skirmishers into the Hougoumont wood (napoleon-series). Range ASSUMED]
  - Nassau battalion (wood): down 2% (range 1%-2%), captured avg 0, routed 0/3
  - French 1st battalion: down 2% (range 1%-2%), captured avg 0, routed 0/3
  - French 2nd battalion: down 1% (range 1%-2%), captured avg 0, routed 0/3
  - sync peak share 0.38, start IQR 1.5s, ragged 0.64 m, rounds/casualty 889, first shot at 213 m, lines open fire at 103 m, out of ranks at end 1

## firefight_1815 (3 seeds)
- PASS two regiments in a firefight hit about one to four men a minute between them (0.8-4 while it lasts): 3/3 (need 60%)  [Griffith, Battle Tactics of the Civil War: 1.65 casualties a minute for two 400-man regiments in the open at the opening range (eras/weapons_1862.py [GRIF]); via Grossman, On Killing: a regiment firing at an exposed regiment hit one or two men a minute. Band spans the two readings]
- PASS the lines open fire at short range (50-150 m): 3/3 (need 80%)  [short-range musketry (Wikipedia, Napoleonic tactics); band PLACEHOLDER]
- PASS hundreds of rounds per casualty (50-1000): 3/3 (need 80%)  [Vitoria: hundreds of rounds per casualty (militaryhistoryvisualized; Guibert ~1 in 500); close firefights at the low end]
- FAIL officers about as exposed as their men or up to 1.7 times (ratio 0.6-1.7): 1/3 (need 70%)  [Wikipedia Waterloo-campaign OOB, 12 British battalions 16-19 June: ratio 0.57-1.35, median 1.05; Peninsular War, British officers vs men killed+wounded per average strength: ratio 1.6 (napoleon-series 'British Casualties, Peninsular War'); 27th at Waterloo 1.6 (royal-irish.com). Band = the span of the sourced ratios]
- PASS decided by one side giving way, not mutual destruction (loser <=45% down): 3/3 (need 80%)  [Muir: morale decided infantry fights; threshold PLACEHOLDER]
  - British battalion: down 3% (range 2%-3%), captured avg 0, routed 0/3
  - French battalion: down 4% (range 3%-4%), captured avg 0, routed 0/3
  - sync peak share 0.37, start IQR 1.6s, ragged 0.69 m, rounds/casualty 274, first shot at 98 m, lines open fire at 97 m, out of ranks at end 1

## flank_attack_1862 (3 seeds)
- FAIL struck in the flank while fighting to its front, the regiment gives way within 8 minutes of the flank fire: 1/3 (need 60%)  [Antietam, West Woods: Sedgwick's division, hit in the flank, lost 2,200 of 5,300 men in about twenty minutes and fell back (NPS; battlefields.org). Window ASSUMED]
- FAIL it loses men faster once the flank fire starts than before (rate x2 or more): 1/3 (need 60%)  [West Woods (NPS): torn by fire from three directions; du Picq / McQuie: the flank decides. Ratio ASSUMED]
  - Union regiment: down 5% (range 3%-9%), captured avg 9, routed 1/3
  - Confederate regiment: down 0% (range 0%-1%), captured avg 0, routed 0/3
  - Flanking regiment: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - sync peak share 0.22, start IQR 2.5s, ragged 1.03 m, rounds/casualty 212, first shot at 398 m, lines open fire at 96 m, out of ranks at end 0

## Visual criteria (all scenes; not from sources)
- PASS battalions do not start moving all in the same second (peak share <=0.35): median 0.31
- PASS men take several seconds to set off (start spread IQR >=1.5 s): median 1.94