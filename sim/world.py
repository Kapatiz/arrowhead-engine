"""The battle world: soldiers, terrain, weather, command, combat. Battle-independent.

    W = World(battle_spec, era_module, doctrine_cls, behavior_cls); W.run(seconds_of_wall_clock)

Per step (DT): weather -> command (couriers, succession, reports, decisions) -> regiment behaviour (wanted moves) ->
officers and couriers ride -> crowd movement (C core) -> combat (every 2nd step) -> morale, fatigue -> record.
"""
import zlib, os
import math, time, pickle, numpy as np, cv2
from scipy.spatial import cKDTree
from battlesim.core.crowd import Crowd
from battlesim.core.terrain import Terrain, weidmann
from battlesim.core.environment import Environment, clock
from battlesim.core.geometry import Polyline, unit
from battlesim.command.hierarchy import Unit, Command, Order
from battlesim.sim.leaders import plan as leader_plan, blocks as leader_blocks, LETTERS as LETTERS_

FIT,WALKW,INCAP,KO=0,1,2,3
PRIVATE,OFFICER,RIDER,COLORS,NCO=0,1,2,3,4
MUSICIAN,MEDIC,BEARER,DRIVER,PIONEER,SIGNAL=5,6,7,8,9,10      # sim/roles.py
STAND,KNEEL,PRONE=0,1,2

def flight_frac(t,dur,ta):
    """share of the way travelled t s into a flight: even speed for a thrown body; for a fall from a horse, even speed
    in the air (ta s), then slowing evenly to rest by dur (sliding on the ground). Same formula in web/player.html."""
    if t>=dur: return 1.0
    if t<=0: return 0.0
    if ta<=0: return t/dur
    ts=dur-ta; tot=ta+ts/2                                     # distance in units of v: air ta, slide ts/2
    if t<=ta: return t/tot
    x=t-ta; return (ta+x-x*x/(2*ts))/tot

class World:
    FPS=8; DT=1/8; REC_EVERY=8
    def __init__(self,spec,era,doctrine_cls,behavior_cls,seed=7):
        self.spec=spec; self.E=era; self.rng=np.random.default_rng(seed)
        m=spec['map']; self.bounds=tuple(m['window'])
        self.TER=Terrain(self.bounds,1.0,m['H'],m['G'],m.get('buildings',()),m.get('ground'))
        self.ENV=Environment(spec['weather'],self.bounds)
        self.T=0.0; self.step_n=0; self.chunk=0; self.stats=dict(shots=[0,0],hits=[0,0],ff_held=0)
        self.doctrine=doctrine_cls(era); self.behavior=behavior_cls(era,self)
        self._build_forces(spec)
        self.records=[]; self.sounds=[]; self.casualties=[]; self.cause=('unknown',-1)
    # ================================================================== building the armies
    def _build_forces(self,spec):
        from battlesim.eras.leaders import table as _lt
        LT=_lt(spec.get('era','musket_1860s'))
        from battlesim.sim.roles import RoleBuilder
        RB=RoleBuilder(spec.get('era','musket_1860s'),spec); self._RB=RB
        E=self.E; rng=self.rng; units={}; men=[]   # men: dict rows
        def add_man(x,y,side,reg,role,weapon,expf,ammo,arm=0):
            men.append((x,y,side,reg,role,weapon,expf,ammo,arm)); return len(men)-1
        self.regs=[]
        def walk(node,parent,side):
            un=Unit(node['id'],node['name'],node['level'],side,node.get('commander',''),node.get('traits'))
            units[un.id]=un; un.parent=parent
            if parent: parent.children.append(un)
            un.mem['spec']=node
            if un.level=='battery':
                # a battery: its guns are objects (sim/artillery.py); its gunners are men in the crowd, eight a gun
                from battlesim.sim.artillery import CREW
                r=len(self.regs); self.regs.append(un); un.rid=r
                ng=node['guns']; c=np.array(node['pos'],float); h=unit(node['facing']); l=np.array([-h[1],h[0]])
                ex=E.EXPERIENCE[node.get('experience','veteran')]; ids=[]; gps=[]
                for g in range(ng):
                    gp=c+l*(g-(ng-1)/2)*node.get('interval',14.0); gps.append(gp)
                    for k in range(CREW): q=gp-h*(1.5+k*0.9)+l*((k%2)-0.5)*1.4; ids.append(add_man(q[0],q[1],side,r,PRIVATE,0,ex,0,0))
                un.men=np.array(ids,int)
                p=c-h*8; un.officers.append(add_man(p[0],p[1],side,r,OFFICER,0,ex,0,0))
                un.mem.update(arm='artillery',h=h,l=l,c=c.copy(),slot=np.zeros((len(ids),2)),start=c.copy(),formation='battery',colours=[])
                RB.battery_men(un,node,side,r,gps,h,l,add_man,ex)       # drivers for the teams, battery buglers
            elif un.level=='regiment':
                r=len(self.regs); self.regs.append(un); un.rid=r
                n=node['strength']; sb=node.get('smoothbore',node.get('rifles',0.0));   # share armed with the era's second weapon (WEAPON_IDS[1])
                ex=E.EXPERIENCE[node.get('experience','veteran')]
                c=np.array(node['pos'],float); h=unit(node['facing']); arm=1 if node.get('arm')=='cavalry' else 0
                # company officers and sergeants come out of the strength (returns count officers and men)
                coys=[] if arm or node.get('no_companies') else leader_plan(LT,n,node.get('nation','british'))[1]
                n=n-sum(a+b for a,b in coys)
                rcnt,take=RB.regiment_counts(node,side,len(coys),arm,n); n=n-take   # musicians, pioneers, colour guard
                l=np.array([-h[1],h[0]]); off=self.behavior.formation(n,node.get('formation','line'),node)
                ids=[]
                for k in range(n):
                    p=c+l*off[k,0]+h*off[k,1]
                    if node.get('firearms') is not None:          # a body armed mostly with spears: some carry a gun
                        wpn=1 if rng.random()<node['firearms'] else 2
                        ids.append(add_man(p[0],p[1],side,r,PRIVATE,wpn,ex,node.get('rounds',15) if wpn==1 else 0,arm)); continue
                    ids.append(add_man(p[0],p[1],side,r,PRIVATE,int(rng.random()<sb),ex,0 if arm else node.get('rounds',40),arm))
                un.men=np.array(ids,int)
                for k,(dx,dy) in enumerate([(0,-8),(-off[:,0].max()*0.6,-5),(off[:,0].max()*0.6,-5)]):    # colonel, lt col, major
                    p=c+l*dx+h*dy; un.officers.append(add_man(p[0],p[1],side,r,OFFICER,0,ex,0,arm))
                un.mem['colours']=[add_man(c[0]+l[0]*k,c[1]+l[1]*k,side,r,COLORS,0,ex,0) for k in range(int(rcnt['colours'] or 0))]   # ensigns / colour sergeants
                if coys:
                    P0=c+off[:,0:1]*l+off[:,1:2]*h; kk=leader_blocks(P0,c,h,l,node.get('formation','line'),len(coys)); cl=[]
                    for j,(no,ns) in enumerate(coys):
                        q=P0[kk==j]; q=q.mean(0) if len(q) else c
                        offs_=[add_man(*(q-h*(LT['closers_behind']+2.0)+l*(i-no/2)*1.5),side,r,OFFICER,0,ex,0) for i in range(no)]
                        sg=[add_man(*(q-h*(LT['closers_behind']+1.0)+l*(i-ns/2)*1.5),side,r,NCO,0,ex,0) for i in range(ns)]
                        cl.append(dict(letter=LETTERS_[j] if j<len(LETTERS_) else f'C{j+1}',off=offs_,sgt=sg,cmd=offs_[0],next=None,men=np.zeros(0,int)))
                    un.mem['coys']=cl
                RB.make_regiment(un,node,side,r,c,h,l,off,add_man,ex,rcnt)
                un.mem['arm']='cavalry' if arm else 'infantry'
                un.mem.update(h=h,l=l,c=c.copy(),slot=off,start=c.copy(),formation=node.get('formation','line'))
            else:
                p=np.array(node.get('hq',node.get('pos',(0,0))),float)
                un.officers.append(add_man(p[0],p[1],side,-1,OFFICER,0,1.0,0))
                un.mem['riders']=[add_man(p[0]+3*(k+1),p[1],side,-1,RIDER,0,1.0,0) for k in range(node.get('riders',{'brigade':2,'division':3}.get(un.level,3)))]
                for ch in node.get('children',[]): walk(ch,un,side)
        for side,top in enumerate(spec['forces']):
            for node in top: walk(node,None,side)
        self.units=units
        # commanders without a set HQ start behind the middle of their own troops
        def place(un):
            if un.level=='regiment': return [(np.array(un.mem['spec']['pos'],float),un.mem['h'])]
            pts=[]
            for ch in un.children: pts+=place(ch)
            if 'hq' not in un.mem['spec'] and pts:
                c=np.mean([p for p,_ in pts],0); h=unit(np.mean([q for _,q in pts],0)); p=c-h*E.HQ_BEHIND.get(un.level,100)
                p=np.clip(p,np.array(self.bounds[:2])+5,np.array(self.bounds[2:])-5)
                for k,o in enumerate([un.officers[0]]+un.mem.get('riders',[])):
                    row=list(men[o]); row[0]=p[0]+3*k; row[1]=p[1]+1.5*k; men[o]=tuple(row)
            return pts
        for un in units.values():
            if un.parent is None: place(un)
        A=np.array(men,float); N=len(A); self.N=N
        self.C=Crowd(N,self.bounds,0.22,self.TER.building_segments()); self.C.px[:]=A[:,0]; self.C.py[:]=A[:,1]
        if hasattr(self.E,'CAV'): self.C.rad[A[:,8]==1]=self.E.CAV['radius']
        self.sub=np.zeros(N,np.int8); self.mounted=A[:,8]==1
        for i,k in RB.sub.items(): self.sub[i]=k
        if RB.mounted: self.mounted[list(RB.mounted)]=True; self.C.rad[list(RB.mounted)]=self.E.CAV['radius'] if hasattr(self.E,'CAV') else 0.5
        self.mounted[(A[:,4]==RIDER)|((A[:,4]==OFFICER)&(A[:,3]<0))]=True              # couriers and generals ride
        self.mounted0=self.mounted.copy()
        self.side=A[:,2].astype(np.int8); self.reg=A[:,3].astype(np.int16); self.role=A[:,4].astype(np.int8)
        self.weap=A[:,5].astype(np.int8); self.expf=A[:,6].astype(np.float32); self.ammo=A[:,7].astype(np.int16); self.arm=A[:,8].astype(np.int8); self.armv=self.arm
        self.slotface=np.zeros(N,np.float32)
        self.alive=np.ones(N,bool); self.cond=np.zeros(N,np.int8); self.ko_until=np.zeros(N); self.dead_t=np.full(N,-1.0)
        self.morale=np.ones(N,np.float32); self.fatigue=np.zeros(N,np.float32); self.post=np.zeros(N,np.int8)
        for un in self.regs:                   # a regiment that has already been fighting starts the scene shaken
            if 'morale' in un.mem['spec']: self.morale[self.reg==un.rid]=float(un.mem['spec']['morale'])
        self.last_supp=np.full(N,-1e9); self.health=np.ones(N,np.float32); self.bleed=np.zeros(N,np.float32); self.captured=np.zeros(N,bool); self.vfired=np.zeros(N,bool)
        self.nfired=np.zeros(N,np.int16); self.nflint=np.zeros(N,np.int16); self.flint_t=np.full(N,-1e9)   # rounds fired (fouling), strikes on this flint, flint being changed until
        self.face=np.zeros(N,np.float32)
        self.skirm=np.zeros(N,bool); self.skx=np.zeros(N,np.float32); self.ydep=np.zeros(N,np.float32)
        self.jit=self.rng.normal(0,1,(N,2)).astype(np.float32); self.pace=self.rng.uniform(0.8,1.2,N).astype(np.float32)
        self.slotx=np.zeros(N,np.float32); self.sloty=np.zeros(N,np.float32); self.abs_tgt=np.full((N,2),np.nan,np.float32)
        for un in self.regs:
            self.slotx[un.men]=un.mem['slot'][:,0]; self.sloty[un.men]=un.mem['slot'][:,1]
            self.face[un.men]=math.atan2(un.mem['h'][1],un.mem['h'][0])
        self.want=np.zeros((N,2),np.float32); self.speed=np.zeros(N,np.float32)
        self.Cmd=Command(self.E,units,self.rng); self.C_=self.Cmd
        if spec.get('orders_in_force_at_start'): self.Cmd.instant_until=1.0
        self.script=sorted(spec['orders'],key=lambda o: o['t'])
        self.scripted=sorted(spec.get('scripted_casualties',[]),key=lambda o: o['t'])
        self.flash=[]
        self.backstep=np.zeros(N,bool)      # men stepping back while still facing the enemy
        self.assign_codes(spec)
        from battlesim.sim.human import Human
        from battlesim.sim.perception import Perception
        from battlesim.sim.artillery import Artillery
        self.human=Human(self); self.perception=Perception(self); self.art=Artillery(self)
        from battlesim.sim.leaders import Leaders
        self.leaders=Leaders(self)
        from battlesim.sim.roles import Roles
        self.roles=Roles(self)
        from battlesim.sim.wounds import Wounds
        self.wounds=Wounds(self); self.wound_rows=[]
        from battlesim.sim.civilians import Civilians
        self.civ=Civilians(self)                       # townspeople and farm families (drawn gray; sim/civilians.py)
        self._stage(spec)                              # troops that come onto the field later (node 'arrive')
    # ================================================================== troops arriving during the battle
    STAGE_OFF=2600.0          # m beyond the map edge where troops not yet arrived wait (out of sight and range)
    def _stage(self,spec):
        """A node of the order of battle with arrive=dict(t='15:00', road=[(x,y),...], gap_s=..., via='Brussels road')
        comes onto the map by that road: its first point on the map edge, the second giving the direction inward.
        Until then all its men (regiments, batteries, commanders and their riders) wait off the map, inactive, out of
        sight and out of range. Its regiments and batteries come in one after another in the order of the battle
        file, each its column's length (at 1.3 m/s, plus gap_s) after the one before (ASSUMED order of march), placed
        as they stood in the file (formation kept) with their head on the road just inside the edge."""
        self.staged=np.zeros(self.N,bool); self.arrivals=[]
        def walk(node):
            if node.get('arrive'): self._stage_node(node)
            for c in node.get('children',[]): walk(c)
        for side in spec['forces']:
            for n in side: walk(n)
        self.arrivals.sort(key=lambda a:a['t'])
    def _subtree(self,un):
        out=[un]
        for c in un.children: out+=self._subtree(c)
        return out
    def _stage_node(self,node):
        A=node['arrive']; t0=clock(A['t'])-self._t0(); road=np.asarray(A['road'],float)
        e=road[0]; d=road[1]-road[0]; d=d/np.linalg.norm(d); l=np.array([-d[1],d[0]])
        top=self.units[node['id']]; t=t0; k=0
        cmd=[]
        for u in self._subtree(top):
            if u.level in ('regiment','battery'):
                rid=getattr(u,'rid',None)
                idx=np.nonzero(self.reg==rid)[0] if rid is not None else np.asarray(u.men,int)
                if len(idx)==0: continue
                P=self.pos[idx]; c=np.median(P,0); h0=np.asarray(u.mem.get('h',d),float); h0=h0/np.linalg.norm(h0)
                ang=math.atan2(d[1],d[0])-math.atan2(h0[1],h0[0]); ca,sa=math.cos(ang),math.sin(ang)
                rel=P-c; rel=np.c_[rel[:,0]*ca-rel[:,1]*sa,rel[:,0]*sa+rel[:,1]*ca]
                depth=float(np.ptp(rel@d))+4.0
                cin=e+d*(depth/2+3.0)
                off=e-d*(self.STAGE_OFF+200.0*k)
                self.C.px[idx]=(off+rel)[:,0]; self.C.py[idx]=(off+rel)[:,1]; self.staged[idx]=True
                u.mem['staged']=True
                self.arrivals.append(dict(t=t,unit=u,idx=idx,rel=rel,cin=cin,h=d,via=A.get('via','road'),node=node['id']))
                if u.level=='battery' and getattr(self,'art',None) is not None:
                    for gi in u.mem.get('gun_ids',[]):
                        gn=self.art.g[gi]; gn['_rel']=self._rot(gn['pos']-c,ca,sa); gn['pos']=off+gn['_rel']
                        for v in gn.get('vehicles',[]): v['_rel']=self._rot(np.asarray(v['pos'],float)-c,ca,sa); v['pos']=off+v['_rel']
                t+=depth/1.3+A.get('gap_s',30.0); k+=1
            else:
                cmd+=[o for o in u.officers]+list(u.mem.get('riders',[]))
        if cmd:                              # the commanders ride in with the head of the column
            cmd=np.array(sorted(set(cmd)),int); P=self.pos[cmd]; c=np.median(P,0); rel=P-c
            off=e-d*(self.STAGE_OFF-100.0)
            self.C.px[cmd]=(off+rel)[:,0]; self.C.py[cmd]=(off+rel)[:,1]; self.staged[cmd]=True
            self.arrivals.append(dict(t=t0,unit=top,idx=cmd,rel=np.clip(rel,-15,15),cin=e+d*25.0+l*12.0,h=d,via=A.get('via','road'),node=node['id']))
    @staticmethod
    def _rot(v,ca,sa): v=np.asarray(v,float); return np.array([v[0]*ca-v[1]*sa,v[0]*sa+v[1]*ca])
    def _arrive(self,T):
        while self.arrivals and self.arrivals[0]['t']<=T:
            a=self.arrivals.pop(0); u=a['unit']; idx=a['idx']; P=a['cin']+a['rel']
            self.C.px[idx]=P[:,0]; self.C.py[idx]=P[:,1]; self.staged[idx]=False
            self.C.vx[idx]=0; self.C.vy[idx]=0; self.face[idx]=math.atan2(a['h'][1],a['h'][0])
            if u.level in ('regiment','battery'):
                u.mem['staged']=False; u.mem['c']=np.asarray(a['cin'],float); u.mem['h']=np.asarray(a['h'],float)
                u.mem['l']=np.array([-a['h'][1],a['h'][0]]); u.mem['fire_c']=u.mem['c'].copy()
                if u.level=='battery' and getattr(self,'art',None) is not None:
                    for gi in u.mem.get('gun_ids',[]):
                        gn=self.art.g[gi]; gn['pos']=a['cin']+gn['_rel']; gn['face']=math.atan2(a['h'][1],a['h'][0])
                        for v in gn.get('vehicles',[]): v['pos']=a['cin']+v['_rel']
                self.Cmd.log.append((T,f"{u.name} comes up by the {a['via']}"))
            else:
                u.mem['arrived_t']=T
    # ================================================================== codes for every unit and every man
    LEVEL_SLOT={'army':None,'wing':0,'corps':0,'division':1,'brigade':2,'regiment':3,'battery':3}
    def assign_codes(self,spec):
        """Unit code: side letter, then the number at each level of command from biggest to smallest -
        side.corps-division-brigade-regiment, e.g. U2-3-1-4 (II Corps, 3rd Division, 1st Brigade, 4th regiment).
        A level a unit does not have is 0 (Picton's division, under Wellington directly: A0-5-...). The number is the
        unit's historical designation where the battle file gives one (node 'num'), otherwise its order in the battle
        file among its parent's children of the same level. Headquarters codes stop at their own level (U2-3-1).
        Man IDs add a part: 001.. for the men in the ranks, O1.. officers (O1 commands), F1.. colour bearers,
        R1.. couriers/riders at a headquarters; guns are G1.. of their battery."""
        letters=spec.get('side_letters') or [s_.get('letter',s_['name'][0]) for s_ in spec.get('sides',[])] or ['A','B']
        def num(un,siblings):
            n=un.mem['spec'].get('num')
            if n is not None: return int(n)
            same=[c for c in siblings if self.LEVEL_SLOT.get(c.level)==self.LEVEL_SLOT.get(un.level)]
            return same.index(un)+1
        def walk(un,path,sib):
            slot=self.LEVEL_SLOT.get(un.level,0)
            if slot is not None:
                path=list(path); path[slot]=num(un,sib)
                last=slot
            else: last=-1
            un.path=path
            if un.level in ('regiment','battery'): parts=path[:4]
            else: parts=path[:max(last+1,1)]
            un.code=f"{letters[un.side]}{parts[0]}"+''.join(f'-{x}' for x in parts[1:])
            for c in un.children: walk(c,path,un.children)
        roots=[u for u in self.units.values() if u.parent is None]
        for sd in (0,1):
            rs=[u for u in roots if u.side==sd]
            for u in rs: walk(u,[0,0,0,0],rs)
        codes=np.empty(self.N,dtype=object)
        for un in self.units.values():
            if un.level in ('regiment','battery'):
                for k,m in enumerate(un.men): codes[m]=f'{un.code}-{k+1:03d}'
                for k,m in enumerate(un.officers): codes[m]=f'{un.code}-O{k+1}'
                for k,m in enumerate(un.mem.get('colours',[])): codes[m]=f'{un.code}-F{k+1}'
                for cy in un.mem.get('coys',[]):                    # company officers -A1 (captain) -A2 ..., sergeants -AS1 ...
                    for k,m in enumerate(cy['off']): codes[m]=f"{un.code}-{cy['letter']}{k+1}"
                    for k,m in enumerate(cy['sgt']): codes[m]=f"{un.code}-{cy['letter']}S{k+1}"
                R=un.mem.get('roles') or {}                       # sim/roles.py: musicians -M, bandsmen -B, pioneers -P,
                for key,ch in (('mus','M'),('band','B'),('pio','P'),('guard','G'),('med','D')):   # colour guard -G, medical -D
                    for k,m in enumerate(R.get(key,[])): codes[m]=f'{un.code}-{ch}{k+1}'
                for k,m in enumerate(un.mem.get('bat_mus',[])): codes[m]=f'{un.code}-M{k+1}'
                dv=[d for v in un.mem.get('train',[]) for d in v['drivers']]
                for k,m in enumerate(dv): codes[m]=f'{un.code}-V{k+1}'      # drivers of the limbers and caissons
            else:
                for k,m in enumerate(un.officers): codes[m]=f'{un.code}-O{k+1}'
                for k,m in enumerate(un.mem.get('riders',[])): codes[m]=f'{un.code}-R{k+1}'
        for i in range(self.N):
            if codes[i] is None: codes[i]=f'X-{i}'
        self.man_code=codes
    # ================================================================== queries used by command and behaviour
    @property
    def pos(self): return self.C._P.T          # a live view: reads cost nothing, and it moves with the men
    @property
    def C_units(self): return self.units
    def fit(self,idx): return self.alive[idx]&(self.cond[idx]==FIT)&~self.captured[idx]
    def ranks(self,idx):
        """fit men who are in their battalion's ranks (not straggling, not carrying a wounded man)"""
        return self.fit(idx)&(self.act[idx]==0)
    def unit_men(self,un):
        if un.level=='regiment': return un.men
        ls=un.leaves(); return np.concatenate([r.men for r in ls]) if ls else np.zeros(0,int)
    def unit_strength(self,un):
        m=self.unit_men(un); return int(self.fit(m).sum())
    def unit_centre(self,un):
        # computed once per unit per step (it is asked for many times a step; within a step it barely moves)
        ck=getattr(self,'_uc_cache',None)
        if ck is None or ck[0]!=self.step_n: ck=None
        key=id(un); v=ck[1].get(key) if ck is not None else None
        if v is not None: return v.copy()
        m=self.unit_men(un); f=m[self.fit(m)]
        if len(f)==0: f=m
        if len(f)==0: v=self.pos[un.cmdr].copy() if un.cmdr>=0 else np.zeros(2)
        else: v=np.median(self.pos[f],0)
        if ck is not None: ck[1][key]=v
        return v.copy()
    def unit_fresh(self,un):
        m=self.unit_men(un); f=self.fit(m)
        return len(m)>0 and f.mean()>0.85 and float(self.morale[m[f]].mean())>0.7
    def unit_under_fire(self,un):
        return any(np.linalg.norm(r.mem.get('inc',np.zeros(2)))>3 for r in un.leaves())
    def unit_status(self,un):
        m=self.unit_men(un); f=self.fit(m); ls=un.leaves()
        st=dict(strength=int(f.sum()),losses=float(1-f.mean()) if len(m) else 1.0,
                ammo=float(np.median(self.ammo[m[f]])) if f.any() else 0.0,
                broken=float(np.mean([r.mem.get('state') in ('ROUT','RALLY') for r in ls])) if ls else 0.0,
                engaged_min=(self.T-min([r.mem.get('fire_t0',1e9) for r in ls]))/60 if ls else 0.0)
        if un.level=='regiment' and un.mem.get('enfilade'): st['enfilade']=un.mem['enfilade']
        if un.level=='regiment': st.update(state=un.mem.get('state'),cs=int(un.mem.get('cohesion_state',0)))
        return st
    def enemy_seen_by(self,man,R):
        if man<0: return np.zeros(0,int)
        en=np.nonzero(self.alive&(self.cond==FIT)&(self.side!=self.side[man])&(self.role==PRIVATE)&~self.captured)[0]
        if len(en)==0: return en
        d=np.hypot(*(self.pos[en]-self.pos[man]).T); en=en[d<min(R,self.ENV.vis_range)]
        if len(en)==0: return en
        blk,_=self.TER.los(np.repeat(self.pos[man][None],len(en),0),self.pos[en],2.4,1.5,n=24)   # mounted eye height
        return en[~blk]
    def _scripted_casualty(self,e,T):
        """e = dict(t, unit, who='commander'|'officer:k'|'company:A', kind='killed'|'wounded', cause, note):
        the man is the one holding that post at that moment"""
        un=self.units.get(e['unit'])
        if un is None: return
        who=e.get('who','commander'); m=-1
        if who=='commander': m=un.cmdr
        elif who.startswith('officer:'):
            k=int(who.split(':')[1]); m=un.officers[k] if k<len(un.officers) else -1
        elif who.startswith('company:'):
            cy=[c for c in un.mem.get('coys',[]) if c['letter']==who.split(':')[1]]
            m=cy[0]['cmd'] if cy else -1
        if m<0 or not self.alive[m] or self.cond[m]>=INCAP: return
        kind=e.get('kind','killed'); self.cause=(e.get('cause','musket'),-1)
        if kind=='killed':
            self.alive[m]=False; self.dead_t[m]=T; self.health[m]=0; self.on_casualty(m,'killed')
        else:
            self.cond[m]=INCAP; self.health[m]=min(self.health[m],0.5); self.on_casualty(m,'incapacitated')
            if hasattr(self,'human'): self.human.fallen(self,m,T)
        self.cause=('unknown',-1)
        self.Cmd.log.append((T,f"{un.name}: {e.get('note','commander '+kind)}"))
    def commander_lost(self,un):
        """the men see their commander fall. A second and third loss in quick succession hurt less each time: the
        shock is in losing the man they knew, and the next officer is already giving the orders."""
        m=self.unit_men(un); k=un.mem.get('cmd_losses',[]); k=[t for t in k if self.T-t<120]
        self.morale[m]-=self.E.COMMANDER_LOSS_SHOCK*self.expf[m]*0.5**len(k); un.mem['cmd_losses']=k+[self.T]
    # ================================================================== main loop
    def __getstate__(self):
        d=dict(self.__dict__); name=self.E.__name__
        for o in (self.doctrine,self.behavior,self.Cmd):
            for k in ('E','era'):
                if getattr(o,k,None) is self.E: setattr(o,k,name)
        d['E']=name; return d
    def __setstate__(self,d):
        import importlib; self.__dict__.update(d); self.E=importlib.import_module(d['E'])
        for o in (self.doctrine,self.behavior,self.Cmd):
            for k in ('E','era'):
                if getattr(o,k,None)==d['E']: setattr(o,k,self.E)
    # ---------------- sound hook (audio is built elsewhere; the sim only reports what makes a sound and where)
    SOUND_TYPES=('musket','rifle','cannon','explosion','impact','shout','debris','shell','clash','bugle','drum','ricochet')
    # shout kinds (crowd calls for the audio engine) and the names of bugle / drum calls, by index in column 7
    SHOUTS=('','charge','cheer','orders','panic','battle_cry')
    # ---------------- casualty stream (for live tickers and statistics; every man who goes down, is taken or dies)
    CASUALTY_KINDS=('killed','incapacitated','stunned','wounded','captured','died_of_wounds','recovered','unhorsed','evacuated')
    CAUSES=('unknown','musket','rifle','lance','sabre','bayonet','roundshot','shell','canister','bled','trampled','sword','assegai')
    DUST_GROUND={0:0.3,1:0.0,2:0.05,4:0.2,6:1.0,7:0.2,8:0.02,9:0.8,10:0.2,13:0.6,15:0.9}   # by ground code (ASSUMED): roads and ploughland worst
    def _raise_dust(self,dt):
        """men, horses and gun teams moving on dry ground raise dust; a horse at the trot or gallop far more than a man
        walking (rates ASSUMED; the ground's dryness from the weather: rain and wet ground lay it)"""
        ENV=self.ENV
        if not hasattr(ENV,'dust') or ENV.rain>0.3 or ENV.wetness>0.6: return
        v=np.hypot(self.C.vx,self.C.vy); mv=np.nonzero(self.alive&(v>0.7))[0]
        if len(mv)==0: return
        g=self.TER.ground_code(self.pos[mv]) if hasattr(self.TER,'ground_code') else np.zeros(len(mv),int)
        k=np.array([self.DUST_GROUND.get(int(c),0.1) for c in range(17)],np.float32)[np.clip(g,0,16)]
        horse=getattr(self,'mounted',np.zeros(self.N,bool))[mv]|(self.arm[mv]==1)
        amt=k*np.where(horse,0.06*np.minimum(v[mv],9)**1.5,0.008*v[mv])*dt
        ok=amt>0
        if ok.any(): ENV.add_dust(self.pos[mv[ok],0],self.pos[mv[ok],1],amt[ok])
        ENV.step_dust(dt)
    def on_casualty(self,man,kind,cause=None,by=None):
        """ONE hook for casualties: called the moment a man is killed, wounded, stunned, captured, dies of his wounds or
        gets up again. cause/by default to what the caller set in self.cause = (cause, attacking regiment index)."""
        c=cause if cause is not None else self.cause[0]; b=self.cause[1] if by is None else by
        if not hasattr(self,'casualties'): self.casualties=[]
        self.casualties.append((self.T,int(man),self.CASUALTY_KINDS.index(kind),self.CAUSES.index(c) if c in self.CAUSES else 0,
                                int(b),float(self.C.px[man]),float(self.C.py[man])))
        # the wound that goes with it (sim/wounds.py): one row per casualty row, -1 where it is not a wound
        if getattr(self,'wounds',None) is not None: self.wound_rows.append(self.wounds.row(int(man),kind,c))
        if kind in ('killed','incapacitated','stunned','unhorsed'): self._fall_from_horse(int(man),kind)
    def on_sound(self,kind,x,y,dir=np.nan,h=np.nan,reg=-1,sub=''):
        """ONE hook: called whenever something makes a sound. Positions in metres (x east, y south); dir = the way the
        source faces (radians, 0 east, pi/2 south); h = height of the source above the ground (a musket's muzzle);
        reg = regiment index (volleys and crowd shouts are grouped by it); sub = shout kind or call name.
        Only recorded here, for the browser player (export/web.py), which hands it to the audio engine."""
        if not hasattr(self,'sound_names'): self.sound_names=['']
        si=0
        if sub:
            if kind=='shout': si=self.SHOUTS.index(sub) if sub in self.SHOUTS else 0
            else:
                if sub not in self.sound_names: self.sound_names.append(sub)
                si=self.sound_names.index(sub)
        self.sounds.append((self.T,self.SOUND_TYPES.index(kind),float(x),float(y),float(dir),float(h),int(reg),si))
    def sound_many(self,kinds,P,dirs=None,hs=None,regs=None):
        n=len(P)
        dirs=np.full(n,np.nan) if dirs is None else dirs; hs=np.full(n,np.nan) if hs is None else hs; regs=np.full(n,-1) if regs is None else regs
        for k,p,d,h,r in zip(kinds,P,dirs,hs,regs): self.on_sound(str(k),p[0],p[1],d,h,int(r))
    def _t0(self): return clock(self.spec['start'])
    def _end(self): return clock(self.spec['end'])-clock(self.spec['start'])
    def run_for(self,budget):
        t0=time.time()
        while self.T<self._end() and time.time()-t0<budget: self.step()
    def summary(self):
        out=[]
        for sd in (0,1):
            m=np.nonzero((self.side==sd)&(self.role==PRIVATE))[0]
            out.append(f"side{sd} down {int((~self.alive[m]|(self.cond[m]!=0)|self.captured[m]).sum())} captured {int(self.captured[m].sum())}")
        return ' | '.join(out)+f" | shots {self.stats['shots']} hits {self.stats['hits']}"
    def _reaction(self,T):
        """Between what a unit is told to do and what each man does there is a delay.
        A big change of direction, a start or a stop is a new word of command: the colonel takes a few seconds to
        give it, it then travels out from the officers (repeated by sergeants), and each man takes his own moment to
        react. Until then he keeps doing what he was doing. Small steering changes pass straight through.
        Speed changes are also limited by how fast a man or horse can speed up or slow down."""
        R=self.E.REACTION if hasattr(self.E,'REACTION') else dict(turn_deg=35,colonel=(1.5,6.0),word_mps=12.0,man_median=0.8,man_sigma=0.55,
                                                              acc_man=1.2,acc_horse=2.5,burst_gap=20.0,rout_mult=0.4)
        N=self.N; DT=self.DT
        if not hasattr(self,'held_want'):
            # everyone starts standing still: the first order of the day is a new word of command like any other
            self.held_want=np.zeros_like(self.want); self.held_speed=np.zeros_like(self.speed); self.react_t=np.full(N,-1.0)
            self.alert=np.exp(self.rng.normal(0,R['man_sigma'],N)).astype(np.float32)   # some men are always quicker
            self.reg_go=np.zeros(len(self.regs)); self.reg_burst=np.full(len(self.regs),-1e9); self.cur_speed=np.zeros(N)
        nw=self.want; ns=self.speed; hw=self.held_want; hs=self.held_speed
        up=self.alive&(self.cond<=WALKW)
        if not hasattr(self,'waiting'): self.waiting=np.zeros(N,bool)
        # men whose moment has come now act on the latest word (not re-delayed by it)
        due=self.waiting&(self.react_t<=T)
        hw[due]=nw[due]; hs[due]=ns[due]; self.waiting[due]=False
        # what counts as a new command for this man
        cosang=(nw*hw).sum(1)
        # start/stop with hysteresis so the little shuffles that keep a man on his mark do not count
        start=(ns>0.8)&(hs<0.3); stop=(ns<0.15)&(hs>0.8)
        turn=(ns>0.6)&(hs>0.6)&(cosang<np.cos(np.radians(R['turn_deg'])))
        big=up&(start|stop|turn)
        # a man standing still who has to take a step or two (dressing his place, closing a gap, edging into cover)
        # does it in his own time - no word of command, but not all on the same frame either
        step=up&~big&(ns>0.35)&(hs<0.15)
        # horsemen already in the charge or the melee act on their own; no word of command
        hot=np.array([u.mem.get('state') in ('CHARGE','MELEE') and u.mem.get('arm')=='cavalry' for u in self.regs]+[False])
        hotm=hot[np.where(self.reg>=0,self.reg,len(self.regs))]
        big&=~hotm; step&=~hotm
        # the wounded, prisoners, men out of the ranks and the men with jobs of their own (musicians, surgeons,
        # bearers, drivers, pioneers) do not wait for a word of command: each moves in his own moment
        own=up&((self.cond!=FIT)|self.captured|(self.role>=MUSICIAN)|(getattr(self,'act',np.zeros(N,np.int8))>0))
        step|=own&big; big&=~own
        st_=np.nonzero(step&~self.waiting)[0]
        if len(st_):
            self.react_t[st_]=T+R['man_median']*1.2*self.alert[st_]*self.rng.uniform(0.3,1.7,len(st_)); self.waiting[st_]=True
        trig=np.nonzero(big&~self.waiting)[0]
        if len(trig):
            regs_=self.reg[trig]
            for r in np.unique(regs_):
                if r<0: continue
                if T-self.reg_burst[r]>R['burst_gap']:
                    un=self.regs[r]; comp=un.traits.get('competence',0.6) if hasattr(un,'traits') else 0.6
                    # a colonel who has just shouted his own word (forming square against cavalry) is not delayed again
                    fresh=T-un.mem.get('react_set',-1e9)<15 if hasattr(un,'mem') else False
                    sl=self.leaders.slow(un.side,T) if getattr(self,'leaders',None) is not None else 1.0
                    self.reg_go[r]=T+(0 if fresh else self.rng.uniform(*R['colonel'])*(1.4-0.8*comp)*sl)
                self.reg_burst[r]=T
            # the word has to reach him: from the colonel through the company officers and sergeants, as far as a
            # shout carries in the din (sim/leaders.py); inf = he did not hear it
            word=np.zeros(len(trig))
            for r in np.unique(regs_):
                if r<0: continue
                sel=regs_==r; word[sel]=self.leaders.word_delay(r,trig[sel],T,self.reg_go[r])
            indiv=R['man_median']*self.alert[trig]*self.rng.uniform(0.6,1.4,len(trig))*np.clip(0.7+0.5*self.expf[trig],0.6,1.6)
            dl=word+indiv
            # officers act on their own word; men already running from the enemy react fast
            dl=np.where(self.role[trig]!=PRIVATE,0.3,dl)
            rout=np.array([self.regs[r].mem.get('state')=='ROUT' if r>=0 else False for r in regs_])
            dl=np.where(rout,dl*R['rout_mult'],dl)
            self.react_t[trig]=T+dl; self.waiting[trig]=True
        adopt=up&~self.waiting
        hw[adopt]=nw[adopt]; hs[adopt]=ns[adopt]
        # until a man reacts he keeps on: already marching keeps marching, standing keeps standing
        out_w=hw.copy(); out_s=hs.copy()
        # men cannot change speed instantly
        acc=np.where(self.arm==1,R['acc_horse'],R['acc_man'])*DT
        self.cur_speed=np.clip(out_s,self.cur_speed-acc*2.0,self.cur_speed+acc)
        self.want[:]=out_w; self.speed[:]=self.cur_speed
    def step(self):
        T=self.T; DT=self.DT; E=self.E; C=self.C
        self._uc_cache=(self.step_n,{}) if not os.environ.get('NO_UC_CACHE') else None   # unit centres are cached only inside a step
        self.ENV.update(T,DT); self.TER.apply_weather(self.ENV.wetness,self.ENV.snow)
        if self.step_n%5==0: self.ENV.step_smoke(5*DT)
        if self.step_n%8==3: self._raise_dust(8*DT)
        if self.step_n%8==5 and getattr(self,'civ',None) is not None: self.civ.step(self.T,8*DT)
        self.want[:]=0; self.speed[:]=0
        if getattr(self,'arrivals',None): self._arrive(T)
        # ---- historical orders from the battle file
        while self.script and self.script[0]['t']<=T:
            o=self.script.pop(0)
            self.Cmd.send(self,Order(o['kind'],o['to'],o.get('by',''),o.get('objective'),o.get('target'),dict(o.get('params',{})),o.get('note',''),o.get('source','')),T)
        # ---- casualties the battle file sets from the record (a general killed at a known time)
        while getattr(self,'scripted',None) and self.scripted[0]['t']<=T:
            self._scripted_casualty(self.scripted.pop(0),T)
        # ---- command
        self.Cmd.step(self,T,DT)
        if self.step_n%8==0: self.Cmd.reports_step(self,T)
        for un in self.units.values():
            if un.cmdr<0 or T<un.no_cmd_until: continue
            if un.inbox:
                ready=[x for x in un.inbox if x[0]<=T]
                if ready:
                    un.inbox=[x for x in un.inbox if x[0]>T]
                    for _,o in sorted(ready,key=lambda x:x[0]): self.doctrine.accept(self,self.Cmd,un,o,T)
            if un.level!='regiment' and self.step_n%160==(zlib.crc32(un.id.encode())%160):
                self.doctrine.monitor(self,self.Cmd,un,T)
        # ---- each battalion looks; regiments act; then what each man feels and does on his own
        self.perception.step(self,T)
        self.behavior.step(self,T)
        if getattr(self,'art',None) is not None and self.art.g: self.art.step(T)
        self.human.step(self,T)
        # ---- commanders place themselves; company officers and sergeants take their posts, steady the men, fall
        self._officers(T)
        if getattr(self,'leaders',None) is not None: self.leaders.step(T)
        if getattr(self,'roles',None) is not None: self.roles.step(T)
        # ---- men do not all move on the same frame: the word of command spreads out from the officer
        self._reaction(T)
        # ---- move
        up=self.alive&(self.cond<=WALKW)
        if getattr(self,'staged',None) is not None and self.staged.any():
            up=up&~self.staged; self.want[self.staged]=0; self.speed[self.staged]=0
        C.active[:]=up.astype(np.uint8)
        pos=self.pos
        if self.step_n%4==0:
            tr=cKDTree(pos[up]); cnt=np.zeros(self.N); cnt[up]=tr.query_ball_point(pos[up],0.8,return_length=True)-1
            self.rho=cnt/(math.pi*0.64)+0.3
        rho=getattr(self,'rho',np.ones(self.N))
        mf=self.TER.move_factor(C.px,C.py,self.want[:,0],self.want[:,1])
        fat=1-(1-E.FATIGUE['slow_at_full'])*self.fatigue
        v=self.want*(self.speed*mf*fat*np.clip(weidmann(rho)/weidmann(1.25),0.12,1.0))[:,None]
        v[(self.cond>=INCAP)|~self.alive]=0
        C.dvx[:]=v[:,0]; C.dvy[:]=v[:,1]; C.step(DT)
        sp=np.hypot(C.vx,C.vy); mv=sp>0.3
        if self.step_n%16==0:                       # men on the move beat down tall crops
            tm=mv&self.alive&(self.cond<=WALKW)
            if tm.any(): self.TER.trample(pos[tm])
        wantf=np.where(mv&~self.backstep,np.arctan2(C.vy,C.vx),self.face); self.face[:]=self.face+((wantf-self.face+np.pi)%(2*np.pi)-np.pi)*min(1,DT*6)
        # ---- fatigue: running tires, rest recovers, heat makes it worse
        F=E.FATIGUE; heat=F['heat_mult'] if self.ENV.temp_c>=F['heat_from_c'] else 1.0
        runs=sp>np.where(getattr(self,'arm',np.zeros(self.N,np.int8))==1,5.0,1.8)      # horses tire at the gallop, men at the run
        rate=np.where(runs,F['run']*heat,np.where(sp>0.5,F['march']*heat,F['rest']))
        self.fatigue[:]=np.clip(self.fatigue+rate*DT,0,1)
        # ---- combat
        if self.step_n%2==0: self.behavior.combat(self,T,2*DT)
        self.behavior.after_combat(self,T)
        # (morale recovery, fear and contagion are in sim/human.py)
        # bleeding: wounded men weaken; bleeding slows as wounds clot; some die of their wounds
        b=np.nonzero(self.alive&(self.bleed>0))[0]
        if len(b):
            self.health[b]-=self.bleed[b]*DT; self.bleed[b]*=math.exp(-DT/E.WOUND['clot_tau'])
            d=b[self.health[b]<=E.WOUND['die_below']]
            if len(d):
                self.alive[d]=False; self.dead_t[d]=T; self.health[d]=0
                for x in d: self.on_casualty(x,'died_of_wounds','bled',-1)
        w=np.nonzero(self.alive&(self.cond==KO)&(T>=self.ko_until))[0]
        if len(w):
            self.cond[w]=FIT
            for x in w: self.on_casualty(x,'recovered','unknown',-1)
        if getattr(self,'fly_now',None): self._flights(T)
        if self.step_n%self.REC_EVERY==0 and self.spec.get('record',True): self.record(T)
        if self.step_n%self.STAT_EVERY==0: self.stat_frame(T)
        self.T+=DT; self.step_n+=1; self._uc_cache=None
    # ================================================================== a rider falling at speed
    SEAT_H=1.5      # m, a rider's body above the ground in the saddle (ASSUMED: horse ~1.5-1.6 m at the withers)
    SLIDE_MU=0.6    # friction of a body sliding and rolling on grass (ASSUMED)
    def _fall_from_horse(self,j,kind):
        """a rider struck down, or whose horse is shot under him, keeps the horse's speed as he leaves the saddle: he
        falls from the saddle's height and slides and rolls on along the ground until friction stops him. Projectile
        and friction physics (DERIVED); seat height and friction ASSUMED. At a gallop of 5.6 m/s (eras CAV) this is
        about 3 m in the air and 2-3 m along the ground; at a walk he just slumps."""
        was=(bool(self.mounted0[j]) and kind=='unhorsed') or bool(self.mounted[j]) or int(self.arm[j])==1
        if not was: return
        v=np.array([float(self.C.vx[j]),float(self.C.vy[j])]); sp=float(np.hypot(*v))
        if sp<1.5: return
        g=9.81; ta=math.sqrt(2*self.SEAT_H/g); d_air=sp*ta; d_slide=sp*sp/(2*self.SLIDE_MU*g); ts=sp/(self.SLIDE_MU*g)
        u=v/sp+self.rng.normal(0,0.08,2); u=u/np.hypot(*u)
        self.throw(j,u,d_air+d_slide,0.0,z0=self.SEAT_H,dur=ta+ts,ta=ta,v0=sp)
    # ================================================================== bodies thrown by a shot or a burst
    def throw(self,j,u,dist,apex,z0=0.0,dur=None,ta=0.0,v0=0.0):
        """man j (already a casualty) is thrown dist metres along unit vector u, rising apex metres; the flight time is
        that of a body thrown to that height (2*sqrt(2h/g)), or a short tumble when there is no rise. Kept in
        self.flights (t, man, x0, y0, x1, y1, apex, duration) for the player and the renderer."""
        if not hasattr(self,'flights'): self.flights=[]; self.fly_now={}
        if j in self.fly_now: return
        if dur is None: dur=2*math.sqrt(2*apex/9.81) if apex>0.05 else 0.4
        x0,y0=float(self.C.px[j]),float(self.C.py[j])
        x1=float(np.clip(x0+u[0]*dist,self.bounds[0]+1,self.bounds[2]-1)); y1=float(np.clip(y0+u[1]*dist,self.bounds[1]+1,self.bounds[3]-1))
        self.fly_now[j]=(self.T,x0,y0,x1,y1,dur,ta,v0); self.flights.append((self.T,int(j),x0,y0,x1,y1,float(apex),dur,float(z0),float(ta)))
        self.stats['thrown']=self.stats.get('thrown',0)+1
    def _flights(self,T):
        done=[]
        for j,(t0,x0,y0,x1,y1,dur,ta,v0) in self.fly_now.items():
            s=flight_frac(T+self.DT-t0,dur,ta); self.C.px[j]=x0+(x1-x0)*s; self.C.py[j]=y0+(y1-y0)*s
            if s>=1.0: done.append(j)
        for j in done: del self.fly_now[j]
    def _officers(self,T):
        E=self.E; pos=self.pos
        for un in self.units.values():
            if un.cmdr<0: continue
            busy={c['man'] for c in self.Cmd.couriers}
            if un.level=='regiment':
                mem=un.mem; h=mem['h']; l=mem['l']
                spots=[(0,-8),(-mem.get('half_n',40)*0.6,-5),(mem.get('half_n',40)*0.6,-5)]
                fm=mem.get('formation','line')
                if fm in ('square','rally'):
                    spots=[(0,0),(-2.0,1.0),(2.0,1.0)]        # officers and colours inside the square
                elif fm=='rear_about':
                    spots=[(0,-0.4),(-mem.get('half_n',40)*0.5,-0.4),(mem.get('half_n',40)*0.5,-0.4)]   # between the two faced ranks
                elif mem.get('cohesion_state',0)>=2 and mem.get('state') in ('FIRE','GIVE','WAIT','HOLD'):
                    # a wavering battalion: the officers go to the front by the colours to steady the men
                    spots=[(0,2.5),(-mem.get('half_n',40)*0.3,1.5),(mem.get('half_n',40)*0.3,1.5)]
                for k,o in enumerate(un.officers[:3]):
                    if o in busy: continue
                    p=mem['c']+l*spots[k][0]+h*spots[k][1]; d=p-pos[o]; L=np.hypot(*d)
                    self.want[o]=d/max(L,1e-6); self.speed[o]=min(1.6,L)
                continue
            kids=[c for c in un.children if self.unit_strength(c)>0]
            if not kids: continue
            hs=[r.mem['h'] for r in un.leaves() if self.unit_strength(r)>0]
            h=unit(np.mean(hs,0)) if hs else np.array([0.,1.])
            p=self.unit_centre(un)-h*E.HQ_BEHIND.get(un.level,100)
            p=np.clip(p,np.array(self.bounds[:2])+5,np.array(self.bounds[2:])-5)
            for k,o in enumerate([un.cmdr]+un.mem.get('riders',[])):
                if o in busy or not self.alive[o]: continue
                q=p+np.array([3.0*k,1.5*k]); d=q-pos[o]; L=np.hypot(*d)
                self.want[o]=d/max(L,1e-6); self.speed[o]=min(E.MOUNTED_SPEED,L*0.5)
    # ================================================================== recording
    def record(self,T):
        ff=np.array([q for (tf,q) in self.flash if T-tf<0.25],int)
        # positions in decimetres; int16 holds maps up to ~3.2 km, bigger windows (the whole of Quatre Bras) need int32
        pdt=np.int16 if max(abs(b) for b in self.bounds)<3200 else np.int32
        r=dict(t=T,x=np.round(self.C.px*10).astype(pdt),y=np.round(self.C.py*10).astype(pdt),
               f=np.round(self.face/np.pi*127).astype(np.int8),s=(self.alive.astype(np.int8)*8+self.cond).astype(np.int8),
               p=self.post.copy(),hp=np.round(np.clip(self.health,0,1)*255).astype(np.uint8),flash=ff,cap=np.nonzero(self.captured)[0],
               states=[u.mem.get('state','WAIT') for u in self.regs],h=[tuple(u.mem['h']) for u in self.regs],forms=[u.mem.get('formation','line') for u in self.regs],
               coh=[int(u.mem.get('cohesion_state',0)) for u in self.regs],
               **(self.art.gun_arrays() if getattr(self,'art',None) is not None and self.art.g else {}),
               **(self.art.train_arrays() if getattr(self,'art',None) is not None and getattr(self.art,'train',None) else {}),
               gflash=np.array([q for (tf,q) in getattr(self,'gun_flash',[]) if T-tf<0.5],int),
               act=np.nonzero(self.act)[0].astype(np.int32) if hasattr(self,'act') else np.zeros(0,np.int32),
               unh=np.nonzero(self.roles.unhorsed)[0].astype(np.int32) if getattr(self,'roles',None) is not None else np.zeros(0,np.int32))
        if (self.step_n//self.REC_EVERY)%2==0:
            sm=self.ENV.smoke; r['smoke']=np.clip(cv2.resize(sm,(sm.shape[1]//2,sm.shape[0]//2),interpolation=cv2.INTER_AREA)*40,0,255).astype(np.uint8)
            if getattr(self,'civ',None) is not None and self.civ.n: r.update(self.civ.record())
            du=getattr(self.ENV,'dust',None)
            if du is not None: r['dust']=np.clip(cv2.resize(du,(du.shape[1]//2,du.shape[0]//2),interpolation=cv2.INTER_AREA)*40,0,255).astype(np.uint8)
        self.records.append(r); self.flash=[f for f in self.flash if T-f[0]<0.3]
        self.gun_flash=[f for f in getattr(self,'gun_flash',[]) if T-f[0]<0.6]
    # ================================================================== statistics, recorded every second of every run
    STAT_EVERY=8
    STATE_NAMES=('WAIT','ADV','FIRE','HOLD','GIVE','RETIRE','CHARGE','MELEE','ROUT','RALLY','LIMBERED','UNLIMBERING','IN_ACTION')
    FORM_NAMES=('line','column','square','rally','rear_about','deep4','battery')
    STAT_COLS=('fit','killed','wounded','stunned','captured','out_of_ranks','state','cohesion','formation','x','y',
               'fx1','fy1','fx2','fy2','officers_fit','morale','supp','ammo')
    def stat_frame(self,T):
        """one row per regiment and one per side, every second; saved with each chunk (stats_NN.pkl) and turned into
        stats.json by export/stats.py. Cheap enough to keep on for every run."""
        if not hasattr(self,'stat_series'): self.stat_series=[]
        al=self.alive; cd=self.cond; cap=self.captured; act=getattr(self,'act',np.zeros(self.N,np.int8)); pos=self.pos
        fit=al&(cd==FIT)&~cap
        rows=np.full((len(self.regs),len(self.STAT_COLS)),np.nan,np.float32)
        for k,u in enumerate(self.regs):
            m=u.men; f=m[fit[m]]
            rows[k,0]=len(f); rows[k,1]=(~al[m]).sum(); rows[k,2]=(al[m]&((cd[m]==WALKW)|(cd[m]==INCAP))&~cap[m]).sum()
            rows[k,3]=(al[m]&(cd[m]==KO)).sum(); rows[k,4]=cap[m].sum(); rows[k,5]=(act[f]>0).sum()
            st=u.mem.get('state','WAIT'); rows[k,6]=self.STATE_NAMES.index(st) if st in self.STATE_NAMES else -1
            if u.mem.get('staged'): rows[k,:]=np.nan; rows[k,6]=-2; continue     # not yet on the field
            rows[k,7]=u.mem.get('cohesion_state',0); fm=u.mem.get('formation','line'); rows[k,8]=self.FORM_NAMES.index(fm) if fm in self.FORM_NAMES else -1
            if len(f):
                P=pos[f]; c=np.median(P,0); rows[k,9:11]=c
                if len(f)>=3:
                    h=np.asarray(u.mem['h'],float); h=h/max(np.linalg.norm(h),1e-9); l=np.array([-h[1],h[0]])
                    x=(P-c)@l; y=(P-c)@h; fr=np.percentile(y,90); a,b=np.percentile(x,[3,97])
                    rows[k,11:13]=c+l*a+h*fr; rows[k,13:15]=c+l*b+h*fr
                rows[k,16]=self.morale[f].mean(); rows[k,17]=getattr(self,'supp',np.zeros(self.N))[f].mean(); rows[k,18]=np.median(self.ammo[f])
            offs=np.nonzero((self.reg==k)&(self.role==OFFICER))[0]; rows[k,15]=fit[offs].sum()
        self.stat_series.append((float(T),rows,list(self.stats['shots']),list(self.stats['hits'])))
    def save_chunk(self,folder='.'):
        pickle.dump(getattr(self,'stat_series',[]),open(f'{folder}/stats_{self.chunk:02d}.pkl','wb')); self.stat_series=[]
        pickle.dump(self.records,open(f'{folder}/rec_{self.chunk:02d}.pkl','wb')); self.records=[]
        np.save(f'{folder}/snd_{self.chunk:02d}.npy',np.array(self.sounds,np.float32).reshape(-1,8)); self.sounds=[]
        # casualties: t, man, kind, cause, attacking regiment (-1 unknown), x, y  (float64 so man ids stay exact)
        np.save(f'{folder}/cas_{self.chunk:02d}.npy',np.array(getattr(self,'casualties',[]),np.float64).reshape(-1,7)); self.casualties=[]
        # wounds, row for row with the casualties: part, side, weapon, severity, flags, wound number (sim/wounds.py)
        np.save(f'{folder}/wnd_{self.chunk:02d}.npy',np.array(getattr(self,'wound_rows',[]),np.int16).reshape(-1,6)); self.wound_rows=[]
        self.chunk+=1
