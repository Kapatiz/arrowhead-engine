"""TEST scenario on the Quatre Bras ground (not historical positions): two British battalions advancing through
tall rye; a French lancer regiment hidden by the crops comes at them from the flank. Checks: spotting over the rye,
the colonel's choice of square / rally square / rear rank about, horses refusing steady bayonets, colours."""
import os, pickle, numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
def spec():
    d=pickle.load(open(os.path.join(HERE,'quatrebras.pkl'),'rb'))
    W=(0,0,3200,3300)
    def reg(i,name,n,pos,face,form='line',arm='infantry',nation='british',cav_type=None,colours=0,exp='veteran',traits=None):
        r=dict(id=i,name=name,level='regiment',strength=n,pos=pos,facing=face,formation=form,arm=arm,nation=nation,colours=colours,experience=exp,rounds=60,traits=traits or {})
        if cav_type: r['cav_type']=cav_type
        return r
    allied=[dict(id='picton',name="Picton's division",level='division',commander='Picton',hq=(1800,1000),children=[
        dict(id='pack',name="Pack's brigade",level='brigade',commander='Pack',children=[
            reg('r42','42nd Highlanders',500,(1950,1700),(0,1),'line',colours=2),
            reg('r44','2/44th Foot',450,(2300,1680),(0,1),'column',colours=2)])])]
    french=[dict(id='pire',name="Pire's cavalry division",level='division',commander='Pire',hq=(1300,2400),children=[
        dict(id='pire_b',name="Wathiez's brigade",level='brigade',commander='Wathiez',children=[
            reg('l6','6th Lancers',400,(1300,2150),(0.7,-0.7),'line',arm='cavalry',nation='french',cav_type='lancer',traits=dict(aggression=0.9))])])]
    return dict(name='Quatre Bras test',era='napoleonic_1815',side_letters=['A','F'],start='15:00',end='15:14',
        map=dict(window=W,H=d['H'],G=d['G'],buildings=[],ground=d['ground'],background=os.path.join(HERE,'quatrebras_bg_1p5.png'),bg_ppm=1.5),
        weather=dict(lat=50.571,lon=4.453,date='1815-06-16',utc_offset=0.3,start='15:00',ground_wetness=0.1,
                     keys=[dict(t='12:00',fog_vis=20000,rain=0.0,cloud=0.3,wind=(1.5,-0.5),temp_c=22)]),
        forces=[allied,french],
        orders=[dict(t=0,kind='ATTACK',to='picton',objective=[(1700,2100),(2600,2100)],params=dict(first_line=2)),
                dict(t=20,kind='ATTACK',to='pire',objective=[(1900,1750),(2000,1750)])],
        rear=[(0.0,-1.0),(0.0,1.0)], fire_intensity=(1.0,1.0),
        camera=[(0,(1700,1900),900),(150,(1850,1800),400),(220,(1960,1740),160),(840,(1960,1740),160)])
