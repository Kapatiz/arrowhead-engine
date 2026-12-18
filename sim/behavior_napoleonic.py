"""Regiment behaviour for 1815: everything in the musket-era behaviour, plus
- infantry formations: line (2 ranks British / 3 French), column, square (four deep, faces outward), rally square
  (a dense clump on the colours), and "rear rank, about face"
- spotting cavalry: mounted officers see over the rye, men on foot do not; galloping horses are heard close by
- the colonel's choice under time pressure: square if there is time, rally square if not, rear rank about if struck
  from behind, otherwise stand and volley; the time each needs comes from how far each man has to walk
- cavalry: approach at walk/trot, gallop, sprint; horses will not run onto a steady hedge of bayonets and swirl round
  it; loose or broken infantry are ridden down and sabred/lanced; colours draw the horsemen; after a charge they
  rally back and come again
- colours: carried by ensigns in the centre; lost if the bearers fall with enemy horsemen on them before a sergeant
  picks them up
Numbers are in eras/napoleonic_1815.py.
"""
import math, numpy as np
from scipy.spatial import cKDTree
from battlesim.core.geometry import Polyline, unit
from battlesim.sim.behavior_musket import Behavior as MusketBehavior, FIT, WALKW, INCAP, KO, PRIVATE, OFFICER, RIDER, COLORS, STAND, KNEEL, PRONE

class Behavior(MusketBehavior):
    # ================================================================== formations
    def formation(self,n,kind='line',spec=None):
        E=self.E; spec=spec or {}
        if spec.get('arm')=='cavalry':
            C=E.CAV; files=int(math.ceil(n/C['ranks'])); k=np.arange(n)
            return np.stack([(k%files-(files-1)/2)*C['file'],-(k//files)*C['rank_gap']],1)
        ranks=E.RANKS_BY_NATION.get(spec.get('nation','british'),2)
        k=np.arange(n)
        if kind in ('line','rear_about'):
            files=int(math.ceil(n/ranks))
            return np.stack([(k%files-(files-1)/2)*E.FILE_SPACING,-(k//files)*E.RANK_GAP],1)
        if kind=='column':                       # column of companies at quarter distance
            nc=E.COMPANIES_PER_REGIMENT; per=int(math.ceil(n/nc)); cf=int(math.ceil(per/ranks)); comp=k//per; j=k%per
            return np.stack([(j%cf-(cf-1)/2)*E.FILE_SPACING,-(j//cf)*E.RANK_GAP-comp*E.COLUMN_DISTANCE],1)
        if kind=='square':                       # hollow square, four deep, each face looking outward
            R=E.SQUARE_RANKS; per_face=int(math.ceil(n/4)); files=int(math.ceil(per_face/R)); half=files*E.FILE_SPACING/2+R*E.RANK_GAP
            out=np.zeros((n,2)); face=k//per_face; j=k%per_face; x=(j%files-(files-1)/2)*E.FILE_SPACING; d=half-(j//files)*E.RANK_GAP
            for f,(ax,ay) in enumerate([(0,1),(1,0),(0,-1),(-1,0)]):     # front, right, rear, left
                m=face==f; nx,ny=ax,ay; tx,ty=-ny,nx
                out[m,0]=nx*d[m]+tx*x[m]; out[m,1]=ny*d[m]+ty*x[m]
            return out
        if kind=='rally':                        # dense clump on the colours, roughly round
            r=E.RALLY_SQUARE_RADIUS_PER_SQRT_MAN*math.sqrt(n); a=k*2.399963; rr=r*np.sqrt((k+0.5)/n)
            return np.stack([rr*np.cos(a),rr*np.sin(a)],1)
        return super().formation(n,kind,spec)
    def slot_facing(self,un,ox,oy,kind):
        """direction each man faces in his formation, as an angle offset from the regiment's front"""
        if kind in ('square','rally'):
            # outward: a man at slot (ox across the front, oy along it) faces away from the centre. The world
            # direction is ox*l + oy*h, and l is h turned 90 degrees to the left, so the angle from the front is atan2(ox,oy)
            return np.arctan2(ox,oy)
        if kind=='rear_about':
            back=oy<-0.5*self.E.RANK_GAP                 # the rear rank faced about
            return np.where(back,math.pi,0.0)
        return np.zeros(len(ox))
    def reform(self,W,un,kind=None):
        m=self._fit_men(W,un); m=m[~W.skirm[m]]
        if len(m)==0: return
        kind=kind or un.mem.get('formation','line'); un.mem['formation']=kind; un.mem['formed_t']=W.T
        F=self.formation(len(m),kind,un.mem['spec'])
        if kind in ('square','rally'):
            # men take the nearest free post: closest-first assignment (keeps them walking short distances)
            c=un.mem['c']; h=un.mem['h']; l=un.mem['l']
            P=c[None]+np.outer(F[:,0],l)+np.outer(F[:,1],h)
            from scipy.optimize import linear_sum_assignment
            if len(m)<=900:
                D=np.linalg.norm(W.pos[m][:,None]-P[None],axis=2); ri,ci=linear_sum_assignment(D)
                W.slotx[m[ri]]=F[ci,0]; W.sloty[m[ri]]=F[ci,1]
            else:
                order=np.argsort(W.pos[m]@l); W.slotx[m[order]]=F[np.argsort(P@l),0]; W.sloty[m[order]]=F[np.argsort(P@l),1]
        else:
            rk=np.round(-W.sloty[m]/self.E.RANK_GAP); order=np.lexsort((W.slotx[m],rk))
            W.slotx[m[order]]=F[:,0]; W.sloty[m[order]]=F[:,1]
    def skip(self,un): return un.mem.get('arm')=='cavalry'
    # ================================================================== per step
    def step(self,W,T):
        E=self.E; sn=W.step_n
        if sn%8==1: self._anti_cavalry(W,T)
        super().step(W,T)
        self._cavalry(W,T)
        self._colours(W,T)
        # formation facing for every formed man (used for the fire arc and drawing)
        for un in W.regs:
            if un.mem.get('arm')=='cavalry': continue
            m=un.men; kind=un.mem.get('formation','line'); base=math.atan2(un.mem['h'][1],un.mem['h'][0])
            W.slotface[m]=base+self.slot_facing(un,W.slotx[m],W.sloty[m],kind)
            if kind in ('square','rally','rear_about') and un.mem.get('state') in ('FIRE','HOLD','ADV'):
                idle=m[W.ranks(m)]; W.face[idle]=W.slotface[idle]
        self._feature_facing(W)
        if sn%8==3:
            for un in W.regs:
                mem=un.mem
                if mem.get('arm')=='cavalry': continue
                m=un.men[W.ranks(un.men)]
                if len(m)==0: continue
                sl=mem['c'][None]+np.outer(W.slotx[m],mem['l'])+np.outer(W.sloty[m],mem['h'])
                at=np.hypot(*(W.pos[m]-sl).T)<1.5; mem['formed_frac']=float(at.mean())
                plant=mem.get('formation') in ('square','rally') and mem.get('state') in ('FIRE','HOLD') and mem['formed_frac']>0.8
                W.C.pinned[m]=np.where(plant&at,1,W.C.pinned[m]*(mem.get('state')=='HOLD'))
        if sn%4==0: self._melee(W,T)
    # ------------------------------------------------------------------ infantry against cavalry
    def _threat(self,W,un):
        """enemy horsemen this battalion knows about: seen by its mounted officers or anyone in the ranks, or heard galloping"""
        E=self.E; pos=W.pos
        cav=np.nonzero(W.alive&(W.cond==FIT)&(W.arm==1)&(W.side!=un.side)&(W.role==PRIVATE))[0]
        if len(cav)==0: return None
        c=un.mem['c']; d=np.hypot(*(pos[cav]-c).T); near=cav[d<900]; dn=d[d<900]
        if len(near)==0: return None
        o=np.argsort(dn)[:40:4]; s=near[o]; ds=dn[o]
        eyes=[x for x in un.officers if W.alive[x] and W.cond[x]==FIT]
        seen=np.zeros(len(s),bool)
        for e in eyes[:2]:
            blk,tr=W.TER.los(np.repeat(pos[e][None],len(s),0),pos[s],E.CAV['eye'],E.CAV['target_h'],n=30,vis_range=W.ENV.vis_range)
            seen|=(~blk)&(tr*W.ENV.sight_transmission(np.repeat(pos[e][None],len(s),0),pos[s])>0.25)
        fm=un.men[W.fit(un.men)][::25]
        if len(fm):
            dq,iq=cKDTree(pos[fm]).query(pos[s])
            blk,tr=W.TER.los(pos[fm[iq]],pos[s],1.6,E.CAV['target_h'],n=24,vis_range=W.ENV.vis_range)
            seen|=(~blk)&(tr>0.35)
        sp=np.hypot(W.C.vx[s],W.C.vy[s]); seen|=(sp>4.5)&(ds<E.HEAR_GALLOP_M)
        if not seen.any():
            # a neighbouring battalion may have shouted a warning: horsemen it saw coming on, close by
            from battlesim.sim.perception import known
            for r,cn in known(un,W.T,max_age=15.0,arm='cavalry').items():
                d=float(np.hypot(*(cn['pos']-c)))
                if d<E.REACT_GALLOP_M and cn['closing']>2.0 and not cn.get('own'):
                    return dict(man=-1,dist=d,closing=float(cn['closing']),dir=unit(cn['pos']-c),told=True)
            return None
        k=np.argmin(np.where(seen,ds,1e9)); j=s[k]
        v=np.array([W.C.vx[j],W.C.vy[j]]); toward=max(0.5,-(v@unit(pos[j]-c)))
        return dict(man=j,dist=float(ds[k]),closing=float(toward),dir=unit(pos[j]-c))
    def _time_to_form(self,W,un,kind):
        m=self._fit_men(W,un); F=self.formation(len(m),kind,un.mem['spec'])
        c=un.mem['c']; P=c[None]+np.outer(F[:,0],un.mem['l'])+np.outer(F[:,1],un.mem['h'])
        if len(m)==0: return 0.0
        d=np.sqrt(((W.pos[m][:,None]-P[None][:, ::max(1,len(P)//60)])**2).sum(-1)).min(1)
        return float(np.percentile(d,90)/1.3+4.0)
    def _anti_cavalry(self,W,T):
        E=self.E
        for un in W.regs:
            mem=un.mem
            # a battalion still waiting for its orders forms square just the same when horsemen come at it
            if mem.get('arm') in ('cavalry','artillery') or mem.get('state') in (None,'ROUT','RALLY','RETIRE'): continue
            th=self._threat(W,un)
            form=mem.get('formation','line')
            if th is None and form in ('square','rally','rear_about'):
                # horsemen that have drawn off to re-form are still there: a colonel stays in square while
                # enemy cavalry hovers within sight, and only deploys again once it has gone well away
                for o in W.regs:
                    if o.side==un.side or o.mem.get('arm')!='cavalry' or o.mem.get('state')=='ROUT': continue
                    if len(o.men[W.fit(o.men)])<20: continue
                    if float(np.hypot(*(o.mem['c']-mem['c'])))<E.CAV_STAY_SQUARE_M: mem['cav_seen']=T; break
            if th is None:
                if form in ('square','rally','rear_about') and T-mem.get('cav_seen',-1e9)>60 and mem.get('auto_form'):
                    self.reform(W,un,mem.get('pre_form','line')); mem['auto_form']=False; mem['hold_m']=E.HOLD_FIRE_M; mem['held']=False
                    if mem.get('deferred') is not None: o_=mem.pop('deferred'); super().assign(W,un,o_,T)
                continue
            mem['cav_seen']=T
            # cavalry far off is watched, not answered: colonels formed when horsemen came on at them
            if not (th['dist']<E.REACT_M or (th['closing']>4.0 and th['dist']<E.REACT_GALLOP_M)) and form not in ('square','rally','rear_about'):
                mem.pop('react_at',None); continue
            mem['held']=th['dist']>E.HOLD_FIRE_CAV and not mem.get('volleyed_cav'); mem['hold_m']=E.HOLD_FIRE_CAV
            if th['dist']<=E.HOLD_FIRE_CAV: mem['volleyed_cav']=True
            if form in ('square',) : continue
            # the colonel needs a moment to grasp it and give the word
            if 'react_at' not in mem or T-mem.get('react_set',-1e9)>30:
                comp=un.traits['competence']; mem['react_at']=T+W.rng.uniform(*E.ORDER_DELAY)*(1.4-0.8*comp); mem['react_set']=T
                continue
            if T<mem['react_at']: continue
            t_left=th['dist']/max(th['closing'],0.5)
            behind=float(th['dir']@mem['h'])<-0.5
            pre=form if form in ('line','column') else mem.get('pre_form','line')
            if form!='rally' and t_left>self._time_to_form(W,un,'square'): choice='square'
            elif form!='rally' and t_left>self._time_to_form(W,un,'rally')*0.8: choice='rally'
            elif behind and form=='line': choice='rear_about'
            else: choice=None
            if choice and choice!=form:
                mem['pre_form']=pre; mem['auto_form']=True; self.reform(W,un,choice)
                if mem.get('state') in ('ADV','WAIT','GIVE'): mem.update(state='FIRE',fire_c=mem['c'].copy(),placed=True)
                W.Cmd.log.append((T,f"{un.name}: {'forms square' if choice=='square' else 'forms a rally square' if choice=='rally' else 'rear rank, about face'}"))
                W.on_sound('shout',*mem['c'],reg=un.rid,sub='orders')
            mem.pop('react_at',None)
    # ------------------------------------------------------------------ cavalry
    def _horse_meet(self,W,un,o,T):
        """two bodies of horse meet: usually one turns before or at the shock. The side that is formed, moving and fresh
        wins; a line of horse standing to receive a charge, or one blown and scattered after its own charge, gives way.
        A fresh second line taking a disordered, tired enemy (in flank especially) almost always won (French cavalry
        doctrine as summarised on the Napoleonic Wargame Club board - secondary; Waterloo, the Union Brigade). The
        weights are ASSUMED. The loser rides back to rally; the winner pursues a short way and is itself now blown."""
        W_=W; C=self.E.CAV; pos=W.pos
        def score(u,moving):
            mm=self._fit_men(W,u)
            if len(mm)==0: return -9.0
            sc=float(W.morale[mm].mean())+0.8*u.mem.get('wind',1.0)
            if u.mem.get('state') in ('RALLY','ROUT'): sc-=0.8                       # scattered, re-forming
            if not moving: sc-=0.4                                                    # caught at the halt
            if u.mem.get('spec',{}).get('cav_type') in ('cuirassier','carabinier','dragoon') : sc+=0.1   # weight of horse and man
            return sc+W.rng.normal(0,0.15)
        moving_o=o.mem.get('state') in ('ADV','CHARGE')
        hd=o.mem.get('h',np.zeros(2)); flank=abs(float(un.mem['h']@hd))<0.5 or float(un.mem['h']@hd)>0.5
        a=score(un,True)+(0.3 if flank and o.mem.get('state')!='CHARGE' else 0.0); b=score(o,moving_o)
        win,lose=(un,o) if a>=b else (o,un)
        lc=lose.mem['c']; lh=lose.mem['h']
        lose.mem.update(state='RALLY',t_state=T,rally_pt=lc-lh*C['rally_back'] if lose.mem.get('state')!='RALLY' else lose.mem.get('rally_pt',lc-lh*C['rally_back']))
        mm=self._fit_men(W,lose); W.morale[mm]=np.minimum(W.morale[mm],0.45); lose.mem['beaten_t']=T
        win.mem.update(state='MELEE',t_state=T,tgt=lose.id,blow=(lose.rid,'front',False))
        W.Cmd.log.append((T,f"{lose.name} gives way before {win.name}"))
        W.on_sound('clash',*lose.mem['c'],reg=win.rid); W.on_sound('shout',*win.mem['c'],reg=win.rid,sub='cheer')
    @staticmethod
    def _blade(spec):
        """'sword' (the point) or 'sabre' (the edge). French heavy cavalry and dragoons were taught the thrust, light
        cavalry the cut (historyofwar 'Sabre (Napoleonic)'; PBS 'Weapons of the Grande Armee'); the British 1796 swords,
        light and heavy, were cutting blades (hroarr 'Napoleonic flame war: cut vs thrust'). A battle file can set
        spec['blade'] = 'thrust' or 'cut'."""
        b=spec.get('blade')
        if b is None: b='thrust' if spec.get('nation')=='french' and spec.get('cav_type') in ('cuirassier','carabinier','dragoon') else 'cut'
        return 'sword' if b=='thrust' else 'sabre'
    def _cav_target(self,W,un,horse_only=False,reach=700.0):
        """enemy horse in reach: blown or scattered horse first (see _horse_meet)"""
        from battlesim.sim.perception import known
        best=None; c=un.mem['c']
        for r,cn in known(un,W.T,max_age=20.0,arm='cavalry').items():
            o=W.regs[r]
            if o.side==un.side or cn['n']<20: continue
            d=float(np.hypot(*(cn['pos']-c)))
            if d>reach: continue
            sc=0.6+d/700-(0.5 if o.mem.get('state') in ('RALLY',) else 0)-(0.4 if o.mem.get('wind',1.0)<0.4 else 0)
            if best is None or sc<best[0]: best=(sc,o,cn['pos'])
        if horse_only or best is not None: return best
        return self._cav_target_foot(W,un)
    def _cav_target_foot(self,W,un):
        """the colonel picks the most promising enemy foot his regiment can see (or has just been told of) within
        700 m: broken > faltering > in line > column > square. He goes by what was seen, not where they really are."""
        from battlesim.sim.perception import known
        pos=W.pos; c=un.mem['c']; best=None
        for r,cn in known(un,W.T,max_age=20.0,arm='infantry').items():
            o=W.regs[r]
            if o.side==un.side or cn['n']<20: continue
            oc=cn['pos']; d=float(np.hypot(*(oc-c)))
            if d>700: continue
            fm=o.mem.get('formation','line'); look=cn.get('cs')
            score={'rally':1.0,'rear_about':0.9,'line':0.8,'column':1.1,'square':3.0}.get(fm,1.0)
            if look is not None and look>=4: score=0.0
            elif look is not None and look>=2: score=min(score,0.4)
            score+=d/700
            if best is None or score<best[0]: best=(score,o,oc)
        return best
    def _cavalry(self,W,T):
        E=self.E; C=E.CAV; pos=W.pos; DT=W.DT
        for un in W.regs:
            mem=un.mem
            if mem.get('arm')!='cavalry' or mem.get('staged'): continue
            st=mem.setdefault('state','WAIT'); m=self._fit_men(W,un)
            if len(m)==0: continue
            # the horses' wind: the gallop spends it, a walk or a halt gives it back. A charge faster than about 20 km/h
            # broke the formation and blew the horses (Wikipedia 'Horses in the Napoleonic Wars'). Rates ASSUMED.
            wind=mem.setdefault('wind',float(mem['spec'].get('wind',1.0)))
            rate={'CHARGE':-C['wind_sprint'],'MELEE':-C['wind_melee']}.get(st,C['wind_rest'] if st in ('WAIT','RALLY') else 0.0)
            if st=='ADV': rate=-C['wind_gallop'] if mem.get('galloping') else C['wind_rest']*0.3
            mem['wind']=float(np.clip(wind+rate*DT,0.0,1.0))
            if st=='WAIT':
                # cavalry kept in reserve goes for enemy horse that comes within reach - above all horse that is blown
                # and scattered after a charge (Waterloo: the Union Brigade, blown and scattered, was overwhelmed by a
                # countercharge of fresh French cuirassiers and lancers - warfarehistorynetwork, Warlord, history-hit)
                if W.step_n%8==(un.rid%8) and mem['wind']>0.5:
                    tg=self._cav_target(W,un,horse_only=True,reach=C['react_m'])
                    if tg is not None:
                        mem.update(state='ADV',t_state=T,tgt=tg[1].id,countercharge=True)
                        W.Cmd.log.append((T,f'{un.name} goes for {tg[1].name}'))
                continue
            lost=1-len(m)/len(un.men); mc=float(W.morale[m].mean())
            h=mem['h']; l=mem['l']; c=mem['c']
            if st in ('ADV','CHARGE','MELEE') and (mc<0.35 or lost>0.5):
                mem.update(state='RALLY',t_state=T,rally_pt=c-h*C['rally_back']); W.Cmd.log.append((T,f'{un.name} falls back to rally'));
            st=mem['state']
            if st=='ADV':
                tg=self._cav_target(W,un)
                if tg is not None:
                    mem['tgt']=tg[1].id; goal=tg[2]
                else: goal=mem.get('fire_c',c+h*100)
                d=goal-c; L=float(np.hypot(*d)); h=unit(d) if L>1 else h; mem['h']=h; mem['l']=np.array([-h[1],h[0]])
                v=C['trot'] if L>C['gallop_at'] else C['gallop']
                if mem['wind']<C['blown']: v=min(v,C['trot'])          # blown horses can do no more than trot
                mem['galloping']=v>C['trot']
                mem['c']=c+h*min(L,v*DT)
                if tg is not None and L<C['gallop_at'] and mem['wind']>=C['blown']:
                    mem.update(state='CHARGE',t_state=T,charges=mem.get('charges',0)+1); W.Cmd.log.append((T,f'{un.name} charges {tg[1].name}')); W.on_sound('shout',*c,reg=un.rid,sub='charge')
            elif st=='CHARGE':
                tgt=W.Cmd.u(mem['tgt']); tm=tgt.men[W.fit(tgt.men)]
                if len(tm)==0: mem['state']='ADV'; continue
                cols=[x for x in tgt.mem.get('colours',[]) if W.alive[x]]
                goal=pos[cols].mean(0) if cols and tgt.mem.get('formation')!='square' else np.median(pos[tm],0)
                d=goal-c; L=float(np.hypot(*d)); h=unit(d) if L>1 else h; mem['h']=h; mem['l']=np.array([-h[1],h[0]])
                v=C['sprint'] if L<C['sprint_at'] else C['gallop']
                if mem['wind']<C['blown']: v=C['trot']
                mem['c']=c+h*min(L,v*DT)
                horse_t=tgt.mem.get('arm')=='cavalry'
                if horse_t and L<C['meet_m']: self._horse_meet(W,un,tgt,T)
                near=cKDTree(pos[tm]).query(pos[m])[0]
                if not horse_t and ((near<4).mean()>0.15 or L<3):
                    mem.update(state='MELEE',t_state=T); mem.pop('n_at_contact',None)
                    # where does the blow land? from the front, the flank or the rear of the battalion - and is that side
                    # covered by its formation (a square faces every way; a rear rank faced about covers the rear only)
                    dot=float(mem['h']@tgt.mem['h']); tf=tgt.mem.get('formation','line')
                    blow='front' if dot<-0.5 else ('rear' if dot>0.5 else 'flank')
                    covered=tf in ('square','rally') or (blow=='front' and tf in ('line','column','rear_about')) or (blow=='rear' and tf=='rear_about')
                    mem['blow']=(tgt.rid,blow,covered); W.Cmd.log.append((T,f"{un.name} strikes {tgt.name} in the {blow}"))
            elif st=='MELEE':
                tgt=W.Cmd.u(mem['tgt']); tm=tgt.men[W.fit(tgt.men)]
                if len(tm): mem['c']=np.median(pos[m],0)
                # a charge spends itself quickly: against a steady formed body the horsemen swirl round it for a few
                # seconds and go off; against broken men they ride through and keep at it a little longer
                # is the battalion they hit formed, steady and facing them? (a square or a line with its rear rank faced
                # about faces every way; a plain line or column only to its front)
                covered=mem.get('blow',(None,None,False))[2]
                steady_t=(len(tm)>0 and covered and tgt.mem.get('cohesion_state',0)<2 and tgt.mem.get('formed_frac',0)>0.7
                          and tgt.mem.get('state') not in ('ROUT','RALLY'))
                lim=C['melee_vs_formed'] if steady_t else C['melee_vs_loose']
                n0=mem.setdefault('n_at_contact',len(m)); lossf=1-len(m)/max(n0,1)
                if T-mem['t_state']>lim or len(tm)<10 or lossf>C['melee_break_loss']:
                    mem.pop('n_at_contact',None)
                    mem.update(state='RALLY',t_state=T,rally_pt=mem['c']-mem['h']*C['rally_back'])
            elif st=='RALLY':
                d=mem['rally_pt']-c; L=float(np.hypot(*d)); mem['c']=c+unit(d)*min(L,C['trot']*DT) if L>1 else c
                W.morale[m]=np.minimum(1,W.morale[m]+0.006*DT)
                if L<2 and T-mem['t_state']>C['rally_time'] and mc>0.6 and mem.get('charges',0)<C['max_charges']:
                    mem.update(state='ADV',t_state=T); self.reform(W,un,'line')
            # ---- horsemen
            if st in ('CHARGE','MELEE'):                 # charging or cutting counts as fighting back (sim/human.py)
                if not hasattr(W,'last_fire_t'): W.last_fire_t=np.full(W.N,-1e9)
                W.last_fire_t[m]=T
            h=mem['h']; l=mem['l']; ox=W.slotx[m].astype(float); oy=W.sloty[m].astype(float)
            rag=0.4 if st=='ADV' else (2.0 if st=='CHARGE' else 4.0)
            ox=ox+W.jit[m,0]*rag; oy=oy+W.jit[m,1]*rag*0.5
            sl=mem['c'][None]+np.outer(ox,l)+np.outer(oy,h)
            if st=='MELEE':
                foe=np.nonzero(W.alive&(W.cond<=WALKW)&(W.side!=un.side)&~W.captured)[0]
                if len(foe):
                    dq,iq=cKDTree(pos[foe]).query(pos[m],distance_upper_bound=25); ok=np.isfinite(dq)
                    if ok.any():
                        j=foe[iq[ok]]; st_=self._steady_front(W,j,pos[m[ok]])
                        tgtp=pos[j].copy()
                        nrm=pos[m[ok]]-pos[j]; nrm/=np.linalg.norm(nrm,axis=1)[:,None]+1e-6
                        side_=np.array([nrm[:,1],-nrm[:,0]]).T
                        tgtp[st_]=pos[j][st_]+nrm[st_]*C['swirl_dist']+side_[st_]*4.0
                        sl[ok]=tgtp
            pull=sl-pos[m]; pl=np.hypot(pull[:,0],pull[:,1])+1e-6
            want=pull/pl[:,None]
            spd={'ADV':C['trot'],'CHARGE':C['sprint'],'MELEE':C['walk']*1.5,'RALLY':C['trot']}.get(st,C['walk'])
            sp=np.minimum(spd*1.15,np.maximum(0.3,pl*1.2))
            # horses will not run onto a steady hedge of bayonets: strip the inward part of their motion and swirl along it
            inf=np.nonzero(W.alive&(W.cond==FIT)&(W.side!=un.side)&(W.arm==0)&(W.role==PRIVATE))[0]
            if len(inf) and st in ('CHARGE','MELEE'):
                dq,iq=cKDTree(pos[inf]).query(pos[m],distance_upper_bound=C['refuse_dist']); ok=np.isfinite(dq)
                if ok.any():
                    j=inf[iq[ok]]; steady=self._steady_front(W,j,pos[m[ok]])
                    nrm=pos[m[ok]]-pos[j]; nrm/=np.linalg.norm(nrm,axis=1)[:,None]+1e-6
                    w=want[ok]; inward=(w*nrm).sum(1); w=np.where((steady&(inward<0))[:,None],w-inward[:,None]*nrm+np.array([nrm[:,1],-nrm[:,0]]).T*0.6,w)
                    want[ok]=w/(np.linalg.norm(w,axis=1)[:,None]+1e-6); sp[ok]=np.where(steady,np.minimum(sp[ok],2.5),sp[ok])
            W.want[m]=want; W.speed[m]=sp
            W.face[m]=np.arctan2(want[:,1],want[:,0])
            for k,o in enumerate(un.officers[:1]):
                if W.alive[o]:
                    p=mem['c']-h*6; d=p-pos[o]; L=np.hypot(*d); W.want[o]=d/max(L,1e-6); W.speed[o]=min(spd,L*1.5)
    def _steady_front(self,W,j,attacker_pos):
        """is infantryman j part of a steady front facing the horseman? (formed square/line/rally, facing him, the
        battalion not wavering). Steadiness is the battalion's, not each man's: a shaken man in a closed rank still
        stands in the rank. Cavalry succeeded when infantry wavered (Muir p.130)."""
        j=np.asarray(j,int); ap=np.asarray(attacker_pos,float).reshape(-1,2); ok=np.zeros(len(j),bool)
        if len(j)==0: return ok
        reg=W.reg[j]
        for r in np.unique(reg):
            if r<0: continue
            mem=W.regs[r].mem; fm=mem.get('formation','line')
            if mem.get('state') in ('ROUT','RALLY') or mem.get('cohesion_state',0)>=2: continue
            if mem.get('formed_frac',1.0)<0.8 and fm in ('square','rally','rear_about'): continue   # still forming: gaps
            if fm not in ('square','rally','line','rear_about','column'): continue
            sel=reg==r; jj=j[sel]; aa=ap[sel]
            ang=np.arctan2(aa[:,1]-W.pos[jj,1],aa[:,0]-W.pos[jj,0]); dif=np.abs((ang-W.slotface[jj]+np.pi)%(2*np.pi)-np.pi)
            o=(dif<math.radians(70))&(W.morale[jj]>0.0)&(W.act[jj]==0)
            if fm=='rally': o&=W.rng.random(len(jj))<0.7          # a rally square has gaps (PLACEHOLDER)
            ok[sel]=o
        return ok
    def _settle(self,fm): return {'square':25.0,'rally':10.0,'rear_about':6.0}.get(fm,0.0)   # PLACEHOLDER
    # ------------------------------------------------------------------ hand to hand
    def _melee(self,W,T):
        E=self.E; C=E.CAV; pos=W.pos; rng=W.rng; dt=4*W.DT; sn_=W.step_n
        cav=np.nonzero(W.alive&(W.cond==FIT)&(W.arm==1)&(W.role==PRIVATE))[0]
        if len(cav)==0: return
        inf=np.nonzero(W.alive&(W.cond<=WALKW)&~W.captured&((W.arm==0)|((W.arm==1)&(W.role==PRIVATE))))[0]   # men on foot, and enemy troopers
        # a gunner under his gun carriage is hard to reach from the saddle (Lippitt: the gunners may take refuge under the
        # carriages); he is struck only now and then (share ASSUMED)
        und=getattr(W,'under',None)
        if und is not None and und.any(): inf=inf[~und[inf]|(rng.random(len(inf))<0.25)]
        if len(inf)==0: return
        inf_all=inf
        # horsemen riding back to rally or running do not turn to fight: the losers of a cavalry fight are cut down
        # from behind (du Picq: the losses fall in the flight)
        flee=np.array([W.regs[r].mem.get('state') in ('RALLY','ROUT') and T-W.regs[r].mem.get('beaten_t',-1e9)<90 if r>=0 else False for r in W.reg[cav]])
        for sd in (0,1):
            hm=cav[(W.side[cav]==sd)&~flee]
            if len(hm)==0: continue
            inf=inf_all[W.side[inf_all]!=sd]                 # only the other side's men (own troopers would fill the nearest slots)
            if len(inf)==0: continue
            tr=cKDTree(pos[inf])
            reach=np.array([C['reach'].get(W.regs[W.reg[x]].mem['spec'].get('cav_type','hussar'),2.0) for x in hm])
            dq,iq=tr.query(pos[hm],k=3,distance_upper_bound=float(reach.max()))
            for a,(drow,irow) in enumerate(zip(dq,iq)):
                tgts=[inf[i] for d_,i in zip(drow,irow) if np.isfinite(d_) and d_<=reach[a] and W.side[inf[i]]!=sd]
                if not tgts: continue
                # colours first, then the nearest man
                j=next((t for t in tgts if W.role[t]==COLORS),tgts[0])
                if W.role[j]!=PRIVATE:
                    # an officer, sergeant or colour bearer among formed men is covered by their bayonets: judge the
                    # face by the nearest man in the ranks of his regiment
                    rk=W.regs[W.reg[j]].men if W.reg[j]>=0 else np.zeros(0,int); rk=rk[W.ranks(rk)] if len(rk) else rk
                    if len(rk):
                        dd=np.hypot(*(pos[rk]-pos[j]).T); k_=int(np.argmin(dd))
                        steady=bool(dd[k_]<2.5 and self._steady_front(W,np.array([rk[k_]]),pos[hm[a]][None])[0])
                    else: steady=False
                else:
                    steady=False if W.arm[j]==1 else self._steady_front(W,np.array([j]),pos[hm[a]][None])[0]
                ctype=W.regs[W.reg[hm[a]]].mem['spec'].get('cav_type','hussar')
                p=C['strike_vs_formed']+(C['lancer_bonus_vs_formed'] if ctype=='lancer' else 0) if steady else C['strike_vs_loose']
                if rng.random()<1-math.exp(-C['strike_rate']*dt*p):
                    W.cause=('lance' if ctype=='lancer' else self._blade(W.regs[W.reg[hm[a]]].mem['spec']),int(W.reg[hm[a]])); self.wound(W,j,T); W.on_sound('clash',*pos[j],reg=int(W.reg[hm[a]]))
                    W.morale[j]-=0.05
                # the man with the bayonet hits back
                if W.cond[j]==FIT and W.role[j]==PRIVATE and W.arm[j]==0 and rng.random()<1-math.exp(-C['bayonet_vs_horse']*dt*(1.0 if steady else 0.35)):
                    W.cause=('bayonet',int(W.reg[j])); self.wound(W,hm[a],T)
        # every foot soldier with a horseman inside bayonet reach goes for him (horsemen caught inside a square die fast)
        ft=np.nonzero(W.alive&(W.cond==FIT)&(W.arm==0)&(W.role==PRIVATE)&~W.captured)[0]
        if len(ft):
            dq,iq=cKDTree(pos[cav]).query(pos[ft],distance_upper_bound=2.2); ok=np.isfinite(dq)
            ft=ft[ok]; hv=cav[iq[ok]]; diff=W.side[ft]!=W.side[hv]; ft=ft[diff]; hv=hv[diff]
            if len(ft):
                # a horse shying at the face of a square is hard to reach; one that got inside, among the men, is not
                face=self._steady_front(W,ft,pos[hv])
                rate=C['bayonet_vs_horse']*np.where(face,C['bayonet_at_face'],1.0)
                hit=rng.random(len(ft))<1-np.exp(-rate*dt*W.morale[ft].clip(0.2,1))
                for x,f_ in zip(hv[hit].tolist(),ft[hit].tolist()):
                    if W.alive[x]: W.cause=('bayonet',int(W.reg[f_])); self.wound(W,x,T)
            # men near horsemen in the open lose heart; men in a steady square much less
        # broken or unformed men with a horseman on top of them throw down their muskets (a steady square never does)
        if sn_%16==0:
            # only horsemen still at it (charging or in the melee) stop to take prisoners, not those riding back
            busy_cav=np.array([W.regs[r].mem.get('state') in ('CHARGE','MELEE') if r>=0 else False for r in W.reg[cav]])
            loose=np.nonzero(W.alive&(W.cond==FIT)&(W.arm==0)&(W.role==PRIVATE)&~W.captured&(W.morale<0.45))[0] if busy_cav.any() else np.zeros(0,int)
            cav_=cav; cav=cav[busy_cav] if busy_cav.any() else cav
            if len(loose):
                dq_,iq_=cKDTree(pos[cav]).query(pos[loose],distance_upper_bound=4.0); ok_=np.isfinite(dq_)
                ok_&=W.side[cav[np.minimum(iq_,len(cav)-1)]]!=W.side[loose]
                cand=loose[ok_]; hpos=pos[cav[iq_[ok_]]]
                # a man still standing in a closed square does not give himself up on his own: only men of a battalion
                # that has broken, or one caught out of formation, are ridden down and taken
                if len(cand):
                    keep=np.array([not (W.regs[r].mem.get('formation') in ('square','rally') and W.regs[r].mem.get('formed_frac',0)>0.6
                                        and W.regs[r].mem.get('state')!='ROUT') if r>=0 else True for r in W.reg[cand]])
                    cand=cand[keep]; hpos=hpos[keep]
                if len(cand):
                    st_=self._steady_front(W,cand,hpos)
                    sel_=~st_&(rng.random(len(cand))<E.CAV_SURRENDER); give=cand[sel_]
                    if len(give):
                        W.captured[give]=True; W.cond[give]=WALKW; W.C.pinned[give]=0
                        for x,hp_ in zip(give,hpos[sel_]):
                            W.on_casualty(x,'captured','unknown',int(W.reg[cav[cKDTree(pos[cav]).query(hp_)[1]]]))
            cav=cav_
        # between charges a formed square steadies itself: officers dress the ranks, the men see the horsemen go off
        for un in W.regs:
            mm=un.mem
            if mm.get('arm')=='cavalry' or mm.get('formation') not in ('square','rally') or mm.get('formed_frac',0)<0.8: continue
            fm_=un.men[W.fit(un.men)]
            if len(fm_)==0: continue
            dq_=cKDTree(pos[cav]).query(pos[fm_].mean(0))[0]
            if dq_>60: W.morale[fm_]=np.minimum(1.0,W.morale[fm_]+E.SQUARE_RECOVER*dt)
        near=np.nonzero(W.alive&(W.cond==FIT)&(W.arm==0))[0]
        if len(near):
            dq,iq=cKDTree(pos[cav]).query(pos[near],distance_upper_bound=50)
            ok=np.isfinite(dq)&(W.side[cav[np.minimum(iq,len(cav)-1)]]!=W.side[near])
            nn=near[ok]
            if len(nn):
                # men who stand in a formed face looking at the horsemen are frightened much less than men caught
                # side-on, from behind or out of their ranks (Muir p.130: cavalry worked through fear)
                hv=cav[np.minimum(iq,len(cav)-1)][ok]
                steady=self._steady_front(W,nn,pos[hv])
                # judge each battalion by the face the horsemen are actually at: for every horseman close by, is the
                # man nearest him standing formed and facing him? (a rear rank faced about covers the back of a line;
                # nothing covers the end of a line)
                face_ok={}
                hc=cav[(W.side[cav]!=W.side[nn[0]]) if len(nn) else np.zeros(len(cav),bool)] if False else cav
                for r in np.unique(W.reg[nn]):
                    if r<0: continue
                    rm=W.regs[r].men[W.ranks(W.regs[r].men)]
                    if len(rm)==0: continue
                    foe=cav[W.side[cav]!=W.regs[r].side]
                    if len(foe)==0: continue
                    dh,ih=cKDTree(pos[rm]).query(pos[foe],distance_upper_bound=6.0); okh=np.isfinite(dh)
                    if okh.sum()<1: continue
                    st_=self._steady_front(W,rm[ih[okh]],pos[foe[okh]])
                    face_ok[r]=(int(okh.sum()),float(st_.mean()))
                sf=np.array([face_ok.get(r,(0,1.0))[1] for r in W.reg[nn]])
                fm=np.array([W.regs[r].mem.get('formation','line') if r>=0 else 'line' for r in W.reg[nn]])
                shock=np.where(steady|(sf>0.5),E.CAV_SHOCK_LINE*0.15,np.where(fm=='rally',E.CAV_SHOCK_LINE*0.5,E.CAV_SHOCK_LINE))
                W.morale[nn]-=shock*dt*W.expf[nn]; W.last_supp[nn]=T
                # horsemen in among the flank or rear of a line or column: the whole battalion goes to pieces quickly
                # (Wikipedia, Line (formation): flank/rear charges usually broke cohesion completely unless it formed square)
                for cu in W.regs:
                    bl=cu.mem.get('blow')
                    if cu.mem.get('arm')!='cavalry' or cu.mem.get('state')!='MELEE' or bl is None or bl[2]: continue
                    r=bl[0]
                    if face_ok.get(r,(0,1.0))[0]>=5:
                        rm=W.regs[r].men[W.ranks(W.regs[r].men)]
                        W.morale[rm]-=E.CAV_ROLLUP*dt*W.expf[rm]; W.last_supp[rm]=T
    # ------------------------------------------------------------------ colours
    def _colours(self,W,T):
        pos=W.pos
        for un in W.regs:
            cols=un.mem.get('colours',[])
            if not cols: continue
            c=un.mem.get('c'); h=un.mem['h']; l=un.mem['l']; st=un.mem.get('state')
            for k,x in enumerate(cols):
                if W.alive[x] and W.cond[x]==FIT and not W.captured[x]:
                    if st=='ROUT': d_=-h+W.rng.normal(0,0.3,2); W.want[x]=d_/np.linalg.norm(d_); W.speed[x]=2.4; continue
                    p=c+l*(k-0.5)*1.2-h*(0 if un.mem.get('formation') in ('square','rally') else 1.0); d=p-pos[x]; L=np.hypot(*d)
                    W.want[x]=d/max(L,1e-6); W.speed[x]=min(2.0,L*1.5)
                    continue
                key=f'colour_{k}'
                if un.mem.get(key+'_lost') or un.mem.get(key+'_saved_t',0)>T: continue
                # bearer down: a sergeant nearby picks it up, unless enemy horsemen are on it
                foe=np.nonzero(W.alive&(W.cond==FIT)&(W.side!=un.side)&(W.arm==1))[0]
                fr=un.men[W.fit(un.men)]
                df=np.hypot(*(pos[foe]-pos[x]).T).min() if len(foe) else 1e9
                dr=np.hypot(*(pos[fr]-pos[x]).T) if len(fr) else np.array([1e9])
                dwell=un.mem.get(key+'_dwell',0.0)
                if df<2.5 and dr.min()>4.0: un.mem[key+'_dwell']=dwell+W.DT
                else: un.mem[key+'_dwell']=0.0
                if un.mem[key+'_dwell']>3.0:
                    un.mem[key+'_lost']=True; W.Cmd.log.append((T,f"{un.name}: {'King' if k==0 else 'Regimental'}'s Colour taken")); W.on_sound('shout',*pos[x],sub='cheer')
                elif dr.min()<2.5:
                    nb=fr[np.argmin(dr)]; W.role[nb]=COLORS; un.mem['colours'][k]=nb; un.men=un.men[un.men!=nb]
                    un.mem[key+'_saved_t']=T+5

    # ================================================================== orders for cavalry
    def assign(self,W,un,o,T):
        if un.mem.get('arm')!='cavalry':
            # a battalion standing in square with horsemen about does not deploy to advance: the order waits
            if un.mem.get('formation') in ('square','rally','rear_about') and un.mem.get('auto_form') and T-un.mem.get('cav_seen',-1e9)<60 \
               and o.kind in ('ATTACK','MOVE','RELIEVE','SUPPORT','REINFORCE'):
                un.mem['deferred']=o; W.Cmd.log.append((T,f'{un.name}: stays in square, order held until the cavalry is gone')); return
            return super().assign(W,un,o,T)
        mem=un.mem; obj=o.objective
        pts=np.asarray(obj.P if isinstance(obj,Polyline) else obj,float).reshape(-1,2)
        mem.update(task=o.kind,state='ADV' if o.kind=='ATTACK' else mem.get('state','WAIT'),fire_c=pts.mean(0),t_state=T)
        if o.kind=='WITHDRAW': mem.update(state='RALLY',rally_pt=mem['c']-mem['h']*300,t_state=T)
