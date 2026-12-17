"""What each battalion knows about the enemy.

A battalion knows what its officers and men can see, and what nearby battalions shout to it. Nothing else.
Every couple of seconds its observers look: mounted officers see over crops and hedges (eye about 2.4-2.5 m), men on
foot see from their own eye height (standing, kneeling or lying), and smoke, dusk, fog and vegetation cut what they
can make out (terrain.los + environment.sight_transmission). What they see is kept as a contact per enemy battalion:
where it was, roughly how many, foot or horse, whether it was coming on, and how it looked (steady or wavering - you
can see a line falter at a few hundred metres). Contacts age; old ones are only "last seen there".
Battalions whose officers are close together pass on what they know (voice / a rider), a little late.

Behaviour reads contacts instead of the true positions of the enemy: who to charge, where is out of sight, whether
the fire coming in is from an enemy the men can see.
"""
import math, numpy as np
from scipy.spatial import cKDTree

FIT=0; PRIVATE,OFFICER,RIDER,COLORS=0,1,2,3

class Perception:
    LOOK_EVERY=16          # steps (2 s at 8 fps)
    SHARE_EVERY=40         # steps
    SHARE_R=150.0          # m between officers to pass word (PLACEHOLDER)
    SHARE_DELAY=8.0        # s, word passed on is this much older (PLACEHOLDER)
    SEE_STATE_M=400.0      # m within which you can see whether a line is steady or faltering (PLACEHOLDER)
    def __init__(self,W):
        E=W.E; self.mount_eye=E.CAV['eye'] if hasattr(E,'CAV') else 2.4
        for un in W.regs: un.mem['contacts']={}
    def step(self,W,T):
        sn=W.step_n
        for un in W.regs:
            if sn%self.LOOK_EVERY==(un.rid*3)%self.LOOK_EVERY: self._look(W,un,T)
        if sn%self.SHARE_EVERY==7: self._share(W,T)
    def _observers(self,W,un):
        """who is looking, and from what height"""
        E=W.E; pos=W.pos; eyes=[]; obs=[]
        for o in un.officers:
            # a battalion's field officers (colonel, lieutenant-colonel, major) are mounted
            if W.alive[o] and W.cond[o]==FIT: obs.append(o); eyes.append(self.mount_eye)
        m=un.men[W.ranks(un.men)]
        if len(m):
            if un.mem.get('arm')=='cavalry':
                pick=m[::max(1,len(m)//12)]; obs+=list(pick); eyes+=[self.mount_eye]*len(pick)
            else:
                fr=m[np.abs(W.sloty[m])<0.1]
                if len(fr)==0: fr=m
                pick=fr[::max(1,len(fr)//10)]; obs+=list(pick); eyes+=list(np.array(E.EYE)[W.post[pick]])
                sk=m[W.skirm[m]]
                if len(sk): pick=sk[::max(1,len(sk)//4)]; obs+=list(pick); eyes+=list(np.array(E.EYE)[W.post[pick]])
        return np.array(obs,int),np.array(eyes,float)
    def _look(self,W,un,T):
        obs,eyes=self._observers(W,un)
        if len(obs)==0: return
        pos=W.pos; c=pos[obs].mean(0); R=min(1500.0,W.ENV.vis_range*1.5)
        en=np.nonzero(W.alive&(W.cond<=1)&(W.side!=un.side)&~W.captured&(W.reg>=0))[0]
        if len(en)==0: return
        d=np.hypot(*(pos[en]-c).T); en=en[d<R]; d=d[d<R]
        if len(en)==0: return
        o=np.argsort(d); take=np.unique(np.concatenate([o[:40],o[::max(1,len(o)//40)]])); cand=en[take]
        flags=en[(W.role[en]==OFFICER)|(W.role[en]==COLORS)]                # always look for colours and officers
        cand=np.unique(np.concatenate([cand,flags]))
        dq,iq=cKDTree(pos[obs]).query(pos[cand])
        # what stands out: a rider (2.2 m), a mounted officer (2.4 m), the colours on their staff (about 3 m, seen over
        # crops and hedges); a man on foot only by his own height and posture (PLACEHOLDER heights)
        th=np.where(W.arm[cand]==1,2.2,np.array(W.E.TGT_H)[W.post[cand]])
        th=np.where(W.role[cand]==OFFICER,2.4,np.where(W.role[cand]==COLORS,3.0,th))
        blk,tr=W.TER.los(pos[obs[iq]],pos[cand],eyes[iq],th,n=24,vis_range=W.ENV.vis_range)
        vis=(~blk)&(tr*W.ENV.sight_transmission(pos[obs[iq]],pos[cand])>0.2)
        if not vis.any(): return
        seen=cand[vis]; con=un.mem['contacts']
        for r in np.unique(W.reg[seen]):
            k=seen[W.reg[seen]==r]; p=pos[k].mean(0); v=np.array([W.C.vx[k].mean(),W.C.vy[k].mean()])
            u=un.mem.get('c',c); closing=float(-(v@((p-u)/max(np.hypot(*(p-u)),1e-6))))
            en_un=W.regs[r]; dist=float(np.hypot(*(p-u)))
            look=en_un.mem.get('cohesion_state',0) if dist<self.SEE_STATE_M else None
            # formed enemy seen for the first time close by: a surprised man needs an instant to collect himself
            # (du Picq, Battle Studies ch. I); surprise was the reason a force gave up in 8% of McQuie's engagements
            old=con.get(int(r))
            if (old is None or not old.get('own') or T-old['t']>60.0) and T>5.0 and len(k)>=10 and getattr(W,'human',None) is not None:
                Hh=W.human.H
                if dist<Hh.get('surprise_m',0) and un.mem.get('arm')!='artillery':
                    mm=un.men[W.fit(un.men)]
                    W.morale[mm]-=Hh['surprise_shock']/W.nerve[mm]; W.supp[mm]=np.minimum(1.0,W.supp[mm]+0.3/W.nerve[mm]); W.last_supp[mm]=T
                    W.Cmd.log.append((T,f'{un.name} is surprised by {en_un.name} {dist:.0f} m off'))
            con[int(r)]=dict(t=T,pos=p,n=int(round(len(k)*len(en)/max(len(cand),1))),arm=en_un.mem.get('arm','infantry'),
                             closing=closing,cs=look,dist=dist,own=True)
    def _share(self,W,T):
        regs=[u for u in W.regs if any(W.alive[o] for o in u.officers)]
        for a in regs:
            pa=np.array([W.pos[o] for o in a.officers if W.alive[o]])
            for b in regs:
                if b is a or b.side!=a.side: continue
                pb=np.array([W.pos[o] for o in b.officers if W.alive[o]])
                if np.min(np.hypot(*(pa[:,None]-pb[None]).transpose(2,0,1)))>self.SHARE_R: continue
                for r,cnt in b.mem['contacts'].items():
                    mine=a.mem['contacts'].get(r)
                    t=cnt['t']-self.SHARE_DELAY
                    if mine is None or mine['t']<t:
                        x=dict(cnt); x['t']=t; x['own']=False; a.mem['contacts'][r]=x
# ------------------------------------------------------------------------- queries used by behaviour
def known(un,T,max_age=60.0,arm=None):
    """contacts this battalion has seen or been told of within max_age seconds"""
    return {r:c for r,c in un.mem.get('contacts',{}).items() if T-c['t']<=max_age and (arm is None or c['arm']==arm)}
def knows(un,r,T,max_age=30.0):
    c=un.mem.get('contacts',{}).get(int(r)); return c is not None and T-c['t']<=max_age
