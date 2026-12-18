"""The people layer: what each man feels and does on his own, and how a battalion's state of mind changes.
Era-independent; the World calls it every step. Numbers live in the era file under HUMAN (defaults below); none of
them come from a source unless the comment says so. They are tuned against the bench (bench/TARGETS.md).

Each man has
- nerve: how hard he is to frighten (fixed; spread round the battalion's experience)
- suppression (supp): short-lived fear from balls passing close and comrades hit beside him; fades in seconds
- morale: his longer-term will to stay; worn down by sustained suppression and losses, raised by calm, officers and
  the colours, pulled towards the mood of the men around him, and hit hard by the sight of men running
- an activity: in the ranks, straggling to the rear, carrying a wounded man, or being carried
- a slow personal shuffle round his place in the ranks

Each battalion has a graded state of mind, worked out from its men:
  steady -> shaken -> wavering -> falling back -> broken
with hysteresis (it has to get clearly better, and stay better, before it moves back up). The behaviour module reads
the state: shaken men advance slower and stop charging; a wavering battalion stops its advance and fires where it
stands, bunches on the colours and leaks stragglers; a battalion falling back gives ground facing the enemy; broken is
the rout.

Sourced behaviour:
- men helped wounded comrades to the rear, sometimes as a way out of the firing line; orders forbade leaving the ranks
  on that pretext (AskHistorians answer quoting period orders; Napoleonic Medical Encyclopedia, Medical Evacuations)
- cavalry won against infantry by fear: it succeeded when the infantry wavered (Muir, Tactics and the Experience of
  Battle, p.130) - so a battalion's state of mind, not its numbers, decides what horsemen can do to it
"""
import math, numpy as np
from scipy.spatial import cKDTree

FIT,WALKW,INCAP,KO=0,1,2,3
PRIVATE,OFFICER,RIDER,COLORS=0,1,2,3
STEADY,SHAKEN,WAVERING,FALLING_BACK,BROKEN=0,1,2,3,4
STATE_NAMES=['steady','shaken','wavering','falling back','broken']
IN_RANKS,STRAGGLE,CARRY,CARRIED=0,1,2,3

DEFAULT=dict(
    nerve_sigma=0.25,            # spread of individual nerve (lognormal sigma)
    supp_tau=8.0,                # s, suppression fades
    supp_near_miss=0.10,         # per ball passing within ~3 m
    supp_comrade=0.20,           # per comrade hit within ~5 m
    morale_comrade=0.015,        # lasting morale loss per comrade hit close by
    erode=0.010,                 # morale lost per second per unit of suppression
    contagion_tau=25.0,          # s, a man's morale drifts toward his neighbours'
    flight_shock=0.004,          # per second per running friend in sight within 40 m (capped)
    leader_r=15.0, leader_boost=0.004,   # per s, an officer or the colours close by
    calm_after=20.0, recover=0.0015,     # s without suppression, then per-second recovery
    # battalion state thresholds on mean morale (down / up) - PLACEHOLDER
    th_down=(0.66,0.50,0.38), th_up=(0.74,0.58,0.46), up_hold=10.0,
    give_speed=0.35,             # m/s a battalion falling back gives ground (PLACEHOLDER)
    give_max=120.0,              # m given before the colonel turns it into a withdrawal or it breaks
    # men leaving the ranks (per second, PLACEHOLDER)
    straggle_rate=(0.0,0.0005,0.002,0.006),   # by state steady/shaken/wavering/falling back, for the least steady men
    straggle_share=0.12,         # the least steady share of men who straggle at all
    carry_p=(0.05,0.12,0.25,0.35),            # chance that a fallen man is carried off, by state
    carry_return=0.4,            # chance a carrier goes back to the ranks afterwards
    carry_dist=180.0,            # m behind the battalion where the wounded are left
    straggle_dist=(120.0,300.0), # m behind the battalion where stragglers stop
    return_p=0.01,               # per second, a straggler goes back once his battalion is steady and calm
    shuffle_sigma=0.30, shuffle_tau=6.0,      # m, s: a man shifts about on his feet in the ranks
    unseen_mult=1.3,             # fire from an enemy the battalion cannot see frightens more (PLACEHOLDER)
    enemy_falter_boost=0.004,    # per second per enemy battalion seen wavering/giving ground/running within 300 m (PLACEHOLDER)
    # --- psychology of fire and of the flanks (research/psychology_sources.md); the multipliers are ASSUMED, the
    # direction of each effect is sourced
    flank_fear=1.5, rear_fear=2.0,          # balls from the flank / from behind frighten more than from the front
    passive_mult=1.3, active_mult=0.85,     # men who stand under fire without firing wear down faster than men who fire
    active_window=20.0,                     # s since a man last fired for him to count as 'firing back'
    art_near=0.25,                          # a roundshot bounding past within ~3 m, a shell or case bursting close
    surprise_m=80.0, surprise_shock=0.06,   # formed enemy first seen this close: a jolt to every man of the battalion
    turned_r=220.0, turned_drain=0.0025,    # per s per formed enemy body seen beyond the flank (twice that behind)
)

class Human:
    def __init__(self,W):
        self.H=dict(DEFAULT); self.H.update(getattr(W.E,'HUMAN',{}))
        N=W.N; rng=W.rng; H=self.H
        W.supp=np.zeros(N,np.float32)
        W.nerve=(np.exp(rng.normal(0,H['nerve_sigma'],N))/np.clip(W.expf,0.5,3.0)).astype(np.float32)
        W.act=np.zeros(N,np.int8); W.act_goal=np.full((N,2),np.nan,np.float32); W.carry_of=np.full(N,-1,np.int32)
        W.drift=np.zeros((N,2),np.float32); W.covoff=np.zeros((N,2),np.float32)
        # the least steady men of each battalion are the ones who look for a way out
        W.timid=np.zeros(N,bool)
        for un in W.regs:
            m=un.men
            if len(m)==0: continue
            q=np.quantile(W.nerve[m],H['straggle_share']); W.timid[m]=W.nerve[m]<=q
        for un in W.regs: un.mem.setdefault('cohesion_state',STEADY); un.mem.setdefault('cohesion',1.0)
    # ---------------------------------------------------------------- events from combat
    def near_miss(self,W,idx,unseen=None,mult=None,base=None):
        idx=np.asarray(idx,int)
        if len(idx)==0: return
        k=(self.H['supp_near_miss'] if base is None else base)/W.nerve[idx]
        if unseen is not None: k=k*np.where(unseen,self.H['unseen_mult'],1.0)
        if mult is not None: k=k*mult
        np.add.at(W.supp,idx,k); W.supp[idx]=np.minimum(W.supp[idx],1.0); W.last_supp[idx]=W.T
    def comrade_hit(self,W,idx,mult=1.0):
        idx=np.asarray(idx,int)
        if len(idx)==0: return
        W.supp[idx]=np.minimum(1.0,W.supp[idx]+mult*self.H['supp_comrade']/W.nerve[idx])
        W.morale[idx]-=mult*self.H['morale_comrade']/W.nerve[idx]; W.last_supp[idx]=W.T
    def fallen(self,W,j,T):
        """a man has gone down incapacitated: perhaps one or two comrades carry him off"""
        H=self.H; r=W.reg[j]
        if r<0 or W.arm[j]==1: return
        un=W.regs[r]; cs=un.mem.get('cohesion_state',STEADY)
        if cs>=BROKEN or W.rng.random()>H['carry_p'][min(cs,3)]: return
        m=un.men; ok=W.alive[m]&(W.cond[m]==FIT)&~W.captured[m]&(W.act[m]==IN_RANKS)&(W.role[m]==PRIVATE)
        c=m[ok]
        if len(c)==0: return
        d=np.hypot(*(W.pos[c]-W.pos[j]).T); near=c[np.argsort(d)[:2]]; near=near[np.sort(d)[:2]<5.0]
        if len(near)==0: return
        ag=W.roles.aid_goal(r) if getattr(W,'roles',None) is not None else None    # to the dressing station if it has one
        goal=(ag+W.rng.normal(0,3,2)) if ag is not None else un.mem['c']-un.mem['h']*H['carry_dist']+W.rng.normal(0,15,2)
        W.act[near]=CARRY; W.carry_of[near]=j; W.act_goal[near]=goal
        W.act[j]=CARRIED; W.act_goal[j]=goal
    # ---------------------------------------------------------------- every step
    def step(self,W,T):
        H=self.H; DT=W.DT; sn=W.step_n
        W.supp*=math.exp(-DT/H['supp_tau'])
        if sn%8==0: self._morale(W,T,8*DT)
        if sn%8==4: self._units(W,T,8*DT)
        if sn%16==6: self._leave_ranks(W,T,16*DT)
        self._shuffle(W,DT)
        self._activities(W,T)
    def _morale(self,W,T,dt):
        H=self.H; pos=W.pos
        up=np.nonzero(W.alive&(W.cond==FIT)&~W.captured&(W.reg>=0))[0]
        if len(up)==0: return
        # sustained fear wears men down; calm and leadership bring them back
        lead=getattr(W,'lead',None); LT=getattr(getattr(W,'leaders',None),'L',None)
        if lead is not None and LT is not None:
            # a leader close by takes some of the sting out of fire and helps the men pull themselves together (leaders.py)
            ld=np.minimum(lead[up],1.0)
            W.morale[up]-=H['erode']*W.supp[up]*dt/W.nerve[up]*(1-LT['lead_erode_cut']*ld)*self._activity(W,up,T)
            W.morale[up]=np.minimum(1,W.morale[up]+LT['lead_boost']*lead[up]*dt)
            calm=up[(T-W.last_supp[up])>H['calm_after']]
            W.morale[calm]=np.minimum(1,W.morale[calm]+H['recover']*dt*W.nerve[calm]*(1+lead[calm]))
        else:
            W.morale[up]-=H['erode']*W.supp[up]*dt/W.nerve[up]*self._activity(W,up,T)
            calm=up[(T-W.last_supp[up])>H['calm_after']]
            W.morale[calm]=np.minimum(1,W.morale[calm]+H['recover']*dt*W.nerve[calm])
        tr=cKDTree(pos[up])
        # officers and colours steady the men round them
        lead=np.nonzero(W.alive&(W.cond==FIT)&((W.role==OFFICER)|(W.role==COLORS))&(W.reg>=0))[0]
        if getattr(W,'leaders',None) is not None: lead=lead[:0]     # sim/leaders.py does it, by kind of leader
        if len(lead):
            nb=tr.query_ball_point(pos[lead],H['leader_r'])
            for li,lst in zip(lead,nb):
                if not lst: continue
                ix=up[np.array(lst)]; ix=ix[W.reg[ix]==W.reg[li]]
                W.morale[ix]=np.minimum(1,W.morale[ix]+H['leader_boost']*dt)
        # each man drifts towards the mood of the men round him (same battalion, within 6 m)
        # (pairs within 6 m in one call and summed with bincount: the per-man loop was the slowest part of the step)
        mor=W.morale[up]; reg=W.reg[up]; n_=len(up)
        pr=tr.query_pairs(6.0,output_type='ndarray')
        if len(pr): pr=pr[reg[pr[:,0]]==reg[pr[:,1]]]
        a_=np.concatenate([np.arange(n_),pr[:,0],pr[:,1]]) if len(pr) else np.arange(n_)
        b_=np.concatenate([np.arange(n_),pr[:,1],pr[:,0]]) if len(pr) else np.arange(n_)
        mean=(np.bincount(a_,weights=mor[b_].astype(np.float64),minlength=n_)/np.bincount(a_,minlength=n_)).astype(np.float32)
        W.morale[up]+= (mean-mor)*min(1.0,dt/H['contagion_tau'])
        # the sight of friends running is the worst thing on a battlefield
        rout=np.array([u.mem.get('state')=='ROUT' for u in W.regs]+[False])
        r_of=np.where(W.reg>=0,W.reg,len(W.regs))
        running=W.alive&(W.cond<=WALKW)&~W.captured&rout[r_of]
        for sd in (0,1):
            rm=np.nonzero(running&(W.side==sd))[0]
            if len(rm)==0: continue
            obs=up[(W.side[up]==sd)&~rout[r_of[up]]]
            if len(obs)==0: continue
            k=cKDTree(pos[rm]).query_ball_point(pos[obs],40.0,return_length=True)
            W.morale[obs]-=H['flight_shock']*np.minimum(k,10)*dt/W.nerve[obs]
        # seeing the enemy falter puts heart into men: the fight swings when one side starts to give
        for un in W.regs:
            n=0
            for r,c in un.mem.get('contacts',{}).items():
                if T-c['t']<10 and c.get('cs') is not None and c['cs']>=WAVERING and c['dist']<300: n+=1
            if n:
                m=un.men[W.ranks(un.men)]
                W.morale[m]=np.minimum(1.0,W.morale[m]+H['enemy_falter_boost']*min(n,3)*dt)
        self._turned(W,T,dt)
        np.clip(W.morale,-0.5,1.0,out=W.morale)
    def _activity(self,W,up,T):
        """standing under fire with nothing to do is worse than firing back: the rear ranks, 'forced to wait as
        spectators', broke before their turn came (du Picq, Battle Studies ch. II); fear was greatest just before
        action (Dollard, Fear in Battle: three-quarters afraid in first action, most just before it); cavalry spent
        most of a battle waiting under fire, which was very wearing (Muir, via review). Multipliers ASSUMED."""
        H=self.H; lf=getattr(W,'last_fire_t',None)
        if lf is None: return 1.0
        firing=(T-lf[up])<H['active_window']
        return np.where(firing,H['active_mult'],H['passive_mult']).astype(np.float32)
    def _turned(self,W,T,dt):
        """an enemy body seen beyond a battalion's flank or behind it wears its men down: a threat to the flank had a
        moral effect beyond its numbers (du Picq ch. I: 50 horsemen on the Austrian flank at Arcola led to a position
        being given up); envelopment, encirclement or penetration was the commonest reason a force gave up an attack
        or a defence - 33% of 52 engagements, and an adjacent unit withdrawing another 13% (McQuie 1987, 'Battle
        Outcomes', via the Dupuy Institute). A square faces every way and is exempt, and so is a garrison holding a walled farm or enclosure all round
        (its walls face every way: Hougoumont was invested on several sides and held). Rates ASSUMED."""
        H=self.H
        if W.step_n%16: return
        dt=dt*2
        from battlesim.sim.perception import known
        for un in W.regs:
            mem=un.mem
            if mem.get('arm')!='infantry' or mem.get('formation') in ('square','rally','rear_about') or mem.get('state') in (None,'ROUT'): continue
            if mem.get('all_round') and mem.get('state')=='HOLD': continue
            if 'h' not in mem or 'c' not in mem: continue
            m=un.men[W.fit(un.men)]
            if len(m)<20: continue
            h=mem['h']; l=mem['l']; c=mem['c']
            x=(W.pos[m]-c)@l; hw=float(np.percentile(np.abs(x),95))+10.0; yb=float(np.percentile((W.pos[m]-c)@h,3))-15.0
            k=0.0; side=None
            for r,cn in known(un,T,max_age=20.0).items():
                if cn['n']<20 or W.regs[r].side==un.side: continue
                rel=cn['pos']-c; ex=float(rel@l); ey=float(rel@h); d=float(np.hypot(ex,ey))
                if d>H['turned_r']: continue
                if ey<yb: k+=2.0; side='rear'
                elif abs(ex)>hw and ey<hw: k+=1.0; side=side or 'flank'
            if k>0:
                W.morale[m]-=H['turned_drain']*min(k,4.0)*dt/W.nerve[m]
                if T-mem.get('turned_t',-1e9)>120: W.Cmd.log.append((T,f'{un.name}: enemy on its {side}'))
                mem['turned_t']=T
    def _units(self,W,T,dt):
        H=self.H; E=W.E
        for un in W.regs:
            mem=un.mem; m=un.men; ok=W.alive[m]&(W.cond[m]==FIT)&~W.captured[m]&(W.act[m]==IN_RANKS)
            if ok.sum()==0: mem['cohesion_state']=BROKEN; continue
            M=float(W.morale[m[ok]].mean()); S=float(W.supp[m[ok]].mean()); mem['cohesion']=M; mem['supp']=S
            cs=mem.get('cohesion_state',STEADY)
            if mem.get('state')=='ROUT': new=BROKEN
            elif mem.get('state')=='RALLY': new=WAVERING
            else:
                sq=mem.get('formation') in ('square','rally') and mem.get('formed_frac',0)>0.8
                k=getattr(E,'SQUARE_STEADY',1.0) if sq else 1.0
                dn=[t*(k if i>=1 else 1.0) for i,t in enumerate(H['th_down'])]; upt=[t*(k if i>=1 else 1.0) for i,t in enumerate(H['th_up'])]
                level=0
                for i,t in enumerate(dn):
                    if M<t: level=i+1
                under_fire=(T-float(W.last_supp[m[ok]].max()))<15
                if level==FALLING_BACK and not under_fire: level=WAVERING      # no reason to give ground if nothing is coming
                if level>cs: new=level; mem['better_since']=None
                elif level<cs:
                    # going back up needs the mood clearly better (upper threshold) for a while
                    target=cs
                    for i in range(cs,0,-1):
                        if M>upt[i-1]: target=i-1
                        else: break
                    if target<cs:
                        bs=mem.get('better_since')
                        if bs is None: mem['better_since']=T; new=cs
                        elif T-bs>H['up_hold']: new=target; mem['better_since']=None
                        else: new=cs
                    else: new=cs; mem['better_since']=None
                else: new=cs; mem['better_since']=None
            if new!=cs:
                mem['cohesion_state']=new; mem['cohesion_t']=T
                if un.mem.get('arm')!='cavalry' and new in (WAVERING,FALLING_BACK) and new>cs:
                    W.Cmd.log.append((T,f'{un.name} is {STATE_NAMES[new]}'))
    def _leave_ranks(self,W,T,dt):
        """the least steady men slip away when their battalion is shaken; they come back when it is steady again"""
        H=self.H; rng=W.rng
        for un in W.regs:
            mem=un.mem
            if mem.get('arm')=='cavalry': continue
            cs=mem.get('cohesion_state',STEADY); m=un.men
            if cs in (SHAKEN,WAVERING,FALLING_BACK) and mem.get('state') not in ('ROUT','RALLY'):
                ok=W.alive[m]&(W.cond[m]==FIT)&~W.captured[m]&(W.act[m]==IN_RANKS)&W.timid[m]&(W.role[m]==PRIVATE)
                if mem.get('formation') in ('square','rally'): ok&=False      # nobody walks out of a square with horsemen about
                c=m[ok]
                if len(c):
                    # a file closer or officer close by keeps a man in his place
                    offs=W.leaders.watchers(un) if getattr(W,'leaders',None) is not None else [o for o in un.officers if W.alive[o] and W.cond[o]==FIT]
                    watched=np.zeros(len(c),bool)
                    if offs: watched=cKDTree(W.pos[offs]).query(W.pos[c])[0]<12
                    p=H['straggle_rate'][cs]*dt*np.where(watched,0.3,1.0)
                    go=c[rng.random(len(c))<p]
                    if len(go):
                        back=mem['c']-mem['h']*rng.uniform(*H['straggle_dist'],len(go))[:,None]+rng.normal(0,25,(len(go),2))
                        W.act[go]=STRAGGLE; W.act_goal[go]=back
            # stragglers drift back to the colours once the battalion is steady and quiet
            back=m[(W.act[m]==STRAGGLE)&W.alive[m]&(W.cond[m]==FIT)&~W.captured[m]]
            if len(back) and cs<=SHAKEN and mem.get('state') not in ('ROUT',) and mem.get('supp',0)<0.05:
                ret=back[rng.random(len(back))<H['return_p']*dt]; W.act[ret]=IN_RANKS
    def _shuffle(self,W,DT):
        H=self.H; t=H['shuffle_tau']
        W.drift+=(-W.drift*DT/t+W.rng.normal(0,1,W.drift.shape).astype(np.float32)*H['shuffle_sigma']*math.sqrt(2*DT/t))
    def _activities(self,W,T):
        """men out of the ranks: walking back, carrying a wounded comrade, being carried"""
        act=W.act
        if not (act!=IN_RANKS).any(): return
        pos=W.pos
        # carried men lie across their carriers: put them between them
        car=np.nonzero(act==CARRY)[0]
        if len(car):
            j=W.carry_of[car]; dead=~W.alive[car]|(W.cond[car]!=FIT)|W.captured[car]
            # a carrier who is hit drops his man; the man stays where he fell
            for a,b in zip(car[dead],j[dead]):
                act[a]=IN_RANKS if W.alive[a] else act[a]; W.carry_of[a]=-1
                if b>=0 and not (W.act==CARRY)[W.carry_of==b].any(): act[b]=IN_RANKS
            car=car[~dead]; j=j[~dead]
            if len(car):
                g=W.act_goal[car]; d=g-pos[car]; L=np.hypot(d[:,0],d[:,1])
                W.want[car]=d/np.maximum(L,1e-6)[:,None]; W.speed[car]=np.where(L>2,0.9,0.0); W.C.pinned[car]=0
                # the casualty moves with the first of his carriers
                first={}
                for a,b in zip(car,j): first.setdefault(int(b),a)
                bb=np.array(list(first.keys())); aa=np.array(list(first.values()))
                W.C.px[bb]=W.C.px[aa]-0.6; W.C.py[bb]=W.C.py[aa]+0.2
                for a in car[L<3]:
                    b=W.carry_of[a]; W.carry_of[a]=-1
                    if W.rng.random()<self.H['carry_return']: act[a]=IN_RANKS
                    else: act[a]=STRAGGLE; W.act_goal[a]=pos[a]+W.rng.normal(0,8,2)
                    if b>=0 and act[b]==CARRIED: act[b]=IN_RANKS          # left lying at the rear (still wounded)
        st=np.nonzero((act==STRAGGLE)&W.alive&(W.cond==FIT)&~W.captured)[0]
        if len(st):
            d=W.act_goal[st]-pos[st]; L=np.hypot(d[:,0],d[:,1])
            W.want[st]=d/np.maximum(L,1e-6)[:,None]; W.speed[st]=np.where(L>3,1.0*W.pace[st],0.0); W.C.pinned[st]=0
