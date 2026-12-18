"""Standard test scenes for the behaviour bench. Each scene is a small, battle-independent situation with an outcome
that sources describe (see bench/TARGETS.md). Scenes are built on flat synthetic ground so that results depend on
behaviour, not on one battle's map. Positions in metres, x east, y south; 'north' is towards y=0.

scene(name, seed) -> battle spec (same format as battles/<name>/battle.py)
"""
import numpy as np

W_=(0,0,1000,1400)

def _map(kind='open',wall=None):
    x0,y0,x1,y1=W_; H=np.zeros((y1-y0,x1-x0),np.float32); G=np.zeros_like(H,dtype=np.int16)
    if kind=='crops': G[:]=2                                   # tall rye/wheat: hides men on foot, not riders
    if kind=='crops_behind':                                    # open grass, with a field of tall rye from y=670 to 760
        ys=np.arange(y0,y1); G[((ys>=670)&(ys<760))[:,None].repeat(x1-x0,1)]=2
    if kind=='ridge_y':                                         # a low rise running east-west at y=680 (reverse slope behind it)
        ys=np.arange(y0,y1,dtype=np.float32); H[:]=3.0*np.exp(-((ys-680.0)/30.0)**2)[:,None]
    if kind=='fold':                                            # a low fold of ground running north-south at x=650
        xs=np.arange(x0,x1,dtype=np.float32); H[:]=2.5*np.exp(-((xs-650.0)/25.0)**2)[None,:]
    if wall is not None:                                        # a stone wall along y=wall[1] from x=wall[0] to wall[2]
        xa,yw,xb=wall[:3]; code=wall[3] if len(wall)>3 else 14   # (or a hedge 3 / rail fence 11 given as 4th value)
        G[int(yw)-1:int(yw)+1,int(xa):int(xb)]=code
    return dict(window=W_,H=H,G=G,buildings=[],ground={})

def _weather():
    return dict(lat=50.571,lon=4.453,date='1815-06-16',utc_offset=0.3,start='15:00',ground_wetness=0.1,
                keys=[dict(t='12:00',fog_vis=20000,rain=0.0,cloud=0.3,wind=(1.5,-0.5),temp_c=20)])

def reg(i,name,n,pos,face,form='line',arm='infantry',nation='british',cav_type=None,colours=0,exp='veteran',traits=None,rounds=60):
    r=dict(id=i,name=name,level='regiment',strength=n,pos=pos,facing=face,formation=form,arm=arm,nation=nation,
           colours=colours,experience=exp,rounds=rounds,traits=traits or {})
    if cav_type: r['cav_type']=cav_type
    return r

def _spec(name,era,forces,orders,dur_s,mapkind='open',wall=None):
    m,s=divmod(dur_s,60)
    return dict(name=name,era=era,start='15:00',end=f'{15+int(m)//60}:{int(m)%60:02d}',map=_map(mapkind,wall),
                side_letters=(['A','F'] if era=='napoleonic_1815' else ['U','C']),
                weather=_weather(),forces=forces,orders=orders,rear=[(0.0,1.0),(0.0,-1.0)],fire_intensity=(1.0,1.0),
                record=False)

# ---------------------------------------------------------------------------------------------------------------
def scene(name,seed=0):
    rng=np.random.default_rng(seed)
    if name=='square_cav':
        # a veteran battalion already in square; a lancer regiment comes at it and keeps coming (up to 4 charges)
        inf=reg('inf','Veteran battalion (square)',500,(500,700),(0,1),'square',colours=2)
        cav=reg('cav','Lancers',400,(500,1250),(0,-1),arm='cavalry',nation='french',cav_type='lancer',traits=dict(aggression=0.9))
        return _spec(name,'napoleonic_1815',[[inf],[cav]],[dict(t=5,kind='ATTACK',to='cav',objective=[(480,700),(520,700)])],420)
    if name=='line_cav_flank':
        # a battalion in line facing north; cuirassiers hidden behind a low fold of ground off its right flank come over
        # it about 75 m from the end of the line at the gallop - too late to form anything (69th at Quatre Bras was caught
        # before it could form square); the rear rank turning about does not help against a blow along the line
        inf=reg('inf','Battalion in line',500,(500,700),(0,-1),'line',colours=2)
        cav=reg('cav','Cuirassiers',400,(780,690),(-1,0),arm='cavalry',nation='french',cav_type='cuirassier',traits=dict(aggression=0.9))
        return _spec(name,'napoleonic_1815',[[inf],[cav]],[dict(t=0,kind='ATTACK',to='cav',objective=[(500,690),(500,710)])],300,mapkind='fold')
    if name=='rally_cav':
        # a battalion in line in tall crops; lancers seen late, ~300 m off at the gallop (42nd at Quatre Bras)
        inf=reg('inf','Highland battalion in rye',500,(500,700),(0,-1),'line',colours=2)
        cav=reg('cav','Lancers',400,(560,1000),(0,-1),arm='cavalry',nation='french',cav_type='lancer',traits=dict(aggression=0.9))
        return _spec(name,'napoleonic_1815',[[inf],[cav]],[dict(t=0,kind='ATTACK',to='cav',objective=[(480,700),(520,700)])],300,mapkind='crops')
    if name=='rear_about':
        # a battalion in line struck from behind; no time for square (44th at Quatre Bras)
        inf=reg('inf','Battalion in line',450,(500,700),(0,-1),'line',colours=2)
        cav=reg('cav','Lancers',400,(500,860),(0,-1),arm='cavalry',nation='french',cav_type='lancer',traits=dict(aggression=0.9))
        return _spec(name,'napoleonic_1815',[[inf],[cav]],[dict(t=0,kind='ATTACK',to='cav',objective=[(480,700),(520,700)])],300)
    if name=='firefight_1815':
        # two equal battalions in line advance on each other and fight it out
        a=reg('a','British battalion',500,(500,950),(0,-1),'line',colours=2)
        b=reg('b','French battalion',500,(500,450),(0,1),'line',nation='french',colours=1)
        return _spec(name,'napoleonic_1815',[[a],[b]],
                     [dict(t=0,kind='ATTACK',to='a',objective=[(350,450),(650,450)]),dict(t=0,kind='ATTACK',to='b',objective=[(350,950),(650,950)])],720)
    if name=='firefight_1862':
        a=reg('a','Union regiment',450,(500,950),(0,-1),'line',colours=2,rounds=40)
        b=reg('b','Confederate regiment',450,(500,450),(0,1),'line',colours=1,rounds=40)
        return _spec(name,'musket_1860s',[[a],[b]],
                     [dict(t=0,kind='ATTACK',to='a',objective=[(350,450),(650,450)]),dict(t=0,kind='ATTACK',to='b',objective=[(350,950),(650,950)])],900)
    if name=='flank_attack_1862':
        # the firefight of firefight_1862, and a second Confederate regiment coming in on the Union regiment's right
        # flank a few minutes into it (Antietam, West Woods: Sedgwick's division, hit in the flank, lost 2,200 of 5,300
        # men in about twenty minutes and fell back - NPS; battlefields.org)
        a=reg('a','Union regiment',450,(500,950),(0,-1),'line',colours=2,rounds=40)
        b=reg('b','Confederate regiment',450,(500,450),(0,1),'line',colours=1,rounds=40)
        f=reg('f','Flanking regiment',450,(1150,570),(-1,0),'line',colours=1,rounds=40)
        return _spec(name,'musket_1860s',[[a],[b,f]],
                     [dict(t=0,kind='ATTACK',to='a',objective=[(350,450),(650,450)]),dict(t=0,kind='HOLD',to='b',objective=[(350,450),(650,450)]),
                      dict(t=0,kind='ATTACK',to='f',objective=[(520,480),(520,660)])],900)
    if name=='assault_wall_1862':
        # two regiments attack one holding a stone wall 500 m away
        d=reg('d','Regiment at the wall',400,(500,602),(0,1),'line',colours=1,rounds=40)
        a1=reg('a1','Attacking regiment 1',400,(400,1150),(0,-1),'line',colours=2,rounds=40)
        a2=reg('a2','Attacking regiment 2',400,(620,1150),(0,-1),'line',colours=2,rounds=40)
        wall=[(300,600),(700,600)]
        return _spec(name,'musket_1860s',[[d],[a1,a2]],
                     [dict(t=0,kind='HOLD',to='d',objective=wall),
                      dict(t=0,kind='ATTACK',to='a1',objective=[(300,600),(500,600)]),dict(t=0,kind='ATTACK',to='a2',objective=[(500,600),(700,600)])],
                     900,wall=(300,600,700))
    if name in ('artillery_open','artillery_ridge'):
        # a French 6-pdr battery fires at a battalion 500 m away that has nothing to fire back at; on open ground,
        # or behind a low rise (Waterloo: men lay down behind the ridge and many shots went over)
        inf=reg('inf','Battalion under fire',500,(500,720),(0,-1),'line',colours=2)
        bat=dict(id='bat',name='French foot battery',level='battery',guns=6,gun_type='fr6',pos=(500,220),facing=(0,1),experience='veteran')
        s=_spec(name,'napoleonic_1815',[[inf],[bat]],[],600,mapkind=('ridge_y' if name=='artillery_ridge' else 'open'))
        return s
    if name=='succession_square':
        # the square of square_cav loses its commander and the next two who take over, within three minutes
        # (42nd at Quatre Bras: Macara killed, Dick severely wounded, Davidson mortally wounded; Campbell kept it - it held)
        s=scene('square_cav',seed); s['name']=name
        s['scripted_casualties']=[dict(t=40,unit='inf',who='commander',kind='killed',note='commanding officer killed'),
                                  dict(t=100,unit='inf',who='commander',kind='wounded',note='second commander severely wounded'),
                                  dict(t=160,unit='inf',who='commander',kind='wounded',note='third commander mortally wounded')]
        return s
    if name in ('lane_misread','lane_hold'):
        # a brigade of five regiments holds a sunken road (Rodes's brigade at Antietam, 850 men); a Union brigade fires into it
        # from the front and a regiment gets round its right end and fires along the road (Barlow). Its brigadier orders the
        # right regiment to throw back its flank. lane_misread: that order is misread as a withdrawal (Lightfoot) - does the
        # brigade leave the road, as Rodes reports it did? lane_hold: the same fight with no forced misreading.
        R=[('r26','26th Alabama',162),('r12','12th Alabama',162),('r3','3rd Alabama',100),('r5','5th Alabama',161),('r6','6th Alabama',265)]
        xs=np.cumsum([0]+[n for _,_,n in R]); xs=200+600*(xs[:-1]+xs[1:])/2/xs[-1]
        cs=[reg(i,nm,n,(float(x),612),(0,-1),'line',colours=1,rounds=40) for (i,nm,n),x in zip(R,xs)]
        for c_ in cs: c_['morale']=0.58      # three hours in the road under fire before it broke (NPS): shaken (value ASSUMED)
        bde=dict(id='rodes',name="Rodes's brigade",level='brigade',commander='Rodes',hq=(500,660),children=cs)
        us=[reg(f'u{k}',f'Union regiment {k+1}',350,(300+180*k,420),(0,1),'line',colours=2,rounds=40) for k in range(3)]
        ub=dict(id='ubde',name='Union brigade',level='brigade',commander='Kimball',hq=(480,340),children=us)
        bar=reg('barlow','Flanking regiment',300,(1010,600),(-1,0),'line',colours=2,rounds=40,traits=dict(initiative=0.9,aggression=0.8))
        s=_spec(name,'musket_1860s',[[ub,bar],[bde]],
                [dict(t=0,kind='HOLD',to='rodes',objective=[(200,600),(800,600)]),
                 dict(t=0,kind='ATTACK',to='ubde',objective=[(220,600),(780,600)]),
                 dict(t=30,kind='ATTACK',to='barlow',objective=[(800,560),(800,640)])],780,wall=(200,600,800))
        if name=='lane_misread': s['force_misread']=['r6']
        return s
    if name=='column_vs_line_1815':
        # a French battalion in attack column with its voltigeurs ahead comes on at a British battalion waiting in line
        # (Picton at Quatre Bras: the light companies fell back as the columns came on; a volley into the deploying mass,
        # then the charge - Siborne's account; Waterloo, d'Erlon: the same, the line overlapping the column's flanks)
        a=reg('a','British battalion',550,(500,700),(0,-1),'line',colours=2)
        b=reg('b','French battalion (column)',600,(500,250),(0,1),'column',nation='french',colours=1,traits=dict(aggression=0.8))
        return _spec(name,'napoleonic_1815',[[a],[b]],[dict(t=0,kind='ATTACK',to='b',objective=[(400,700),(600,700)])],600)
    if name=='cover_hold_1862':
        # a regiment told to hold a line on open ground 28 m behind a stone wall; another regiment comes at it.
        # Does it take post along the wall (Fredericksburg: the sunken road and stone wall)?
        d=reg('d','Regiment told to hold',400,(500,672),(0,-1),'line',colours=1,rounds=40)
        a=reg('a','Attacking regiment',400,(500,160),(0,1),'line',colours=2,rounds=40)
        return _spec(name,'musket_1860s',[[d],[a]],
                     [dict(t=0,kind='HOLD',to='d',objective=[(350,660),(650,660)]),
                      dict(t=0,kind='ATTACK',to='a',objective=[(350,660),(650,660)])],900,wall=(300,632,700))
    if name=='cover_attack_wall_1862':
        # attackers cross a field with a stone wall 120 m short of the enemy line (which stands in the open): do they
        # stop at the wall and fire from it rather than in the open further on (6th Wisconsin at the pike fence)?
        d=reg('d','Regiment in the open',400,(500,672),(0,-1),'line',colours=1,rounds=40)
        a=reg('a','Attacking regiment',400,(500,160),(0,1),'line',colours=2,rounds=40)
        return _spec(name,'musket_1860s',[[d],[a]],
                     [dict(t=0,kind='HOLD',to='d',objective=[(350,660),(650,660)]),
                      dict(t=0,kind='ATTACK',to='a',objective=[(350,660),(650,660)])],900,wall=(250,540,750))
    if name=='wood_fight_1815':
        # a Nassau battalion holding a line 30 m inside the south edge of a wood (tall trees, undergrowth, paths: the
        # Bossu Wood); a French regiment of two battalions comes at it across 450 m of open ground. Wood and built-up
        # ground were held by men in skirmish order, small groups; attackers sent skirmishers into a wood with formed
        # supports behind (thenapoleonicwars.net forum, Waterloo examples - weak). Does the fight inside the wood go on
        # at short range, the attackers losing their order, rather than lines volleying as in the open?
        d=reg('d','Nassau battalion (wood)',800,(500,560),(0,1),'line',nation='nassau',colours=1)
        a1=reg('a1','French 1st battalion',600,(420,1080),(0,-1),'column',nation='french',colours=1)
        a2=reg('a2','French 2nd battalion',600,(600,1080),(0,-1),'column',nation='french',colours=0)
        s=_spec(name,'napoleonic_1815',[[d],[dict(id='fb',name='French brigade',level='brigade',commander='Soye',children=[a1,a2])]],
                [dict(t=0,kind='HOLD',to='d',objective=[(330,570),(670,570)]),
                 dict(t=0,kind='ATTACK',to='fb',objective=[(330,570),(670,570)])],1200)
        G=s['map']['G']; G[200:600,250:750]=8                    # the wood: south edge at y=600
        return s
    if name=='farm_fight_1815':
        # a militia battalion holding a walled farm (yard 60 x 50 m inside a 2 m wall, buildings along its north side,
        # an orchard to the south) on open ground; two French battalions come at it (Gemioncourt: the 5th Militia held
        # the farm, which was lost, retaken and lost again - Wikipedia citing De Bas & Wommersom; Hougoumont: attackers
        # met devastating fire as they broke cover, napoleon-series). The farm's south wall faces the attack.
        d=reg('d','Light battalion (farm)',400,(500,640),(0,1),'line',nation='hanoverian',colours=0,exp='veteran')
        a1=reg('a1','French 1st battalion',550,(430,1080),(0,-1),'column',nation='french',colours=1)
        a2=reg('a2','French 2nd battalion',550,(570,1080),(0,-1),'column',nation='french',colours=0)
        s=_spec(name,'napoleonic_1815',[[d],[dict(id='fb',name='French brigade',level='brigade',commander='Gauthier',children=[a1,a2])]],
                [dict(t=0,kind='HOLD',to='d',objective=[(473,642),(473,662),(527,662),(527,642)]),
                 dict(t=0,kind='ATTACK',to='fb',objective=[(440,664),(560,664)])],1200)
        G=s['map']['G']
        G[613:617,470:530]=12                                     # farm buildings along the north side of the yard
        G[664:666,470:530]=19; G[615:666,470:472]=19; G[615:666,528:530]=19   # yard walls, loopholed: south, west, east
        G[666:720,460:540]=10                                     # orchard south of the wall
        return s
    if name=='post_reserve_1815':
        # the walled farm of farm_fight_1815 held by a light battalion, with a line battalion of the same brigade
        # 200 m behind it in reserve; three French battalions come at it. Does the brigadier feed his reserve into the
        # post when it is hard pressed, or send it to retake the post if the garrison is driven out (Hougoumont,
        # La Haye Sainte, Gemioncourt)?
        s=scene('farm_fight_1815',seed); s['name']=name
        g=reg('g','Light battalion (farm)',300,(500,640),(0,1),'line',nation='hanoverian',colours=0)
        r=reg('r','Reserve battalion',500,(500,440),(0,1),'line',nation='british',colours=2)
        a1=reg('a1','French 1st battalion',550,(400,1080),(0,-1),'column',nation='french',colours=1)
        a2=reg('a2','French 2nd battalion',550,(500,1100),(0,-1),'column',nation='french',colours=0)
        a3=reg('a3','French 3rd battalion',550,(600,1080),(0,-1),'column',nation='french',colours=0)
        s['forces']=[[dict(id='bb',name='British brigade',level='brigade',commander='Byng',traits=dict(aggression=0.6),children=[g,r])],
                     [dict(id='fb',name='French brigade',level='brigade',commander='Bauduin',children=[a1,a2,a3])]]
        s['orders']=[dict(t=0,kind='HOLD',to='bb',objective=[(473,642),(473,662),(527,662),(527,642)],params=dict(reserve=['r'])),
                     dict(t=0,kind='ATTACK',to='fb',objective=[(420,664),(580,664)])]
        s['end']='15:30'
        return s
    if name=='post_retake_1815':
        # the same farm held by a weak militia battalion the brigadier does not feed (params feed=False): when it is
        # driven out, does the reserve go in with the bayonet and take the farm back (Gemioncourt; the Coldstream
        # reserve at Hougoumont's north gate)?
        s=scene('post_reserve_1815',seed); s['name']=name
        g=s['forces'][0][0]['children'][0]; g.update(strength=200,name='Militia battalion (farm)',experience='green',rounds=3,ammo_supply=False)
        # short of ammunition with none coming, so it is driven out when its fire dies (the test needs a lost post: behind
        # loopholed walls a garrison with cartridges now holds against three battalions)
        s['orders'][0]['params']=dict(reserve=['r'],feed=False)
        return s
    if name=='farm_keep_1815':
        # the farm with a barricade of carts and boxes across the yard 35 m behind its south wall (a Rorke's Drift
        # biscuit-box wall). A light battalion alone holds it against three battalions: when it can no longer hold the
        # outer wall, does it go back behind the barricade and hold there instead of giving the farm up?
        s=scene('farm_fight_1815',seed); s['name']=name
        # a green militia battalion (with the 5 m cover window a veteran one is never shaken on the wall by this attack)
        g=reg('g','Militia battalion (farm)',200,(500,640),(0,1),'line',nation='hanoverian',colours=0,exp='green')   # pressed enough to need its inner line
        a1=reg('a1','French 1st battalion',550,(400,1080),(0,-1),'column',nation='french',colours=1)
        a2=reg('a2','French 2nd battalion',550,(500,1100),(0,-1),'column',nation='french',colours=0)
        a3=reg('a3','French 3rd battalion',550,(600,1080),(0,-1),'column',nation='french',colours=0)
        s['forces']=[[g],[dict(id='fb',name='French brigade',level='brigade',commander='Bauduin',children=[a1,a2,a3])]]
        s['orders']=[dict(t=0,kind='HOLD',to='g',objective=[(473,642),(473,662),(527,662),(527,642)],
                          params=dict(inner=[(473,626),(527,626)])),
                     dict(t=0,kind='ATTACK',to='fb',objective=[(420,664),(580,664)])]
        s['map']['G'][628:630,472:528]=17                          # the barricade across the yard
        s['end']='15:30'
        return s
    if name in ('post_ammo_1815','post_noammo_1815'):
        # the farm of farm_fight_1815, its garrison with only 20 rounds a man, attacked by two battalions. post_ammo:
        # the brigade has two ammunition carts behind the post (Hougoumont's tumbril); post_noammo: none (La Haye
        # Sainte, whose rifle ammunition never came). Does the garrison get its cartridges and hold - and fall without?
        s=scene('farm_fight_1815',seed); s['name']=name
        g=reg('g','Light battalion (farm)',400,(500,640),(0,1),'line',nation='hanoverian',colours=0,rounds=12)
        g['ammo_supply']=False                       # its own men cannot fetch more: only the brigade's carts bring any
        a1=reg('a1','French 1st battalion',550,(430,1080),(0,-1),'column',nation='french',colours=1)
        a2=reg('a2','French 2nd battalion',550,(570,1080),(0,-1),'column',nation='french',colours=0)
        s['forces']=[[dict(id='bb',name='British brigade',level='brigade',commander='Byng',hq=(500,470),children=[g])],
                     [dict(id='fb',name='French brigade',level='brigade',commander='Gauthier',children=[a1,a2])]]
        s['orders']=[dict(t=0,kind='HOLD',to='bb',objective=[(473,642),(473,662),(527,662),(527,642)],
                          params=dict(ammo_carts=2 if name=='post_ammo_1815' else 0)),
                     dict(t=0,kind='ATTACK',to='fb',objective=[(440,664),(560,664)])]
        s['end']='15:30'
        return s
    if name=='zulu_wall_1879':
        # a company with Martini-Henrys behind a 4 ft mealie-bag wall on a low ledge; an ibutho of 600 comes at it from
        # 450 m, with bush 100 m in front of the wall to fall back into (Rorke's Drift, first rush: checked within 50 yd
        # and driven back into the bush - Chard). Does it rush, recoil to cover and come on again?
        d=reg('d','Company at the wall',90,(500,664),(0,-1),'line',colours=0,rounds=200); d.update(no_companies=True,no_roles=True)
        z=dict(id='z',name='Ibutho',level='regiment',strength=600,pos=(500,220),facing=(0,1),formation='line',arm='impi',
               nation='zulu',colours=0,experience='zulu',rounds=15,firearms=0.12,no_companies=True,no_roles=True,
               traits=dict(aggression=0.9))
        s=_spec(name,'zulu_1879',[[d],[z]],
                [dict(t=0,kind='HOLD',to='d',objective=[(430,660),(570,660)],params=dict(ranks=1)),
                 dict(t=0,kind='ATTACK',to='z',objective=[(440,657),(560,657)],params=dict(cover=[(500,575),(430,580),(570,580)]))],1500,wall=(430,660,570,17))
        G=s['map']['G']; H=s['map']['H']
        G[560:590,400:600]=18                                   # bush
        H[662:,:]=1.3                                           # the shelf the post stands on: a 4-5 ft bank (Knight)
        s['side_letters']=['B','Z']
        return s
    if name=='reverse_slope_1815':
        # the battalion of artillery_ridge, but standing on the forward slope in full view of the battery: does it go
        # back over the crest out of sight (Wellington: infantry moved to the reverse slope and lay down)?
        s=scene('artillery_ridge',seed); s['name']=name
        s['forces'][0][0]['pos']=(500,640)
        return s
    if name=='conceal_crops_1815':
        # the battalion of artillery_open standing on open grass under the battery's fire, with a field of tall rye
        # starting 30 m behind it: does it go back into the crops and lie down out of the gunners' sight?
        s=scene('artillery_open',seed); s['name']=name
        s['forces'][0][0]['pos']=(500,640); s['map']=_map('crops_behind')
        return s
    if name=='guns_squares_1815':
        # a British foot battery in front of and between two battalion squares; cuirassiers charge over the guns at the
        # squares (Waterloo, the afternoon cavalry charges): do the gunners fire, run into the squares, and come back to
        # their guns when the horsemen go off?
        s1=reg('sq1','Left square',500,(430,700),(0,1),'square',colours=2)
        s2=reg('sq2','Right square',500,(570,700),(0,1),'square',colours=2)
        bat=dict(id='bat',name='British foot battery',level='battery',guns=6,gun_type='br9',pos=(500,728),facing=(0,1),
                 experience='veteran',nation='british')
        cav=reg('cav','Cuirassiers',400,(500,1250),(0,-1),arm='cavalry',nation='french',cav_type='cuirassier',traits=dict(aggression=0.9))
        return _spec(name,'napoleonic_1815',[[s1,s2,bat],[cav]],[dict(t=5,kind='ATTACK',to='cav',objective=[(480,700),(520,700)])],480)
    if name=='cav_reserve_1815':
        # British heavy dragoons, already blown and scattered from a long charge (wind 0.25, rallying back), and a fresh
        # French lancer regiment waiting 450 m off: does the fresh reserve go for them and win (Waterloo, the Union
        # Brigade overwhelmed by a countercharge of fresh French lancers and cuirassiers)?
        bri=reg('bri','Heavy dragoons (blown)',400,(500,900),(0,1),arm='cavalry',nation='british',cav_type='dragoon')
        bri['wind']=0.25
        fr=reg('fr','Lancers (fresh)',350,(500,1350),(0,-1),arm='cavalry',nation='french',cav_type='lancer')
        sp=_spec(name,'napoleonic_1815',[[bri],[fr]],[dict(t=0,kind='ATTACK',to='bri',objective=[(450,1350),(550,1350)])],360)
        return sp
    if name=='cav_fresh_1815':
        # the same meeting with both regiments fresh: the charging side should not always win (control)
        bri=reg('bri','Heavy dragoons',400,(500,900),(0,1),arm='cavalry',nation='british',cav_type='dragoon')
        fr=reg('fr','Lancers',350,(500,1350),(0,-1),arm='cavalry',nation='french',cav_type='lancer')
        return _spec(name,'napoleonic_1815',[[bri],[fr]],[dict(t=0,kind='ATTACK',to='bri',objective=[(450,1350),(550,1350)])],360)
    if name=='artillery_column':
        # the battery of artillery_open firing at the same battalion standing in column instead of line
        s=scene('artillery_open',seed); s['name']=name
        s['forces'][0][0]['formation']='column'
        return s
    raise KeyError(name)

SCENES=['square_cav','line_cav_flank','rally_cav','rear_about','firefight_1815','firefight_1862','assault_wall_1862','artillery_open','artillery_ridge',
        'succession_square','lane_misread','lane_hold','column_vs_line_1815','artillery_column',
        'cover_hold_1862','cover_attack_wall_1862','reverse_slope_1815','conceal_crops_1815','guns_squares_1815','flank_attack_1862','cav_reserve_1815','wood_fight_1815','farm_fight_1815','post_reserve_1815','post_retake_1815','farm_keep_1815','post_ammo_1815','post_noammo_1815']

# ---------------------------------------------------------------------------------------------------------------
def background(spec,path,ppm=2.0):
    """a plain map picture for a bench scene (grass, crops, walls, a hillshade of the ground) so it can be rendered"""
    import cv2
    m=spec['map']; G=m['G']; H=m['H']
    col={0:(96,140,92),2:(84,170,196),14:(120,120,128),3:(40,90,45),11:(60,90,120),13:(120,175,190),8:(50,95,55)}   # BGR: grass, crops, wall, hedge, fence, stubble, woods
    img=np.zeros(G.shape+(3,),np.uint8); img[:]=col[0]
    for k,c in col.items(): img[G==k]=c
    gy,gx=np.gradient(H.astype(np.float32)); shade=np.clip(1.0-(gx*0.6+gy*0.6),0.75,1.15)
    img=np.clip(img*shade[...,None],0,255).astype(np.uint8)
    img=cv2.resize(img,(int(G.shape[1]*ppm),int(G.shape[0]*ppm)),interpolation=cv2.INTER_LINEAR)
    cv2.imwrite(path,img); return path
