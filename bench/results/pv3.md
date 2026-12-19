# Bench report: pv3.jsonl

8 runs

## firefight_1815 (2 seeds)
- PASS two regiments in a firefight hit about one to four men a minute between them (0.8-4 while it lasts): 2/2 (need 60%)  [Griffith, Battle Tactics of the Civil War: 1.65 casualties a minute for two 400-man regiments in the open at the opening range (eras/weapons_1862.py [GRIF]); via Grossman, On Killing: a regiment firing at an exposed regiment hit one or two men a minute. Band spans the two readings]
- PASS the lines open fire at short range (50-150 m): 2/2 (need 80%)  [short-range musketry (Wikipedia, Napoleonic tactics); band PLACEHOLDER]
- PASS hundreds of rounds per casualty (50-1000): 2/2 (need 80%)  [Vitoria: hundreds of rounds per casualty (militaryhistoryvisualized; Guibert ~1 in 500); close firefights at the low end]
- FAIL officers about as exposed as their men or up to 1.7 times (ratio 0.6-1.7): 0/2 (need 70%)  [Wikipedia Waterloo-campaign OOB, 12 British battalions 16-19 June: ratio 0.57-1.35, median 1.05; Peninsular War, British officers vs men killed+wounded per average strength: ratio 1.6 (napoleon-series 'British Casualties, Peninsular War'); 27th at Waterloo 1.6 (royal-irish.com). Band = the span of the sourced ratios]
- PASS decided by one side giving way, not mutual destruction (loser <=45% down): 2/2 (need 80%)  [Muir: morale decided infantry fights; threshold PLACEHOLDER]
  - British battalion: down 3% (range 3%-3%), captured avg 0, routed 0/2
  - French battalion: down 3% (range 3%-4%), captured avg 0, routed 0/2
  - sync peak share 0.36, start IQR 1.7s, ragged 0.68 m, rounds/casualty 269, first shot at 99 m, lines open fire at 98 m, out of ranks at end 1

## column_vs_line_1815 (2 seeds)
- PASS the column is checked and driven back: 2/2 (need 60%)  [Picton at Quatre Bras: volley into the deploying mass, then the charge (Siborne's account); Waterloo, d'Erlon's columns recoiled (projecthougoumont; napoleonguide). Share ASSUMED]
- PASS the line charges after its fire: 2/2 (need 50%)  [Picton's 'Charge!' after the volley (Siborne); share ASSUMED]
- PASS the column loses more than the line (x1.5): 2/2 (need 60%)  [the line overlapped the column and more muskets bore on it (projecthougoumont); ratio ASSUMED]
  - British battalion: down 0% (range 0%-0%), captured avg 0, routed 0/2
  - French battalion (column): down 3% (range 2%-3%), captured avg 12, routed 2/2
  - sync peak share 0.36, start IQR 1.3s, ragged 1.88 m, rounds/casualty 240, first shot at 420 m, lines open fire at 63 m, out of ranks at end 0

## farm_fight_1815 (2 seeds)
- PASS a battalion holding a walled farm is not driven out by twice its number within 20 minutes of the first shot: 2/2 (need 60%)  [La Haye Sainte: about 400 KGL held nearly five hours against repeated attacks until their ammunition ran out (historynewsnetwork, Simms; Wikipedia); Hougoumont held nine hours (warfarehistorynetwork). Gemioncourt (a militia battalion) was lost, retaken and lost (Wikipedia). Window and odds ASSUMED]
- PASS behind the walls it loses far fewer men than the attackers (ratio <=0.5): 2/2 (need 60%)  [Hougoumont: the first assault from the wood cost the French about 1,500 men to the Guards firing from behind the garden wall (Oxford Waterloo 200; weaponsandwarfare). Ratio ASSUMED]
  - Light battalion (farm): down 1% (range 1%-1%), captured avg 0, routed 0/2
  - French 1st battalion: down 1% (range 1%-1%), captured avg 0, routed 0/2
  - French 2nd battalion: down 1% (range 0%-1%), captured avg 0, routed 0/2
  - sync peak share 0.42, start IQR 1.3s, ragged 0.61 m, rounds/casualty 1305, first shot at 197 m, lines open fire at 67 m, out of ranks at end 0

## guns_squares_1815 (2 seeds)
- PASS the gunners are in the squares (or under the carriages) while the horsemen are among the guns (>=70%): 2/2 (need 70%)  [Waterloo: the guns fired canister as the cavalry approached, then the gunners retired into the squares (Waterloo Association); Lippitt 1865: refuge under the carriages. Share ASSUMED]
- PASS they come back and fire again after the horsemen go off: 2/2 (need 60%)  [Waterloo: the gunners returned to their guns between the charges (Waterloo Association; Warlord). Pass rate PLACEHOLDER]
- PASS few gunners are cut down (<=15% of the crews down): 2/2 (need 60%)  [Waterloo: the French horsemen could not hurt the gunners sheltering in the squares and did not spike or carry off the guns (Waterloo Association). Band ASSUMED]
  - Left square: down 0% (range 0%-0%), captured avg 0, routed 0/2
  - Right square: down 2% (range 1%-2%), captured avg 0, routed 0/2
  - British foot battery: down 3% (range 0%-6%), captured avg 0, routed 0/2
  - Cuirassiers: down 34% (range 33%-35%), captured avg 0, routed 0/2
  - sync peak share 0.10, start IQR 9.2s, ragged 0.44 m, rounds/casualty 60, lines open fire at nan m, out of ranks at end 0

## Visual criteria (all scenes; not from sources)
- FAIL battalions do not start moving all in the same second (peak share <=0.35): median 0.36
- PASS men take several seconds to set off (start spread IQR >=1.5 s): median 1.69