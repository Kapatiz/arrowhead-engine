"""Field artillery: guns are their own objects (drawn as rectangles), served by crews who are ordinary men in the
crowd (drawn as triangles around the gun). A battery is a unit in the chain of command (level 'battery').

Sourced (NPS Antietam "Artillery at Antietam" parts 1-2; NPS Fort Scott artillery drill):
- crew: eight cannoneers per gun, five at the gun (gunner + Nos. 1-4), No. 5 carries ammunition from the limber,
  Nos. 6-7 prepare ammunition and cut fuses
- rate: about one aimed shot a minute; in extreme conditions one every 15 s; canister rate could be doubled
- canister: 27 iron balls, effective 50-300 yd; spherical case: 40-80 balls, fused, 500-1,500 yd;
  shell: breaks into 5-12 large pieces; solid shot: no charge, longest and most accurate
- ranges (5 deg): 12-pdr Napoleon 1,619 yd; 3-inch Ordnance rifle 1,830 yd; 10-pdr Parrott ~1,900 yd
PLACEHOLDER (no source found): aiming scatter, ricochet length, burst radii, fuse failures, unlimber time,
target choice rules, crew-loss and morale effects.
"""
import math, numpy as np
from scipy.spatial import cKDTree

YD=0.9144
# type: rifled?, max range m, canister range m, aimed shots/min (roundshot; canister faster), ammunition carried, scatter
# (fraction of range: across, along) [scatter PLACEHOLDER]
# 1860s: NPS Antietam (above).  1815: napoleonguide.com 'Artillery Ranges' (max / effective / canister, metres by nation
# and calibre); historyofwar.org 'Artillery, Napoleonic' (about 2 roundshot or 3 canister a minute in battle; the
# British did not use canister beyond ~350 yd); Wikipedia 'Canon de 12 Gribeauval' (1 round a minute).
GUNS={
 'napoleon': dict(rifled=False,range=1619*YD,sure=1100*YD,canister=300*YD,rpm=1.0,rpm_can=2.0,kinds=('solid','case','canister'),scatter=(0.010,0.030)),
 'parrott10':dict(rifled=True, range=1900*YD,canister=300*YD,rpm=1.0,rpm_can=2.0,kinds=('shell','case','canister'),scatter=(0.004,0.015)),
 'ordnance3':dict(rifled=True, range=1830*YD,canister=300*YD,rpm=1.0,rpm_can=2.0,kinds=('shell','case','canister'),scatter=(0.004,0.015)),
 'fr6':      dict(rifled=False,range=1350,eff=725,canister=410,rpm=2.0,rpm_can=3.0,kinds=('solid','canister'),scatter=(0.012,0.035)),
 'fr8':      dict(rifled=False,range=1350,eff=725,canister=500,rpm=2.0,rpm_can=3.0,kinds=('solid','canister'),scatter=(0.012,0.035)),
 'fr12':     dict(rifled=False,range=1600,eff=825,canister=550,rpm=1.0,rpm_can=2.0,kinds=('solid','canister'),scatter=(0.012,0.035)),
 'br6':      dict(rifled=False,range=1350,eff=640,canister=360,can_use=350*YD,rpm=2.0,rpm_can=3.0,kinds=('solid','case','canister'),scatter=(0.012,0.035)),
 'br9':      dict(rifled=False,range=1550,eff=825,canister=410,can_use=350*YD,rpm=2.0,rpm_can=3.0,kinds=('solid','case','canister'),scatter=(0.012,0.035)),
 # howitzers fire shell (and canister close in); ranges PLACEHOLDER until sourced
 'how55':    dict(rifled=False,range=1200,eff=640,canister=360,rpm=1.5,rpm_can=2.0,kinds=('shell','canister'),scatter=(0.015,0.04)),
 'how6in':   dict(rifled=False,range=1200,eff=640,canister=360,rpm=1.5,rpm_can=2.0,kinds=('shell','canister'),scatter=(0.015,0.04)),
}
THROW_R=3.0      # m: a shell bursting this close throws a man it strikes (ASSUMED)
CANISTER_M=(50*YD,300*YD); CASE_M=(500*YD,1500*YD); CANISTER_BALLS=27; CASE_BALLS=60; SHELL_PIECES=8
# what the balls do in battle, not on the proving ground: about half of canister balls hit in trials (Graves, 'Field
# Artillery of the War of 1812', napoleon-series.org), trials 'proved to be optimistic' in battle, and a well-handled gun
# inflicted one to two casualties a round (Hughes, Firepower, ibid.). Spherical case: hard to tell whether the fuse was cut
# right (ibid.). The per-ball shares and the fuse failures are ASSUMED to land in Hughes's band.
CANISTER_P=0.35; CASE_P=0.08; CASE_FAIL=0.3
GUN_LEN,GUN_W=3.6,1.6          # carriage + tube footprint drawn as a rectangle (m)
CREW=8; AT_GUN=5
# gunners and enemy horse (Waterloo): fire on until the horsemen are close, the last discharge canister, then run for the
# nearest square or get under the carriages; serve the guns again when the horsemen have gone. Distances ASSUMED.
SHELTER_AT=60.0; LEAVE_MAX=250.0; SQUARE_REACH=160.0; RETURN_AT=140.0; SQUEEZE_R=0.08; UNDER_HIT=0.25
ART_POSTURE=(1.0,0.7,0.3)      # chance a man in the path is actually hit: standing, kneeling, lying (PLACEHOLDER)
SHOT_CARRY=0.85                # chance a roundshot goes on after striking a man, up to 12 men (ASSUMED)
LIMBER_SPEED=2.5; UNLIMBER_S=60.0
AMMO=dict(solid=40,shell=40,case=40,canister=16)   # rounds with the gun (limber + caisson share, PLACEHOLDER)
SND={'cannon':'cannon','burst':'explosion'}

class Artillery:
    def __init__(self,W):
        self.W=W; g=[]
        for un in W.units.values():
            if un.level!='battery': continue
            sp=un.mem['spec']; n=sp['guns']; h=np.array(sp['facing'],float); h/=np.linalg.norm(h); l=np.array([-h[1],h[0]])
            c=np.array(sp['pos'],float); un.mem.update(h=h,l=l,c=c.copy(),state='LIMBERED' if sp.get('deploy') else 'IN_ACTION',
                                                     offmap=sp.get('offmap',False),gun_ids=[])
            for k in range(n):
                p=c+l*(k-(n-1)/2)*sp.get('interval',14.0)          # 14 m between guns (PLACEHOLDER; drill gave ~14 yd)
                un.mem['gun_ids'].append(len(g)); g.append(dict(i=len(g),pos=p,face=math.atan2(h[1],h[0]),side=un.side,bat=un.id,type=sp['gun_type'],
                    ammo=dict(AMMO),next_t=W.rng.uniform(0,30),state='ok',crew=[]))
        self.g=g
        # crews: men in the crowd, attached to their gun
        for un in W.units.values():
            if un.level!='battery' or un.mem['offmap']: continue
            crew=list(un.men); per=CREW
            for k,gi in enumerate(un.mem['gun_ids']): self.g[gi]['crew']=crew[k*per:(k+1)*per]
        # the train: limbers and caissons with their teams and drivers (drivers built in sim/roles.py)
        from battlesim.eras.roles import table as _rt
        self.RT=_rt(W.spec.get('era','musket_1860s')); A=self.RT['artillery']; self.HL=self.RT['horse_len']; self.train=[]
        for un in W.units.values():
            if un.level!='battery' or un.mem['offmap']: continue
            for v in un.mem.get('train',[]):
                gn=self.g[un.mem['gun_ids'][v['gun']]]
                v.update(bat=un.id,side=un.side,gi=gn['i'],state='ok',dirv=np.array([math.cos(v['face']),math.sin(v['face'])]))
                gn.setdefault('vehicles',[]).append(v); self.train.append(v)
            ch=A.get('chest',{}).get(un.mem['spec'].get('gun_type'))
            if ch and un.mem.get('train'):
                for gi in un.mem['gun_ids']:
                    gn=self.g[gi]; ncais=sum(1 for v in gn.get('vehicles',[]) if v['kind']=='caisson')
                    nres=A['chests']['caisson']*ncais+A['chests'].get('caisson_limber',0)*ncais
                    gn['chest']=dict(ch); gn['nres']=nres
                    gn['ammo']={k:q*A['chests']['limber'] for k,q in ch.items()}
                    gn['reserve']={k:q*nres for k,q in ch.items()}
    # ------------------------------------------------------------------ helpers
    def gun_arrays(self):
        if not self.g: return dict(gx=np.zeros(0,np.int16),gy=np.zeros(0,np.int16),gf=np.zeros(0,np.int8),gs=np.zeros(0,np.int8),gk=np.zeros(0,np.int8))
        st={'ok':0,'silent':1,'abandoned':2,'disabled':3}
        return dict(gx=np.array([round(x['pos'][0]*10) for x in self.g],np.int32),gy=np.array([round(x['pos'][1]*10) for x in self.g],np.int32),
                    gf=np.array([round(x['face']/math.pi*127) for x in self.g],np.int8),gs=np.array([x['side'] for x in self.g],np.int8),
                    gk=np.array([st[x['state']] for x in self.g],np.int8))
    def crew_at_gun(self,gun):
        W=self.W; c=[m for m in gun['crew'] if W.alive[m] and W.cond[m]==0 and not W.captured[m]]
        if not c: return 0
        d=np.hypot(*(W.pos[c]-gun['pos']).T); return int((d<6).sum())
    # ------------------------------------------------------------------ per step
    def step(self,T):
        W=self.W; DT=W.DT; pos=W.pos
        if getattr(self,'train',None): self.train_step(T)
        for un in W.units.values():
            if un.level!='battery': continue
            mem=un.mem; guns=[self.g[i] for i in mem['gun_ids']]
            if mem.get('staged'): continue                                   # not yet on the field
            o=un.order
            if o is not None and o.kind=='DEPLOY' and mem.get('deploy_t')!=o.issued_t:
                mem.update(deploy_t=o.issued_t,state='LIMBERED',dest=np.array(o.objective,float),
                           h=np.array(o.params.get('facing',mem['h']),float)); mem['h']/=np.linalg.norm(mem['h']); mem['l']=np.array([-mem['h'][1],mem['h'][0]])
            if mem['state']=='LIMBERED' and 'dest' in mem:
                d=mem['dest']-mem['c']; L=np.hypot(*d)
                mf=float(W.TER.move_factor(mem['c'][0],mem['c'][1],d[0],d[1])) if not mem['offmap'] else 1.0
                mem['c']=mem['c']+d/max(L,1e-6)*min(L,LIMBER_SPEED*max(mf,0.3)*DT)
                for k,gn in enumerate(guns):
                    gn['pos']=mem['c']+mem['l']*(k-(len(guns)-1)/2)*14.0-mem['h']*0.0; gn['face']=math.atan2(d[1],d[0])
                if L<1.0: mem.update(state='UNLIMBERING',t_unl=T); W.Cmd.log.append((T,f'{un.name} unlimbers'))
            elif mem['state']=='UNLIMBERING' and T-mem['t_unl']>UNLIMBER_S:
                mem['state']='IN_ACTION'; W.Cmd.log.append((T,f'{un.name} opens fire'))
                for gn in guns: gn['face']=math.atan2(mem['h'][1],mem['h'][0])
            # crews stand at their posts (gunner + 4 at the gun, the rest back at the limber chest; No. 5 runs the
            # rounds from the limber to the gun - NPS Antietam 'Artillery at Antietam')
            lim=-(1.8+self.RT['artillery']['limber_gap']+self.HL*3+1.0) if self.train else -9.0
            shel=self._shelter(un,guns,T) if (mem['state']=='IN_ACTION' and not mem['offmap'] and not mem.get('crew_fled')) else None
            for gn in guns:
                hh=np.array([math.cos(gn['face']),math.sin(gn['face'])]); ll=np.array([-hh[1],hh[0]])
                run=(T-gn.get('last_shot',-1e9))<10.0
                posts=[(-1.5,0),(-0.5,1.3),(-0.5,-1.3),(-2.5,1.0),(-2.5,-1.0),((-2.6,1.8) if run else (lim+0.5,0.9)),(lim,-0.9),(lim-1.0,0)]
                for k,m in enumerate(gn['crew']):
                    if not (W.alive[m] and W.cond[m]==0) or W.captured[m]: continue
                    if mem.get('crew_fled'):
                        W.want[m]=-mem['h']; W.speed[m]=2.4; continue
                    if shel is not None and m in shel:
                        p,v=shel[m]; d=p-pos[m]; L=np.hypot(*d)
                        W.want[m]=d/max(L,1e-6); W.speed[m]=min(v,L*1.5) if L>0.4 else 0.0; continue
                    p=gn['pos']+hh*posts[k%8][0]+ll*posts[k%8][1]; d=p-pos[m]; L=np.hypot(*d)
                    v=LIMBER_SPEED if mem['state']=='LIMBERED' else (2.4 if k%8==5 else 1.6)
                    if L>8.0 and mem['state']=='IN_ACTION': v=3.0                    # back to the gun at the run
                    W.want[m]=d/max(L,1e-6); W.speed[m]=min(v,L*1.5)
            if un.cmdr>=0 and W.alive[un.cmdr]:
                if shel is not None and un.cmdr in shel:
                    p,v=shel[un.cmdr]; d=p-pos[un.cmdr]; L=np.hypot(*d); W.want[un.cmdr]=d/max(L,1e-6); W.speed[un.cmdr]=min(v,L*1.5) if L>0.4 else 0.0
                else:
                    p=mem['c']-mem['h']*6; d=p-pos[un.cmdr]; L=np.hypot(*d); W.want[un.cmdr]=d/max(L,1e-6); W.speed[un.cmdr]=min(2.0,L)
            # crews that have lost heart leave the guns
            if not mem['offmap']:
                cm=un.men[W.fit(un.men)]
                if len(cm)==0 or float(W.morale[cm].mean())<0.3 or len(cm)<0.3*len(un.men):
                    if not mem.get('crew_fled'): mem['crew_fled']=True; W.Cmd.log.append((T,f'{un.name}: gun crews driven off'))
                    for gn in guns: gn['state']='abandoned'
            if mem['state']!='IN_ACTION' or mem.get('crew_fled') or mem.get('shel'): continue
            for gn in guns:
                if gn['state'] in ('abandoned','disabled'): continue
                if 'reserve' in gn and self._resupply(un,gn,T): continue
                if T<gn['next_t']: continue
                n_at=AT_GUN if mem['offmap'] else self.crew_at_gun(gn)
                if n_at<2: gn['state']='silent'; gn['next_t']=T+10; continue
                gn['state']='ok'; self._fire(un,gn,T,n_at)
    # ------------------------------------------------------------------ fire one gun
    def _fire(self,un,gn,T,n_at):
        W=self.W; G=GUNS[gn['type']]; rng=W.rng; pos=W.pos
        en=np.nonzero(W.alive&(W.cond==0)&(W.side!=gn['side'])&~W.captured)[0]   # lay on formed men, not the wounded going back
        if len(en)==0: gn['next_t']=T+20; return
        # open fire only in 'sure range' (Lippitt 1865: smooth-bore 12-pdr about 1100 yd, 6-pdr about 750 yd)
        d=np.hypot(*(pos[en]-gn['pos']).T); ok=d<G.get('sure',G.get('eff',G['range']) if not G['rifled'] else G['range'])
        if not ok.any(): gn['next_t']=T+20; return
        en=en[ok]; d=d[ok]
        o=np.argsort(d)[:400:4]; cand=en[o]
        if not un.mem['offmap']:
            from battlesim.core.terrain import MAN_H
            blk,tr=W.TER.los(np.repeat(gn['pos'][None],len(cand),0),pos[cand],1.3,np.array(MAN_H)[W.post[cand]]*0.9,n=30,vis_range=W.ENV.vis_range)
            # men lying in tall crops or woods are hard to see from the guns (Quatre Bras: the Bossu wood, the undulating
            # ground and the tall crops made infantry targets difficult - weaponsandwarfare 'Kellermann's attack')
            cand=cand[(~blk)&(tr>0.15)]
            if len(cand)==0: gn['next_t']=T+15; return
        tgt,tfm=self._choose(un,gn,cand,T)
        if tgt is None: gn['next_t']=T+10; return
        R=float(np.hypot(*(tgt-gn['pos']))); K=G['kinds']
        if tfm=='column' and 'solid' in K and R>G['canister']: kind='solid'   # 'plough through them from head to rear' (Lippitt)
        elif R<=G.get('can_use',G['canister']) and 'canister' in K: kind='canister'   # British: heavy canister from 350 yd (Graves)
        elif 'case' in K and CASE_M[0]<=R<=CASE_M[1]: kind='case'
        elif 'shell' in K: kind='shell'
        else: kind='solid'
        if gn['ammo'].get(kind,0)<=0:
            alt=[k for k in ('case','shell','solid','canister') if gn['ammo'].get(k,0)>0 and k in K]
            if not alt:
                if 'reserve' in gn: gn['state']='silent'; gn['next_t']=T+5; return          # waiting for the next chest
                gn['state']='silent'; gn['next_t']=T+1e9; W.Cmd.log.append((T,f'{un.name}: a gun is out of ammunition')); return
            kind=alt[0]
        gn['ammo'][kind]-=1; gn['last_shot']=T
        # serving the gun counts as fighting back (sim/human.py: waiting under fire wears men down faster)
        if not hasattr(W,'last_fire_t'): W.last_fire_t=np.full(W.N,-1e9)
        cr=[m for m in gn['crew'] if W.alive[m]]
        if cr: W.last_fire_t[np.array(cr,int)]=T
        hh=(tgt-gn['pos'])/max(R,1e-6); gn['face']=math.atan2(hh[1],hh[0])
        rate=(G['rpm_can'] if kind=='canister' else G['rpm'])*min(1.0,n_at/AT_GUN)
        gn['next_t']=T+60.0/rate*rng.uniform(0.8,1.25)
        W.on_sound('cannon',*gn['pos'],dir=gn['face'],h=1.2,reg=getattr(un,'rid',-1))
        if not hasattr(W,'gun_flash'): W.gun_flash=[]
        W.gun_flash.append((T,gn['i']))                          # muzzle flash, drawn by the renderer
        W.ENV.add_smoke(np.array([gn['pos'][0]]),np.array([gn['pos'][1]]),25.0)
        # the blast throws up dust in front of the muzzle (ASSUMED amount)
        if hasattr(W.ENV,'add_dust'):
            m_=gn['pos']+np.array([math.cos(gn['face']),math.sin(gn['face'])])*6.0; W.ENV.add_dust(np.array([m_[0]]),np.array([m_[1]]),6.0)
        sx,sl=G['scatter']; ll=np.array([-hh[1],hh[0]])
        aim=gn['pos']+hh*R*(1+rng.normal(0,sl))+ll*R*rng.normal(0,sx)
        alive=np.nonzero(W.alive&(W.cond<=3))[0]; tree=cKDTree(pos[alive])
        hits=[]
        if kind=='canister':
            for _ in range(CANISTER_BALLS):
                a=math.atan2(hh[1],hh[0])+rng.normal(0,0.06); u=np.array([math.cos(a),math.sin(a)])
                rr=rng.uniform(CANISTER_M[0],G['canister']*1.15)
                if rng.random()<CANISTER_P: hits+=self._ray(tree,alive,gn['pos']+u*3,u,rr,0.35,first_only=True)
                self._horses(gn['pos']+u*3,u,rr,T)
        elif kind=='solid':
            # first graze at the aim point, then a low bound onward through anyone in its path
            # a ball bounding along a column's files can strike man after man (weaponsandwarfare/Griffith: a line loses
            # one file of 2-3 men to a ball, a deep column perhaps a dozen); each man struck saps it (SHOT_CARRY, ASSUMED)
            Lb=rng.uniform(80,200); path=self._ray(tree,alive,aim-hh*3,hh,Lb,0.35,first_only=False,max_hits=40)
            self._horses(aim-hh*3,hh,Lb,T)
            for j in path:
                if W.alive[j] and rng.random()<ART_POSTURE[int(W.post[j])]:
                    hits.append(j)
                    if len(hits)>=12 or rng.random()>SHOT_CARRY: break
            W.on_sound('debris',*aim)                                  # the ball lands and bounds on
            if hasattr(W.ENV,'add_dust'): W.ENV.add_dust(np.array([aim[0]]),np.array([aim[1]]),3.0)   # earth thrown up where it grazes
        elif kind=='shell':
            if rng.random()<0.15: W.on_sound('debris',*aim)               # fuse failure (PLACEHOLDER)
            else:
                W.on_sound('shell',*aim)                                # incoming: whistle, then burst
                for _ in range(SHELL_PIECES):
                    a=rng.uniform(0,2*math.pi); u=np.array([math.cos(a),math.sin(a)])
                    hits+=self._ray(tree,alive,aim,u,rng.uniform(5,25),0.3,first_only=True)
                self._shock(aim,18.0,T)
        elif kind=='case':
            burst=aim-hh*rng.uniform(30,75)                             # bursts short and sprays forward
            W.on_sound('shell',*burst)
            for _ in range(CASE_BALLS if rng.random()>CASE_FAIL else 0):
                if rng.random()>CASE_P: continue
                a=math.atan2(hh[1],hh[0])+rng.normal(0,0.18); u=np.array([math.cos(a),math.sin(a)])
                rb=rng.uniform(30,130); hits+=self._ray(tree,alive,burst,u,rb,0.3,first_only=True)
                self._horses(burst,u,rb,T,p=0.25)
            self._shock(burst+hh*40,25.0,T)
        # the wind of the ball and the burst: men close to its path who were not struck are shaken - artillery's effect
        # was moral as much as material (du Picq: 'the material and moral effect of a battery of one hundred pieces' at
        # Wagram; Dollard, Fear in Battle: bomb fragments, mortars and shells the most feared weapons). art_near ASSUMED
        Hm=getattr(W,'human',None)
        if Hm is not None:
            if kind=='solid': cen,rad=aim-hh*3+hh*Lb/2,Lb/2+3.0
            elif kind=='case': cen,rad=burst+hh*45,30.0
            else: cen,rad=aim,(10.0 if kind=='canister' else 12.0)
            cand_=np.nonzero(W.alive&(W.cond==0)&(W.side!=gn['side'])&(np.hypot(*(W.pos-cen).T)<rad))[0]
            if kind=='solid' and len(cand_):
                rel=W.pos[cand_]-(aim-hh*3); a_=rel@hh; b_=np.abs(rel@np.array([-hh[1],hh[0]]))
                cand_=cand_[(a_>-2)&(a_<Lb+2)&(b_<3.0)]
            cand_=cand_[~np.isin(cand_,np.array(hits,int))] if len(hits) else cand_
            if len(cand_): Hm.near_miss(W,cand_,base=Hm.H.get('art_near',0.25))
        W.art_shots=getattr(W,'art_shots',0)+1
        W.cause=({'canister':'canister','solid':'roundshot','shell':'shell','case':'shell'}[kind],int(un.rid) if hasattr(un,'rid') else -1)
        hits=list(set(hits))
        for j in hits:                                   # a battery hit by guns knows it is being fired on (counter-battery)
            if W.reg[j]>=0 and W.regs[W.reg[j]].mem.get('arm')=='artillery': W.regs[W.reg[j]].mem['art_hit_t']=T
        if hits and kind in ('canister','case'):
            # balls from the gun or the burst: a wall or bank in front of a man stops them as it stops musket balls
            from battlesim.core.terrain import MAN_H
            src=gn['pos'] if kind=='canister' else burst
            cf=W.TER.cover_factor(pos[hits],np.repeat(np.asarray(src,float)[None],len(hits),0),np.array(MAN_H)[W.post[hits]])
            hits=[j for j,c in zip(hits,cf) if c>=0.999 or rng.random()<c]
        for j in set(hits):
            # a ball skipping along the ground and splinters flying low pass over many men lying flat (Waterloo:
            # men lay down so that many shots went over) - PLACEHOLDER factors by posture standing/kneeling/prone
            # (roundshot: the posture was already applied man by man along its path)
            if W.alive[j] and (kind=='solid' or rng.random()<ART_POSTURE[int(W.post[j])]): W.behavior.wound(W,j,T); W.on_sound('impact',*pos[j])
        self._throw(kind,hits,aim,hh,rng)
        W.cause=('unknown',-1)
    def _throw(self,kind,hits,aim,hh,rng):
        """bodies moved by the blow. A shell bursting on or beside a man throws him: a shell 'caught a Virginia gunner
        between the shoulder blades and flung his lifeless body three feet into the air' (Fredericksburg; Taylor 2015 via
        civilwarmed.org 'Supposed to be dead'); a man 'whirled about in the air like a feather, thrown to the ground on my
        hands and knees' by a near burst lived (Vicksburg 1863, Wells diary via Civil War Monitor 'Narrow escapes').
        Height up to ~0.9 m SOURCED (one case); THROW_R and the spread ASSUMED; distance 'several feet' read as 1-3 m.
        A roundshot does not throw men into the air: a 6-pdr ball (2.8 kg, 439 m/s at the muzzle, Wikipedia 'M1841
        6-pounder') that went through a file - one shot killed a captain and 25 men of the 40th (paperspast 1916) - gave
        each man little of its momentum: a quarter of 2.8 kg x 300 m/s to a 70 kg man is 3 m/s, so he is knocked down
        along the line of the shot, under a metre or so (DERIVED; the shares ASSUMED). Canister and case balls: no throw."""
        W=self.W; pos=W.pos; cas=[j for j in set(hits) if (not W.alive[j]) or W.cond[j]>=2]
        if not cas: return
        if kind=='shell':
            for j in cas:
                d=float(np.hypot(*(pos[j]-aim)))
                if d>THROW_R: continue
                k=1-d/(THROW_R+1.0); v=pos[j]-aim; n=float(np.hypot(*v))
                u=v/n if n>0.2 else np.array([math.cos(a:=rng.uniform(0,2*math.pi)),math.sin(a)])
                W.throw(j,u,rng.uniform(1.0,3.0)*k,rng.uniform(0.3,0.9)*k)
        elif kind=='solid':
            for j in cas: W.throw(j,np.asarray(hh,float),rng.uniform(0.2,1.0),0.0)
    def _shelter(self,un,guns,T):
        """the gunners when enemy horsemen come at the guns. Waterloo: the guns on the ridge were to hold their fire till the
        cavalry approached, fire canister, then the gunners retired into the squares (Waterloo Association, 'French cavalry
        assault'); gunners fired 'at the last moment' and ran to the nearby squares (Warlord, 'Waterloo'). Lippitt (1865):
        the last discharge canister from all the pieces at once, then a swift withdrawal; if the cavalry reaches the guns
        the gunners may take refuge under the carriages; they leave the guns only at the last extremity. Returns
        {man: (point, speed)} while they are away from their posts, else None."""
        W=self.W; pos=W.pos; mem=un.mem; sh=mem.get('shel')
        if sh is None and (W.step_n+un.rid)%4: return None
        cav=np.nonzero(W.alive&(W.arm==1)&(W.cond==0)&(W.side!=un.side)&~W.captured)[0]
        gp=np.array([g['pos'] for g in guns]); dmin=np.inf
        dall=np.inf; dchg=np.inf
        if len(cav):
            rr=W.reg[cav]; come=np.array([r>=0 and W.regs[r].mem.get('state') in ('ADV','CHARGE','MELEE') for r in rr])
            cv=cav[come]
            if len(cv): dmin=float(cKDTree(pos[cv]).query(gp)[0].min())
            dall=float(cKDTree(pos[cav]).query(gp)[0].min())
            hot=np.array([r>=0 and W.regs[r].mem.get('state') in ('CHARGE','MELEE') for r in rr])
            if hot.any(): dchg=float(cKDTree(pos[cav[hot]]).query(gp)[0].min())
        if not hasattr(W,'under'): W.under=np.zeros(W.N,bool)
        def centre(r):
            u=W.regs[r]; fm=u.men[W.fit(u.men)]
            return np.median(pos[fm],0) if len(fm)>=30 and u.mem.get('formation')=='square' else None
        if sh is None:
            crew=[m for g in guns for m in g['crew'] if W.alive[m] and W.cond[m]==0 and not W.captured[m]]
            # the battery's officers go in with their men
            crew+=[o for o in ([un.cmdr] if un.cmdr>=0 else [])+list(getattr(un,'officers',[]) or []) if W.alive[o] and W.cond[o]==0 and not W.captured[o] and o not in crew]
            if dmin>LEAVE_MAX or not crew: return None
            sq=[]                                        # the squares near the guns and their hollow centres
            for u in W.regs:
                if u.side!=un.side or u.mem.get('arm')!='infantry' or u.mem.get('formation')!='square' or u.mem.get('state')=='ROUT': continue
                if (W.fit(u.men)).sum()<60: continue
                c=centre(u.rid)
                if c is not None: sq.append((u.rid,c))
            # the run to the nearest square sets how close the horsemen may come first (a horse covers ground about three
            # times as fast as a running man)
            runs=[min(float(np.hypot(*(c-pos[m]))) for _,c in sq) for m in crew] if sq else []
            runs=[d for d in runs if d<SQUARE_REACH]
            lead=min(LEAVE_MAX,SHELTER_AT+2.5*float(np.median(runs))) if runs else SHELTER_AT
            if dmin>lead: return None
            tgt={}; nin={}; lead_=lead
            for m in crew:
                best=None
                for r,c in sq:
                    d=float(np.hypot(*(c-pos[m])))
                    if d<SQUARE_REACH and (best is None or d<best[0]): best=(d,r)
                if best is not None:
                    k=nin.get(best[1],0); nin[best[1]]=k+1
                    tgt[m]=(np.array([((k%5)-2)*0.9,((k//5)%5-2)*0.9]),3.2,best[1]); W.C.rad[m]=SQUEEZE_R   # the square opens its files
                else:
                    g=min(guns,key=lambda g: np.hypot(*(g['pos']-pos[m])))
                    hh=np.array([math.cos(g['face']),math.sin(g['face'])]); ll=np.array([-hh[1],hh[0]])
                    tgt[m]=(g['pos']-hh*1.0+ll*0.5*((m%3)-1),2.4,-1); W.under[m]=True
            mem['shel']=sh=dict(t=T,tgt=tgt,lead=lead_)
            W.Cmd.log.append((T,f"{un.name}: the gunners run for the squares" if nin else f"{un.name}: the gunners take refuge under the carriages"))
        elif dchg>RETURN_AT and dall>RETURN_AT*0.6 and T-sh['t']>8.0:   # the horsemen have gone off: back to the guns
            for m in sh['tgt']: W.C.rad[m]=0.22; W.under[m]=False
            mem.pop('shel',None); W.Cmd.log.append((T,f"{un.name}: the gunners run back to their guns"))
            for g in guns: g['next_t']=min(g['next_t'],T+6.0)
            return None
        out={}
        for m,(p,v,r) in sh['tgt'].items():
            if r>=0:
                c=centre(r)
                if c is None:                                # the square broke up: away to the rear
                    sh['tgt'][m]=(pos[m]-mem['h']*40.0,3.0,-1); W.C.rad[m]=0.22; out[m]=sh['tgt'][m][:2]; continue
                out[m]=(c+p,v)
            else: out[m]=(p,v)
        return out
    def _choose(self,un,gn,cand,T):
        """what the gun lays on. Lippitt (Tactical Use of the Three Arms, 1865): 'artillery should play on the enemy's
        troops, without attending to his batteries, except in urgent cases' - when his guns do serious damage - and then
        no more than a third of the guns; Wellington's gunners had orders to refrain from counter-battery fire (Wikipedia
        'Cavalie Mercer'). Dense bodies are the best targets: a ball ploughs a column 'from head to rear'.
        Weights ASSUMED. Returns (aim point, target formation)."""
        W=self.W; pos=W.pos; rr=W.reg[cand]
        urgent=T-un.mem.get('art_hit_t',-1e9)<120.0
        on_bat=sum(1 for i in un.mem['gun_ids'] if self.g[i].get('tgt_art') and self.g[i] is not gn)
        cap=math.ceil(len(un.mem['gun_ids'])/3)
        # friends in the line of fire: no gun fires over or through its own side's men close in front of the muzzle
        fr=np.nonzero(W.alive&(W.cond<=1)&(W.side==gn['side'])&~W.captured)[0]
        fr=fr[np.hypot(*(pos[fr]-gn['pos']).T)>3.5] if len(fr) else fr
        def clear(aim):
            if not len(fr): return True
            v=aim-gn['pos']; L=float(np.hypot(*v)); u_=v/max(L,1e-6)
            rel=pos[fr]-gn['pos']; a=rel@u_; b=np.abs(rel@np.array([-u_[1],u_[0]]))
            near=(a>0)&(a<min(L,400.0))&(b<np.maximum(3.0,a*0.12))
            return not near.any()
        opts=[]
        for r in np.unique(rr):
            sel=cand[rr==r]; u=W.regs[r] if r>=0 else None
            arm=u.mem.get('arm','infantry') if u is not None else 'infantry'
            dist=float(np.median(np.hypot(*(pos[sel]-gn['pos']).T)))
            if arm=='artillery':
                if not urgent or on_bat>=cap: continue
                score=len(sel)*4.0/(1+dist/400)           # guns that are hitting us: silence them
            else:
                fm=u.mem.get('formation','line') if u is not None else 'line'
                dens={'column':1.8,'square':1.8,'rally':1.6,'deep4':1.4}.get(fm,1.0)
                if W.skirm[sel].mean()>0.5: dens*=0.3   # skirmishers are a poor mark
                score=len(sel)*dens/(1+dist/400)
            if len(sel)<4 and arm!='artillery': score*=0.2   # a man or two alone is not worth a round
            opts.append((score,sel,arm,(u.mem.get('formation','line') if u is not None else 'line')))
        for score,sel,arm,fm in sorted(opts,key=lambda o:-o[0]):
            dd=np.hypot(*(pos[sel]-gn['pos']).T); near=sel[np.argsort(dd)[:5]]; aim=pos[near].mean(0)
            if clear(aim):
                gn['tgt_art']=(arm=='artillery'); return aim,fm
        gn['tgt_art']=False; return None,None
    def _ray(self,tree,alive,p0,u,L,r,first_only=True,max_hits=1):
        mid=p0+u*L/2; cand=tree.query_ball_point(mid,L/2+r)
        if not cand: return []
        c=alive[np.array(cand)]; P=self.W.pos[c]-p0; t=P@u; ok=(t>0)&(t<L)
        perp=np.abs(P[:,0]*u[1]-P[:,1]*u[0]); ok&=perp<r
        if not ok.any(): return []
        c=c[ok]; t=t[ok]; o=np.argsort(t)
        return [int(c[o[0]])] if first_only else [int(x) for x in c[o[:max_hits]]]
    def _shock(self,p,R,T):
        W=self.W; near=np.nonzero(W.alive&(np.hypot(*(W.pos-p).T)<R))[0]
        W.morale[near]-=0.04*W.expf[near]; W.last_supp[near]=T          # PLACEHOLDER: a shell bursting close shakes men
    # ------------------------------------------------------------------ the train
    def _resupply(self,un,gn,T):
        """the ready chest is empty: the next comes from the caisson (Civil War: the limbers change places);
        when the caissons are empty they go back to the train to refill. True while the gun waits."""
        W=self.W; A=self.RT['artillery']; K=GUNS[gn['type']]['kinds']
        if sum(gn['ammo'].get(k,0) for k in K)>0 and gn.get('resup_t') is None: return False
        if gn.get('refill_t') is not None:
            if T<gn['refill_t']: return True
            gn['reserve']={k:q*gn['nres'] for k,q in gn['chest'].items()}; gn['refill_t']=None
            for v in gn.get('vehicles',[]): v['to_rear']=False
            W.Cmd.log.append((T,f'{un.name}: caissons back from the train'))
        if gn.get('resup_t') is None:
            if sum(gn['reserve'].get(k,0) for k in K)>0:
                gn['resup_t']=T+(60.0 if A.get('swap_limbers') else 90.0)      # time to bring up the next chest  ASSUMED
                gn['state']='silent'
                if not un.mem.get('said_swap'): un.mem['said_swap']=True; W.Cmd.log.append((T,f"{un.name}: {'limbers changed' if A.get('swap_limbers') else 'fresh ammunition brought up from the caissons'}"))
            elif A.get('caisson_refill'):
                gn['refill_t']=T+A['refill_s']; gn['state']='silent'
                for v in gn.get('vehicles',[]):
                    if v['kind']=='caisson': v['to_rear']=True
                W.Cmd.log.append((T,f'{un.name}: caissons sent back to the train for ammunition'))
            else: return False
            return True
        if T<gn['resup_t']: return True
        for k,q in gn['chest'].items():
            n=min(q,gn['reserve'].get(k,0)); gn['ammo'][k]=gn['ammo'].get(k,0)+n; gn['reserve'][k]-=n
        gn['resup_t']=None; gn['state']='ok'
        return False
    def _horses(self,p0,u,L,T,r=1.0,p=0.5):
        """a ball passing through a team may kill a horse (PLACEHOLDER chance)"""
        if not getattr(self,'train',None): return
        W=self.W; HL=self.HL
        for v in self.train:
            if v['alive_h']<=0: continue
            for k in range(v['pairs']):
                c=v['lead']-v['dirv']*HL*(k+0.5); P=c-p0; t=P@u
                if 0<t<L and abs(P[0]*u[1]-P[1]*u[0])<r and W.rng.random()<p:
                    v['alive_h']-=1; W.roles.dead_horses.append((T,float(c[0]),float(c[1]),float(math.atan2(v['dirv'][1],v['dirv'][0]))))
                    break
    def train_step(self,T):
        """limbers and caissons follow their guns; teams with too few horses or no driver are stuck"""
        W=self.W; A=self.RT['artillery']; HL=self.HL; DT=W.DT; pos=W.pos
        for v in self.train:
            gn=self.g[v['gi']]; un=W.units[v['bat']]; mem=un.mem
            drv=[d for d in v['drivers'] if W.alive[d] and W.cond[d]<=1 and not W.captured[d]]
            mob=v['alive_h']>=A['min_team'] and len(drv)>0
            v['state']='ok' if mob else 'stuck'
            h=np.asarray(mem['h'],float); h=h/max(np.linalg.norm(h),1e-9); l=np.array([-h[1],h[0]])
            ncais=[x for x in gn.get('vehicles',[]) if x['kind']=='caisson']; qi=ncais.index(v) if v in ncais else 0
            if mem.get('crew_fled') or v.get('to_rear'):
                rear=np.asarray(W.spec['rear'][un.side],float); d=rear-v['lead']; u=d/max(np.hypot(*d),1e-6)
                tgt=v['lead']+u*20; face=u
            elif mem['state']=='LIMBERED':
                u=np.array([math.cos(gn['face']),math.sin(gn['face'])])
                if v['kind']=='limber': tgt=gn['pos']+u*(1.8+1.4+1.0+HL*v['pairs'])
                else: tgt=gn['pos']-u*(1.8+3.0+HL*0.2)-u*(HL*v['pairs']+3.0)*qi+l*0.0
                face=u
            else:
                te=gn['pos']-h*1.8; lead=te-h*A['limber_gap']
                tgt=lead if v['kind']=='limber' else lead-h*A['caisson_gap']+l*(qi-(len(ncais)-1)/2)*3.5
                face=h if A.get('pole_to_gun',True) else -h
            if mob:
                d=tgt-v['lead']; L=float(np.hypot(*d)); sp=min(4.0,max(0.5,L*0.8))
                if L>0.3: v['lead']=v['lead']+d/L*min(L,sp*DT)
                f=face if L<4 else d/max(L,1e-6)
                v['dirv']=v['dirv']+(f-v['dirv'])*min(1.0,DT*1.5); v['dirv']/=max(np.linalg.norm(v['dirv']),1e-9)
            lft=np.array([-v['dirv'][1],v['dirv'][0]])
            for k,dd in enumerate(v['drivers']):
                if not (W.alive[dd] and W.cond[dd]<=1) or W.captured[dd]: continue
                p=v['lead']-v['dirv']*HL*(min(k,v['pairs']-1)+0.5)+lft*0.55; d=p-pos[dd]; L=float(np.hypot(*d))
                W.want[dd]=d/max(L,1e-6); W.speed[dd]=min(6.0,L*2.0); W.C.pinned[dd]=0
    def train_arrays(self):
        T_=self.train
        return dict(vx=np.array([round(v['lead'][0]*10) for v in T_],np.int32),vy=np.array([round(v['lead'][1]*10) for v in T_],np.int32),
                    vf=np.array([round(math.atan2(v['dirv'][1],v['dirv'][0])/math.pi*127) for v in T_],np.int8),
                    vk=np.array([0 if v['kind']=='limber' else 1 for v in T_],np.int8),vs=np.array([v['side'] for v in T_],np.int8),
                    vh=np.array([v['alive_h'] for v in T_],np.int8),vp=np.array([v['pairs'] for v in T_],np.int8))

