"""Behaviour bench: run the standard scenes with several random seeds and measure what happened.

    python3 -m battlesim.bench.run_bench [tag] [seeds] [scene,scene,...]

Writes bench/results/<tag>.jsonl (one line per run) and bench/results/<tag>.md (summary against TARGETS.md).
Runs two simulations at a time (the workspace has two cores).
"""
import sys, os, json, time, math, importlib, multiprocessing as mp
import numpy as np
sys.path.insert(0,'/home/claude')
HERE=os.path.dirname(os.path.abspath(__file__))

def _world(scene_name,seed):
    from battlesim.bench.scenes import scene
    from battlesim.sim.run import ERAS,_cls
    from battlesim.sim.world import World
    spec=scene(scene_name,seed); em,dc,bc=ERAS[spec['era']]
    return World(spec,importlib.import_module(em),_cls(dc),_cls(bc),seed=1000+seed),spec

def run_one(args):
    scene_name,seed=args
    from battlesim.sim.world import World, FIT
    t0=time.time(); W,spec=_world(scene_name,seed)
    from battlesim.core.environment import clock
    dur=clock(spec['end'])-clock(spec['start'])
    N=W.N; prev_mov=np.zeros(N,bool); still=np.full(N,10.0); starts=[]   # (t, man)
    trans={u.rid:[] for u in W.regs}; last_state={u.rid:None for u in W.regs}; tasks={u.rid:[] for u in W.regs}
    last_cs={u.rid:None for u in W.regs}; cs_trans={u.rid:[] for u in W.regs}
    rag=[]; inside_max={u.rid:0 for u in W.regs}; dist_first=None; t_first=None; cen_d=[]; gun_sh=[]; t_close=None
    W._bench_cas=[]
    while W.T<dur:
        n0=len(getattr(W,'casualties',[]))
        W.step()
        for e in W.casualties[n0:]:
            if e[2] in (0,1,3,4): W._bench_cas.append((e[0],e[1]))
        v=np.hypot(W.C.vx,W.C.vy); mov=v>0.5
        st_=mov&~prev_mov&(still>=2.0)&W.alive
        if st_.any(): starts+= [(W.T,int(j)) for j in np.nonzero(st_)[0]]
        still=np.where(mov,0.0,still+W.DT); prev_mov=mov
        if W.step_n%8==0:
            for u in W.regs:
                s=u.mem.get('state')
                if s!=last_state[u.rid]: trans[u.rid].append((round(W.T,1),s)); last_state[u.rid]=s
                tk=u.mem.get('task')
                if tk and (not tasks[u.rid] or tasks[u.rid][-1][1]!=tk): tasks[u.rid].append((round(W.T,1),tk))
                cs=u.mem.get('cohesion_state')
                if cs!=last_cs[u.rid]: cs_trans[u.rid].append((round(W.T,1),cs)); last_cs[u.rid]=cs
            # raggedness: how far formed men stand from their place while the battalion stands or advances in order
            for u in W.regs:
                if u.mem.get('arm')=='cavalry' or u.mem.get('state') not in ('ADV','FIRE'): continue
                m=u.men[W.fit(u.men)]
                if len(m)<20: continue
                sl=u.mem['c'][None]+np.outer(W.slotx[m],u.mem['l'])+np.outer(W.sloty[m]+W.ydep[m],u.mem['h'])
                rag.append(float(np.median(np.hypot(*(W.pos[m]-sl).T))))
            # horsemen inside a square
            cav=np.nonzero(W.alive&(W.cond==FIT)&(W.arm==1))[0]
            for u in W.regs:
                if u.mem.get('formation') not in ('square','rally') or u.mem.get('arm')=='cavalry': continue
                m=u.men[W.fit(u.men)]
                if len(m)<20 or len(cav)==0: continue
                c=np.median(W.pos[m],0); r=np.hypot(*(W.pos[m]-c).T); rin=np.percentile(r,15)*0.9
                d=np.hypot(*(W.pos[cav]-c).T); k=int(((d<rin)&(W.side[cav]!=u.side)).sum())
                inside_max[u.rid]=max(inside_max[u.rid],k)
            # gunners when enemy horsemen are at the guns: in a square or under the carriages?
            art=getattr(W,'art',None)
            if art is not None and getattr(art,'g',None) and len(cav):
                for sd in (0,1):
                    gs=[g for g in art.g if g['side']==sd]
                    hc=cav[W.side[cav]!=sd]
                    if not gs or not len(hc): continue
                    gp=np.array([g['pos'] for g in gs]); dd=np.hypot(*(W.pos[hc][:,None,:]-gp[None]).transpose(2,0,1)).min()
                    if dd>40: continue
                    crew=np.array([m for g in gs for m in g['crew'] if W.alive[m] and W.cond[m]==0 and not W.captured[m]],int)
                    if not len(crew): continue
                    safe=np.asarray(getattr(W,'under',np.zeros(W.N,bool)))[crew].copy()
                    for u in W.regs:
                        if u.side!=sd or u.mem.get('formation')!='square': continue
                        m=u.men[W.fit(u.men)]
                        if len(m)<20: continue
                        c=np.median(W.pos[m],0); r=np.hypot(*(W.pos[m]-c).T); rin=np.percentile(r,15)*0.9
                        safe|=np.hypot(*(W.pos[crew]-c).T)<rin
                    gun_sh.append(float(safe.mean())); t_close=W.T if t_close is None else t_close
            # distance between opposing infantry when the first shot is fired
            if t_first is None and sum(W.stats['shots'])>0:
                t_first=W.T; inf=[u for u in W.regs if u.mem.get('arm')!='cavalry']
                if len(inf)>=2:
                    a=[W.unit_centre(u) for u in inf if u.side==0]; b=[W.unit_centre(u) for u in inf if u.side==1]
                    if a and b: dist_first=float(min(np.hypot(*(p-q)) for p in a for q in b))
            if W.step_n%80==0:
                a=[W.unit_centre(u) for u in W.regs if u.side==0 and W.unit_strength(u)>10]; b=[W.unit_centre(u) for u in W.regs if u.side==1 and W.unit_strength(u)>10]
                if a and b: cen_d.append((round(W.T),float(min(np.hypot(*(p-q)) for p in a for q in b))))
    sdl=W.stats.get('shot_d',([],[]))
    shot_d=[float(np.median(x)) if len(x) else None for x in sdl]
    out=dict(scene=scene_name,seed=seed,wall_s=round(time.time()-t0,1),T=round(W.T,1),shots=W.stats['shots'],hits=W.stats['hits'],shot_d=shot_d,
             t_first_shot=t_first,dist_first_shot=dist_first,centre_dist=cen_d,ragged_m=(float(np.median(rag)) if rag else None),regs=[],post_events=list(getattr(W,'post_events',[])))
    for u in W.regs:
        m=u.men; al=W.alive[m]; cd=W.cond[m]
        r=dict(name=u.name,side=int(u.side),arm=u.mem.get('arm'),n=int(len(m)),fit=int(W.fit(m).sum()),killed=int((~al).sum()),
               wounded=int((al&(cd>0)&~W.captured[m]).sum()),captured=int(W.captured[m].sum()),
               states=trans[u.rid],cohesion=cs_trans[u.rid],tasks=tasks[u.rid],routed=any(s=='ROUT' for _,s in trans[u.rid]),
               charges=int(u.mem.get('charges',0)),colours_lost=int(sum(1 for k in range(2) if u.mem.get(f'colour_{k}_lost'))),
               inside_max=inside_max[u.rid],formation=u.mem.get('formation'),line_fire_t0=u.mem.get('line_fire_t0'),
               line_fire_dist=u.mem.get('line_fire_dist'),given=u.mem.get('given'),stragglers=int((W.act[m]==1).sum()),
               carriers=int((W.act[m]==2).sum()),final_state=u.mem.get('state'),fell_inner=bool(u.mem.get('fell_inner')),final_cohesion=u.mem.get('cohesion_state'))
        # synchrony: share of a battalion's men who start moving in the same second (within a 20 s window round each peak)
        ms=set(m.tolist()); ts=np.array([t for t,j in starts if j in ms])
        if len(ts)>=30:
            sec=np.floor(ts).astype(int); cnt=np.bincount(sec-sec.min()); peaks=[]
            for p in np.argsort(cnt)[::-1][:3]:
                win=cnt[max(0,p-10):p+11].sum()
                if win>=30: peaks.append(cnt[p]/win)
            r['sync_peak_share']=float(max(peaks)) if peaks else None
            pk=sec.min()+int(np.argmax(cnt)); near=ts[np.abs(ts-(pk+0.5))<10]
            r['start_iqr_s']=float(np.subtract(*np.percentile(near,[75,25]))) if len(near)>=10 else None
        out['regs'].append(r)
    # who is exposed: summed hit chance of the shots aimed at each man, officers against enlisted men (Fox)
    ex=getattr(W,'exposure',np.zeros(W.N)); kind=W.leaders.kind if getattr(W,'leaders',None) is not None else np.zeros(W.N,np.int8)
    out['exposure']={}
    for sd in (0,1):
        inreg=(W.reg>=0)&(W.side==sd)&(np.array([W.regs[r].mem.get('arm')=='infantry' if r>=0 else False for r in W.reg]))
        off=inreg&((kind==1)|(kind==2)); enl=inreg&~off
        if off.sum() and enl.sum():
            dn=lambda m: float(((~W.alive[m])|(W.cond[m]>0)|W.captured[m]).mean())
            out['exposure'][sd]=dict(off=float(ex[off].mean()),enl=float(ex[enl].mean()),
                                    ratio=float(ex[off].mean()/max(ex[enl].mean(),1e-9)),off_n=int(off.sum()),
                                    off_down=dn(np.nonzero(off)[0]),enl_down=dn(np.nonzero(enl)[0]))
    out['art_shots']=int(getattr(W,'art_shots',0))
    # when each regiment's men went down (killed, wounded, captured), for rate checks
    out['cas_t']={}
    for e in getattr(W,'cas_all',[]): pass
    cl=getattr(W,'_bench_cas',None)
    if cl:
        for u in W.regs:
            ms=set(u.men.tolist()); out['cas_t'][u.name]=[round(t,1) for t,m in cl if m in ms]
    if gun_sh:
        out['gun_shelter']=float(np.median(gun_sh)); out['gun_close_t']=t_close
        ls=[g.get('last_shot',-1e9) for g in W.art.g]; out['gun_resume']=bool(max(ls)>t_close+20.0)
        cr=np.array([m for g in W.art.g for m in g['crew']],int)
        out['gun_crew_down']=float(((~W.alive[cr])|(W.cond[cr]>0)|W.captured[cr]).mean())
    # where the men stand at the end: in cover against the enemy (cover factor < 0.6 standing), hidden from his guns
    from battlesim.core.terrain import MAN_H
    guns=np.array([g['pos'] for g in getattr(getattr(W,'art',None),'g',[])]) if getattr(getattr(W,'art',None),'g',None) else np.zeros((0,2))
    for g_,u in zip(out['regs'],W.regs):
        if u.mem.get('arm')!='infantry': continue
        m=u.men[W.fit(u.men)]
        if len(m)==0: continue
        foe=np.nonzero(W.alive&(W.side!=u.side)&(W.cond==FIT))[0]
        if len(foe):
            thr=W.pos[foe].mean(0)-W.pos[m].mean(0); thr=thr/max(np.linalg.norm(thr),1e-6)
            g_['in_cover']=float((W.TER.cover_map(W.pos[m],thr,MAN_H[0])<0.6).mean())
        eg=np.array([g['pos'] for g in W.art.g if g['side']!=u.side]) if len(guns) else np.zeros((0,2))
        if len(eg):
            mm=m[::5]; A=np.repeat(eg,len(mm),0); B=np.tile(W.pos[mm],(len(eg),1)); hh=np.tile(np.array(MAN_H)[W.post[mm]]*0.9,len(eg))
            blk,tr=W.TER.los(A,B,1.3,hh,n=30); vis=np.where(blk,0.0,tr).reshape(len(eg),len(mm)).max(0)
            g_['hidden']=float((vis<=0.15).mean())
    out['leader_log']=[(round(t,1),x) for t,x in W.leaders.log][:100] if getattr(W,'leaders',None) is not None else []
    out['log']=[(round(t,1),x) for t,x in W.Cmd.log][:300]
    return out

def main():
    tag=sys.argv[1] if len(sys.argv)>1 else time.strftime('%m%d_%H%M')
    seeds=int(sys.argv[2]) if len(sys.argv)>2 else 4
    from battlesim.bench.scenes import SCENES
    sc=sys.argv[3].split(',') if len(sys.argv)>3 else SCENES
    os.makedirs(os.path.join(HERE,'results'),exist_ok=True); path=os.path.join(HERE,'results',f'{tag}.jsonl')
    # scenes whose checks are borderline or count only a handful of men get twice the runs, so a pass or fail is not
    # one lucky seed (with 3 runs the flank checks swung between 1/3 and 3/3 on the same code)
    EXTRA={'flank_attack_1862':2,'assault_wall_1862':2,'cover_hold_1862':2,'lane_misread':2,'lane_hold':2,
           'firefight_1815':2,'firefight_1862':2,'artillery_open':2}
    if os.environ.get('NO_EXTRA'): EXTRA={}
    jobs=[(s,k) for s in sc for k in range(seeds*EXTRA.get(s,1))]
    # RESUME=1: keep the runs already in the file (a bench cut off by a restart carries on where it stopped)
    mode='w'
    if os.environ.get('RESUME') and os.path.exists(path):
        done={(r['scene'],r['seed']) for r in map(json.loads,open(path)) }
        jobs=[j for j in jobs if j not in done]; mode='a'
        print(f'resuming: {len(done)} runs kept, {len(jobs)} to go',flush=True)
    t0=time.time()
    with mp.Pool(2) as pool, open(path,mode) as f:
        for r in pool.imap_unordered(run_one,jobs):
            f.write(json.dumps(r)+'\n'); f.flush()
            print(f"{r['scene']:>18} seed {r['seed']}  {r['wall_s']:6.1f}s  "+' | '.join(f"{g['name'][:18]}: fit {g['fit']}/{g['n']} cap {g['captured']} {'ROUT' if g['routed'] else ''} sync {g.get('sync_peak_share')}" for g in r['regs']),flush=True)
    print(f'done in {time.time()-t0:.0f}s -> {path}')
    from battlesim.bench.report import report
    print(report(path))

if __name__=='__main__': main()
