# Behaviour bench: what each scene should show, and where that comes from

Scenes are small and on flat synthetic ground, so they test behaviour rules, not one battle's map. Each target
turns a sourced description into a pass/fail check. Where a source gives no number, the threshold is marked
PLACEHOLDER: it only makes the description checkable and can be changed without touching code.

| Scene | What should happen | Source |
|---|---|---|
| square_cav | A steady, formed square is very rarely broken by cavalry alone. Horses swirl round it and do not ride into it. Squares that were broken were usually poor quality, tired, disorganised or discouraged, had damp powder, or had a dead horse crash into them. | Wikipedia, "Battle of Garcia Hernandez" (Commentary): https://en.wikipedia.org/wiki/Battle_of_Garc%C3%ADa_Hern%C3%A1ndez ; Muir, *Tactics and the Experience of Battle in the Age of Napoleon* p.130 (cavalry would not charge home on steady, well-formed infantry; quoted in a review at deepfriedhappymice.com) |
| line_cav_flank | Infantry caught in line by cavalry from the flank usually suffers heavily and breaks. Example: the 69th at Quatre Bras lost about 28% and its King's Colour. | napoleonguide.com, infantry formations; Wikipedia, "Battle of Quatre Bras order of battle" |
| rally_cav | A battalion surprised in tall crops forms a rally square. It mostly survives with significant loss. Horsemen who get inside are killed or taken (42nd at Quatre Bras). | Cornwell excerpt; Wikipedia OOB (42nd: 3+42 killed, 14+228 wounded over the whole day) |
| rear_about | A battalion struck from behind with no time for square turns its rear rank about and volleys. Some horsemen still reach the centre and go for the colours (44th at Quatre Bras). | Cornwell excerpt; essexregiment.co.uk |
| firefight_1815 | Fire opens at short range. Hundreds of rounds are fired per casualty. The fight is decided when one side gives way, not by mutual destruction. | Wikipedia, "Napoleonic tactics" (short-range musket fire); militaryhistoryvisualized.com (Vitoria about 800 rounds per casualty; Guibert about 1 in 500); Muir |
| firefight_1862 | The fight takes place at about 100 yards and turns into a long firefight that rarely ends decisively. | Hess, *The Rifled Musket in Civil War Combat* (average range just under 100 yards); Griffith, *Battle Tactics of the Civil War* (review in muse.jhu.edu) |
| assault_wall_1862 | Attackers halt and fire rather than close with the bayonet. Defenders behind cover lose far less. | Griffith; Buechler, "Give 'em the Bayonet", *Civil War History* 7 (1961) |

Visual criteria (my own, not from sources): a battalion's men should not all start moving in the same second,
and formed ranks should look slightly ragged rather than perfect.

Other sourced behaviour used by the rules:
- Men helped wounded comrades to the rear, sometimes as a way to leave the firing line. Orders forbade leaving the
  ranks on the pretext of carrying the wounded. (AskHistorians answer citing period orders; Napoleonic Medical
  Encyclopedia, "Medical Evacuations": comrades who carried the wounded away were men who did not fight.)
- Infantry sat or lay down, still in formation, to shelter from artillery behind a ridge (Waterloo; erenow
  Waterloo battlefield guide; history.co.uk).

## Leaders (added with sim/leaders.py)
| scene | target | source |
|---|---|---|
| firefight_1862 | officers' exposure 1.1-1.8x the men's | Fox, Regimental Losses ch. IV: Gettysburg officers 27% vs men 21% killed+wounded; Shiloh 21.3% vs 17.9%; war-wide killed 1:16 vs organisation 1:28 |
| firefight_1815 | officers' exposure 0.6-1.4x the men's | Wikipedia Waterloo-campaign OOB, 12 British battalions, 16-19 June: officers 54.8% vs men 53.1% down (ratio 0.57-1.35, median 1.05). Battle-wide figure, includes artillery and cavalry |
| succession_square | square holds though three commanders fall within three minutes | 42nd at Quatre Bras: Macara killed, Dick wounded, Davidson mortally wounded, Campbell kept command; it held |
| lane_misread | the regiment beside the one that misread goes too (>=60% of runs); the whole brigade can leave the road (>=30% of runs) | Rodes's report, O.R. 19/1 p.1037-38 (one documented case; shares ASSUMED) |
| lane_hold | without the misreading the brigade mostly stays | Sunken Road held about three hours (NPS); threshold ASSUMED |
| all | movement starts spread out (visual criteria) | not sourced |
