# Bench report: as3.jsonl

9 runs

## post_noammo_1815 (3 seeds)
- PASS with no ammunition coming, the garrison is driven out before the end: 3/3 (need 60%)  [La Haye Sainte: about 400 KGL held nearly five hours and fell between 18:00 and 18:30 when their ammunition ran out (erenow/Barbero; Wikipedia). Pass rate ASSUMED]
  - Light battalion (farm): down 75% (range 67%-84%), captured avg 262, routed 3/3
  - French 1st battalion: down 1% (range 0%-1%), captured avg 0, routed 0/3
  - French 2nd battalion: down 0% (range 0%-1%), captured avg 0, routed 0/3
  - sync peak share 0.45, start IQR 1.4s, ragged 0.53 m, rounds/casualty 1136, first shot at 189 m, lines open fire at 66 m, out of ranks at end 0

## farm_keep_1815 (3 seeds)
- PASS pressed on its outer wall, the garrison goes back behind the inner barricade: 3/3 (need 60%)  [Rorke's Drift: about 18:00 the defenders drew back from the hospital end behind the biscuit-box wall across the yard (Chard's report; Wikipedia). Pass rate ASSUMED]
- PASS with its inner line it still holds the farm 25 minutes after the first shot (alone, against three battalions): 2/3 (need 60%)  [Rorke's Drift held from the inner line until the Zulus drew off; La Haye Sainte and Hougoumont gave up orchard and garden and held the buildings (Wikipedia; napoleon-series). Window ASSUMED]
  - Militia battalion (farm): down 29% (range 0%-87%), captured avg 74, routed 1/3
  - French 1st battalion: down 1% (range 0%-1%), captured avg 0, routed 0/3
  - French 2nd battalion: down 0% (range 0%-1%), captured avg 0, routed 0/3
  - French 3rd battalion: down 0% (range 0%-0%), captured avg 0, routed 0/3
  - sync peak share 0.39, start IQR 1.3s, ragged 1.56 m, rounds/casualty 1206, first shot at 195 m, lines open fire at 62 m, out of ranks at end 0

## farm_fight_1815 (3 seeds)
- PASS a battalion holding a walled farm is not driven out by twice its number within 20 minutes of the first shot: 3/3 (need 60%)  [La Haye Sainte: about 400 KGL held nearly five hours against repeated attacks until their ammunition ran out (historynewsnetwork, Simms; Wikipedia); Hougoumont held nine hours (warfarehistorynetwork). Gemioncourt (a militia battalion) was lost, retaken and lost (Wikipedia). Window and odds ASSUMED]
- PASS behind the walls it loses far fewer men than the attackers (ratio <=0.5): 2/3 (need 60%)  [Hougoumont: the first assault from the wood cost the French about 1,500 men to the Guards firing from behind the garden wall (Oxford Waterloo 200; weaponsandwarfare). Ratio ASSUMED]
  - Light battalion (farm): down 1% (range 1%-2%), captured avg 0, routed 0/3
  - French 1st battalion: down 1% (range 1%-1%), captured avg 0, routed 0/3
  - French 2nd battalion: down 0% (range 0%-1%), captured avg 0, routed 0/3
  - sync peak share 0.42, start IQR 1.3s, ragged 0.65 m, rounds/casualty 1033, first shot at 198 m, lines open fire at 67 m, out of ranks at end 0

## Visual criteria (all scenes; not from sources)
- FAIL battalions do not start moving all in the same second (peak share <=0.35): median 0.43
- FAIL men take several seconds to set off (start spread IQR >=1.5 s): median 1.33