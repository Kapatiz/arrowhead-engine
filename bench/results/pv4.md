# Bench report: pv4.jsonl

6 runs

## firefight_1815 (2 seeds)
- PASS two regiments in a firefight hit about one to four men a minute between them (0.8-4 while it lasts): 2/2 (need 60%)  [Griffith, Battle Tactics of the Civil War: 1.65 casualties a minute for two 400-man regiments in the open at the opening range (eras/weapons_1862.py [GRIF]); via Grossman, On Killing: a regiment firing at an exposed regiment hit one or two men a minute. Band spans the two readings]
- PASS the lines open fire at short range (50-150 m): 2/2 (need 80%)  [short-range musketry (Wikipedia, Napoleonic tactics); band PLACEHOLDER]
- PASS hundreds of rounds per casualty (50-1000): 2/2 (need 80%)  [Vitoria: hundreds of rounds per casualty (militaryhistoryvisualized; Guibert ~1 in 500); close firefights at the low end]
- FAIL officers about as exposed as their men or up to 1.7 times (ratio 0.6-1.7): 1/2 (need 70%)  [Wikipedia Waterloo-campaign OOB, 12 British battalions 16-19 June: ratio 0.57-1.35, median 1.05; Peninsular War, British officers vs men killed+wounded per average strength: ratio 1.6 (napoleon-series 'British Casualties, Peninsular War'); 27th at Waterloo 1.6 (royal-irish.com). Band = the span of the sourced ratios]
- PASS decided by one side giving way, not mutual destruction (loser <=45% down): 2/2 (need 80%)  [Muir: morale decided infantry fights; threshold PLACEHOLDER]
  - British battalion: down 3% (range 2%-4%), captured avg 0, routed 0/2
  - French battalion: down 4% (range 4%-4%), captured avg 0, routed 0/2
  - sync peak share 0.36, start IQR 1.8s, ragged 0.69 m, rounds/casualty 223, first shot at 97 m, lines open fire at 96 m, out of ranks at end 1

## farm_fight_1815 (2 seeds)
- PASS a battalion holding a walled farm is not driven out by twice its number within 20 minutes of the first shot: 2/2 (need 60%)  [La Haye Sainte: about 400 KGL held nearly five hours against repeated attacks until their ammunition ran out (historynewsnetwork, Simms; Wikipedia); Hougoumont held nine hours (warfarehistorynetwork). Gemioncourt (a militia battalion) was lost, retaken and lost (Wikipedia). Window and odds ASSUMED]
- FAIL behind the walls it loses far fewer men than the attackers (ratio <=0.5): 1/2 (need 60%)  [Hougoumont: the first assault from the wood cost the French about 1,500 men to the Guards firing from behind the garden wall (Oxford Waterloo 200; weaponsandwarfare). Ratio ASSUMED]
  - Light battalion (farm): down 1% (range 0%-1%), captured avg 0, routed 0/2
  - French 1st battalion: down 1% (range 1%-1%), captured avg 0, routed 0/2
  - French 2nd battalion: down 0% (range 0%-0%), captured avg 0, routed 0/2
  - sync peak share 0.37, start IQR 1.5s, ragged 0.58 m, rounds/casualty 1046, first shot at 197 m, lines open fire at 64 m, out of ranks at end 0

## firefight_1862 (2 seeds)
- PASS two regiments in a firefight hit about one to four men a minute between them (0.8-4 while it lasts): 2/2 (need 60%)  [Griffith, Battle Tactics of the Civil War: 1.65 casualties a minute for two 400-man regiments in the open at the opening range (eras/weapons_1862.py [GRIF]); via Grossman, On Killing: a regiment firing at an exposed regiment hit one or two men a minute. Band spans the two readings]
- PASS firefight range about 100 yards (median 50-150 m): 2/2 (need 80%)  [Hess, Civil War Infantry Tactics: average combat range just under 100 yards]
- PASS long, indecisive firefight (>=5 min of firing): 2/2 (need 70%)  [Griffith, Battle Tactics of the Civil War: firefights that rarely achieved decisive results]
- PASS officers more exposed than their men, about as Fox found (ratio 1.1-1.8): 2/2 (need 70%)  [Fox, Regimental Losses ch. IV: killed+wounded officers 27% vs men 21% at Gettysburg, 21.3% vs 17.9% at Shiloh; killed 1:16 vs 1:28 war-wide]
  - Union regiment: down 2% (range 2%-3%), captured avg 0, routed 0/2
  - Confederate regiment: down 1% (range 1%-1%), captured avg 0, routed 0/2
  - sync peak share 0.22, start IQR 2.4s, ragged 0.49 m, rounds/casualty 304, first shot at 348 m, lines open fire at 94 m, out of ranks at end 0

## Visual criteria (all scenes; not from sources)
- PASS battalions do not start moving all in the same second (peak share <=0.35): median 0.30
- PASS men take several seconds to set off (start spread IQR >=1.5 s): median 1.94