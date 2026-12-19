"""Regiment behaviour and combat for the musket era. A regiment carries out the task its brigade gave it; how men
fight and move inside it is decided here.

Tasks (from orders): ATTACK, SUPPORT, MOVE, HOLD (occupy a road/wall), REINFORCE (pack into a held line), WITHDRAW,
REFUSE_FLANK. States: WAIT ADV FIRE HOLD CHARGE RETIRE ROUT RALLY.

Rules (approved with the user, Dec 2026):
- approach in column of companies, deploy into line within DEPLOY_DISTANCE; skirmishers ~50 m ahead
- halt where the enemy can be seen within ~95 m; keep firing lanes clear (side-step to a free stretch)
- regiments keep an interval from their neighbours; a line arriving behind another waits 60 m back, lying down
- nobody fires through friends (rear rank past the front rank's shoulders excepted)
- close up on the colors; lines follow the ground (each file steps to where it can see over the crest)
- kneel to fire, lie down in support; relieved/worn regiments go back behind the ridge into reserve
- routed men scatter, then gather on the colors behind cover; rallied regiments come back
- fire from the side bends the threatened end of a line back; a regiment holding a road asks its brigade, and the
  order to "throw back the flank" can be misread as "withdraw" (command module); neighbours may follow
- a steady regiment charges a wavering enemy close in front; men facing a charge lose heart, wavering men give up
- a colonel with initiative moves onto an exposed enemy flank to fire along the enemy line (Barlow)
"""
import math, numpy as np
from scipy.spatial import cKDTree
from battlesim.core.geometry import Polyline, unit
from battlesim.core.terrain import MAN_H
import os as _os
# threads for the big neighbour queries in combat: 1 by default (the bench already runs one battle per core); set
# BATTLESIM_WORKERS=-1 to use every core for a single large battle
_WK=int(_os.environ.get('BATTLESIM_WORKERS','1'))

FIT,WALKW,INCAP,KO=0,1,2,3
PRIVATE,OFFICER,RIDER,COLORS=0,1,2,3
REVEAL_S=8.0; REVEAL_VIS=0.5        # s a man's own smoke marks him after he fires, and how visible that makes him (ASSUMED)
STAND,KNEEL,PRONE=0,1,2

THRUST_X=2.0          # ASSUMED: a sword thrust kills twice as often as a sabre cut
ART_FEAR=0.91/0.74    # DERIVED (see wound())

class Behavior:
    def __init__(self,era,W):
        self.E=era; E=era
        self.EYE=np.array(E.EYE); self.TGT_H=np.array(E.TGT_H); self.PT=np.array(E.POSTURE_TARGET)
        x0,y0,x1,y1=W.bounds; self.GC=2.0; self.GNX=int((x1-x0)/2)+1; self.GNY=int((y1-y0)/2)+1
    # ================================================================== formations
    def formation(self,n,kind='line',spec=None):
        E=self.E
        if kind=='deep4': ranks=4
        else: ranks=E.RANKS
        files=int(math.ceil(n/ranks)); k=np.arange(n)
        if kind!='column':
            return np.stack([(k%files-(files-1)/2)*E.FILE_SPACING,-(k//files)*E.RANK_GAP],1)
        nc=E.COMPANIES_PER_REGIMENT; per=int(math.ceil(n/nc)); cf=int(math.ceil(per/ranks))
        comp=k//per; j=k%per
        return np.stack([(j%cf-(cf-1)/2)*E.FILE_SPACING,-(j//cf)*E.RANK_GAP-comp*E.COLUMN_DISTANCE],1)
    def reform(self,W,un,kind=None):
        """re-dress the fit men into `kind` (close up on the colors: no holes, rear rank steps up)"""
        m=self._fit_men(W,un); m=m[~W.skirm[m]]
        if len(m)==0: return
        kind=kind or un.mem.get('formation','line'); un.mem['formation']=kind
        F=self.formation(len(m),kind)
        rk=np.round(-W.sloty[m]/self.E.RANK_GAP); order=np.lexsort((W.slotx[m],rk))
        W.slotx[m[order]]=F[:,0]; W.sloty[m[order]]=F[:,1]
    def _fit_men(self,W,un):
        """fit men in the ranks (stragglers and men carrying the wounded are out of the ranks)"""
        m=un.men; return m[W.ranks(m)]
    # ================================================================== orders -> tasks
    def assign(self,W,un,o,T):
        E=self.E; mem=un.mem; k=o.kind
        if mem.get('state') in ('ROUT','RALLY') and k not in ('WITHDRAW',):
            mem['pending']=o; return
        mem.update(task=k,order_t=T,placed=False,retro=False,support=False,reserve=False,pushed=0.0,max_push=400.0,
                   in_place=False,flank=False,handover=False)
        W.abs_tgt[un.men]=np.nan; W.C.pinned[un.men]=0
        if k in ('ATTACK','SUPPORT','MOVE'):
            line=o.objective if isinstance(o.objective,Polyline) else Polyline(o.objective)
            p=o.params; s=p.get('s',line.length/2)
            # which side of the objective line the battalion comes from: as given, or the side it is on now
            # (so a battle file can draw the line in either direction)
            if 'side' in p: sgn=p['side']
            else:
                _,d0=line.project(np.asarray(mem.get('c',W.unit_centre(un)),float)[None]); sgn=1.0 if d0[0]>=0 else -1.0
            gap=p.get('gap',p.get('behind',0.0)) if k!='ATTACK' else 0.0
            fc=line.point(s,sgn*(E.HALT_M+gap)); h=unit(line.point(s,0)-line.point(s,sgn*E.HALT_M))
            mem.update(line=line,s=s,side=sgn,fire_c=fc,h=h,l=np.array([-h[1],h[0]]),half_n=p.get('frontage',60)/2)
            if k=='ATTACK':
                mem['state']='ADV'
                # a cautious colonel halts and opens fire further out; a bold one closes in (PLACEHOLDER spread)
                mem['halt_m']=E.HALT_M*float(np.clip(1+0.5*(0.5-un.traits.get('aggression',0.5)),0.75,1.25))
                NP=getattr(E,'NATION_PRACTICE',{}).get(mem['spec'].get('nation',''),{})
                if mem.get('formation')=='column' and NP.get('column_halt_m'):
                    # the column means to close: it makes for a point column_halt_m short of the objective
                    mem['halt_m']=NP['column_halt_m']; mem['fire_c']=line.point(s,sgn*NP['column_halt_m'])
                # an objective inside a wood is not fired at from the open: the attackers go in, skirmishers first
                # with formed supports behind them, and the fight is at short range among the trees (woods and
                # built-up ground were fought for in skirmish order by small groups - Waterloo and Ligny examples,
                # thenapoleonicwars.net; Jerome's men going into the Hougoumont wood with skirmishers first,
                # napoleon-series 'Hougoumont'). Distances and the larger skirmish share ASSUMED.
                tp=line.point(s,0.0)
                if int(W.TER.at(W.TER.G,tp[0],tp[1]))==8:
                    mem.update(into_wood=True,halt_m=getattr(E,'WOOD_HALT_M',15.0)); mem['fire_c']=line.point(s,sgn*mem['halt_m'])
                    if not mem.get('skirm_done'): self._skirmishers(W,un,share=getattr(E,'WOOD_SKIRM_SHARE',0.3)); mem['skirm_done']=True
                # storming a post the enemy has just taken (Hougoumont's reserve companies, Gemioncourt, Bossu Wood): the
                # battalion goes straight in to close range and in with the bayonet, without waiting for the men
                # inside to waver first (napoleon-series 'Hougoumont'; De Bas & Wommersom). Distance ASSUMED.
                if p.get('storm'):
                    mem.update(storm=True,halt_m=E.CHARGE_RANGE*0.8,skirm_done=True,storm_post=(line,p.get('post_side',1.0))); mem['fire_c']=line.point(s,sgn*mem['halt_m'])
                if not mem.get('skirm_done'): self._skirmishers(W,un); mem['skirm_done']=True
            else:
                mem.update(state='ADV',retro=True,support=True,ordered_support=True)
        elif k in ('HOLD','REINFORCE'):
            seg=o.objective if isinstance(o.objective,Polyline) else Polyline(o.objective)
            if k=='HOLD': seg=self._snap_to_cover(W,un,seg,T)
            m=self._fit_men(W,un); sgn=-1.0 if float(mem['h']@seg.normal(seg.length/2))>0 else 1.0   # our side = behind the way we face
            if 'side' in o.params: sgn=float(o.params['side'])     # a post taken from the enemy is held from its inside
            if o.params.get('inner') is not None: mem['inner']=o.params['inner']
            ranks=o.params.get('ranks',2) if k=='HOLD' else 4
            # a wall is manned file by file at the usual spacing: men beyond what the wall's length takes stand back
            # as a reserve inside (a farm's garrison - the rest in the yard and buildings), not packed onto the wall
            mall=m
            if k=='HOLD':
                fmax=max(1,int(seg.length/E.FILE_SPACING)+1)
                if len(m)>ranks*fmax:
                    dist_=np.abs(seg.project(W.pos[m])[1]); keep=np.argsort(dist_)[:ranks*fmax]
                    res=np.setdiff1d(m,m[keep]); m=m[keep]
                    rr=W.rng
                    W.abs_tgt[res]=seg.point(rr.uniform(0,seg.length,len(res)),sgn*rr.uniform(8.0,16.0,len(res)))
                    mem['reserve_men']=res
            files=int(math.ceil(len(m)/ranks))
            ss=np.linspace(min(1.0,seg.length/2),max(seg.length-1.0,seg.length/2),files)
            ds=([sgn*1.3,-sgn*0.2][:ranks] if ranks<=2 else [sgn*(1.3-0.9*r) for r in range(ranks)]) if k=='HOLD' else [sgn*(2.0+0.9*r) for r in range(4)]
            tg=np.concatenate([seg.point(ss,d) for d in ds])[:len(m)]
            o_=np.argsort(seg.project(W.pos[m])[0]+0.01*np.arange(len(m)))
            rank_of=np.repeat(np.arange(ranks),files)[:len(m)]; srt=np.lexsort((np.tile(np.arange(files),ranks)[:len(m)],rank_of))
            W.abs_tgt[m[o_]]=tg[srt] if len(srt)==len(m) else tg
            m=mall
            nrm=-sgn*seg.normal(seg.length/2); h=unit(nrm)
            # a line held along walls that turn through a right angle or more (two or three sides of a farm or
            # enclosure) faces every way: an all-round defence
            P_=np.asarray(seg.P if hasattr(seg,'P') else o.objective,float); turn=0.0
            if len(P_)>=3:
                dv=np.diff(P_,axis=0); a_=np.arctan2(dv[:,1],dv[:,0]); turn=float(np.abs((np.diff(a_)+np.pi)%(2*np.pi)-np.pi).sum())
            mem['all_round']=turn>=math.radians(80)
            mem.update(state='HOLD',feature=seg,side=sgn,h=h,l=np.array([-h[1],h[0]]),c=seg.point(seg.length/2),
                       held=(k=='HOLD'),fire_c=seg.point(seg.length/2),line=seg,s=seg.length/2,half_n=seg.length/2)
        elif k=='WITHDRAW':
            # "about face, forward march": the men go back as they stand, keeping their places in the line
            m=self._fit_men(W,un)
            if len(m):
                c0=np.median(W.pos[m],0); d0=W.pos[m]-c0
                W.slotx[m]=(d0@mem['l']).astype(W.slotx.dtype); W.sloty[m]=(d0@mem['h']).astype(W.sloty.dtype); W.ydep[m]=0
                mem['c']=c0
            mem.update(state='RETIRE',ret_to=self.reserve_point(W,un))
        elif k=='REFUSE_FLANK':
            mem['refuse_side']=o.params.get('side',1.0)
            if mem.get('state')=='HOLD': self._refuse_in_feature(W,un)
            else: mem['refuse']=(mem['refuse_side'],math.radians(50))
            mem['task']='HOLD' if mem.get('feature') is not None else mem.get('task')
    def _snap_to_cover(self,W,un,seg,T):
        """a line to hold drawn on open ground near a wall, fence, hedge or bank: the battalion takes post along the
        cover instead, if it lies within 40 m and is clearly better (Fredericksburg: behind the stone wall of the sunken
        road; Hardee: take advantage of the ground)"""
        from battlesim.core.terrain import MAN_H
        if getattr(seg,'_snapped',False): return seg
        P=np.asarray(seg.P,float)
        sm=np.linspace(0,seg.length,15); pts=np.array([seg.point(x,0.0) for x in sm]).reshape(-1,2)
        mid=seg.length/2; nrm=seg.normal(mid); f=nrm if float(nrm@un.mem['h'])>=0 else -nrm      # f: towards the enemy
        offs=np.arange(-40.0,40.01,0.25)
        # the two ranks stand 1.3 m behind and 0.2 m in front of the line held (see the HOLD layout): judge both
        ex=0
        for dr in (-1.9,0.2):                       # rear rank judged 0.6 m further back: a margin, so men who shuffle stay covered
            Q=(pts[None,:,:]+(offs[:,None,None]+dr)*f[None,None,:]).reshape(-1,2)
            cf=W.TER.cover_map(Q,f,MAN_H[0]); vf=np.maximum(W.TER.visibility_map(Q,f,MAN_H[0]),REVEAL_VIS)
            ex=ex+(cf*vf).reshape(len(offs),len(pts)).mean(1)/2
        ex=ex+0.003*np.abs(offs)
        k0=int(np.argmin(np.abs(offs))); kb=int(np.argmin(ex))
        if ex[k0]-ex[kb]<0.25: return seg
        new=Polyline(P+f*offs[kb]); new._snapped=True
        W.Cmd.log.append((T,f'{un.name} takes post along the cover {abs(offs[kb]):.0f} m {"forward" if offs[kb]>0 else "back"} of its line'))
        return new
    def _skirmishers(self,W,un,share=None):
        E=self.E; m=self._fit_men(W,un); fr=m[np.abs(W.sloty[m])<0.1]
        if len(fr)==0 or (share or 0)>0.2: fr=m
        ns=max(6,int((E.SKIRM_SHARE if share is None else share)*len(un.men))); pick=fr[np.linspace(0,len(fr)-1,min(ns,len(fr))).astype(int)]
        W.skirm[pick]=True; hw=max(10.0,len(m)/E.RANKS*E.FILE_SPACING/2)
        W.skx[pick]=(np.linspace(-hw,hw,len(pick))+W.rng.normal(0,3,len(pick))).astype(np.float32)
    def _refuse_in_feature(self,W,un):
        """the end companies leave the road and form a line bent back behind it, facing the flank"""
        mem=un.mem; seg=mem['feature']; m=self._fit_men(W,un); sgn=mem['side']; rs=mem['refuse_side']
        s,_=seg.project(W.pos[m]); along=s if rs>0 else seg.length-s
        piv=0.65*seg.length; b=along>piv
        if not b.any(): return
        sp=piv if rs>0 else seg.length-piv; P=seg.point(sp,sgn*1.0); t=seg.tangent(sp)*rs; n=seg.normal(sp)*sgn
        d0=along[b]-piv; th=math.radians(60)
        W.abs_tgt[m[b]]=(P[None]+np.outer(d0*math.cos(th),t)+np.outer(d0*math.sin(th)+W.jit[m[b],1]*0.3,n)).astype(np.float32)
        W.C.pinned[m[b]]=0; mem['refused_t']=W.T
    # ================================================================== places
    def reserve_point(self,W,un):
        """back behind the ridge out of the enemy's sight, clear of ground others are crossing"""
        mem=un.mem; h=mem['h']; l=mem['l']; c=W.unit_centre(un); pos=W.pos
        from battlesim.sim.perception import known
        kc=[cn['pos'] for cn in known(un,W.T,max_age=300.0).values()]
        busy=[(r.mem.get('c',c),r.mem.get('fire_c',c)) for r in W.regs if r is not un and r.side==un.side and r.mem.get('state') in ('WAIT','ADV','FIRE') and not r.mem.get('reserve')]
        x0,y0,x1,y1=W.bounds
        def clear(p):
            for a,b in busy:
                ab=b-a; t=np.clip((p-a)@ab/max(ab@ab,1e-6),0,1)
                if np.linalg.norm(p-(a+ab*t))<70: return False
            return x0+30<p[0]<x1-30 and y0+30<p[1]<y1-30
        best=None
        for k in range(150,425,25):
            for lat in (0,60,-60,120,-120):
                p=c-h*k+l*lat
                if not clear(p): continue
                hid=True
                if kc:
                    ec=np.array(kc)[int(np.argmin([np.hypot(*(q-p)) for q in kc]))]; hid=bool(W.TER.los(p[None],ec[None],1.6,1.5,n=30)[0][0])
                if hid: return p
                if best is None: best=p
        return best if best is not None else c-h*200
    def rally_point(self,W,un):
        mem=un.mem; fm=un.men[W.fit(un.men)]; c=np.median(W.pos[fm],0) if len(fm) else mem['c']
        from battlesim.sim.perception import known
        kc=[cn['pos'] for cn in known(un,W.T,max_age=300.0).values()]
        if not kc: return c-mem['h']*60
        ec=np.array(kc)[int(np.argmin([np.hypot(*(q-c)) for q in kc]))]
        for k in range(20,160,20):
            p=c-mem['h']*k
            if W.TER.los(p[None],ec[None],1.6,1.5,n=30)[0][0]: return p
        return c-mem['h']*140
    # ================================================================== helpers
    def ahead_y(self,W,un,Y):
        """nearest friendly line clearly in front (>15 m ahead, covering >=40% of our frontage); abreast neighbours,
        units falling back, reserves and the unit we are relieving do not count"""
        mem=un.mem; skip=[r.rid for r in W.regs if r.side==un.side and (r.mem.get('state') in ('ROUT','RETIRE','RALLY') or r.mem.get('reserve') or r is un)]
        ok=W.alive&(W.cond<INCAP)&(W.side==un.side)&(W.role==PRIVATE)&~W.skirm&~np.isin(W.reg,skip)
        o=np.nonzero(ok)[0]
        if len(o)==0: return None
        rel=W.pos[o]-mem['c']; x=rel@mem['l']; y=rel@mem['h']; half=mem.get('half_n',40)
        k=(np.abs(x)<half)&(y>15)&(y<Y)
        if k.sum()<8: return None
        cover=len(np.unique(np.clip(((x[k]+half)/(2*half)*10).astype(int),0,9)))
        return float(np.percentile(y[k],10)) if cover>=4 else None
    def find_slot(self,W,un,alive_n):
        E=self.E; mem=un.mem; line=mem['line']; s0,d0=line.project(mem['c'][None]); s0=s0[0]; d0=d0[0]
        half=max(20.0,math.ceil(alive_n/2)*E.FILE_SPACING/2); occ=[]
        rel=W.Cmd.u(un.parent.mem.get('relieving')) if un.parent and un.parent.mem.get('relieving') else None
        for o in W.regs:
            if o is un or o.side!=un.side or o.mem.get('flank') or not o.mem.get('placed'): continue
            if o.mem.get('state') not in ('FIRE','ADV') or (rel is not None and o in rel.children): continue
            if o.parent is not None and un.parent is not None and o.parent.mem.get('relieving')==None and un.parent.mem.get('relieving')==o.parent.id: continue
            so,do=line.project(o.mem['fire_c'][None])
            if abs(do[0]-d0)<70: occ.append((so[0]-o.mem.get('half_n',60),so[0]+o.mem.get('half_n',60)))
        def clash(c): return any(min(c+half,b)-max(c-half,a)>0.3*2*half for a,b in occ)
        mem['half_n']=half
        if not clash(s0): return None
        for k in range(1,60):
            for sg in (1,-1):
                c=s0+sg*k*8
                if 40<c<line.length-20 and not clash(c): return line.point(c,d0)
        return None
    def ground_follow(self,W,un):
        mem=un.mem; m=self._fit_men(W,un); front=m[np.abs(W.sloty[m])<0.1]
        en=np.nonzero(W.alive&(W.side!=un.side)&(W.cond==FIT)&(W.role==PRIVATE))[0]
        if len(front)<3 or len(en)==0: return
        base=mem['c'][None]+np.outer(W.slotx[front],mem['l'])
        _,iq=cKDTree(W.pos[en]).query(base); tgt=W.pos[en[iq]]
        hide=mem.get('support',False); ks=[0,-3,-6,-9,-12] if hide else [0,3,6,9,-3]
        best=np.zeros(len(front)); done=np.zeros(len(front),bool)
        for k in ks:
            p=base+mem['h'][None]*k; blk,_=W.TER.los(p,tgt,self.EYE[PRONE] if hide else self.EYE[KNEEL],1.5,n=24)
            good=blk if hide else ~blk; nw=good&~done; best[nw]=k; done|=good
        o=np.argsort(W.slotx[front]); b=best[o]
        sm=np.array([np.median(b[max(0,i-3):i+4]) for i in range(len(b))])
        W.ydep[m]=np.interp(W.slotx[m],W.slotx[front][o],sm).astype(np.float32)
    def flank_initiative(self,W,un,T):
        """Barlow: a colonel with initiative moves onto the end of the enemy line to fire along it"""
        mem=un.mem; E=self.E
        en=np.nonzero(W.alive&(W.cond==FIT)&(W.side!=un.side)&(W.role==PRIVATE)&~W.captured)[0]
        if len(en)<30: return
        c=mem['c']; d=np.hypot(*(W.pos[en]-c).T); en=en[d<350]
        if len(en)<30: return
        P=W.pos[en]; mu=P.mean(0); U,S_,Vt=np.linalg.svd(P-mu,full_matrices=False); ax=Vt[0]
        if S_[0]<3*S_[1]: return                                  # not a line
        proj=(P-mu)@ax; ends=[mu+ax*proj.min(),mu+ax*proj.max()]
        end=min(ends,key=lambda e: np.hypot(*(e-c))); outward=unit(end-mu)
        nrm=np.array([-ax[1],ax[0]]); nrm=nrm if (c-mu)@nrm>0 else -nrm       # our side of the enemy line
        for back in (40,70,100):
            for off in (25,45):
                p=end+outward*back+nrm*off
                x0,y0,x1,y1=W.bounds
                if not (x0+20<p[0]<x1-20 and y0+20<p[1]<y1-20): continue
                if np.hypot(*(p-c))>400: continue
                samp=en[np.argsort(proj)][::max(1,len(en)//8)]
                blk,_=W.TER.los(np.repeat(p[None],len(samp),0),W.pos[samp],self.EYE[KNEEL],1.0,n=30)
                if (~blk).mean()<0.6: continue
                if any(np.hypot(*(r.mem.get('c',p)-p))<50 for r in W.regs if r.side==un.side and r is not un and W.unit_strength(r)>0): continue
                h=-outward; mem.update(fire_c=p,h=h,l=np.array([-h[1],h[0]]),state='ADV',retro=True,flank=True,placed=True)
                W.Cmd.log.append((T,f'{un.name}: moves onto the enemy flank')); W.on_sound('shout',*W.unit_centre(un),reg=un.rid,sub='orders')
                return
    def enemy_close(self,W,un,R):
        """can the battalion see enemy men within R metres of its centre? (front-rank eye height, through crops/smoke)"""
        c=un.mem.get('c'); m=self._fit_men(W,un)
        if c is None or len(m)==0: return False
        en=np.nonzero(W.alive&(W.cond==FIT)&(W.side!=un.side)&~W.captured)[0]
        if len(en)==0: return False
        d=np.hypot(*(W.pos[en]-c).T); en=en[d<R+40]
        if len(en)==0: return False
        obs=m[::max(1,len(m)//12)]; tg=en[::max(1,len(en)//12)]
        A=np.repeat(W.pos[obs],len(tg),0); B=np.tile(W.pos[tg],(len(obs),1))
        ok=np.hypot(*(A-B).T)<R
        if not ok.any(): return False
        th=np.where(W.arm[np.tile(tg,len(obs))]==1,2.2,1.5)[ok] if hasattr(W,'arm') else 1.5
        blk,tr=W.TER.los(A[ok],B[ok],1.6,th,n=20,vis_range=W.ENV.vis_range)
        return bool(((~blk)&(tr*W.ENV.sight_transmission(A[ok],B[ok])>0.2)).any())
    def _enemy_line_in_front(self,W,un,m,R):
        """distance to the nearest formed enemy line (its front rank, where its ranks stand - not skirmishers or men
        walking back to their places) that our front rank can make out within R m ahead; None if none"""
        mem=un.mem; pos=W.pos
        # our own front rank, standing in its place (not skirmishers out ahead or men still walking back to the line)
        sp=mem['c'][None]+np.outer(W.slotx[m],mem['l'])+np.outer(W.sloty[m]+W.ydep[m],mem['h'])
        inpl=np.hypot(*(pos[m]-sp).T)<6.0
        fr=m[(np.abs(W.sloty[m])<0.1)&~W.skirm[m]&inpl]
        if len(fr)==0: fr=m[~W.skirm[m]&inpl]
        if len(fr)==0: return None
        fr=fr[::max(1,len(fr)//12)]
        P=[]
        for o in W.regs:
            if o.side==un.side or o.mem.get('arm')=='cavalry' or o.mem.get('state') in ('ROUT','RALLY',None): continue
            om=o.men[W.ranks(o.men)]; om=om[(np.abs(W.sloty[om])<0.1)&~W.skirm[om]]
            osp=o.mem['c'][None]+np.outer(W.slotx[om],o.mem['l'])+np.outer(W.sloty[om]+W.ydep[om],o.mem['h'])
            om=om[np.hypot(*(pos[om]-osp).T)<6.0]
            if len(om)<5: continue
            om=om[::max(1,len(om)//20)]
            P.append(o.mem['c'][None]+np.outer(W.slotx[om],o.mem['l'])+np.outer(W.sloty[om]+W.ydep[om],o.mem['h']))
        if not P or len(fr)==0: return None
        P=np.concatenate(P)
        dq,iq=cKDTree(P).query(pos[fr],distance_upper_bound=R); ok=np.isfinite(dq)
        if not ok.any(): return None
        a=pos[fr[ok]]; b=P[iq[ok]]; ahead=((b-a)@mem['h'])>0
        if not ahead.any(): return None
        a=a[ahead]; b=b[ahead]; d=dq[ok][ahead]
        # close in, a line is made out through smoke by its flashes and the noise of its volleys: a low threshold
        blk,tr=W.TER.los(a,b,1.6,1.0,n=24,vis_range=W.ENV.vis_range)
        vis=(~blk)&(tr*W.ENV.sight_transmission(a,b)>0.05)
        if vis.sum()<max(2,0.2*len(fr)) and not (mem.get('supp',0)>0.05 and float(np.linalg.norm(mem.get('inc',np.zeros(2))))>5):
            return None
        return float(np.median(d[vis])) if vis.any() else float(np.median(d))
    def _disorder(self,W,un,m,st,T):
        """crossing hedges, fences, walls, woods or mud breaks up the ranks; once clear, and if not under fire, the
        colonel halts to dress them (O.R. vol 11: 'I halted the lines, dressed them'; NC regimental histories: ranks
        broken in getting across were soon in order on the farther side)"""
        mem=un.mem; dt=8*W.DT
        if len(m)==0: return
        d=W.TER.at(W.TER.DIS,W.pos[m,0],W.pos[m,1]); rough=float(np.clip(d-0.3,0,None).mean())
        moving=st in ('ADV','GIVE','RETIRE') and T>=mem.get('dress_until',-1)
        dis=mem.get('disorder',0.0)
        dis=dis+rough*dt*0.4 if moving else dis*math.exp(-dt/(8.0 if T<mem.get('dress_until',-1) else 40.0))
        mem['disorder']=float(min(dis,1.0))
        if st=='ADV' and dis>0.35 and rough<0.02 and mem.get('supp',0)<0.02 and T>=mem.get('dress_until',-1):
            from battlesim.sim.perception import known
            close=any(np.hypot(*(c['pos']-mem['c']))<150 for c in known(un,T,30.0).values())
            if not close:
                mem['dress_until']=T+W.rng.uniform(8,20)*(1.3-0.6*un.traits.get('competence',0.5))
                W.Cmd.log.append((T,f'{un.name} halts to dress its ranks'))
    def _fire_dir(self,un):
        """direction the fire comes from (towards the enemy): the incoming fire if there has been any, else the front"""
        inc=un.mem.get('inc'); h=un.mem['h']
        if inc is not None and np.linalg.norm(inc)>5: return inc/np.linalg.norm(inc)
        return h
    def _seek_cover(self,W,un,m):
        """men halted under fire edge to the best cover within a few steps of their place - behind a wall, a fence, a
        bank, a tree - judged against where the fire is coming from; further when the battalion wavers. A wall has room
        for so many men; the rest stay where they are. (Hardee: skirmishers take advantage of any cover; Gettysburg,
        1 July: men sought cover in the railroad cut; a line paused at a fence and fired)"""
        from battlesim.core.terrain import MAN_H
        mem=un.mem
        if len(m)==0: return
        if mem.get('supp',0)<0.02 or mem.get('formation') in ('square','rally'):
            W.covoff[m]*=0.5; return
        r=2.5+5.0*(mem.get('cohesion_state',0)>=2)
        thr=self._fire_dir(un); mh=MAN_H[0]
        base=W.pos[m]-W.covoff[m]
        ang=np.linspace(0,2*np.pi,12,endpoint=False); dirs=np.stack([np.cos(ang),np.sin(ang)],1)
        offs=[np.zeros(2)]+[v*rr for rr in (0.8,1.6,r) for v in dirs]
        fl=REVEAL_VIS if mem.get('state') in ('FIRE','GIVE','HOLD') else 0.1
        ev=lambda P: W.TER.cover_map(P,thr,mh)*np.maximum(W.TER.visibility_map(P,thr,mh),fl)
        best=np.zeros((len(m),2)); bs=ev(base)
        here=ev(W.pos[m])
        for o in offs[1:]:
            P=base+o; sc=ev(P)+0.03*np.hypot(*o)
            sp=W.TER.at(W.TER.SPD,P[:,0],P[:,1])
            b=(sc<bs-0.15)&(sp>0)
            best[b]=o; bs=np.where(b,sc,bs)
        # room behind cover: one man to 0.7 m; the men who gain most get there first
        gain=here-bs; order=np.argsort(-gain); taken=set(); out=np.zeros((len(m),2),np.float32)
        for k in order:
            if not best[k].any(): continue
            cell=tuple(np.floor((base[k]+best[k])/0.7).astype(int))
            if cell in taken: continue
            taken.add(cell); out[k]=best[k]
        W.covoff[m]=out
    def _wait_cover(self,W,un,m,T):
        """a battalion standing still: under musketry it edges to cover close by; under artillery fire with no enemy
        foot close, it goes back behind the crest out of the gunners' sight (Wellington had his infantry move to the
        reverse slope and lie down - Waterloo)"""
        mem=un.mem; h=mem['h']; c=mem['c']
        if mem.get('shift_to') is not None: return
        guns=[g for g in getattr(getattr(W,'art',None),'g',[]) if g['side']!=un.side and g['state']=='ok']
        en=np.nonzero(W.alive&(W.side!=un.side)&(W.cond==FIT)&(W.arm==0)&(W.role==PRIVATE))[0]
        foot_near=len(en) and float(np.hypot(*(W.pos[en]-c).T).min())<300
        if guns and not foot_near and mem.get('supp',0)>0.0:
            G=np.array([g['pos'] for g in guns]); hw=max(8.0,len(m)/2*self.E.FILE_SPACING/2); l=mem['l']
            def seen(off):
                # men lying down here: does any gun see them over the crest or through the crops?
                P=c[None]+np.outer(np.linspace(-hw,hw,9),l)+h*off
                A=np.repeat(G,len(P),0); B=np.tile(P,(len(G),1))
                blk,tr=W.TER.los(A,B,1.3,0.35,n=30); v=np.where(blk,0.0,tr).reshape(len(G),len(P)).max(0)
                return float((v>0.15).mean())
            s0=seen(0.0)
            if s0>0.5:
                for off in np.arange(-10.0,-81.0,-5.0):
                    if seen(off)<0.2:
                        mem['shift_to']=c+h*off
                        mem['lying']=True
                        W.Cmd.log.append((T,f'{un.name} goes back {abs(off):.0f} m out of the guns\' sight (behind the crest or into the crops) and lies down')); return
            return
        if mem.get('supp',0)>0.02:
            sc=self._cover_line(W,un,m,T,fwd=10.0,back=40.0)
            if sc is not None:
                mem['shift_to']=c+h*sc
                W.Cmd.log.append((T,f'{un.name} moves {abs(sc):.0f} m {"forward" if sc>0 else "back"} to better cover'))
    def _cover_line(self,W,un,m,T,fwd=30.0,back=20.0,min_gain=0.25,why=''):
        """ideal cover pulls a whole battalion: is there a line within reach - a wall, fence, hedge, bank or the
        crest of a rise - where its front rank would stand much better covered against the fire than where it is?
        Returns the offset along its front (m, + towards the enemy) or None. Won't go within 50 m of the enemy line."""
        from battlesim.core.terrain import MAN_H
        mem=un.mem; h=mem['h']; l=mem['l']; c=mem['c']; E=self.E
        thr=self._fire_dir(un)
        hw=max(8.0,len(m)/max(E.RANKS if hasattr(E,'RANKS') else 2,1)*E.FILE_SPACING/2)
        xs=np.linspace(-hw,hw,15)
        en=np.nonzero(W.alive&(W.side!=un.side)&(W.cond==FIT)&(W.arm==0)&(W.role==PRIVATE)&~W.captured)[0]
        lim=fwd
        if len(en):
            y=(W.pos[en]-c)@h; x=(W.pos[en]-c)@l; ahead=y[(y>0)&(np.abs(x)<hw+60)]
            if len(ahead): lim=min(fwd,float(np.percentile(ahead,10))-50.0)
        ss=np.arange(-back,max(lim,0)+0.01,0.5)
        if len(ss)==0: return None
        # every rank must fit in behind the cover, not only the front rank
        nr=int(E.RANKS_BY_NATION.get(mem['spec'].get('nation','british'),2)) if hasattr(E,'RANKS_BY_NATION') else int(getattr(E,'RANKS',2))
        ex=0
        floor=REVEAL_VIS if mem.get('state') in ('FIRE','ADV','HOLD') else 0.1   # firing men give themselves away
        for r_ in range(nr):
            mg=0.6 if r_==nr-1 else 0.0                  # the same margin for the last rank
            P=(c[None,None,:]+xs[None,:,None]*l[None,None,:]+(ss[:,None,None]-r_*E.RANK_GAP-mg)*h[None,None,:]).reshape(-1,2)
            cf=W.TER.cover_map(P,thr,MAN_H[0])
            vf=np.maximum(W.TER.visibility_map(P,thr,MAN_H[0]),floor)       # a hedge or crops hide what they do not stop
            ex=ex+(cf*vf).reshape(len(ss),len(xs)).mean(1)/nr
        # a spot is only as good as the spot a pace short of it: men never stand exactly on their mark
        sh=2; exr=np.maximum(ex,np.r_[np.full(sh,ex[0]),ex[:-sh]]) if len(ex)>sh else ex
        ex=exr
        k0=int(np.argmin(np.abs(ss))); score=ex+0.004*np.abs(ss)
        kb=int(np.argmin(score))
        if ex[k0]-ex[kb]<min_gain or abs(ss[kb])<1.0: return None
        return float(ss[kb])
    def _cohesion_effects(self,W,un,m,st,cs,T):
        """what a battalion's state of mind does to what it is doing (states in sim/human.py)"""
        mem=un.mem; E=self.E; H=W.human.H
        if mem.get('formation') in ('square','rally'): return st                 # a square stands or breaks
        # so does a garrison holding a farm's walls all round: there is no giving ground a few paces behind a wall -
        # the post is held or it falls (La Haye Sainte held about five hours until its ammunition was gone; Hougoumont
        # nine hours - historynewsnetwork/Simms; warfarehistorynetwork)
        if mem.get('all_round') and st=='HOLD': return st
        under=mem.get('supp',0.0)>0.03
        if st=='ADV' and cs>=2 and under and not mem.get('retro'):
            mem.update(state='FIRE',fire_c=mem['c'].copy(),placed=True,t_state=T,quiet=0.0)
            W.Cmd.log.append((T,f'{un.name}: the advance stalls; it halts and fires')); return 'FIRE'
        if st in ('FIRE','HOLD','ADV','WAIT') and cs==3 and not mem.get('support'):
            mem.update(state='GIVE',t_state=T,given=0.0,prev_state=st); W.C.pinned[un.men]=0; W.abs_tgt[un.men]=np.nan
            W.Cmd.log.append((T,f'{un.name} gives ground')); return 'GIVE'
        if st=='GIVE':
            if cs<=2 and T-mem['t_state']>10:
                mem.update(state='FIRE',fire_c=mem['c'].copy(),placed=True,t_state=T,quiet=0.0)
                W.Cmd.log.append((T,f'{un.name} halts and fires again')); return 'FIRE'
            if mem.get('given',0)>H['give_max']:
                # a capable colonel turns it into an orderly withdrawal; otherwise it goes to pieces
                if W.rng.random()<un.traits.get('competence',0.5):
                    mem.update(state='RETIRE',t_state=T,ret_to=self.reserve_point(W,un),fellback=True)
                    W.Cmd.log.append((T,f'{un.name} withdraws in order'))
                    return 'RETIRE'
                mem.update(state='ROUT',t_state=T); W.Cmd.log.append((T,f'{un.name} breaks')); W.on_sound('shout',*W.unit_centre(un),reg=un.rid,sub='panic')
                return 'ROUT'
        return st
    # ================================================================== per step
    def step(self,W,T):
        E=self.E; pos=W.pos; DT=W.DT; sn=W.step_n
        up=W.alive&(W.cond<=WALKW)
        for un in W.regs:
            mem=un.mem; st=mem.setdefault('state','WAIT')
            m=self._fit_men(W,un)
            if len(m)==0: continue
            lost=1-float(W.fit(un.men).mean()); mc=float(W.morale[m].mean()); cs=mem.get('cohesion_state',0)
            W.backstep[un.men]=(st=='GIVE')
            mem['inc']=mem.get('inc',np.zeros(2))*math.exp(-DT/30)
            if W.skirm[un.men].any() and (st not in ('ADV','WAIT','HOLD') or (st!='HOLD' and mem.get('formation')!='line')): W.skirm[un.men]=False
            if st=='HOLD' and sn%32==(un.rid*3)%32 and mem.get('arm')=='infantry' and not mem.get('support'):
                # a regiment holding a wall, road or bank keeps skirmishers out in front until the enemy's main line
                # comes on: at Fredericksburg the gunners on Marye's Heights 'looking over the stone wall ... saw our
                # skirmishers' falling back before the attack (Washington Artillery narrative, hathi.library.illinois.edu).
                # Distances as for the attack (SKIRM_AHEAD); PLACEHOLDER
                en=np.nonzero(W.alive&(W.cond==FIT)&(W.side!=un.side)&(W.role==PRIVATE)&~W.skirm&~W.captured&(W.arm==0))[0]
                if len(en):
                    rel=W.pos[en]-mem['c']; ahead=rel@mem['h']; lat=np.abs(rel@mem['l'])
                    dd=ahead[(ahead>0)&(lat<300)]; dmin=float(dd.min()) if len(dd) else 1e9
                    have=W.skirm[un.men].any(); close=max(E.HOLD_FIRE_M,E.HALT_M)+E.SKIRM_AHEAD+40.0
                    if not have and close<dmin<getattr(E,'SKIRM_DEF_FAR',900.0) and not mem.get('skirm_def_done'):
                        self._skirmishers(W,un); mem['skirm_def_done']=True; W.Cmd.log.append((T,f'{un.name} sends its skirmishers out'))
                    elif have and dmin<=close:
                        W.skirm[un.men]=False; W.Cmd.log.append((T,f'{un.name}: skirmishers fall back on the line'))
            if mem.get('arm')=='artillery' or mem.get('staged'): continue   # batteries: sim/artillery.py; not yet arrived
            if getattr(self,'skip',None) and self.skip(un): continue
            if st=='WAIT':
                # a line waiting for the enemy covers itself with a screen of skirmishers (its light or flank companies)
                # that falls back on the line when the enemy's main body comes close (Oman, via Muir: the skirmishers
                # screened the line; the attackers do the same). Distances as for the attack (SKIRM_AHEAD); PLACEHOLDER
                if sn%32==(un.rid*3)%32 and mem.get('formation')=='line' and mem.get('arm')=='infantry' and not mem.get('support'):
                    far=self._enemy_line_in_front(W,un,m,getattr(E,'SKIRM_DEF_FAR',900.0))
                    close=self._enemy_line_in_front(W,un,m,max(E.HOLD_FIRE_M,E.HALT_M)+E.SKIRM_AHEAD+40.0)
                    have=W.skirm[un.men].any()
                    if not have and far is not None and close is None and not mem.get('skirm_def_done'):
                        self._skirmishers(W,un); mem['skirm_def_done']=True; W.Cmd.log.append((T,f'{un.name} sends its skirmishers out'))
                    elif have and close is not None:
                        W.skirm[un.men]=False; W.Cmd.log.append((T,f'{un.name}: skirmishers fall back on the line'))
                # no orders yet: the battalion stands in its ranks where it is, and defends itself when an enemy it can
                # see comes within musket range (it does not need an order to do that)
                if sn%16==(un.rid*5)%16 and self.enemy_close(W,un,E.HOLD_FIRE_M):
                    mem.update(state='FIRE',fire_c=mem['c'].copy(),placed=True,t_state=T,quiet=0.0)
                    NP=getattr(E,'NATION_PRACTICE',{}).get(mem['spec'].get('nation',''),{})
                    if NP.get('volley_m') and mem.get('formation') in ('line',) and not mem.get('volley_done'):
                        mem.update(held=True,hold_m=NP['volley_m'],volley_doctrine=True)
                        W.Cmd.log.append((T,f'{un.name}: makes ready, holds its fire'))
                    else: W.Cmd.log.append((T,f'{un.name}: stands and fires without orders'))
                if sn%160==(un.rid*7)%160 and mem.get('formation') not in ('square','rally','column') and mem.get('arm')!='cavalry':
                    self._wait_cover(W,un,m,T)
                if mem.get('shift_to') is not None:
                    to=mem['shift_to']-mem['c']; dd=float(np.hypot(*to))
                    if dd<0.5: mem['shift_to']=None
                    else: mem['c']=mem['c']+to/dd*min(dd,0.9*W.DT)
                self._move(W,un,m,'WAIT',mc,lost,T); continue
            # -- state of mind: a wavering battalion stops its advance; one falling back gives ground facing the enemy
            if sn%8==2 and mem.get('arm')!='cavalry':
                st=self._cohesion_effects(W,un,m,st,cs,T)
            # -- formation upkeep
            if sn%160==(un.rid*7)%160 and st in ('ADV','FIRE','CHARGE') and mem.get('formation') not in ('square','rally','rear_about'):
                want='line'
                if st=='ADV' and mem.get('task') in ('ATTACK','SUPPORT','MOVE') and not mem.get('flank'):
                    far=np.hypot(*(mem['c']-mem['fire_c']))>E.DEPLOY_DISTANCE
                    en=np.nonzero(W.alive&(W.side!=un.side)&(W.cond==FIT)&(W.role==PRIVATE))[0]
                    near=len(en) and cKDTree(pos[en]).query(mem['c'])[0]<450
                    want='column' if far and not near else 'line'
                    # French practice: the attack went in in column and tried to deploy only when it halted under fire
                    # (Oman, Wellington's Army ch. IV: 'when they were already under fire and heavily engaged')
                    if getattr(E,'NATION_PRACTICE',{}).get(mem['spec'].get('nation',''),{}).get('attack_in_column') and mem.get('formation')=='column':
                        want='column'
                self.reform(W,un,want)
            if sn%240==(un.rid*11)%240 and st=='FIRE' and not mem.get('attack_x'): self.ground_follow(W,un)
            if sn%8==5 and mem.get('arm')!='cavalry': self._disorder(W,un,m,st,T)
            if sn%80==(un.rid*13)%80 and st in ('FIRE','WAIT','GIVE') and mem.get('arm')!='cavalry': self._seek_cover(W,un,m)
            if st!='FIRE': W.ydep[un.men]*=0.98
            # -- fire from the side
            inc=mem['inc']
            if sn%16==5 and np.linalg.norm(inc)>15:
                u=inc/np.linalg.norm(inc); ang=math.degrees(math.acos(np.clip(u@mem['h'],-1,1)))
                sd=1.0 if u@mem['l']>0 else -1.0
                if st=='FIRE':
                    if ang>45: mem['refuse']=(sd,math.radians(min(ang-20,70)))
                    else: mem.pop('refuse',None)
                if st=='HOLD': mem['enfilade']=sd if ang>45 else None
            # -- contagion: a regiment holding a road sees its neighbour going back under fire
            #    (with company leaders on, sim/leaders.py does this: the colonel asks, or a shaken battalion conforms)
            if getattr(W,'leaders',None) is None and st=='HOLD' and sn%80==(un.rid*3)%80 and un.parent is not None and np.linalg.norm(inc)>5:
                for nb in un.parent.children:
                    if nb is un: continue
                    if nb.mem.get('state') in ('RETIRE','ROUT') and T-nb.mem.get('t_state',-1e9)<120:
                        if np.hypot(*(W.unit_centre(nb)-mem['c']))<300 and W.rng.random()<0.25*(1-un.traits['competence']*0.6):
                            mem.update(state='RETIRE',t_state=T,ret_to=self.reserve_point(W,un)); W.C.pinned[un.men]=0; W.abs_tgt[un.men]=np.nan
                            W.Cmd.log.append((T,f'{un.name} follows {nb.name} back'))
                            break
            # -- a battalion sent to retake a post that finds it empty (the enemy has not got in yet, or has gone) goes in
            #    and holds it rather than charging the enemy standing outside it (ASSUMED: within 40 m, nobody inside)
            if mem.get('storm_post') is not None and sn%16==11 and st in ('ADV','FIRE'):
                pl,ps_=mem['storm_post']; P_=np.asarray(pl.P if hasattr(pl,'P') else pl,float)
                lo_=P_.min(0)-5.0; hi_=P_.max(0)+5.0
                if float(np.hypot(*(np.asarray(mem['c'],float)-P_.mean(0))))<40.0+float(np.hypot(*(hi_-lo_)))/2:
                    en_=np.nonzero(W.alive&(W.side!=un.side)&(W.cond==FIT)&~W.captured)[0]
                    inside=((pos[en_]>=lo_)&(pos[en_]<=hi_)).all(1).sum() if len(en_) else 0
                    if inside<5:
                        from battlesim.command.hierarchy import Order
                        mem.pop('storm',None); mem['storm_post']=None
                        self.assign(W,un,Order('HOLD',un.id,'',pl,params=dict(side=ps_,ranks=2)),T)
                        mem['took_t']=T
                        if not hasattr(W,'post_events'): W.post_events=[]
                        W.post_events.append((round(T,1),int(un.side),un.name))
                        W.Cmd.log.append((T,f'{un.name} goes into the post it was sent to retake')); continue
            # -- charge: only a steady battalion, and only at an enemy it can see wavering or giving ground close in front
            doct=mem.get('volley_doctrine') and T-mem.get('volley_t',-1e9)<=20          # the charge that follows the volley
            # (two charges for an ordinary attack; assaults on a post, or on a line whose fire has died, may go in up to
            #  four times - Hougoumont saw assault after assault; the number ASSUMED)
            if sn%16==9 and st in ('FIRE','WAIT') and not mem.get('support') and mem.get('charges',0)<4 and (cs==0 or (doct and cs<=1)) and lost<0.35 \
               and mem.get('formation') not in ('square','rally','rear_about') and mem.get('arm')!='cavalry':
                # foot charge foot: nobody leaves a square or runs at horsemen with the bayonet
                en=np.nonzero(up&(W.side!=un.side)&(W.cond==FIT)&(W.role==PRIVATE)&~W.captured&(W.arm==0)&~W.skirm)[0]
                if len(en):
                    rel=pos[en]-mem['c']; y=rel@mem['h']; x=rel@mem['l']; hn=mem.get('half_n',60)
                    k=(y>0)&(y<E.CHARGE_RANGE)&(np.abs(x)<hn+20)
                    er=[r for r in np.unique(W.reg[en[k]]) if r>=0]
                    wav=any(W.regs[r].mem.get('cohesion_state',0)>=2 for r in er)
                    NP=getattr(E,'NATION_PRACTICE',{}).get(mem['spec'].get('nation',''),{})
                    cav_=NP.get('charge_after_volley'); after_volley=bool(cav_ and mem.get('volley_doctrine') and cav_[0]<=T-mem.get('volley_t',-1e9)<=cav_[1])
                    storm=bool(mem.get('storm'))
                    # a battalion sent against a farm or walled post does not stand firing at its loopholes for ever:
                    # after a while it goes in at the walls and gates with the bayonet, and goes in again later if
                    # thrown back (Hougoumont: assault after assault through the day, Legros' men forcing the north
                    # gate; La Haye Sainte's barn - napoleon-series, Wikipedia). Whether the rush carries is the
                    # bayonet decision below: a garrison with cartridges and its nerve throws it back. 5 min ASSUMED.
                    if not storm and mem.get('task')=='ATTACK' and st=='FIRE' and T-mem.get('t_state',T)>getattr(E,'POST_ASSAULT_S',300.0):
                        storm=any(W.regs[r].mem.get('all_round') and W.regs[r].mem.get('state')=='HOLD' for r in er)
                    # the enemy in front has stopped firing (out of cartridges): the attackers see the fire die away
                    # and go in (La Haye Sainte about 18:30 - erenow/Barbero, Wikipedia). 60 s ASSUMED.
                    lf_=getattr(W,'last_fire_t',None)
                    def _dead_fire(r):
                        fm_=W.regs[r].men[W.fit(W.regs[r].men)]
                        if len(fm_)==0: return True
                        # a few men still firing the odd round they found do not keep the fire up (10% ASSUMED)
                        return float(((T-lf_[fm_])<60.0).mean())<0.1 and float((W.ammo[fm_]<=0).mean())>=0.5
                    silent=bool(er) and lf_ is not None and all(_dead_fire(r) for r in er)
                    if k.sum()>=10 and (k.sum()<1.3*len(m) or storm) and (wav or after_volley or storm or silent):
                        if (storm or silent or mem.get('charges',0)<2) and self.ahead_y(W,un,float(np.median(y[k])))is None and (after_volley or storm or silent or W.rng.random()<0.25*(0.5+un.traits['aggression'])):
                            mem.update(state='CHARGE',t_state=T,charges=mem.get('charges',0)+1,charge_to=pos[en[k]].mean(0),charge_from=mem['c'].copy(),
                                       contact=None,pursuit=False); mem.pop('refuse',None)
                            W.Cmd.log.append((T,f'{un.name} charges')); W.on_sound('shout',*W.unit_centre(un),reg=un.rid,sub='charge')
            # -- press forward: a bold colonel of a steady battalion that sees the enemy line in front faltering beyond
            #    charging distance closes in to finish it (it will then charge if the enemy is still wavering)
            if sn%32==(un.rid*7)%32 and st=='FIRE' and cs==0 and mem.get('task')=='ATTACK' and not mem.get('support') \
               and mem.get('formation') in ('line','column') and mem.get('arm')!='cavalry' and mem.get('pressed',0)<2:
                from battlesim.sim.perception import known
                for r,cn in known(un,T,10.0,arm='infantry').items():
                    rel=cn['pos']-mem['c']; d=float(np.hypot(*rel))
                    if cn.get('cs') is not None and cn['cs']>=2 and E.CHARGE_RANGE<d<160 and float(rel@mem['h'])>0.7*d \
                       and W.rng.random()<0.5*un.traits.get('aggression',0.5):
                        mem.update(state='ADV',retro=True,placed=True,fire_c=mem['c']+mem['h']*(d-E.CHARGE_RANGE*0.8),
                                   pressed=mem.get('pressed',0)+1,t_state=T)
                        W.Cmd.log.append((T,f'{un.name} presses forward')); st='ADV'; break
            # -- a green regiment falls back after heavy loss
            if un.mem['spec'].get('experience')=='green' and st=='FIRE' and lost>E.GREEN_FALLBACK_LOSS and not mem.get('fellback'):
                mem.update(fellback=True,state='RETIRE',t_state=T,ret_to=self.reserve_point(W,un))
            # -- initiative on the flank
            if st=='FIRE' and mem.get('task')=='ATTACK' and not mem.get('flank_tried') and un.traits['initiative']>0.7 and sn%240==(un.rid*13)%240 and T-mem.get('fire_t0',T)>120:
                self.flank_initiative(W,un,T); mem['flank_tried']=mem.get('flank',False)
            # -- falling back to the inner line: a post with a keep behind it (HOLD params inner=[...]) is not given
            #    up when its outer walls can no longer be held - the men go back behind the inner barricade or into the
            #    buildings and hold there (Rorke's Drift: about 18:00 Chard drew the men back from the hospital end to
            #    the biscuit-box wall across the yard, Wikipedia/Chard's report; La Haye Sainte and Hougoumont: the
            #    defenders gave up the orchard and garden and held the buildings - Wikipedia, napoleon-series). When:
            #    the officers take the men back while they still obey - the battalion shaken on the outer line with
            #    the enemy close up to it, or wavering whatever (ASSUMED). Behind the inner line, with the walls on its
            #    flanks, it is a post again: held or lost, not given up a few paces at a time.
            if st=='HOLD' and mem.get('inner') is not None and not mem.get('fell_inner') and sn%16==(un.rid*5)%16 and \
               (cs>=2 or (cs>=1 and self._enemy_line_in_front(W,un,m,E.CHARGE_RANGE) is not None)):
                from battlesim.command.hierarchy import Order
                inner=mem['inner']; mem['fell_inner']=True
                self.assign(W,un,Order('HOLD',un.id,'',inner,params=dict(ranks=2)),T)
                mem.update(fell_inner=True,all_round=True,keep=True); mem.pop('inner',None)
                W.Cmd.log.append((T,f'{un.name} falls back to the inner line')); st=mem['state']
            # -- breaking
            sq=mem.get('formation') in ('square','rally') and mem.get('formed_frac',0)>0.8
            role='defender' if (st=='HOLD' or sq) else 'attacker'
            brk=E.BREAK['charging'] if st=='CHARGE' else E.BREAK[role]
            # men in a closed square, shoulder to shoulder with officers in the middle, held where men in the open ran
            if sq: brk*=getattr(E,'SQUARE_STEADY',1.0)
            if st in ('ADV','FIRE','CHARGE','HOLD','GIVE','WAIT') and (mc<brk or lost>E.BREAK_LOSS[role]):
                mem.update(state='ROUT',t_state=T); W.C.pinned[un.men]=0; W.abs_tgt[un.men]=np.nan
                W.Cmd.log.append((T,f'{un.name} breaks')); W.on_sound('shout',*W.unit_centre(un),reg=un.rid,sub='panic')
            st=mem['state']
            self._move(W,un,m,st,mc,lost,T)
        # posture: kneel to fire, lie down in support/reserve, otherwise stand
        if sn%8==0:
            W.post[:]=STAND
            from battlesim.sim.perception import known
            for un in W.regs:
                st=un.mem.get('state')
                if st=='FIRE': W.post[un.men]=PRONE if un.mem.get('support') else (STAND if getattr(E,'FIRE_STANDING',False) else KNEEL)
                # standing under fire with nothing to fire at: the colonel has them lie down, unless horsemen are about.
                # They stay down once they are: a battalion taken back behind a crest to lie down does not stand up
                # again the moment the balls stop reaching it (Waterloo: the infantry lay on the reverse slope through
                # the cannonade - warfarehistorynetwork; erenow). Lying on for 2 minutes after the last fire ASSUMED.
                lie=(un.mem.get('supp',0)>0.01 or un.mem.get('lying') or T-un.mem.get('lie_t',-1e9)<120.0)
                if st=='WAIT' and lie and un.mem.get('formation') not in ('square','rally') and un.mem.get('arm')!='cavalry':
                    if not any(np.hypot(*(c['pos']-un.mem['c']))<500 for c in known(un,T,30.0,arm='cavalry').values()):
                        W.post[un.men]=PRONE
                        if un.mem.get('supp',0)>0.01: un.mem['lie_t']=T
                elif st!='WAIT': un.mem.pop('lying',None)
            W.post[W.skirm&up]=KNEEL
            self._feature_facing(W)
            # men holding a wall or bank crouch behind it and rise only to fire: Cobb's Georgians in the sunken road
            # 'crouched ... their ranks hidden by the retaining wall' (NPS Civil War Series, Fredericksburg); a man is
            # exposed for a few seconds after each shot (RISE_S, ASSUMED)
            if not hasattr(W,'rise'): W.rise=np.zeros(W.N,bool)
            W.rise[:]=False
            hold=np.isin(W.reg,[u.rid for u in W.regs if u.mem.get('state') in ('HOLD','FIRE') and not u.mem.get('support')])&up&(W.post!=PRONE)
            if hold.any():
                hj=np.nonzero(hold)[0]; top=W.TER.front_top(pos[hj],W.slotface[hj])
                cov=hj[top>=0.9]
                if len(cov):
                    W.rise[cov]=True
                    lf=getattr(W,'last_fire_t',None)
                    firing=(T-lf[cov])<4.0 if lf is not None else np.zeros(len(cov),bool)
                    W.post[cov]=np.where(firing,STAND,KNEEL)
    # ------------------------------------------------------------------ movement by state
    def _move(self,W,un,m,st,mc,lost,T):
        E=self.E; mem=un.mem; pos=W.pos; DT=W.DT; sn=W.step_n; h=mem['h']; l=mem['l']
        c=mem.setdefault('c',np.median(pos[m],0))
        if st=='ADV':
            # an advancing line that meets formed enemy foot it can see within its halting distance stops there and
            # opens fire - wherever that happens, not only at its objective (two lines advancing meet in between)
            if sn%16==(un.rid*3)%16 and mem.get('task')=='ATTACK' and not mem.get('retro') and not mem.get('support') and not mem.get('flank'):
                # skirmishers fall back onto the battalion once the two main lines draw close (PLACEHOLDER distance)
                if W.skirm[un.men].any() and self._enemy_line_in_front(W,un,m,mem.get('halt_m',E.HALT_M)+E.SKIRM_AHEAD) is not None:
                    W.skirm[un.men]=False; W.Cmd.log.append((T,f'{un.name}: skirmishers fall back on the line'))
                # cover in its path close to the enemy draws the line: it halts there and fires from behind it
                # (Gettysburg 1 July: the 6th Wisconsin paused at the fence along the pike and fired)
                if not mem.get('cover_tried') and not mem.get('into_wood') and not mem.get('storm') and mem.get('formation')!='column' and \
                   self._enemy_line_in_front(W,un,m,mem.get('halt_m',E.HALT_M)+90.0) is not None:
                    sc=self._cover_line(W,un,m,T,fwd=40.0,back=0.0)
                    # the best spot at the very edge of what it looks at means the cover itself lies a little further on:
                    # keep going and look again (a line 4 m short of a wall is not behind it)
                    if sc is not None and sc>0 and sc<40.0-1.5:
                        mem['cover_tried']=True
                        mem.update(fire_c=c+h*sc,retro=True,placed=True)
                        W.Cmd.log.append((T,f'{un.name} makes for the cover {sc:.0f} m ahead to fire from it')); return
                hd=self._enemy_line_in_front(W,un,m,mem.get('halt_m',E.HALT_M))
                if hd is not None:
                    spot=self.find_slot(W,un,len(m)) if not mem.get('placed') else None
                    if spot is not None: mem.update(fire_c=spot,retro=True,placed=True)
                    else:
                        mem.update(state='FIRE',t_state=T,quiet=0.0,placed=True,fire_c=c.copy())
                        W.Cmd.log.append((T,f'{un.name} halts and opens fire at about {hd:.0f} m'))
                        NP=getattr(E,'NATION_PRACTICE',{}).get(mem['spec'].get('nation',''),{})
                        if mem.get('formation')=='column' and NP.get('deploy_on_halt'):
                            self.reform(W,un,'line'); mem['disorder']=max(mem.get('disorder',0.0),0.5)
                            W.Cmd.log.append((T,f'{un.name} begins to deploy into line'))
                        return
            to=mem['fire_c']-c; dd=np.hypot(*to)
            mf=float(np.median(W.TER.move_factor(pos[m,0],pos[m,1],np.full(len(m),h[0]),np.full(len(m),h[1]))))
            slow=0.85 if mem.get('cohesion_state',0)==1 else 1.0          # shaken men go forward more slowly
            if T<mem.get('dress_until',-1): slow=0.0                          # halted to dress the ranks
            mem['c']=c+to/max(dd,1e-6)*min(dd,self.pace(un,'quick')*mf*slow*DT)
            if dd<1.5 and (mem.get('retro') or mem.get('flank') or mem.get('handover')):
                mem['c']=np.array(mem['fire_c'],float)           # the line takes the exact spot (a wall's cover ends a pace behind it)
                mem.update(state='FIRE',t_state=T,retro=False)
                if mem.get('support'): mem['in_place']=True
            elif dd<1.5 and sn%16==0 and un.side>=0:
                ya=self.ahead_y(W,un,45)
                if ya is not None and ya<45:                                   # a line in front: stand off behind it
                    mem.update(fire_c=c+h*(ya-E.SUPPORT_GAP),retro=True,support=True,placed=True)
                else:
                    fr=m[np.abs(W.sloty[m])<0.1][::6]
                    # the line halts on the enemy's formed troops, not on his skirmishers
                    en=np.nonzero(W.alive&(W.side!=un.side)&(W.cond==FIT)&(W.role==PRIVATE)&~W.skirm)[0]
                    share=0.0; dmin=1e9
                    if len(en) and len(fr):
                        dq,iq=cKDTree(pos[en]).query(pos[fr],distance_upper_bound=mem.get('halt_m',E.HALT_M)); ok=np.isfinite(dq)
                        if ok.any():
                            blk,_=W.TER.los(pos[fr][ok],pos[en[iq[ok]]],1.6,1.5,n=24); share=(~blk).sum()/len(fr); dmin=dq[ok].min()
                    at_line=abs(mem['line'].project(c[None])[1][0])<8
                    if share>=0.3 or dmin<30 or mem['pushed']>=mem['max_push'] or at_line:
                        spot=self.find_slot(W,un,len(m)) if not mem.get('placed') else None
                        if spot is not None: mem.update(fire_c=spot,retro=True,placed=True)
                        else: mem.update(state='FIRE',t_state=T,quiet=0.0,placed=True)
                    else: mem['fire_c']=mem['fire_c']+h*5.0; mem['pushed']+=5.0
        elif st=='FIRE' and mem.get('formation') not in ('square','rally','rear_about'):   # a square stands
            if mem.get('support') and not mem.get('reserve') and not mem.get('ordered_support') and sn%16==0:
                ya=self.ahead_y(W,un,45)
                if ya is not None: mem.update(fire_c=c+h*(ya-E.SUPPORT_GAP),state='ADV',retro=True)
                elif self.ahead_y(W,un,80) is None: mem.update(support=False,state='ADV',retro=False,placed=False,max_push=mem['pushed']+150,t_state=T)
            from battlesim.sim.perception import known as _known
            cav_near=any(np.hypot(*(c_['pos']-mem['c']))<400 for c_ in _known(un,T,30.0,arm='cavalry').values()) if sn%16==0 else True
            if not mem.get('support') and not cav_near and sn%160==(un.rid*11)%160 and mem.get('supp',0)>0.02 and mem.get('feature') is None:
                sc=self._cover_line(W,un,m,T,fwd=15.0,back=25.0)
                if sc is not None:
                    mem.update(fire_c=c+h*sc,state='ADV',retro=True)
                    W.Cmd.log.append((T,f'{un.name} shifts {abs(sc):.0f} m {"forward" if sc>0 else "back"} to better cover')); return
            if not mem.get('support') and not mem.get('flank') and sn%16==0 and mem.get('try_n',0)>40 and T-mem.get('t_state',0)>30 and not cav_near:
                if mem['blk_n']/mem['try_n']>0.5 and mem.get('slid',0)<50:
                    en=np.nonzero(W.alive&(W.side!=un.side)&(W.cond==FIT))[0]; et=cKDTree(pos[en]) if len(en) else None
                    fr=np.nonzero(W.alive&(W.side==un.side)&(W.reg!=un.rid))[0]; ft=cKDTree(pos[fr])
                    best=None
                    for k in (-1,1):
                        p=c+l*k*25; ne=len(et.query_ball_point(p,150)) if et else 0; nf=len(ft.query_ball_point(c+l*k*60,45))
                        if ne>20 and (best is None or nf-0.2*ne<best[0]): best=(nf-0.2*ne,k)
                    if best: mem.update(fire_c=c+l*best[1]*25,slid=mem.get('slid',0)+25,state='ADV',retro=True)
                    else: mem['slid']=50
                mem['blk_n']=0; mem['try_n']=0
            if not mem.get('support') and not mem.get('flank') and sn%16==0 and mem.get('task')=='ATTACK' and T-max(mem.get('last_shot',-1e9),mem.get('t_state',0))>90:
                en=np.nonzero(W.alive&(W.side!=un.side)&(W.cond==FIT)&(W.role==PRIVATE))[0]
                if len(en) and cKDTree(pos[en]).query(c)[0]<220 and mem.get('repush',0)<120:
                    mem.update(state='ADV',retro=False,max_push=mem['pushed']+30,repush=mem.get('repush',0)+30,t_state=T,placed=False)
                elif len(en)==0 or cKDTree(pos[en]).query(c)[0]>150:
                    mem['quiet']=mem.get('quiet',0)+16*DT
                    if mem['quiet']>60 and mem.get('task')=='ATTACK' and mem.get('pursued',0)<150:     # the enemy has gone: press on
                        mem.update(state='ADV',max_push=mem['pushed']+75,pursued=mem.get('pursued',0)+75,quiet=0.0,placed=False)
        elif st=='CHARGE':
            en=np.nonzero(W.alive&(W.side!=un.side)&(W.cond==FIT)&(W.role==PRIVATE)&~W.captured&(W.arm==0))[0]
            to=mem['charge_to']-c; dd=np.hypot(*to)
            if mem.get('pursuit'):
                # after the enemy gave way: follow 'some hundred yards', then go back 'with calm' to the old line (Bugeaud
                # in Oman, Wellington's Army ch. IV)
                # the chargers cheer and catch their breath a moment before they follow (ASSUMED 3 s)
                if T-mem['t_state']>3.0: mem['c']=c+to/max(dd,1e-6)*min(dd,self.pace(un,'quick')*DT)
                if dd<3 or T-mem['t_state']>75:
                    tp=mem.pop('took_post',None)
                    if tp is None and mem.get('storm_post') is not None:
                        tp=mem['storm_post']; mem['storm_post']=None; mem.pop('storm',None)   # sent to retake it: goes in
                    held=getattr(W,'posts_held',None)
                    if held is None: held=W.posts_held={}
                    if tp is not None and held.get(id(tp[0]),-1) in (-1,un.rid) or (tp is not None and W.regs[held[id(tp[0])]].mem.get('state')!='HOLD'):
                        # a battalion that has driven the garrison out of a farm or walled post goes in and holds it
                        # (La Haye Sainte, taken about 18:30, was held by the French; Gemioncourt changed hands
                        # three times - each side kept what it took). The way in and the facing from its walls.
                        from battlesim.command.hierarchy import Order
                        held[id(tp[0])]=un.rid
                        self.assign(W,un,Order('HOLD',un.id,'',tp[0],params=dict(side=tp[1],ranks=2)),T)
                        mem.update(took_t=T,task='HOLD',pursuit=False,charge_to=None)
                        W.Cmd.log.append((T,f'{un.name} goes into the post it has taken'))
                        if not hasattr(W,'post_events'): W.post_events=[]
                        W.post_events.append((round(T,1),int(un.side),un.name)); return
                    mem.update(state='RETIRE',t_state=T,ret_to=mem.get('charge_from',c).copy(),return_line=True)
                    W.Cmd.log.append((T,f'{un.name} goes back to its old line'))
            else:
                fr=m[(W.sloty[m]>=np.percentile(W.sloty[m],80))] if len(m)>5 else m
                dfront=float(cKDTree(pos[en]).query(pos[fr[::3]])[0].min()) if len(en) and len(fr) else 1e9
                close=dfront<max(40.0,E.CHARGE_RANGE+20.0)
                # at a wall or barricade the rush stops at the wall, a few metres short of the men behind it: that is the
                # moment of decision there (before, the chargers pressed against the wall for up to 90 s)
                at_wall=False
                if dfront<=9.0 and getattr(W.TER,'SOLD',None) is not None and len(fr):
                    q_=pos[fr[::3]]+h[None]*3.0; i_,j_=W.TER._ij(q_[:,0],q_[:,1]); at_wall=bool((W.TER.SOLD[i_,j_]>0).any())
                if mem.get('contact') is None and dfront>4.0 and not at_wall:
                    mem['c']=c+to/max(dd,1e-6)*min(dd,self.pace(un,'double')*DT)
                elif mem.get('contact') is None:
                    mem['contact']=T+W.rng.uniform(2.0,6.0)             # at the bayonets' point: a moment, then one side goes
                if mem.get('contact') is not None and T>=mem['contact']:
                    self._bayonet_decision(W,un,m,en,T)
                elif not close or T-mem['t_state']>90:
                    mem.update(state='FIRE',t_state=T,fire_c=mem['c'].copy(),placed=True,support=False)
        elif st=='RETIRE':
            to=mem['ret_to']-c; dd=np.hypot(*to); mem['c']=c+to/max(dd,1e-6)*min(dd,0.9*DT)
            if dd<2 and mem.get('return_line'):
                # back in its old place after a charge: it waits again, ready to give the next column its volley
                mem.update(state='WAIT',t_state=T,return_line=False,volley_done=False,held=False,placed=True,fire_c=mem['c'].copy())
                self.reform(W,un,'line')
            elif dd<2:
                if mem.get('task')=='WITHDRAW' or mem.get('fellback') or True:
                    mem.update(state='FIRE',t_state=T,support=True,reserve=True,placed=False,fire_c=mem['c'].copy())
                    self.reform(W,un,'line')
        elif st=='GIVE':
            gs=W.human.H['give_speed']; mem['c']=c-h*gs*DT; mem['given']=mem.get('given',0.0)+gs*DT
        elif st=='ROUT':
            if T-mem['t_state']>E.ROUT_TIME:
                mem.update(state='RALLY',t_state=T,c=np.median(pos[m],0)); mem['rally_pt']=self.rally_point(W,un)
        # ---------- men
        if st in ('ADV','FIRE','RETIRE','CHARGE','WAIT','GIVE'):
            ox=W.slotx[m].astype(float).copy(); oy=(W.sloty[m]+W.ydep[m]).astype(float)
            cs=mem.get('cohesion_state',0)
            if cs>=2 and st in ('FIRE','GIVE','WAIT') and mem.get('formation') not in ('square','rally'):
                # wavering men bunch towards the colours and the less steady drift back behind the front rank
                ox=ox*0.85; oy=oy-np.abs(W.jit[m,1])*1.5*(W.nerve[m]<1.0)
            if mem.get('refuse') and st=='FIRE':
                sg,th=mem['refuse']; hn=mem.get('half_n',60); xp=hn/3; xs=ox*sg; b=xs>xp; d0=xs[b]-xp
                ox[b]=sg*(xp+d0*math.cos(th)); oy[b]=oy[b]-d0*math.sin(th)
            rag=0.35+1.2*(1-mc)+(0.8 if st=='CHARGE' else 0)+(1.0 if st=='GIVE' else 0)+1.5*mem.get('disorder',0.0)
            ordered=st=='RETIRE' and mem.get('task')=='WITHDRAW' and not mem.get('fellback')
            if st=='RETIRE' and not ordered: ox=ox*0.6+W.jit[m,0]*5; oy=oy*2.0+W.jit[m,1]*5; rag=0
            elif ordered: rag=0.6        # an ordered withdrawal: "about face, forward march" - the ranks stay together
            ox=ox+W.jit[m,0]*rag*0.5+W.drift[m,0]; oy=oy+W.jit[m,1]*rag+W.drift[m,1]
            sk=W.skirm[m]&((st=='ADV')|(st=='WAIT'))
            if sk.any(): ox[sk]=W.skx[m[sk]]; oy[sk]=E.SKIRM_AHEAD+W.jit[m[sk],1]*4
            sl=mem['c'][None]+np.outer(ox,l)+np.outer(oy,h)
            if st in ('FIRE','WAIT','GIVE'): sl=sl+W.covoff[m]
            pull=sl-pos[m]; pl=np.hypot(pull[:,0],pull[:,1])[:,None]+1e-6
            fwd=(st=='ADV' and not mem.get('retro'))
            d_=pull/pl*np.minimum(pl,1.5)/1.5+(h[None]*0.9 if fwd else 0)
            W.want[m]=d_/(np.linalg.norm(d_,axis=1)[:,None]+1e-6)
            moving=st in ('ADV','RETIRE','GIVE')
            # standing men dress their place slowly; a man well off his place (forming square, closing up) steps out
            vq=self.pace(un,'quick')
            stand=np.where(pl[:,0]>2.0,np.minimum(vq*1.4,0.6+pl[:,0]*0.25),0.6*np.minimum(1,pl[:,0]/0.8))
            W.speed[m]=np.where(moving,vq*1.25*np.minimum(1,pl[:,0]/0.8+1),stand)
            if st=='RETIRE' and not ordered: W.speed[m]*=W.pace[m]
            if st=='GIVE':
                W.speed[m]=np.minimum(W.speed[m],W.human.H['give_speed']*1.6+pl[:,0]*0.3)
                W.face[m]=math.atan2(h[1],h[0])+W.drift[m,0]*0.2      # stepping back, still facing the enemy
            if st=='CHARGE': W.speed[m]=self.pace(un,'double')*W.pace[m]*np.minimum(1,pl[:,0]/0.8+1)
            if sk.any(): W.speed[m[sk]]=np.maximum(W.speed[m[sk]],vq*1.6)
        elif st=='HOLD':
            tg=W.abs_tgt[m].copy(); ok=~np.isnan(tg[:,0])
            sk=W.skirm[m]&ok
            if sk.any(): tg[sk]=tg[sk]+h[None]*(E.SKIRM_AHEAD+W.jit[m[sk],1][:,None]*4)   # out in front of the wall
            if ok.any():
                pull=tg[ok]-pos[m[ok]]; pl=np.hypot(pull[:,0],pull[:,1])
                W.want[m[ok]]=pull/(pl[:,None]+1e-6); W.speed[m[ok]]=np.minimum(E.ADV_SPEED*1.3,pl*2)
                pin=m[ok][(pl<0.6)&~W.skirm[m[ok]]]; W.C.pinned[pin]=1
                W.C.pinned[m[sk]]=0
        elif st=='ROUT':
            back=-h; d_=back[None]+W.rng.normal(0,0.35,(len(m),2)); W.want[m]=d_/np.linalg.norm(d_,axis=1)[:,None]; W.speed[m]=2.6
        elif st=='RALLY':
            rp=mem.get('rally_pt',np.median(pos[m],0))
            tg=rp[None]+np.outer(W.jit[m,0]*6,l)+np.outer(W.jit[m,1]*4,h)
            pull=tg-pos[m]; pl=np.hypot(pull[:,0],pull[:,1])
            W.want[m]=pull/(pl[:,None]+1e-6); W.speed[m]=np.where(pl>1.5,1.0*W.pace[m],0.0)
            W.morale[m]=np.minimum(1,W.morale[m]+np.where(pl<12,E.RALLY_RECOVER[0],E.RALLY_RECOVER[1])*DT)
            if np.median(pl)<15: mem['c']=rp.copy()
            if T-mem['t_state']>E.RALLY_TIME and mc>0.6 and lost<0.4 and not mem.get('fellback'):
                mem.update(state='ADV',t_state=T,retro=True,rallied=mem.get('rallied',0)+1); self.reform(W,un,'line')
                if mem.get('pending') is not None: o=mem.pop('pending'); self.assign(W,un,o,T)
                elif mem.get('feature') is not None and mem.get('task') in ('HOLD','REINFORCE'):
                    mem.update(state='RETIRE',ret_to=self.reserve_point(W,un))     # a broken road garrison does not go back in by itself
    # ================================================================== combat
    def combat(self,W,T,FD):
        E=self.E; pos=W.pos; rng=W.rng; regs=W.regs
        up=W.alive&(W.cond<=WALKW); waiting=np.isin(W.reg,[r.rid for r in regs if r.mem.get('state','WAIT')=='WAIT'])
        priv=W.role==PRIVATE
        # defenders in cover hold their fire until the attackers are close and in sight, then volley
        uid=np.nonzero(up&~waiting&priv)[0]
        foe_tree={}                                  # one tree of each side's men per call, not one per battalion
        for un in regs:
            if not un.mem.get('held'): continue
            m=un.men[W.fit(un.men)]
            if len(m)==0: continue
            foe=uid[W.side[uid]!=un.side]
            if un.mem.get('volley_doctrine'):
                # a line holding its volley for the attacking column does not spend it on the skirmishers in front of
                # it (Bugeaud: the British line stood 'silent and motionless' until the column was close - Oman ch.
                # IV): it fires when the head of a formed enemy body is within volley range
                hh=un.mem['h']; ll=un.mem['l']; near=False
                for e in regs:
                    if e.side==un.side or e.mem.get('arm')!='infantry': continue
                    em=e.men[W.fit(e.men)&~W.skirm[e.men]]
                    if len(em)<20: continue
                    head=e.mem['c']+e.mem['h']*float(np.percentile(W.sloty[em],90))
                    rel=head-un.mem['c']; yy=float(rel@hh); xx=float(rel@ll)
                    if 0<yy<un.mem.get('hold_m',E.HOLD_FIRE_M) and abs(xx)<un.mem.get('half_n',60)+30: near=True; break
                if not near: continue
            if len(foe)==0: continue
            if un.side not in foe_tree: foe_tree[un.side]=cKDTree(pos[foe],balanced_tree=False,compact_nodes=False)
            dq,iq=foe_tree[un.side].query(pos[m[::7]],distance_upper_bound=un.mem.get('hold_m',E.HOLD_FIRE_M)); ok=np.isfinite(dq)
            if ok.any():
                blk,_=W.TER.los(pos[m[::7]][ok],pos[foe[iq[ok]]],1.6,1.5,n=20)
                if (~blk).any() or (un.mem.get('fired_on') and not un.mem.get('volley_doctrine')):
                    un.mem['held']=False; un.mem['volley_t']=T; un.mem.setdefault('fire_t0',T); un.mem['volley_done']=True
                    if un.mem.get('volley_doctrine'): W.Cmd.log.append((T,f'{un.name} gives its volley'))
                    if T-un.mem.get('fire_logged',-1e9)>120: W.Cmd.log.append((T,f'{un.name} opens fire')); un.mem['fire_logged']=T
        held=np.isin(W.reg,[r.rid for r in regs if r.mem.get('held')])
        volley=np.isin(W.reg,[r.rid for r in regs if (r.mem.get('state')=='HOLD' or r.mem.get('volley_doctrine')) and not r.mem.get('held') and T-r.mem.get('volley_t',-99)<3])
        firing=np.isin(W.reg,[r.rid for r in regs if r.mem.get('state') in ('FIRE','HOLD','GIVE') and not r.mem.get('support')])
        giving=np.isin(W.reg,[r.rid for r in regs if r.mem.get('state')=='GIVE'])
        infeat=np.isin(W.reg,[r.rid for r in regs if r.mem.get('state')=='HOLD' or (r.mem.get('feature') is not None and r.mem.get('state')=='FIRE')])
        canfire=up&(W.cond==FIT)&(W.ammo>0)&~held&priv&~W.captured&(firing|W.skirm)&(W.act==0)&(W.flint_t<=T)   # not while fixing a new flint
        cand=np.nonzero(canfire)[0]; newhit=[]; hitby={}; all_tree=None
        miss=E.MISFIRE['rain'] if W.ENV.rain>0.2 else E.MISFIRE['dry']
        for sd in (0,1):
            sh=cand[W.side[cand]==sd]; en=np.nonzero(W.alive&(W.side!=sd)&(W.cond!=WALKW)&~W.captured)[0]
            if len(sh)==0 or len(en)==0: continue
            # nearest enemy for every man (it sets his rate of fire), the wider choice of targets only for the men who
            # fire this step (was: thirty neighbours for every man, a third of the step in a large battle)
            etree=cKDTree(pos[en],balanced_tree=False,compact_nodes=False); KQ=min(30,len(en)); RQ=min(320,W.ENV.vis_range*1.5)
            dmin=np.asarray(etree.query(pos[sh],k=1,distance_upper_bound=RQ,workers=_WK)[0]).reshape(len(sh)); rate=np.where(dmin<60,E.RPM_CLOSE,E.RPM_BASE)/60.0*np.where(giving[sh],0.5,1.0)
            if hasattr(E,'RPM_BANDS'):                # rate by range bands (eras/zulu_1879.py: volley far, independent close)
                rb=np.full(len(sh),E.RPM_BANDS[-1][1])
                for lim,r_ in reversed(E.RPM_BANDS): rb=np.where(dmin<=lim,r_,rb)
                rate=rb/60.0*np.where(giving[sh],0.5,1.0)
            rate=rate*self._weapon_rate(W,sh)        # the rifle loads slower; a fouled barrel slower still
            vol=volley[sh]&~W.vfired[sh]
            fire=(rng.random(len(sh))<rate*FD*np.isfinite(dmin))|(vol&(rng.random(len(sh))<FD/1.5))
            sh=sh[fire]
            if len(sh)==0: continue
            d_,i_=etree.query(pos[sh],k=KQ,distance_upper_bound=RQ)
            d_=np.asarray(d_).reshape(len(sh),-1); i_=np.asarray(i_).reshape(len(sh),-1)
            if d_.shape[1]>6:
                rc=np.sort(rng.integers(3,d_.shape[1],(len(sh),3)),1); cols=np.c_[np.tile([0,1,2],(len(sh),1)),rc]
                d_=np.take_along_axis(d_,cols,1); i_=np.take_along_axis(i_,cols,1)
            ok=np.isfinite(d_); si,ki=np.nonzero(ok); A=sh[si]; B=en[i_[si,ki]]
            eyeA=np.where(getattr(W,'rise',np.zeros(W.N,bool))[A],self.EYE[STAND],self.EYE[W.post[A]])   # he rises to fire
            blk,trans=W.TER.los(pos[A],pos[B],eyeA,np.where(W.cond[B]>=INCAP,0.3,np.where(getattr(W,'armv',np.zeros(W.N,np.int8))[B]==1,2.2,self.TGT_H[W.post[B]])),n=20,vis_range=W.ENV.vis_range)
            vis=np.zeros_like(d_); vis[si,ki]=np.where(blk,0,trans*W.ENV.sight_transmission(pos[A],pos[B]))
            # a man who has just fired marks himself with his smoke: crops or a hedge no longer hide him (smoke "advertised"
            # a position - secondary sources; floor and time ASSUMED)
            if hasattr(W,'last_fire_t'):
                rv=(T-W.last_fire_t[B]<REVEAL_S)&~blk
                if rv.any(): vis[si[rv],ki[rv]]=np.maximum(vis[si[rv],ki[rv]],REVEAL_VIS)
            wgt=np.where(vis>0.15,np.exp(-np.where(ok,d_,999)/E.SPREAD_M)*vis,0); has=wgt.sum(1)>0
            sh=sh[has]; wgt=wgt[has]; dd=d_[has]; ii=i_[has]; vv=vis[has]
            if len(sh)==0: continue
            cw=np.cumsum(wgt,1); pick=(cw<(rng.random(len(sh))*cw[:,-1])[:,None]).sum(1)
            ar=np.arange(len(sh)); tj=en[ii[ar,pick]]; dist=dd[ar,pick]; vj=vv[ar,pick]
            # some shots go at the men who stand out - officers, colour bearers, riders - not at the nearest man:
            # sharpshooters and skirmishers above all (NPS; Essential Civil War Curriculum; McPherson). Shares in eras/leaders.py
            LT=getattr(getattr(W,'leaders',None),'L',None)
            if LT is not None:
                consp=np.nonzero(W.alive&(W.cond==FIT)&(W.side!=sd)&~W.captured&((W.role==OFFICER)|(W.role==COLORS)|(W.role==RIDER)))[0]
                if len(consp):
                    pc=np.where(W.skirm[sh],getattr(E,'AIM_CONSP_SKIRM',LT['aim_conspicuous_skirm']),getattr(E,'AIM_CONSP_LINE',LT['aim_conspicuous_line']))
                    sel=np.nonzero(rng.random(len(sh))<pc)[0]
                    if len(sel):
                        d2,i2=cKDTree(pos[consp]).query(pos[sh[sel]],k=1,distance_upper_bound=LT['aim_conspicuous_m'])
                        # a smoothbore cannot pick off one man far off: only rifles choose a man beyond aim_smooth_m
                        rifled=np.array(['rifle' in n for n in E.WEAPON_IDS]+[False])[np.minimum(W.weap[sh[sel]],len(E.WEAPON_IDS))]
                        d2=np.where(~rifled&(d2>LT['aim_conspicuous_smooth_m']),np.inf,d2)
                        ok2=np.isfinite(d2); sel=sel[ok2]; cand=consp[i2[ok2]]; d2=d2[ok2]
                        if len(sel):
                            th=np.where(W.role[cand]==RIDER,2.4,np.where(W.role[cand]==COLORS,3.0,self.TGT_H[W.post[cand]]))
                            b2,t2=W.TER.los(pos[sh[sel]],pos[cand],self.EYE[W.post[sh[sel]]],th,n=20,vis_range=W.ENV.vis_range)
                            v2=np.where(b2,0,t2*W.ENV.sight_transmission(pos[sh[sel]],pos[cand])); g2=v2>0.15
                            tj[sel[g2]]=cand[g2]; dist[sel[g2]]=d2[g2]; vj[sel[g2]]=v2[g2]
            # no firing through friends (2 m occupancy grid, 1 m steps; first FF_EXEMPT m exempt)
            stand=np.nonzero(up&(W.side==sd)&(W.cond<INCAP))[0]
            occ=np.zeros((self.GNY,self.GNX),np.uint8)
            gx=((pos[stand,0]-W.bounds[0])/2).astype(int); gy=((pos[stand,1]-W.bounds[1])/2).astype(int)
            okg=(gx>=0)&(gx<self.GNX)&(gy>=0)&(gy<self.GNY); occ[gy[okg],gx[okg]]=1
            ux=(pos[tj]-pos[sh])/np.maximum(dist[:,None],1e-6); kk=np.arange(E.FF_EXEMPT,322.0,1.0)
            P=pos[sh][:,None,:]+ux[:,None,:]*kk[None,:,None]; live=kk[None,:]<(dist[:,None]-2.0)
            cx=np.clip(((P[...,0]-W.bounds[0])/2).astype(int),0,self.GNX-1); cy=np.clip(((P[...,1]-W.bounds[1])/2).astype(int),0,self.GNY-1)
            blockf=(occ[cy,cx].astype(bool)&live).any(1)
            for q in np.unique(W.reg[sh]):
                if q<0: continue
                mq=W.reg[sh]==q; g=regs[q].mem; g['try_n']=g.get('try_n',0)+int(mq.sum()); g['blk_n']=g.get('blk_n',0)+int((blockf&mq).sum())
            W.stats['ff_held']+=int(blockf.sum())
            if hasattr(E,'FIRE_ARC_DEG') and hasattr(W,'slotface'):
                ang=np.arctan2(pos[tj,1]-pos[sh,1],pos[tj,0]-pos[sh,0]); dif=np.abs((ang-W.slotface[sh]+np.pi)%(2*np.pi)-np.pi)
                blockf|=(dif>math.radians(E.FIRE_ARC_DEG))&(W.reg[sh]>=0)
            mp=self._misfire(W,sh,miss)
            pulled=~blockf; mf=pulled&(rng.random(len(sh))<mp)
            FL=getattr(E,'FLINT',None)
            if FL is not None:
                W.nflint[sh[pulled]]+=1                                   # every pull strikes the flint
                ch=sh[mf&(W.nflint[sh]>=FL['change_at'])]                  # a worn flint has failed: he fixes a new one
                W.flint_t[ch]=T+FL['change_s']; W.nflint[ch]=0
            kp=pulled&~mf; W.stats['misfires']=W.stats.get('misfires',0)+int(mf.sum())
            sh=sh[kp]; tj=tj[kp]; dist=dist[kp]; vj=vj[kp]
            if len(sh)==0: continue
            W.face[sh]=np.arctan2(pos[tj,1]-pos[sh,1],pos[tj,0]-pos[sh,0]); W.ammo[sh]-=1; W.nfired[sh]+=1; W.vfired[sh]=True
            sd_=W.stats.setdefault('shot_d',([],[]))[sd]                    # a sample of the ranges shots are fired at
            if len(sd_)<20000: sd_.extend(np.round(dist[::5],1).tolist())
            if not hasattr(W,'last_fire_t'): W.last_fire_t=np.full(W.N,-1e9)
            W.last_fire_t[sh]=T
            for q in np.unique(W.reg[sh]): regs[q].mem['last_shot']=T; regs[q].mem.setdefault('fire_t0',T)   # engaged from the first shot
            for q in np.unique(W.reg[sh[~W.skirm[sh]]]):
                if 'line_fire_t0' not in regs[q].mem:
                    regs[q].mem['line_fire_t0']=T; foe=[r for r in regs if r.side!=regs[q].side and W.unit_strength(r)>0 and r.mem.get('arm')!='cavalry']
                    regs[q].mem['line_fire_dist']=float(min([np.hypot(*(W.unit_centre(r)-W.unit_centre(regs[q]))) for r in foe],default=np.nan))
            # cover: what stands between the man and the shooter close in front of him - a wall, hedge, fence, the rim
            # of a road, a rise of ground (core/terrain.py cover_factor); men inside woods have trunks about them
            from battlesim.core.terrain import MAN_H
            cover=W.TER.cover_factor(pos[tj],pos[sh],np.array(MAN_H)[W.post[tj]])
            tf=self.PT[W.post[tj]].copy()
            fe=infeat[tj]&(cover>0.95)                 # the old 'feature' allowance only where the map has no cover drawn
            if fe.any():
                idx=np.nonzero(fe)[0]
                for k in idx:
                    r=regs[W.reg[tj[k]]].mem; seg=r.get('feature')
                    if seg is None: continue
                    t_=seg.tangent(seg.project(pos[tj[k]][None])[0][0])
                    if abs(ux[kp][k]@t_)<0.85: tf[k]=E.FEATURE_COVER
            tf*=np.where(W.cond[tj]>=INCAP,0.3,1.0)
            if hasattr(W,'arm') and hasattr(E,'CAV'):
                cv=W.arm[tj]==1
                if cv.any():
                    tf[cv]=getattr(E,'CAV_TARGET',1.3)                   # horse and rider are a bigger mark (PLACEHOLDER)
                    for k in np.nonzero(cv)[0]:
                        af=E.CAV['armour_factor'].get(regs[W.reg[tj[k]]].mem['spec'].get('cav_type',''),1.0)
                        if dist[k]>50: tf[k]*=af
            for q in np.unique(W.reg[tj]):
                if q<0: continue
                mq=W.reg[tj]==q; u_=pos[sh[mq]]-pos[tj[mq]]; u_=u_/np.maximum(np.linalg.norm(u_,axis=1)[:,None],1e-6)
                regs[q].mem['inc']=regs[q].mem.get('inc',np.zeros(2))+u_.sum(0); regs[q].mem['fired_on']=True
            # balls passing close frighten the men round the target - more so if they cannot see who is firing
            from battlesim.sim.perception import knows
            pair={}; unseen=np.zeros(len(sh),bool)
            for k_,(a_,b_) in enumerate(zip(W.reg[sh],W.reg[tj])):
                key=(int(a_),int(b_))
                if key not in pair: pair[key]=(b_<0) or (a_<0) or not knows(regs[b_],a_,T,30.0)
                unseen[k_]=pair[key]
            if all_tree is None: all_tree=cKDTree(pos,balanced_tree=False,compact_nodes=False)
            nbr=all_tree.query_ball_point(pos[tj],3.0,workers=_WK)
            HH=W.human.H; ff,rf=HH.get('flank_fear',1.0),HH.get('rear_fear',1.0)
            # all shots at once (was a loop over shots calling cover_factor for each: a large part of the step)
            ln_=np.fromiter((len(x) for x in nbr),int,len(nbr))
            near=[]
            if ln_.sum():
                nr0=np.fromiter((j for x in nbr for j in x),int,int(ln_.sum())); k0=np.repeat(np.arange(len(nbr)),ln_)
                keep=W.side[nr0]!=sd; nr0=nr0[keep]; k0=k0[keep]
                if len(nr0):
                    near=[nr0]; nfl=[unseen[k0]]
                    # where the ball comes from: from the flank or from behind it frightens more (du Picq; McQuie)
                    v=pos[sh[k0]]-pos[nr0]; v=v/np.maximum(np.linalg.norm(v,axis=1)[:,None],1e-6)
                    fa=W.slotface[nr0]; cosr=v[:,0]*np.cos(fa)+v[:,1]*np.sin(fa)
                    dm_=np.where(cosr>0.5,1.0,np.where(cosr>-0.5,ff,rf))
                    # a garrison holding its walls all round expects fire from every side: a ball over the far wall is
                    # not the shock of an enemy suddenly on the flank or behind (as a square, sim/human.py _turned)
                    arr_=np.array([u.mem.get('all_round',False) and u.mem.get('state')=='HOLD' for u in regs]+[False])
                    dm_=np.where(arr_[np.where(W.reg[nr0]>=0,W.reg[nr0],len(regs))],1.0,dm_)
                    # a ball passing a man behind a wall, a bank or among trees frightens him less than one in the
                    # open: target cover is listed among the variables of suppression (Fire Suppression Symposium,
                    # DTIC ADA081134), no figure given - COVER_FEAR ASSUMED
                    cfm_=W.TER.cover_factor(pos[nr0],pos[sh[k0]],np.array(MAN_H)[W.post[nr0]])
                    dirm=[dm_]; cfl=[cfm_]; src=[sh[k0]]
            if near:
                nr=np.concatenate(near); cfm=np.concatenate(cfl); s_=np.concatenate(src)
                # a wall, house or barn further off between the firer and the man also shelters him: the ball that
                # passes the man on the inside of the south wall of a farm, fired from beyond its east wall, cannot
                # come near him at all (cover_factor only looks a few metres in front of him)
                if getattr(W.TER,'SOLD',None) is not None:
                    bk,_=W.TER.los(pos[s_],pos[nr],1.6,np.array(MAN_H)[W.post[nr]],n=20)
                    cfm=np.where(bk,np.minimum(cfm,getattr(E,'SOLID_FEAR',0.15)),cfm)
                cf_=getattr(E,'COVER_FEAR',1.0)
                W.human.near_miss(W,nr,np.concatenate(nfl),mult=np.concatenate(dirm)*(1-cf_+cf_*cfm))
            p=np.zeros(len(sh))
            INT=W.spec.get('fire_intensity',(1.0,1.0))[sd]
            for wi,wn in enumerate(E.WEAPON_IDS):
                q=W.weap[sh]==wi
                if q.any(): p[q]=E.hits_per_round(wn,dist[q],tf[q])*vj[q]*INT
            p*=1-0.5*W.supp[sh]                      # a frightened man fires wild: 'the soldier naturally fires too high because he does not aim' (du Picq, Battle Studies ch. II); factor PLACEHOLDER
            p_raw=p.copy(); p=p*cover
            if not hasattr(W,'exposure'): W.exposure=np.zeros(W.N)
            np.add.at(W.exposure,tj,np.minimum(p,0.9))   # summed hit chance of the shots aimed at each man (bench: who is exposed)
            hit=rng.random(len(sh))<np.minimum(p,0.9)
            # a ball that misses the man it was aimed at flies on: one passing close enough to him can still strike the
            # man behind - rear rank, file closer, a mounted officer - with about the same chance scale as the aimed
            # shot, less the further behind he is (E.PASS_ON, ASSUMED). Spreads musketry losses in depth.
            PO=getattr(E,'PASS_ON',None)
            if PO and (~hit).any():
                mi=np.nonzero(~hit)[0]
                foes=np.nonzero(W.alive&(W.side!=sd)&(W.cond<INCAP)&~W.captured)[0]
                if len(mi) and len(foes):
                    u=(pos[tj[mi]]-pos[sh[mi]])/np.maximum(dist[mi],1e-6)[:,None]
                    steps=np.arange(0.5,PO['max_m'],0.5)
                    P2=pos[tj[mi]][:,None,:]+u[:,None,:]*steps[None,:,None]
                    dq,iq=cKDTree(pos[foes],balanced_tree=False,compact_nodes=False).query(P2.reshape(-1,2),distance_upper_bound=PO['corridor'],workers=_WK)
                    dq=dq.reshape(len(mi),-1); iq=iq.reshape(len(mi),-1)
                    mounted=(W.role==RIDER)|(getattr(W,'arm',np.zeros(W.N,np.int8))==1)
                    if getattr(W,'leaders',None) is not None: mounted=mounted|(W.leaders.kind==1)
                    # (all misses at once: the first man in each ball's path who is not the man it was aimed at)
                    fin=np.isfinite(dq); iqc=np.minimum(iq,len(foes)-1)
                    okm=fin&(foes[iqc]!=tj[mi][:,None])
                    rows=np.nonzero(okm.any(1))[0]
                    if len(rows):
                        c0=okm[rows].argmax(1); j2=foes[iqc[rows,c0]]; behind=steps[c0]
                        tgt=tj[mi[rows]]
                        hf=np.where(mounted[j2],1.3,np.array(self.PT)[W.post[j2]]/np.maximum(np.array(self.PT)[W.post[tgt]],1e-6))
                        c2=W.TER.cover_factor(pos[j2],pos[sh[mi[rows]]],np.array(MAN_H)[W.post[j2]])
                        q=p_raw[mi[rows]]*PO['k']*hf*c2*np.exp(-behind/PO['decay_m'])
                        if not hasattr(W,'exposure'): W.exposure=np.zeros(W.N)
                        np.add.at(W.exposure,j2,np.minimum(q,0.9))
                        hit2=rng.random(len(rows))<q
                        for jj,ss in zip(j2[hit2],sh[mi[rows[hit2]]]):
                            newhit.append(jj); hitby.setdefault(int(jj),('musket',int(W.reg[ss])))
            newhit+=list(tj[hit]); W.stats['shots'][sd]+=len(sh); W.stats['hits'][sd]+=int(hit.sum())
            for a_,b_ in zip(sh[hit],tj[hit]):
                wn=E.WEAPON_IDS[W.weap[a_]] if W.weap[a_]<len(E.WEAPON_IDS) else ''
                hitby.setdefault(int(b_),('rifle' if 'rifle' in wn and 'musket' not in wn.replace('rifle_musket','') else 'musket',int(W.reg[a_])))
            W.flash+=[(T,q) for q in sh]
            # muzzle height: by posture, or just over the bank / wall the man fires across (for the audio engine)
            mh=np.array((1.5,1.0,0.35))[W.post[sh]]; top=W.TER.front_top(pos[sh],W.face[sh]); mh=np.where(top>0.3,np.maximum(mh,np.minimum(top+0.3,2.2)),mh)
            W.sound_many(self._sound_kind(W,sh),pos[sh],W.face[sh],mh,W.reg[sh]); W.sound_many(np.full(int(hit.sum()),'impact'),pos[tj[hit]])
            W.ENV.add_smoke(pos[sh,0],pos[sh,1],1.6)
        for j in set(newhit):
            W.cause=hitby.get(int(j),('musket',-1)); self.wound(W,j,T)
        W.cause=('unknown',-1)
    def pace(self,un,kind):
        """drill speed (m/s) of this regiment's army: 'ordinary' | 'quick' | 'double'. The audio engine times the
        footsteps from these, so the picture and the feet agree (audio hand-off v6)."""
        E=self.E; P=getattr(E,'NATION_PACE',None)
        if P:
            p=P.get(un.mem['spec'].get('nation','other'),P.get('other'))
            if p: return p[kind]
        return {'ordinary':E.COMMON_TIME,'quick':E.ADV_SPEED,'double':E.CHARGE_SPEED}[kind]
    def _bayonet_decision(self,W,un,m,en,T):
        """a charge has reached the enemy: bayonet fights were rare - one side nearly always gave way before steel
        was crossed (Muir, Tactics and the Experience of Battle). The side in front gives way if it is already shaken
        or clearly less steady than the men charging it; otherwise the charge is checked and falls back a little.
        (Thresholds ASSUMED.)"""
        mem=un.mem; pos=W.pos; h=mem['h']
        near=en[cKDTree(pos[m]).query(pos[en])[0]<15.0] if len(en) and len(m) else np.zeros(0,int)
        regs_=[r for r in np.unique(W.reg[near]) if r>=0]
        mine=float(W.morale[m].mean()) if len(m) else 0.0
        gave=[]
        for r in regs_:
            e=W.regs[r]; em=e.men[W.fit(e.men)]
            if len(em)==0 or e.mem.get('formation') in ('square',): continue
            theirs=float(W.morale[em].mean())
            # men who have just carried a post are in disorder among the buildings and yards: a counter-attack that
            # comes in before they are sorted out throws them out again (Hougoumont's north gate, closed by the
            # Coldstream reserve; Gemioncourt and Bossu Wood retaken). POST_DISORDER_S ASSUMED.
            fresh_post=T-e.mem.get('took_t',-1e9)<getattr(self.E,'POST_DISORDER_S',120.0)
            # so are men still following up their own successful charge: scattered by the chase, they had to go back
            # 'with calm' to their old line to re-form (Bugeaud, in Oman ch. IV) - as blown, scattered horse was beaten
            # by a fresh countercharge (Waterloo, the Union Brigade). Applying it to foot is ASSUMED.
            fresh_post=fresh_post or (e.mem.get('state')=='CHARGE' and bool(e.mem.get('pursuit')))
            # men with empty pouches cannot stop a charge with fire and do not stand to meet it: La Haye Sainte's
            # garrison, out of ammunition, was overrun (Baring: 'we will stand by you, but we must have ammunition'
            # - his account; erenow/Barbero; Wikipedia). Share out of rounds ASSUMED.
            dry=float((W.ammo[em]<=0).mean())>=getattr(self.E,'DRY_GIVE_SHARE',0.5)
            # a garrison behind its own walls is not rushed out of them by men merely steadier than it: only if it is
            # already wavering, out of cartridges, or has only just got in (Hougoumont's walls held all day against
            # assault after assault; La Haye Sainte fell when its ammunition was gone)
            walled=e.mem.get('all_round') and e.mem.get('state')=='HOLD' and not fresh_post
            if (not walled and (e.mem.get('cohesion_state',0)>=1 or theirs<mine-0.15)) or (walled and e.mem.get('cohesion_state',0)>=2) or fresh_post or dry:
                if e.mem.get('all_round') and e.mem.get('feature') is not None:
                    mem['took_post']=(e.mem['feature'],e.mem.get('side',1.0))
                e.mem.update(state='ROUT',t_state=T); W.morale[em]=np.minimum(W.morale[em],0.3); W.C.pinned[em]=0; W.abs_tgt[em]=np.nan
                W.Cmd.log.append((T,f'{e.name} gives way before the bayonets of {un.name}')); W.on_sound('shout',*W.unit_centre(e),reg=e.rid,sub='panic')
                gave.append(e)
        if gave and mem.get('storm_post') is not None:
            # sent to retake a post: having thrown the enemy out it stops there and holds the walls, not chasing him
            # on past them
            from battlesim.command.hierarchy import Order
            pl,ps_=mem['storm_post']; mem['storm_post']=None; mem.pop('storm',None); mem.pop('took_post',None)
            self.assign(W,un,Order('HOLD',un.id,'',pl,params=dict(side=ps_,ranks=2)),T)
            mem.update(took_t=T,pursuit=False,charge_to=None)
            if not hasattr(W,'post_events'): W.post_events=[]
            W.post_events.append((round(T,1),int(un.side),un.name))
            W.Cmd.log.append((T,f'{un.name} retakes the post and holds it')); W.on_sound('shout',*mem['c'],reg=un.rid,sub='cheer')
        elif gave:
            mem.update(pursuit=True,t_state=T,charge_to=mem['c']+h*80.0)       # 'some hundred yards' (Bugeaud) ~ 90 m
            W.on_sound('shout',*mem['c'],reg=un.rid,sub='cheer')
        else:
            mem.update(state='FIRE',t_state=T,fire_c=mem['c']-h*10.0,placed=True,support=False,retro=True,contact=None)
            W.Cmd.log.append((T,f"{un.name}: the charge is checked"))
    def _feature_facing(self,W):
        """men holding a wall or bank that turns (two or three sides of a farm) face out over the stretch they hold,
        not the battalion's general front: the men on a side wall look out over the side"""
        for un in W.regs:
            mem=un.mem; seg=mem.get('feature')
            if seg is None or mem.get('state')!='HOLD' or not mem.get('all_round') or not hasattr(seg,'N'): continue
            m=un.men[W.alive[un.men]]
            if len(m)==0: continue
            s,_=seg.project(W.pos[m]); n=-mem.get('side',1.0)*np.atleast_2d(seg.normal(s))
            W.slotface[m]=np.arctan2(n[:,1],n[:,0])
    # ------------------------------------------------------------------ the individual weapon
    def _wname(self,W,idx):
        ids=list(self.E.WEAPON_IDS)+['']; return np.array(ids,object)[np.minimum(W.weap[idx],len(ids)-1)]
    def _weapon_rate(self,W,idx):
        """loading rate factor: the weapon itself (E.RPM_FACTOR) and fouling after E.FOUL[weapon] rounds"""
        E=self.E; f=np.ones(len(idx)); RF=getattr(E,'RPM_FACTOR',{}); FO=getattr(E,'FOUL',{})
        if not RF and not FO: return f
        names=self._wname(W,idx)
        for wn in set(names):
            q=names==wn
            f[q]*=RF.get(wn,1.0)
            if wn in FO: f[q]/=1.0+np.maximum(0,W.nfired[idx[q]]-FO[wn])/E.FOUL_HALF
        return f
    def _misfire(self,W,idx,base):
        """chance each pull misfires: flat for the percussion cap, rising as the flint wears (E.FLINT)"""
        FL=getattr(self.E,'FLINT',None)
        if FL is None: return np.full(len(idx),base)
        n=W.nflint[idx].astype(float)
        p=np.interp(n,[0,FL['n_lo'],FL['n_hi']],[FL['p_lo'],FL['p_lo'],FL['p_hi']])
        p=p+np.maximum(0,n-FL['n_hi'])*(FL['p_hi']-FL['p_lo'])/(FL['n_hi']-FL['n_lo'])
        if W.ENV.rain>0.2: p=p*FL['rain_x']
        return np.minimum(p,FL['p_max'])
    def _sound_kind(self,W,idx):
        """'rifle' for rifled arms (rifle-musket, Baker), 'musket' for smoothbores - by the weapon's name"""
        return np.where(np.char.find(self._wname(W,idx).astype(str),'rifle')>=0,'rifle','musket')
    def wound(self,W,j,T):
        """a man is hit: killed, incapacitated, knocked out or walking wounded; wounds set health and bleeding"""
        E=self.E; rng=W.rng; pos=W.pos; hs=E.HIT_SPLIT; WD=E.WOUND
        if not W.alive[j]: return
        if getattr(W,'roles',None) is not None and W.roles.horse_hit(j,T): return      # the ball struck his horse
        up=W.alive&(W.cond<=WALKW)
        r_=rng.random()
        # how often a hit kills depends on what struck: per wound, ordnance about three times as lethal as firearms,
        # edged weapons a little under a quarter (BJMH 'Wounds and weapons in the Napoleonic War', French officers 1808-14);
        # sabre cuts, even to the head, usually healed (Larrey, via hroarr 'Wounds caused by the saber'). The other
        # outcomes keep their proportions.
        # The point kills more often than the edge (de Brack: 'Thrust, thrust ... you will throw to the ground all you
        # touch', via Gevaert, Acta Periodica Duellatorum 2016; a cut 'much easier to survive', ibid.): no count found,
        # THRUST_X ASSUMED.
        lm={'roundshot':3.0,'shell':3.0,'canister':3.0,'sabre':0.23,'lance':0.23,'bayonet':0.23,'sword':0.23*THRUST_X,'assegai':getattr(E,'ASSEGAI_KILL_X',1.0)}.get(W.cause[0],1.0)
        pk=min(0.75,hs['killed']*lm); r_=hs['killed']+(r_-pk)*(1-hs['killed'])/(1-pk) if r_>=pk else r_*hs['killed']/max(pk,1e-9)
        if W.cond[j]!=FIT or r_<hs['killed']:
            W.alive[j]=False; W.dead_t[j]=T; W.health[j]=0; W.bleed[j]=0; W.on_casualty(j,'killed')
        else:
            if r_<hs['killed']+hs['incap']: W.cond[j]=INCAP; kind='incap'; W.human.fallen(W,j,T)
            elif r_<hs['killed']+hs['incap']+hs['ko']: W.cond[j]=KO; W.ko_until[j]=T+rng.uniform(10,60); kind='ko'
            else: W.cond[j]=WALKW; kind='walking'
            # where he is hit (sim/wounds.py) sets how fast he bleeds: a ball through the belly more than one through the hand
            bf=1.0
            if getattr(W,'wounds',None) is not None:
                rec=W.wounds.draw(j,{'incap':'down','ko':'stunned','walking':'walking'}[kind],W.cause[0])
                if kind!='ko': bf=W.wounds.bleed_factor(rec)
            W.health[j]=min(W.health[j],rng.uniform(*WD[kind]['health'])); W.bleed[j]=max(W.bleed[j],rng.uniform(*WD[kind]['bleed'])*bf)
            W.on_casualty(j,{'incap':'incapacitated','ko':'stunned','walking':'wounded'}[kind])
            # a slight wound - a graze of the scalp or a flesh wound of the hand or arm - and a steady man stays in the
            # ranks: 15 of the 150 men of the 13th North Carolina knocked out on 1 July were back by 3 July (civilwartalk,
            # 'Walking wounded at Gettysburg'). Share ASSUMED so that about a tenth of walking wounded fight on.
            if kind=='walking' and getattr(W,'wounds',None) is not None:
                from battlesim.sim.wounds import P_IDX,F_FRACT
                slight=W.wounds.last[j] in (P_IDX['skull'],P_IDX['hand'],P_IDX['forearm'],P_IDX['upper arm'],P_IDX['shoulder'],P_IDX['face']) and not (W.wounds.flags[j]&F_FRACT)
                if slight and W.morale[j]>0.6 and rng.random()<0.25:
                    W.cond[j]=FIT; W.bleed[j]=0.0; W.health[j]=max(W.health[j],0.7)
                    W.on_casualty(j,'recovered','unknown',-1)
        if W.reg[j]>=0:
            nb=np.nonzero((W.reg==W.reg[j])&up)[0]; nb=nb[np.hypot(*(pos[nb]-pos[j]).T)<6]
            # a man struck down by a cannon shot frightens those round him more than one hit by a ball: soldiers' fear
            # of artillery against its share of casualties was 0.91, of infantry weapons 0.74 (Goldhamer, RAND RM-733,
            # Korea POW interviews, via DTIC AD0632254 Table 10): DERIVED x1.23
            W.human.comrade_hit(W,nb[nb!=j],mult=ART_FEAR if W.cause[0] in ('roundshot','shell','canister') else 1.0)
        if W.act[j]==1: W.act[j]=0                                # a straggler who is hit is no longer straggling
    def after_combat(self,W,T):
        E=self.E; pos=W.pos; sn=W.step_n; up=W.alive&(W.cond<=WALKW)
        # shock of a charge; wavering men caught at close quarters give up
        # (not while two lines stand face to face at the bayonet's point: _bayonet_decision settles that)
        chg=[r.rid for r in W.regs if r.mem.get('state')=='CHARGE' and (r.mem.get('contact') is None or r.mem.get('pursuit'))]
        if chg and sn%8==0:
            # horsemen's shock is handled by the cavalry rules (sim/behavior_napoleonic); this is foot against foot
            cm=np.nonzero(np.isin(W.reg,chg)&up&(W.cond==FIT)&(getattr(W,'arm',np.zeros(W.N,np.int8))==0))[0]
            if len(cm):
                ct=cKDTree(pos[cm])
                for sd in (0,1):
                    df=np.nonzero(up&(W.cond==FIT)&(W.side==sd)&~W.captured&(W.role==PRIVATE))[0]; df=df[~np.isin(W.reg[df],chg)]
                    if len(df)==0: continue
                    dq,iq=ct.query(pos[df],distance_upper_bound=40); k=np.isfinite(dq)&(W.side[cm[np.minimum(iq,len(cm)-1)]]!=sd)
                    # men behind a wall or bank the chargers must climb take the rush less hard, in the same proportion
                    # as fire passing them frightens them less (COVER_FEAR; a garrison at its loopholes faced
                    # assault after assault - Hougoumont)
                    kk=np.nonzero(k)[0]
                    if len(kk):
                        cfm_=W.TER.cover_factor(pos[df[kk]],pos[cm[iq[kk]]],np.array(MAN_H)[W.post[df[kk]]])
                        cf_=getattr(E,'COVER_FEAR',1.0)
                        W.morale[df[kk]]-=E.CHARGE_SHOCK*W.expf[df[kk]]*(1-cf_+cf_*cfm_)
                    # wavering men caught at close quarters give up; once their battalion has broken and runs, only the
                    # men the chargers actually overtake are taken (the rest get away - surrendering was hard and the
                    # pursuit short; Muir, ch. on the end of the combat). Distances and rates PLACEHOLDER
                    rout_=np.array([W.regs[r_].mem.get('state')=='ROUT' if r_>=0 else False for r_ in W.reg[df]])
                    rng_=W.rng.random(len(df))
                    # a man gives himself up only when the chargers are on him (within a bayonet's reach)
                    give=df[k&(W.morale[df]<0.6)&(dq<3.0)&np.where(rout_,rng_<0.04,rng_<0.15)]
                    if len(give):
                        W.captured[give]=True; W.cond[give]=WALKW; W.C.pinned[give]=0
                        for x in give: W.on_casualty(x,'captured','unknown',int(W.reg[cm[ct.query(pos[x])[1]]]))
        # men in a road being fired along by an enemy close by, and shaken, give themselves up
        if sn%8==4:
            for un in W.regs:
                if un.mem.get('state')!='HOLD' or not un.mem.get('enfilade'): continue
                m=un.men[W.fit(un.men)&(W.morale[un.men]<0.55)]
                if len(m)==0: continue
                foe=np.nonzero(up&(W.side!=un.side)&(W.cond==FIT)&(W.role==PRIVATE))[0]
                if len(foe)==0: continue
                dq,_=cKDTree(pos[foe]).query(pos[m],distance_upper_bound=100)
                give=m[np.isfinite(dq)&(W.rng.random(len(m))<0.04)]      # PLACEHOLDER rate
                if len(give):
                    W.captured[give]=True; W.cond[give]=WALKW; W.C.pinned[give]=0
                    for x in give: W.on_casualty(x,'captured','unknown',-1)
        # out of rounds: take cartridges from fallen comrades close by
        if sn%40==0:
            dry=np.nonzero(up&(W.ammo<=0)&(W.role==PRIVATE))[0]; donors=np.nonzero(((~W.alive)|(W.cond>=INCAP))&(W.ammo>0))[0]
            if len(dry) and len(donors):
                dq,iq=cKDTree(pos[donors]).query(pos[dry],distance_upper_bound=6.0)
                for a,dd,ii in zip(dry,dq,iq):
                    if np.isfinite(dd) and W.side[donors[ii]]==W.side[a]:
                        k=min(10,int(W.ammo[donors[ii]])); W.ammo[a]+=k; W.ammo[donors[ii]]-=k
        # walking wounded go to their own rear; prisoners are marched to the enemy's rear
        ww=np.nonzero(W.alive&(W.cond==WALKW))[0] if not (getattr(W,'roles',None) is not None and W.roles.on) else np.zeros(0,int)
        if len(ww):                     # (with roles on, sim/roles.py sends them to their dressing station)
            RR=np.array(W.spec['rear'],float); cap=W.captured[ww]
            rear=RR[np.where(cap,1-W.side[ww],W.side[ww]).astype(int)]
            W.want[ww]=np.array(rear,float); W.speed[ww]=np.where(cap,1.0,0.7); W.C.pinned[ww]=0
