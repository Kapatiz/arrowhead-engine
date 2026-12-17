"""Quatre Bras, 16 June 1815: order of battle with strengths and losses.

Source: Wikipedia "Battle of Quatre Bras order of battle" (last edited 19 May 2026), which cites De Bas & Wommersom (1908),
Hofschroer (1998), Muilwijk (2013), Balkoski (1979). The article is flagged as needing more citations.
Allied rows: (name, commander, officers, men, killed off/men, wounded off/men, missing off/men).
French rows: (name, strength) - the article gives no French losses per unit.
"""
ALLIED={
 # Picton's 5th Division (Reserve)
 'pack':  ("Pack's 9th Brigade",'Maj-Gen Sir Denis Pack',[
    ('3/1st Foot (Royal Scots)','Lt-Col Colin Campbell',52,588,(6,60),(12,180),(0,0)),
    ('42nd Highlanders','Lt-Col Sir Robert Macara',39,550,(3,42),(14,228),(0,0)),
    ('2/44th Foot','Lt-Col John Miller Hamerton',36,427,(2,10),(15,94),(0,17)),
    ('92nd Highlanders','Lt-Col John Cameron of Fassiefern',47,568,(6,35),(16,226),(0,0))]),
 'kempt': ("Kempt's 8th Brigade",'Maj-Gen Sir James Kempt',[
    ('1/28th Foot','Col Sir Charles Belson',39,580,(0,11),(4,60),(0,0)),
    ('1/32nd Foot','Maj John Hicks',44,605,(2,21),(20,153),(0,0)),
    ('79th Highlanders','Lt-Col Neil Douglas',46,656,(2,28),(16,258),(1,0)),
    ('1/95th Rifles','Col Sir Andrew Barnard',35,507,(0,8),(4,51),(0,0))]),
 'best':  ("Best's 4th Hanoverian Brigade",'Col Charles Best',[
    ('Landwehr Luneburg','Lt-Col von Ramdohr',24,582,(0,4),(2,8),(0,4)),
    ('Landwehr Munden','Maj von Schmid',37,590,(0,6),(0,14),(0,13)),
    ('Landwehr Osterode','Maj von Reden',35,621,(1,1),(0,3),(0,0)),
    ('Landwehr Verden','Maj von der Decken',34,556,(1,5),(2,14),(2,10))]),
 # Alten's 3rd Division
 'halkett':("Halkett's 5th Brigade",'Maj-Gen Sir Colin Halkett',[
    ('2/30th Foot','Lt-Col Alexander Hamilton',51,579,(0,5),(2,28),(0,0)),
    ('33rd Foot','Lt-Col W. G. K. Elphinstone',41,514,(3,16),(7,67),(0,0)),
    ('2/69th Foot','Lt-Col Charles Morice',38,495,(1,37),(3,109),(0,0)),
    ('2/73rd Foot','Lt-Col William George Harris',39,471,(1,4),(3,44),(0,0))]),
 # Perponcher's 2nd Netherlands Division
 'bylandt':("Bylandt's 1st Brigade",'Gen-Maj van Bylandt',[
    ('27th Jager Bn','Lt-Kol Grunebosch',23,739,(0,3),(1,62),(0,33)),
    ('7th Line Bn','Lt-Kol van den Sande',23,666,(1,6),(1,32),(0,34)),
    ('5th Militia Bn','Lt-Kol Westenberg',22,454,(1,14),(2,42),(0,17)),
    ('7th Militia Bn','Lt-Kol Singendonck',22,622,(0,2),(1,13),(0,77)),
    ('8th Militia Bn','Lt-Kol de Jongh',22,502,(0,6),(1,27),(0,23))]),
 'saxe_weimar':("Saxe-Weimar's 2nd Brigade",'Col Prince Bernhard of Saxe-Weimar',[
    ('2nd Nassau 1st Bn','Kapt Busgen',27,835,(0,5),(1,31),(0,9)),
    ('2nd Nassau 2nd Bn','Maj von Normann',25,819,(1,4),(2,27),(0,0)),
    ('2nd Nassau 3rd Bn','Maj Hechmann',27,819,(0,3),(1,33),(0,0)),
    ('Orange-Nassau 1st Bn','Lt-Kol von Dressel',28,835,(0,1),(0,7),(0,6)),
    ('Orange-Nassau 2nd Bn','Maj Schleyer',22,637,(0,1),(0,12),(0,16))]),
 # Brunswick Corps (Duke of Brunswick killed)
 'brunswick':("Brunswick Corps",'Duke of Brunswick',[
    ('Brunswick Advance Guard','Maj von Rauschenplatt',25,647,(0,9),(4,43),(0,0)),
    ('Brunswick Guard Bn','Maj von Prostler',25,647,(0,15),(5,106),(0,18)),
    ('Brunswick 1st Light Bn','Maj von Holstein',23,649,(0,0),(0,3),(0,22)),
    ('Brunswick 2nd Light Bn','Maj von Brandenstein',21,652,(0,18),(3,49),(0,17)),
    ('Brunswick 3rd Light Bn','Maj von Ebeling',23,649,(0,0),(0,0),(0,0)),
    ('Brunswick 1st Line Bn','Maj Metzner',23,649,(1,16),(2,86),(0,29)),
    ('Brunswick 2nd Line Bn','Maj von Strombeck',27,646,(2,23),(1,162),(0,46)),
    ('Brunswick 3rd Line Bn','Maj von Normann',25,647,(0,4),(1,19),(0,47))]),
 'brunswick_cav':("Brunswick cavalry",'Maj von Cramm',[
    ('Brunswick Hussars','Maj von Cramm',34,656,(2,15),(2,27),(0,23)),
    ('Brunswick Uhlans (1 sqn)','Maj Pott',16,216,(0,4),(0,10),(0,22))]),
 'guards':("Maitland's 1st (Guards) Brigade",'Maj-Gen Peregrine Maitland',[
    ('2/1st Foot Guards','Lt-Col Henry Askew',35,919,(2,23),(4,256),(0,0)),
    ('3/1st Foot Guards','Lt-Col William Stuart',40,982,(2,20),(5,235),(0,0))]),
}
FRENCH={
 'bachelu':("Bachelu's 5th Division",[('1/2nd Light',578),('2/2nd Light',569),('3/2nd Light',577),('4/2nd Light',570),('1/61st Line',423),('2/61st Line',407),
                                      ('1/72nd Line',483),('2/72nd Line',487),('1/108th Line',415),('2/108th Line',406),('3/108th Line',251)]),
 'foy':("Foy's 9th Division",[('1/92nd Line',553),('2/92nd Line',472),('1/93rd Line',471),('2/93rd Line',472),
                              ('1/100th Line',423),('2/100th Line',424),('3/100th Line',246),('1/4th Light',533),('2/4th Light',536),('3/4th Light',535)]),
 'jerome':("Jerome's 6th Division",[('1/1st Light',625),('2/1st Light',625),('3/1st Light',600),('1/3rd Line',600),('2/3rd Line',600),
                                   ('1/1st Line',625),('2/1st Line',600),('3/1st Line',600),('1/2nd Line',600),('2/2nd Line',600),('3/2nd Line',575)]),
 'pire':("Pire's 2nd Cavalry Division",[('1st Chasseurs a cheval',485),('6th Chasseurs a cheval',560),('5th Lancers',412),('6th Lancers',381)]),
 'guiton':("Guiton's cuirassier brigade (Kellermann)",[('8th Cuirassiers',425),('11th Cuirassiers',325)]),
}
ARTILLERY={  # battery: guns
 'Bachelu (18/6th Foot)':'six 6-pdr, two 5.5in how', 'Jerome (3/2nd Foot)':'six 6-pdr, two 5.5in how', 'Foy (1/6th Foot)':'six 6-pdr, two 5.5in how',
 'Pire (2/4th Horse)':'four 6-pdr, two 6in how', 'Reille corps (7/2nd Foot)':'six 12-pdr, two 6in how',
 'Stevenart (Netherlands foot)':'six 6-pdr, two 24-pdr how', 'Bijleveld (Netherlands horse)':'six 6-pdr, two 24-pdr how',
 'Lloyd RA':'five 9-pdr, one 5.5in how', 'Cleeves KGL':'five 9-pdr, one 5.5in how',
}
