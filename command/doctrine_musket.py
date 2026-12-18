"""How commanders of the musket era turn an order into orders for the level below, and how they react to reports.

Division: attacks in successive brigade lines and sends the next line in to relieve a spent one; holds a position with
          its brigades side by side; supports another division by feeding brigades into its weakest stretch.
Brigade:  puts its regiments side by side across the objective; relieves another brigade by passing through it;
          waits in support behind a line; orders a regiment to bend back (refuse) its flank when fired on from the side;
          an aggressive brigadier counterattacks a wavering enemy in front.
Regiment: carries out its task in sim/behavior_musket (approach in column, deploy, advance to where it can see the
          enemy, fire, charge, rally) and may act on its own initiative (move onto an exposed enemy flank).
Thresholds are in the era profile (SPENT, BRIGADE_LINE_GAP ...).
"""
import numpy as np, math
from battlesim.core.geometry import Polyline, unit
from battlesim.command.hierarchy import Order

def _poly(o): return o if isinstance(o,Polyline) else Polyline(o)

class Doctrine:
    def __init__(self,era): self.E=era
    # ------------------------------------------------------------------ entry points
    def accept(self,W,C,un,order,T):
        """a unit's commander acts on an order that has reached him"""
        if order.kind=='AMMO':
            # a cart of cartridges reaches the battalion: every man fills his pouch up to the load it brought
            if un.level=='regiment':
                m=un.men[W.fit(un.men)]; k=int(order.params.get('rounds',30))
                W.ammo[m]=np.maximum(W.ammo[m],np.minimum(W.ammo[m]+k,getattr(self.E,'POUCH_MAX',60)))
                C.log.append((T,f'ammunition reaches {un.name}'))
            return
        un.order=order; un.mem['since']=T
        C.log.append((T,f'{un.name}'+(f' ({un.commander_name})' if un.commander_name else '')+f': {order.kind}'+(f' - {order.note}' if order.note else '')))
        if un.level=='regiment': W.behavior.assign(W,un,order,T); return
        getattr(self,f'{un.level}_{order.kind.lower()}',self._pass_down)(W,C,un,order,T)
    def monitor(self,W,C,un,T):
        """called every ~20 s for every non-regiment unit with a living commander"""
        f=getattr(self,f'{un.level}_monitor',None)
        if f: f(W,C,un,T)
    def _pass_down(self,W,C,un,order,T):
        for ch in un.children:
            C.send(W,Order(order.kind,ch.id,un.id,order.objective,order.target,dict(order.params),order.note),T)
    corps_attack=corps_hold=army_attack=army_hold=_pass_down
    # ------------------------------------------------------------------ helpers
    def _side_sign(self,W,un,line):
        _,d=line.project(W.unit_centre(un)[None]); return 1.0 if d[0]>=0 else -1.0
    def _spent(self,st):
        if not st: return False
        E=self.E.SPENT
        return (st.get('ammo',99)<=E['ammo'] or st.get('losses',0)>=E['losses'] or st.get('broken',0)>=0.5
                or st.get('engaged_min',0)>=E['engaged_min'])
    # ------------------------------------------------------------------ division
    def division_attack(self,W,C,un,order,T):
        line=_poly(order.objective); kids=[c for c in un.children if c.mem.get('available',True)]
        lead=kids[:order.params.get('first_line',1)]; rest=kids[len(lead):]
        for b in lead: C.send(W,Order('ATTACK',b.id,un.id,line,note='first line'),T)
        for k,b in enumerate(rest):
            C.send(W,Order('SUPPORT',b.id,un.id,line,target=lead[0].id,params=dict(gap=self.E.BRIGADE_LINE_GAP*(k+1))),T)
        un.mem.update(front=[b.id for b in lead],queue=[b.id for b in rest],line=line)
    def division_hold(self,W,C,un,order,T):
        line=_poly(order.objective); kids=un.children
        if 'segments' in order.params:
            for b,(s0,s1) in zip(kids,order.params['segments']):
                C.send(W,Order('HOLD',b.id,un.id,line.sub(s0,s1)),T)
        else:
            w=np.array([W.unit_strength(b) for b in kids],float); cut=np.r_[0,np.cumsum(w)/w.sum()]*line.length
            for b,s0,s1 in zip(kids,cut[:-1],cut[1:]): C.send(W,Order('HOLD',b.id,un.id,line.sub(s0,s1)),T)
        un.mem.update(line=line)
    def division_support(self,W,C,un,order,T):
        """come up behind another division's line; feed brigades into its weakest stretches when close"""
        line=_poly(order.objective); un.mem.update(line=line,supporting=order.target,fed=[])
        for b in un.children:
            C.send(W,Order('MOVE',b.id,un.id,line,params=dict(behind=120.0)),T)
    def division_monitor(self,W,C,un,T):
        o=un.order
        if o is None: return
        if o.kind=='ATTACK' and un.mem.get('queue'):
            fr=un.mem['front'][-1]; rep=un.reports.get(fr)
            if rep and self._spent(rep[1]) and T-un.mem.get('last_relief',-1e9)>300:
                nxt=un.mem['queue'].pop(0)
                C.send(W,Order('RELIEVE',nxt,un.id,un.mem['line'],target=fr,note=f'relieve {C.u(fr).name}'),T)
                un.mem['front'].append(nxt); un.mem['last_relief']=T
                for k,b in enumerate(un.mem['queue']):     # the lines behind close up
                    C.send(W,Order('SUPPORT',b,un.id,un.mem['line'],target=nxt,params=dict(gap=self.E.BRIGADE_LINE_GAP*(k+1))),T)
        if o.kind=='SUPPORT':
            line=un.mem['line']; tgt=C.u(un.mem['supporting'])
            for b in un.children:
                if b.id in un.mem['fed'] or not b.mem.get('arrived'): continue
                # the supported division's commander shows where the line is thinnest (he is the local commander)
                s0,s1=self._weakest_stretch(W,tgt,line,W.unit_strength(b))
                C.send(W,Order('REINFORCE',b.id,un.id,line.sub(s0,s1),note='into the line'),T); un.mem['fed'].append(b.id)
    def _weakest_stretch(self,W,div,line,n_men):
        defenders=np.concatenate([r.men for r in div.leaves()]) if div.leaves() else np.zeros(0,int)
        ok=defenders[W.fit(defenders)] if len(defenders) else defenders
        s,d=line.project(W.pos[ok]) if len(ok) else (np.zeros(0),np.zeros(0))
        s=s[np.abs(d)<15]; bins=np.arange(0,line.length+25,25); h,_=np.histogram(s,bins)
        width=max(50.0,n_men/4*self.E.FILE_SPACING)
        taken=self._taken(W,line); best=None
        for i,s0 in enumerate(bins[:-1]):
            s1=s0+width
            if s1>line.length: break
            if any(min(s1,b)-max(s0,a)>0.3*width for a,b in taken): continue
            dens=h[i:i+int(width/25)+1].sum()/width
            if best is None or dens<best[0]: best=(dens,s0,s1)
        return (best[1],best[2]) if best else (0,min(width,line.length))
    def _taken(self,W,line):
        out=[]
        for un in W.Cmd.units.values():
            if un.order is not None and un.order.kind=='REINFORCE' and un.level=='brigade':
                s,_=line.project(_poly(un.order.objective).P); out.append((s.min(),s.max()))
        return out
    # ------------------------------------------------------------------ brigade
    def _abreast(self,W,C,un,line,kind,T,center_s=None,gap=None,regs=None):
        """regiments side by side across `line`, keeping their present left-to-right order"""
        regs=regs or [r for r in un.children if r.mem.get('available',True)]
        if not regs: return
        sgn=self._side_sign(W,un,line)
        cs=[line.project(W.unit_centre(r)[None])[0][0] for r in regs]; regs=[r for _,r in sorted(zip(cs,regs),key=lambda x:x[0])]
        fronts=[max(10.0,math.ceil(W.unit_strength(r)/self.E.RANKS)*self.E.FILE_SPACING) for r in regs]
        total=sum(fronts)+self.E.INTERVAL*(len(regs)-1)
        if center_s is None: center_s=line.project(W.unit_centre(un)[None])[0][0]
        s=float(np.clip(center_s-total/2,0,max(0,line.length-total)))
        for r,fw in zip(regs,fronts):
            sc=s+fw/2; s+=fw+self.E.INTERVAL
            p=dict(s=sc,side=sgn,frontage=fw)
            if gap is not None: p['gap']=gap
            C.send(W,Order(kind,r.id,un.id,line,params=p),T)
    def brigade_attack(self,W,C,un,order,T):
        line=_poly(order.objective); self._abreast(W,C,un,line,'ATTACK',T)
    def brigade_relieve(self,W,C,un,order,T):
        line=_poly(order.objective); tgt=C.u(order.target)
        cs=line.project(W.unit_centre(tgt)[None])[0][0]
        self._abreast(W,C,un,line,'ATTACK',T,center_s=cs); un.mem['relieving']=tgt.id
    def brigade_support(self,W,C,un,order,T):
        line=_poly(order.objective); tgt=C.u(order.target)
        cs=line.project(W.unit_centre(tgt)[None])[0][0]
        self._abreast(W,C,un,line,'SUPPORT',T,center_s=cs,gap=order.params.get('gap',self.E.BRIGADE_LINE_GAP))
        un.mem['supporting']=tgt.id
    def brigade_hold(self,W,C,un,order,T,kind='HOLD'):
        seg=_poly(order.objective); regs=un.children
        # a brigade holding a post keeps a regiment back (params reserve=[ids]): it feeds it into the post when the
        # garrison is hard pressed and sends it to retake the post if the garrison is driven out (monitor below)
        res=[r for r in regs if r.id in order.params.get('reserve',[])]
        carts=int(order.params.get('ammo_carts',0))
        if (res or carts) and kind=='HOLD':
            regs=[r for r in regs if r not in res]
            un.mem.update(reserves=[r.id for r in res],post=seg,garrison=[r.id for r in regs],reserve_used=[],feed=order.params.get('feed',True),
                          ammo_carts=carts,ammo_sent={})
        w=np.array([W.unit_strength(r) for r in regs],float); cut=np.r_[0,np.cumsum(w)/w.sum()]*seg.length
        cs=[seg.project(W.unit_centre(r)[None])[0][0] for r in regs]; regs=[r for _,r in sorted(zip(cs,regs),key=lambda x:x[0])]
        for r,s0,s1 in zip(regs,cut[:-1],cut[1:]): C.send(W,Order(kind,r.id,un.id,seg.sub(s0,s1)),T)
    def _post_reserve(self,W,C,un,T):
        """the brigadier's use of his reserve behind a post. Hougoumont: reinforced again and again through the day,
        three companies of the Coldstream held in reserve behind it sent to repulse the French who had got round to
        the north (napoleon-series 'Hougoumont'; HistoryNet); La Haye Sainte reinforced by several hundred men
        (erenow, Barbero); Gemioncourt lost, retaken, lost (Wikipedia, De Bas & Wommersom). Thresholds ASSUMED."""
        free=[r for r in un.mem['reserves'] if r not in un.mem['reserve_used'] and W.unit_strength(C.u(r))>0]
        seg=un.mem['post']
        for gid in un.mem['garrison']:
            # a brigadier who can see his post himself does not wait for a report to know its men are running out of
            # it (POST_SEE_M ASSUMED); further off he goes by the reports
            g=C.u(gid); cm=un.cmdr
            if cm>=0 and W.alive[cm] and np.hypot(*(W.pos[cm]-W.unit_centre(g)))<getattr(self.E,'POST_SEE_M',400.0):
                st=W.unit_status(g)
            else:
                rep=un.reports.get(gid)
                if not rep: continue
                st=rep[1]
            lost=st.get('state') in ('ROUT','RALLY','RETIRE') or st.get('strength',1)<=5
            # fed in once the post is attacked in earnest (its men have been firing a while), or sooner if it is shaken
            # or losing men: Hougoumont's garrison was fed again and again while the attacks went on, not after it
            # broke (napoleon-series 'Hougoumont'). Times and shares ASSUMED.
            pressed=st.get('cs',0)>=1 or st.get('losses',0)>=getattr(self.E,'POST_FEED_LOSS',0.15) or \
                    st.get('engaged_min',0)>=getattr(self.E,'POST_FEED_MIN',2.0)
            # ammunition: a post running short sends back for it and the brigade sends a cart forward while it has one
            # (Hougoumont: the north gate kept open for reinforcements, supplies and ammunition - warhistory.org; late
            # in the day a driver of the Royal Waggon Train took a tumbril of musket ammunition down to the farm -
            # ageofrevolution.org, Wikipedia. La Haye Sainte fell when its ammunition was gone). Threshold, load ASSUMED.
            if not lost and un.mem.get('ammo_carts',0)>0 and st.get('ammo',99)<=getattr(self.E,'POST_AMMO_LOW',6) and \
               T-un.mem['ammo_sent'].get(gid,-1e9)>getattr(self.E,'POST_AMMO_GAP_S',300.0):
                un.mem['ammo_carts']-=1; un.mem['ammo_sent'][gid]=T
                C.send(W,Order('AMMO',gid,un.id,None,params=dict(rounds=getattr(self.E,'POST_AMMO_ROUNDS',30)),note='ammunition for the post'),T)
            if not free: continue
            if lost:
                r=free.pop(0); un.mem['reserve_used'].append(r)
                C.send(W,Order('ATTACK',r,un.id,seg,params=dict(storm=True,post_side=C.u(gid).mem.get('side',1.0)),note=f'retake the post from which {C.u(gid).name} was driven'),T); return
            if pressed and un.mem.get('feed',True):
                r=free.pop(0); un.mem['reserve_used'].append(r)
                C.send(W,Order('REINFORCE',r,un.id,seg,note=f'into the post to support {C.u(gid).name}'),T); return
    def brigade_reinforce(self,W,C,un,order,T):
        self.brigade_hold(W,C,un,order,T,kind='REINFORCE')
    def brigade_move(self,W,C,un,order,T):
        line=_poly(order.objective); sgn=self._side_sign(W,un,line)
        self._abreast(W,C,un,line,'SUPPORT',T,gap=order.params.get('behind',120.0)); un.mem['moving_up']=T
    def brigade_withdraw(self,W,C,un,order,T):
        for r in un.children: C.send(W,Order('WITHDRAW',r.id,un.id,note=order.note),T)
        un.mem['available']=False
    def brigade_monitor(self,W,C,un,T):
        o=un.order
        if o is None: return
        if un.mem.get('post') is not None: self._post_reserve(W,C,un,T)
        # relieving: once our line is close behind theirs, tell them to fall back through us
        if un.mem.get('relieving'):
            tgt=C.u(un.mem['relieving'])
            near=min((np.hypot(*(W.unit_centre(a)-W.unit_centre(b))) for a in un.children for b in tgt.children if W.unit_strength(a)>0 and W.unit_strength(b)>0),default=1e9)
            if near<80:
                C.send(W,Order('WITHDRAW',tgt.id,un.id,note=f'relieved by {un.name}'),T); un.mem['relieving']=None
        # moving up in support: report arrival when the regiments are in place
        if o.kind=='MOVE' and not un.mem.get('arrived'):
            if all(r.mem.get('in_place') or W.unit_strength(r)==0 for r in un.children): un.mem['arrived']=True
        # a regiment fired on from the side: order it to bend back its flank
        for r in un.children:
            rep=un.reports.get(r.id)
            if rep and rep[1].get('enfilade') and not r.mem.get('refuse_ordered') and r.order is not None and r.order.kind=='HOLD':
                C.send(W,Order('REFUSE_FLANK',r.id,un.id,params=dict(side=rep[1]['enfilade']),note='throw back the flank'),T)
                r.mem['refuse_ordered']=True
        # an aggressive brigadier in support counterattacks a wavering enemy close in front
        if o.kind in ('REINFORCE','MOVE','SUPPORT') and un.traits['aggression']>0.75 and not un.mem.get('counterattacked'):
            seen=W.enemy_seen_by(un.cmdr,250.0)
            if len(seen)>=30 and float(W.morale[seen].mean())<0.6 and W.unit_fresh(un):
                tgt=W.pos[seen].mean(0); here=W.unit_centre(un); ax=unit(tgt-here); lat=np.array([-ax[1],ax[0]])
                line=[tgt-lat*150,tgt+lat*150]
                C.send(W,Order('ATTACK',un.id,un.id,line,note='counterattack'),T); un.mem['counterattacked']=True
