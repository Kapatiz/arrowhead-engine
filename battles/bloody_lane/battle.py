"""Battle package: the Sunken Road (Bloody Lane), Antietam, 17 September 1862, 9:30 AM - 1:00 PM.

Only the orders above division level come from the record (with sources); brigades, regiments and companies act on
their own under the engine's command and behaviour rules.

Sources
- Strengths and losses: D. S. Hartwig, "I Dread the Thought of the Place" (2023), App. C.
- Positions: Carman-Cope atlas (1908) 9:00-9:30 and 10:30 sheets, traced onto USGS 3DEP lidar.
- Regiments in R.H. Anderson's brigades: Antietam Confederate order of battle (Official Records listing).
  Parham's ~82 men served consolidated with Pryor (brigade marker).
- Times: NPS Antietam (Richardson's division advanced about 10:30 a.m.); R.H. Anderson's arrival from brigade markers
  (8-10 a.m.) - the exact clock time is a PLACEHOLDER.
- Weather: NPS - dawn came slowly through fog; HistoryNet - an overcast, drizzly morning gave way to sunshine.
  Wind and temperature: PLACEHOLDER (not found in sources).
PLACEHOLDER: per-regiment split of R.H. Anderson's brigade strengths (even split); commander character traits
(Barlow's initiative and Wright's aggression from their reputations; everyone else average).
"""
import os, json, pickle, math, numpy as np, cv2
HERE=os.path.dirname(os.path.abspath(__file__))
WIN=(450,200,1500,1300)
LANE_W=[(560,733),(885,705)]; LANE_SE=[(885,705),(1234,927)]
LANE=[LANE_W[0],LANE_W[1],LANE_SE[1]]
LINES=json.load(open(os.path.join(HERE,'lines_0930.json')))
def clock(s): h,m=s.split(':'); return (int(h)*60+int(m)-570)*60      # seconds after 9:30

def unit(v): v=np.asarray(v,float); return v/np.linalg.norm(v)
A=np.array(LANE_SE[0],float); TSE=unit(np.array(LANE_SE[1])-A); NSE=np.array([TSE[1],-TSE[0]])   # NSE: toward the Union side
def se_pt(s): return A+TSE*s

def _map():
    d=pickle.load(open(os.path.join(HERE,'bloodylane.pkl'),'rb'))
    x0,y0,x1,y1=WIN; H=d['H'][y0:y1,x0:x1]; G=d['G'][y0:y1,x0:x1]
    bm=(G==12).astype(np.uint8); cs,_=cv2.findContours(bm,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    blds=[(c[:,0,:].astype(float)+np.array(WIN[:2])).tolist() for c in cs if len(c)>=3]
    return dict(window=WIN,H=H,G=G,buildings=blds,ground=None,background=os.path.join(HERE,'background_3ppm.png'),bg_ppm=3.0)

def reg(rid,name,n,pos,facing,exp='veteran',smoothbore=0.0,rounds=40,formation='line',commander='',traits=None):
    return dict(id=rid,name=name,level='regiment',strength=int(n),pos=tuple(map(float,pos)),facing=tuple(map(float,facing)),
                experience=exp,smoothbore=smoothbore,rounds=rounds,formation=formation,commander=commander,traits=traits or {})

def union():
    lane_mid=np.array(LANE,float)
    brig={'Weber':[],'Morris':[],'Kimball':[]}
    french=[('1st Delaware','Weber',650,'new-ish'),('5th Maryland','Weber',550,'new-ish'),('4th New York','Weber',540,'new-ish'),
            ('14th Connecticut','Morris',800,'green'),('130th Pennsylvania','Morris',690,'green'),('108th New York','Morris',750,'green'),
            ('14th Indiana','Kimball',320,'veteran'),('8th Ohio','Kimball',341,'veteran'),('132nd Pennsylvania','Kimball',750,'green'),('7th West Virginia','Kimball',340,'veteran')]
    for name,b,n,exp in french:
        a,bb=np.array(LINES[name],float); c=(a+bb)/2; l=unit(bb-a); h=np.array([-l[1],l[0]])
        if np.dot(h,lane_mid[np.argmin(np.linalg.norm(lane_mid-c,axis=1))]-c)<0: h=-h
        if b in ('Weber','Morris'):
            back=200.0
            while back>20 and (c-h*back)[1]<WIN[1]+25: back-=10
            c=c-h*back
        brig[b].append(reg(name.lower().replace(' ','_'),name,n,c,h,exp,formation='line'))
    rich={'Meagher':[],'Caldwell':[],'Brooke':[]}
    R=[('69th New York','Meagher',317,230,1.0,40,{}),('29th Massachusetts','Meagher',380,345,0.0,40,{}),('63rd New York','Meagher',341,465,1.0,40,{}),('88th New York','Meagher',302,570,1.0,40,{}),
       ('61st/64th New York','Caldwell',442,250,0.0,80,dict(initiative=0.9,aggression=0.8)),('7th New York','Caldwell',290,360,0.0,80,{}),('81st Pennsylvania','Caldwell',290,465,0.0,80,{}),('5th New Hampshire','Caldwell',321,580,0.0,80,{}),
       ('2nd Delaware','Brooke',350,260,0.0,80,{}),('57th New York','Brooke',309,360,0.0,80,{}),('66th New York','Brooke',310,460,0.0,80,{}),('53rd Pennsylvania','Brooke',288,560,0.0,80,{}),('52nd New York','Brooke',119,640,0.0,80,{})]
    for name,b,n,s,sb,rounds,tr in R:
        line=se_pt(s)+NSE*95; back={'Meagher':330,'Caldwell':420,'Brooke':520}[b]
        start=line+unit((-0.2,-1.0))*back
        rich[b].append(reg(name.lower().replace(' ','_').replace('/','_'),name,n,start,-NSE,'veteran',sb,rounds,'column',
                           commander=('Barlow' if 'Barlow' in str(tr) or name.startswith('61st') else ''),traits=tr))
    def bde(bid,name,cmdr,regs,**kw): return dict(id=bid,name=name,level='brigade',commander=cmdr,children=regs,**kw)
    french_div=dict(id='french',name="French's division",level='division',commander='French',children=[
        bde('weber',"Weber's brigade",'Weber',brig['Weber']),bde('morris',"Morris's brigade",'Morris',brig['Morris']),
        bde('kimball',"Kimball's brigade",'Kimball',brig['Kimball'])])
    rich_div=dict(id='richardson',name="Richardson's division",level='division',commander='Richardson',children=[
        bde('meagher',"Irish Brigade",'Meagher',rich['Meagher']),bde('caldwell',"Caldwell's brigade",'Caldwell',rich['Caldwell']),
        bde('brooke',"Brooke's brigade",'Brooke',rich['Brooke'])])
    return [dict(id='ii_corps',name='II Corps',level='corps',commander='Sumner',hq=(900,215),children=[french_div,rich_div])]

def confederate():
    lane=[('26th Alabama','Rodes',162),('12th Alabama','Rodes',162),('3rd Alabama','Rodes',100),('5th Alabama','Rodes',161),('6th Alabama','Rodes',265),
          ('2nd North Carolina','G.B. Anderson',255),('14th North Carolina','G.B. Anderson',475),('4th North Carolina','G.B. Anderson',194),('30th North Carolina','G.B. Anderson',250)]
    # place each regiment on its stretch of the lane, west to east, by its share of files (as on the 10:30 sheet)
    from battlesim.core.geometry import Polyline
    P=Polyline(LANE); tot=sum(n for _,_,n in lane); s=0; out={'Rodes':[],'G.B. Anderson':[]}
    for name,b,n in lane:
        w=P.length*n/tot; sc=s+w/2; s+=w; p=P.point(sc,0); nrm=P.normal(sc); f=nrm if nrm[1]<0 else -nrm
        out[b].append(reg(name.lower().replace(' ','_'),name,n,p-f*2,f,'veteran',0.4,40,'line'))
    hill=dict(id='dh_hill',name="D.H. Hill's division",level='division',commander='D.H. Hill',children=[
        dict(id='rodes',name="Rodes's brigade",level='brigade',commander='Rodes',children=out['Rodes']),
        dict(id='gb_anderson',name="G.B. Anderson's brigade",level='brigade',commander='G.B. Anderson',children=out['G.B. Anderson'])])
    RHA=[('wright',"Wright's brigade",'Wright',466,['44th Alabama','3rd Georgia','22nd Georgia','48th Georgia'],dict(aggression=0.9)),
         ('pryor',"Pryor's brigade",'Pryor',937,['14th Alabama','2nd Florida','5th Florida','8th Florida','3rd Virginia',"Parham's (consolidated)"],{}),
         ('posey',"Posey's brigade",'Posey',700,['12th Mississippi','16th Mississippi','19th Mississippi','2nd Mississippi Bn'],{}),
         ('cumming',"Cumming's brigade",'Cumming',525,['8th Alabama','9th Alabama','10th Alabama','11th Alabama'],{})]
    xs=np.linspace(600,1060,len(RHA)); bdes=[]
    for k,(bid,name,cmdr,n,regs,tr) in enumerate(RHA):
        per=[n//len(regs)+(1 if i<n%len(regs) else 0) for i in range(len(regs))]
        if bid=='pryor': per=[171,171,171,171,171,82]
        rs=[reg(f'{bid}_{i}',rn,pn,(xs[k]+(i-(len(regs)-1)/2)*14,1250+0*i),(0,-1),'new-ish',0.4,40,'column') for i,(rn,pn) in enumerate(zip(regs,per))]
        bdes.append(dict(id=bid,name=name,level='brigade',commander=cmdr,children=rs,traits=tr))
    rha=dict(id='rh_anderson',name="R.H. Anderson's division",level='division',commander='R.H. Anderson',children=bdes)
    return [dict(id='longstreet',name="Longstreet's command",level='corps',commander='Longstreet',hq=(800,1290),children=[hill,rha])]

# Unit numbers for the codes (side.corps-division-brigade-regiment). Union: official designations; regiment number =
# place in the O.R. organization list (O.R. vol. 19 pt 1, as transcribed on rootsweb 6th_alabama_inf antietam.htm;
# Kimball's list matches the War Department tablet: 14th IN, 8th OH, 132nd PA, 7th WV - the 4th Ohio missed the
# campaign). Confederate: brigades were known by commanders, so numbers are the place in the order of battle
# (Wikipedia 'Battle of Antietam order of battle: Confederate'; NPS ANV left wing): D.H. Hill = Ripley, Rodes, Garland,
# G.B. Anderson, Colquitt (Rains' old); R.H. Anderson = Cumming, Parham, Posey, Armistead, Pryor, Wright. The wings
# were not numbered corps in Sept 1862: corps digit 0. NOTE: the War Department tablets put D.H. Hill's division in
# Jackson's command; this file hangs it under Longstreet (simplification - fix in the Bloody Lane rework).
# R.H. Anderson's regiments: order in this file (not checked).
NUMS={'ii_corps':2,'french':3,'richardson':1,'kimball':1,'morris':2,'weber':3,'caldwell':1,'meagher':2,'brooke':3,
      '14th_indiana':1,'8th_ohio':2,'132nd_pennsylvania':3,'7th_west_virginia':4,
      '14th_connecticut':1,'108th_new_york':2,'130th_pennsylvania':3,
      '1st_delaware':1,'5th_maryland':2,'4th_new_york':3,
      '5th_new_hampshire':1,'7th_new_york':2,'61st_64th_new_york':3,'81st_pennsylvania':4,
      '29th_massachusetts':1,'63rd_new_york':2,'69th_new_york':3,'88th_new_york':4,
      '2nd_delaware':1,'52nd_new_york':2,'57th_new_york':3,'66th_new_york':4,'53rd_pennsylvania':5,
      'longstreet':0,'dh_hill':1,'rh_anderson':2,'rodes':2,'gb_anderson':4,
      '3rd_alabama':1,'5th_alabama':2,'6th_alabama':3,'12th_alabama':4,'26th_alabama':5,
      '2nd_north_carolina':1,'4th_north_carolina':2,'14th_north_carolina':3,'30th_north_carolina':4,
      'cumming':1,'posey':3,'pryor':5,'wright':6}
def _numbers(nodes):
    for n in nodes:
        if n['id'] in NUMS: n['num']=NUMS[n['id']]
        _numbers(n.get('children',[]))

def spec():
    forces=[union(),confederate()]
    for f in forces: _numbers(f)
    return dict(
        name='Bloody Lane', era='musket_1860s', start='09:30', end='13:00', side_letters=['U','C'],
        map=_map(),
        weather=dict(lat=39.46,lon=-77.75,date='1862-09-17',utc_offset=-77.75/15,start='09:30',ground_wetness=0.25,
                     keys=[dict(t='06:00',fog_vis=60,rain=0.2,cloud=1.0,wind=(0.8,0.3),temp_c=17),     # foggy, drizzly dawn
                           dict(t='08:30',fog_vis=4000,rain=0.0,cloud=0.5,wind=(1.0,0.4),temp_c=20),
                           dict(t='10:00',fog_vis=20000,rain=0.0,cloud=0.2,wind=(1.2,0.4),temp_c=23),  # sunshine (wind/temp PLACEHOLDER)
                           dict(t='14:00',fog_vis=20000,rain=0.0,cloud=0.2,wind=(1.5,0.5),temp_c=26)]),
        forces=forces,
        orders=[
          dict(t=0,kind='ATTACK',to='french',objective=LANE,params=dict(first_line=1,standing=True),
               note="attack the Confederate line in the sunken road",source="French's report, O.R. XIX pt 1: Weber's brigade led, Morris and Kimball following"),
          dict(t=0,kind='HOLD',to='dh_hill',objective=LANE,params=dict(standing=True),
               note='hold the sunken road',source='NPS: Rodes and G.B. Anderson held the sunken road (about 2,200-2,500 men)'),
          dict(t=clock('10:00'),kind='SUPPORT',to='rh_anderson',objective=LANE,target='dh_hill',
               note='support D.H. Hill at the sunken road',source='brigade markers: R.H. Anderson reached the field 8-10 a.m. (time PLACEHOLDER)'),
          dict(t=clock('10:25'),kind='ATTACK',to='richardson',objective=LANE,params=dict(first_line=1),
               note='attack on French\'s left',source='NPS: about 10:30 a.m. Richardson\'s division, led by the Irish Brigade, advanced'),
        ],
        rear=[(0.0,-1.0),(0.0,1.0)],          # direction of each side's rear (walking wounded, prisoners)
        fire_intensity=(4.4,6.3),             # FITTED to NPS lane totals in earlier runs (option A); not independently sourced
        camera=[(0,(980,620),1000),(150,(870,640),420),(400,(900,690),260),(1800,(1000,640),700),(3600,(1100,720),620),
                (5400,(1080,760),600),(7200,(1080,780),520),(9000,(1020,770),360),(12600,(950,800),900)],
    )

# ---------------------------------------------------------------- for the live-statistics export (export/stats.py)
def _places():
    import pickle, os
    d=pickle.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'bloodylane.pkl'),'rb'))
    return [(n,float(x),float(y)) for n,x,y in d['labels']]
STATS_META=dict(
    sides=[dict(name='Union',letter='U',colour='#2f4f9a'),dict(name='Confederate',letter='C',colour='#b3261e')],
    places=_places(),
    references=[
        dict(what='killed or wounded in and around the Sunken Road, both sides, over about three hours',value=5500,
             source='NPS, Bloody Lane Trail',url='https://www.nps.gov/anti/planyourvisit/bloody-lane-trail.htm'),
        dict(what='Union engaged / casualties, mid-day phase (Sunken Road)',value=[10000,2900],
             source='HistoryNet, Antietam casualties',url='https://historynet.com/battle-of-antietam-casualties'),
        dict(what='Confederate engaged / casualties, mid-day phase (Sunken Road)',value=[6800,2600],
             source='HistoryNet, Antietam casualties',url='https://historynet.com/battle-of-antietam-casualties'),
        dict(what='Confederates in the lane at the start (Rodes and G.B. Anderson)',value=2200,
             source='NPS, Tour Stop 7 Sunken Road',url='https://www.nps.gov/anti/learn/photosmultimedia/tour-stop-7-sunken-road.htm'),
        dict(what="French's division",value=5000,source='NPS, Tour Stop 7 Sunken Road',
             url='https://www.nps.gov/anti/learn/photosmultimedia/tour-stop-7-sunken-road.htm'),
        dict(what="R.H. Anderson's reinforcements",value=3800,source='NPS, Tour Stop 7 Sunken Road',
             url='https://www.nps.gov/anti/learn/photosmultimedia/tour-stop-7-sunken-road.htm')],
    checks=[dict(kind='side_losses',side=0,value=2900,upto='13:00',what='Union casualties, Sunken Road (mid-day phase)',
                 source='HistoryNet, Antietam casualties',url='https://historynet.com/battle-of-antietam-casualties'),
            dict(kind='side_losses',side=1,value=2600,upto='13:00',what='Confederate casualties, Sunken Road (mid-day phase)',
                 source='HistoryNet, Antietam casualties',url='https://historynet.com/battle-of-antietam-casualties')],
    notes=['Simulation numbers, not history. This run is the pinned Bloody Lane run (engine of 17 Dec 2026, before the '
           'behaviour update); it is known to be far too one-sided (see battles/bloody_lane/PINNED.md). '
           'Use it to build the display; re-export after the next run.'])
