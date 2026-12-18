"""The Anglo-Zulu War, 1879: Zulu amabutho (regiments) and the close fight. British units use the musket-era behaviour
(sim/behavior_musket.py: lines, holding walls, fire); a unit with arm='impi' is run here instead.

An ibutho does not keep ranks. Each warrior makes for his own point on the objective (a wall, a line), the body
running in open order, and at about fifty yards it rushes. If the fire is too hot it goes back to the nearest cover,
lies down, and comes on again when it has its breath and its nerve back; its men with guns fire from cover. A
regiment that has lost too many draws off. At close quarters men stab with the iklwa and the soldiers use the bayonet.

Sourced: Chard's report - the first rush 'at a run' checked within 50 yards, the Zulus then using the bush, garden and
walls and the hill for fire, repeated rushes (samilitaryhistory.org); Zulus in open order sank into the grass and came
on again (Gingindlovu); drew together only for the final rush (Knight, 'Old Steady Shots'); the iklwa and shield used
to close and stab (the-past.com). Every number is in eras/zulu_1879.py with its label.
"""
import math, numpy as np
from scipy.spatial import cKDTree
from battlesim.sim.behavior_musket import Behavior as MusketBehavior, FIT, WALKW, INCAP, KO, PRIVATE, STAND, KNEEL, PRONE
from battlesim.core.geometry import Polyline, unit
from battlesim.core.terrain import MAN_H

class Behavior(MusketBehavior):
    def skip(self,un): return un.mem.get('arm')=='impi'
    # ------------------------------------------------------------------ orders
    def assign(self,W,un,o,T):
        if un.mem.get('arm')!='impi': return super().assign(W,un,o,T)
        mem=un.mem; k=o.kind; p=dict(o.params or {})
        mem.update(task=k,order_t=T)
        mem.setdefault('home',np.median(W.pos[un.men],0))
        if k in ('ATTACK','ASSAULT'):
            mem.update(state='APPROACH',obj=Polyline(np.asarray(o.objective,float)),t_state=T,rushes=0,
                       cover=[np.asarray(c,float) for c in p.get('cover',[])],via=[np.asarray(c,float) for c in p.get('via',[])])
            self._targets(W,un,mem['obj'],p.get('depth',3.0))
        elif k=='SNIPE':
            mem.update(state='SNIPE',obj=Polyline(np.asarray(o.objective,float)),t_state=T,cover=[np.asarray(c,float) for c in p.get('cover',[])])
            self._targets(W,un,mem['obj'],p.get('depth',8.0))
        elif k=='WITHDRAW':
            mem.update(state='WITHDRAW',ret=np.asarray(o.objective,float).reshape(-1,2)[0],t_state=T)
            W.Cmd.log.append((T,f'{un.name} draws off'))
        elif k in ('HOLD','MOVE'):
            mem.update(state='COVER',cpt=np.asarray(o.objective,float).reshape(-1,2).mean(0),t_state=T,t_ready=1e9)
    def _targets(self,W,un,line,depth):
        """each man's own point on the objective, in the order the men stand (no crossing), a little scatter"""
        m=un.men; mem=un.mem; rng=W.rng
        s=np.sort(rng.uniform(0,line.length,len(m)))
        here=line.project(W.pos[m])[0]; order=np.argsort(here)
        tg=np.empty((len(m),2)); tg[order]=line.point(s,0.0)
        tg+=rng.normal(0,depth/2,(len(m),2))
        mem['tg']=tg
    # ------------------------------------------------------------------ every step
    def step(self,W,T):
        super().step(W,T)
        Z=getattr(self.E,'ZULU',None)
        if Z is None: return
        for un in W.regs:
            if un.mem.get('arm')=='impi': self._impi(W,un,T,Z)
        if W.step_n%2==1: self._closefight(W,T,2*W.DT)
    def _impi(self,W,un,T,Z):
        mem=un.mem; st=mem.setdefault('state','WAIT'); sn=W.step_n; pos=W.pos; rng=W.rng
        men=un.men; fit=W.alive[men]&(W.cond[men]==FIT)&~W.captured[men]&(W.act[men]==0)
        m=men[fit]
        if len(m)==0: return
        if 'n0' not in mem: mem['n0']=len(men)
        lost=1-fit.sum()/max(mem['n0'],1); mc=float(W.morale[m].mean())
        gun=(W.weap[m]==1)&(W.ammo[m]>0)
        W.skirm[m]=False
        # ---- decisions (every second, staggered)
        if sn%8==(un.rid%8):
            if st in ('APPROACH','RUSH','COVER','RECOIL') and lost>Z['break_loss']:
                mem.update(state='WITHDRAW',ret=mem['home'],t_state=T); W.Cmd.log.append((T,f'{un.name} has lost too many and draws off')); st='WITHDRAW'
            if st in ('APPROACH','RUSH'):
                en=np.nonzero(W.alive&(W.cond<=WALKW)&(W.side!=un.side)&~W.captured)[0]
                dmin=np.full(len(m),np.inf)
                if len(en): dmin=cKDTree(pos[en]).query(pos[m],k=1,distance_upper_bound=400.0)[0]
                lead=float(np.percentile(dmin,25)) if np.isfinite(dmin).any() else np.inf
                if st=='APPROACH' and lead<Z['rush_m']+10:
                    mem.update(state='RUSH',t_state=T,rush_fit=[(T,len(m))]); st='RUSH'
                    W.Cmd.log.append((T,f'{un.name} rushes the wall')); W.on_sound('shout',*np.median(pos[m],0),reg=un.rid,sub='charge')
                if st=='RUSH':
                    rf=mem.setdefault('rush_fit',[(T,len(m))]); rf.append((T,len(m))); rf[:]=[q for q in rf if T-q[0]<=60.0]
                    drop=(rf[0][1]-len(m))/max(rf[0][1],1)
                    if (drop>Z['recoil_loss'] and T-mem['t_state']>15.0) or mc<Z['recoil_morale']:
                        cp=self._nearest_cover(W,un,m)
                        mem.update(state='RECOIL',cpt=cp,t_state=T); st='RECOIL'
                        W.Cmd.log.append((T,f'{un.name} is driven back into cover'))
            elif st=='RECOIL':
                if float(np.median(np.hypot(*(pos[m]-mem['cpt']).T)))<Z['spread']*3+6:
                    mem.update(state='COVER',t_state=T,t_ready=T+rng.uniform(*Z['regroup_s'])); st='COVER'
            elif st=='COVER':
                if mem.get('task') in ('ATTACK','ASSAULT') and T>mem.get('t_ready',1e9) and mc>Z['ready_morale']:
                    mem.update(state='APPROACH',t_state=T,rushes=mem.get('rushes',0)+1); st='APPROACH'
                    self._targets(W,un,mem['obj'],3.0)
                    W.Cmd.log.append((T,f'{un.name} comes on again'))
        # ---- where each man goes
        rs=W.pace[m]
        if st=='APPROACH':
            tg=mem['tg'][fit]; self._go(W,m,tg,Z['run']*rs)
            W.skirm[m[gun]]=True                       # men with guns fire as they come on
        elif st=='RUSH':
            tg=mem['tg'][fit]; self._go(W,m,tg,Z['sprint']*rs)
        elif st in ('RECOIL','COVER'):
            cp=mem.get('cpt',mem['home'])
            off=mem.setdefault('coff',rng.normal(0,Z['spread'],(len(men),2)))[fit]
            self._go(W,m,cp+off,(Z['run'] if st=='RECOIL' else Z['walk'])*rs,stop=0.8)
            if st=='COVER': W.skirm[m[gun]]=True
        elif st=='SNIPE':
            tg=mem['tg'][fit]; self._go(W,m,tg,Z['run']*rs,stop=0.8)
            W.skirm[m[gun]]=True
        elif st=='WITHDRAW':
            off=mem.setdefault('coff',rng.normal(0,Z['spread'],(len(men),2)))[fit]
            self._go(W,m,mem['ret']+off*3,Z['walk']*1.5*rs,stop=2.0)
        else:
            W.speed[m]=0.0
        # ---- how they hold themselves (the musket layer sets postures every 8 steps; set ours after it)
        if sn%8==0:
            if st in ('COVER',): W.post[m]=PRONE; W.post[m[gun]]=KNEEL
            elif st=='SNIPE': W.post[m]=PRONE; W.post[m[gun]]=KNEEL
            else: W.post[m]=STAND
    def _go(self,W,m,tg,v,stop=0.3):
        d=tg-W.pos[m]; L=np.hypot(d[:,0],d[:,1])
        W.want[m]=d/np.maximum(L,1e-6)[:,None]; W.speed[m]=np.where(L>stop,np.minimum(v,L*2.0),0.0); W.C.pinned[m]=0
    def _nearest_cover(self,W,un,m):
        """the nearest of the regiment's cover points behind its men (bush, garden, a wall, the cook house), else 80 m
        back the way it came"""
        mem=un.mem; c=np.median(W.pos[m],0)
        cv=mem.get('cover') or []
        if cv:
            d=[float(np.hypot(*(p-c))) for p in cv]; return np.asarray(cv[int(np.argmin(d))],float)
        back=mem['home']-c; L=float(np.hypot(*back))
        return c+back/max(L,1e-6)*min(80.0,L)
    # ------------------------------------------------------------------ the close fight
    def _closefight(self,W,T,FD):
        E=self.E; CL=E.CLOSE; pos=W.pos; rng=W.rng
        imp=np.array([u.mem.get('arm')=='impi' for u in W.regs]+[False])
        regix=np.where(W.reg>=0,W.reg,len(W.regs)); is_imp=imp[regix]
        fitz=np.nonzero(W.alive&(W.cond==FIT)&is_imp&~W.captured)[0]
        foe=np.nonzero(W.alive&(W.cond==FIT)&~is_imp&~W.captured&(W.side!=(W.side[fitz[0]] if len(fitz) else -1)))[0]
        if len(fitz)==0 or len(foe)==0: return
        tb=cKDTree(pos[foe]); tz=cKDTree(pos[fitz])
        # Zulus stab
        d,i=tb.query(pos[fitz],k=1,distance_upper_bound=CL['reach_spear'])
        ok=np.isfinite(d)
        if ok.any():
            z=fitz[ok]; b=foe[i[ok]]
            p=CL['stab_rate']*FD*CL['stab_hit']*self._barrier(W,z,b)
            hit=rng.random(len(z))<p
            for zz,bb in zip(z[hit],b[hit]):
                if W.alive[bb] and W.cond[bb]==FIT:
                    W.cause=('assegai',int(W.reg[zz])); self.wound(W,bb,T); W.on_sound('clash',*pos[bb],reg=int(W.reg[zz]))
        # soldiers use the bayonet on a man within reach
        d,i=tz.query(pos[foe],k=1,distance_upper_bound=CL['reach_bayonet'])
        ok=np.isfinite(d)
        if ok.any():
            b=foe[ok]; z=fitz[i[ok]]
            p=CL['bayonet_rate']*FD*CL['bayonet_hit']*CL['shield']
            hit=rng.random(len(b))<p
            for bb,zz in zip(b[hit],z[hit]):
                if W.alive[zz] and W.cond[zz]==FIT:
                    W.cause=('bayonet',int(W.reg[bb])); self.wound(W,zz,T); W.on_sound('clash',*pos[zz],reg=int(W.reg[bb]))
        W.cause=('unknown',-1)
    def _barrier(self,W,z,b):
        """a soldier behind the barricade or at a loophole is hard to reach with a spear (CLOSE over_wall/at_loophole)"""
        CL=self.E.CLOSE
        cf=W.TER.cover_factor(W.pos[b],W.pos[z],np.array(MAN_H)[W.post[b]])
        return np.where(cf<0.6,CL['over_wall'],1.0)
