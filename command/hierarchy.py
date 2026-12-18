"""Chain of command: units, commanders, orders, couriers, reports.

Every level (army .. regiment) is a Unit with a commander who is a real man on the map (an index into the soldier
arrays). Orders are messages: they are carried by a mounted courier from the issuer's commander to the receiver's
commander (or by voice when the two are close), take staff time to act on, can be lost when the courier is shot, and
can be misunderstood. Commanders only know their own sight and the reports that have reached them.

Companies are handled inside the regiment (sim/behavior_*): company columns, skirmisher company, closing up.
"""
from dataclasses import dataclass, field
import numpy as np, math

@dataclass
class Order:
    kind: str                       # ATTACK HOLD MOVE SUPPORT RELIEVE REINFORCE WITHDRAW REFUSE_FLANK
    to: str                         # receiving unit id
    by: str                         # issuing unit id ('' for the battle script)
    objective: object=None          # polyline (k x 2) / point, metres
    target: str=None                # unit id for SUPPORT / RELIEVE / REINFORCE
    params: dict=field(default_factory=dict)
    note: str=''
    source: str=''                  # citation when the order comes from the historical record
    issued_t: float=0.0
    misread: bool=False

# confusions that can happen when an order is misunderstood (PLACEHOLDER list; the Bloody Lane case is in the O.R.)
MISREAD_AS={'REFUSE_FLANK':'WITHDRAW'}

class Unit:
    def __init__(self,uid,name,level,side,commander,traits=None):
        self.id=uid; self.name=name; self.level=level; self.side=side; self.commander_name=commander
        self.parent=None; self.children=[]
        self.officers=[]            # soldier indices in order of seniority; officers[0] commands
        self.traits=dict(aggression=0.5,initiative=0.5,competence=0.5); self.traits.update(traits or {})
        self.order=None; self.inbox=[]          # (ready_t, Order)
        self.reports={}                         # child id -> (t, status dict)
        self.no_cmd_until=0.0                   # succession in progress
        self.status={}; self.mem={}             # doctrine scratch space
        self.men=np.zeros(0,int)                # regiments: their soldiers
    @property
    def cmdr(self): return self.officers[0] if self.officers else -1
    def leaves(self):
        if self.level in ('regiment','battery'): return [self]
        out=[]
        for c in self.children: out+=c.leaves()
        return out
    def __repr__(self): return f'<{self.level} {self.name}>'

class Command:
    """Holds the hierarchy and moves orders and reports through it."""
    def __init__(self,era,units,rng):
        self.era=era; self.units=units; self.rng=rng
        self.couriers=[]            # dict(man, order, dest_unit, state: 'out'|'back', home)
        self.log=[]                 # (t, text) for captions / validation
        self.instant_until=-1.0     # set >0 by a battle whose opening orders were already known to every unit (spec 'orders_in_force_at_start')
    def u(self,uid): return self.units[uid]
    # ---------------- sending
    def send(self,W,order,T):
        """issuer's commander sends `order`; voice if close, else courier; the battle script delivers directly"""
        order.issued_t=T; dest=self.u(order.to)
        if not order.by or T<self.instant_until:
            self._deliver(W,dest,order,T,direct=True); return
        src=self.u(order.by); a=src.cmdr; b=dest.cmdr
        if a>=0 and b>=0 and np.hypot(*(W.pos[a]-W.pos[b]))<self.era.VOICE_RANGE:
            W.on_sound('shout',*W.pos[a])
            lead=getattr(W,'leaders',None)
            if lead is not None and np.hypot(*(W.pos[a]-W.pos[b]))>float(lead.voice_at(W.pos[b][None])[0]) and not order.params.get('resent'):
                # shouted, but lost in the firing: he finds out when nothing happens, and sends it again by a rider
                self.log.append((T,f'{dest.name} does not hear the order ({order.kind})'))
                order.params['resent']=True
                src.mem.setdefault('resend',[]).append((T+self.rng.uniform(*lead.L['reissue']),order)); return
            self._deliver(W,dest,order,T+5.0); return
        cour=self._free_courier(W,src)
        if cour is None:                          # no rider to spare: an officer of the unit goes (or it waits)
            src.mem.setdefault('outbox',[]).append(order); return
        self.couriers.append(dict(man=cour,order=order,dest=dest.id,state='out',home=src.id,t0=T))
        self.log.append((T,f'{src.name}: courier sent to {dest.name} ({order.kind})'))
    def _free_courier(self,W,src):
        busy={c['man'] for c in self.couriers}
        for m in src.mem.get('riders',[]):
            if W.alive[m] and W.cond[m]==0 and m not in busy: return m
        return None
    def _deliver(self,W,dest,order,T,direct=False):
        under_fire=W.unit_under_fire(dest)
        p=self.era.MISREAD_P['under_fire' if under_fire else 'calm']
        forced=dest.id in (getattr(W,'spec',{}) or {}).get('force_misread',())
        if not direct and order.kind in MISREAD_AS and (forced or self.rng.random()<p):
            order.misread=True; order.note+=f' [MISREAD as {MISREAD_AS[order.kind]}]'; order.kind=MISREAD_AS[order.kind]
            self.log.append((T,f'{dest.name} misunderstands its order'))
        sl=W.leaders.slow(dest.side,T) if getattr(W,'leaders',None) is not None else 1.0
        ready=T+(0 if direct else self.era.STAFF_TIME.get(dest.level,15)*sl)
        dest.inbox.append((ready,order))
    # ---------------- per step
    def step(self,W,T,dt):
        sp=self.era.MOUNTED_SPEED
        for c in list(self.couriers):
            m=c['man']
            if not W.alive[m] or W.cond[m]>=2:            # courier shot: the order is lost
                self.log.append((T,f'courier to {self.u(c["dest"]).name} hit - order lost'))
                self.u(c['home']).mem.setdefault('lost',[]).append(c['order']); self.couriers.remove(c); continue
            dest=self.u(c['dest']) if c['state']=='out' else self.u(c['home'])
            tgt=W.pos[dest.cmdr] if dest.cmdr>=0 else W.unit_centre(dest)
            d=tgt-W.pos[m]; L=np.hypot(*d)
            W.want[m]=d/max(L,1e-6); W.speed[m]=sp
            # a rider held up by the ranks (or a wall) short of the colonel calls the order across to him, or an
            # officer comes out to take it: he does not sit his horse behind the battalion for minutes (ASSUMED 8 s, 40 m)
            if L<c.get('best',1e9)-0.5: c['best']=L; c['tb']=T
            stuck=L<40 and T-c.get('tb',T)>8.0
            if L<8 or stuck:
                if c['state']=='out':
                    self._deliver(W,dest,c['order'],T); c['state']='back'
                else:
                    self.couriers.remove(c)
        # orders that were shouted and not heard go again by a rider
        for un in self.units.values():
            rs=un.mem.get('resend')
            if rs:
                due=[o for t,o in rs if t<=T]; un.mem['resend']=[(t,o) for t,o in rs if t>T]
                for o in due:
                    cour=self._free_courier(W,un)
                    if cour is None: un.mem.setdefault('outbox',[]).append(o)
                    else:
                        self.couriers.append(dict(man=cour,order=o,dest=o.to,state='out',home=un.id,t0=T))
                        self.log.append((T,f'{un.name}: rider sent to {self.u(o.to).name} ({o.kind})'))
        # retry orders that waited for a rider or were lost
        for un in self.units.values():
            ob=un.mem.get('outbox',[])+un.mem.get('lost',[])
            if ob and self._free_courier(W,un) is not None:
                un.mem['outbox']=[]; un.mem['lost']=[]
                for o in ob: self.send(W,o,T)
        # succession: when a commander falls the next officer takes over after a delay
        for un in self.units.values():
            while un.officers and (not W.alive[un.officers[0]] or W.cond[un.officers[0]]>=2 or W.captured[un.officers[0]]):
                fallen=un.officers.pop(0)
                un.no_cmd_until=T+self.rng.uniform(*self.era.SUCCESSION_DELAY)
                self.log.append((T,f'{un.name}: commander down'))
                W.commander_lost(un)
                if not un.officers and un.level=='regiment' and getattr(W,'leaders',None) is not None:
                    W.leaders.promote(un,T)              # the senior captain takes the regiment
                if not un.officers:                     # senior commander of a subordinate unit moves up
                    for ch in un.children:
                        if len(ch.officers)>1: un.officers.append(ch.officers.pop(0)); break
    def reports_step(self,W,T):
        """routine status reports upward, arriving after the time a rider would take"""
        for un in self.units.values():
            if un.parent is None or un.level not in self.era.REPORT_EVERY: continue
            if T<un.mem.get('next_report',0): continue
            un.mem['next_report']=T+self.era.REPORT_EVERY[un.level]
            st=W.unit_status(un); un.status=st
            a=un.cmdr; b=un.parent.cmdr
            delay=10.0 if a<0 or b<0 else 10.0+np.hypot(*(W.pos[a]-W.pos[b]))/self.era.MOUNTED_SPEED
            un.parent.mem.setdefault('incoming',[]).append((T+delay,un.id,st))
        for un in self.units.values():
            inc=un.mem.get('incoming',[])
            if not inc: continue
            keep=[]
            for (t,cid,st) in inc:
                if t<=T: un.reports[cid]=(t,st)
                else: keep.append((t,cid,st))
            un.mem['incoming']=keep
