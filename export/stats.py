"""Battle statistics for the UI / live-statistics chat (format: export/STATS.md).

    python3 -m battlesim.export.stats <battle> [run_dir] [step_s]

Every run records statistics as it goes (World.stat_frame every second -> stats_NN.pkl, World.on_casualty for every
man -> cas_NN.npy, and the command log). This turns them into <run_dir>/stats.json (+ stats_sides.csv) with:
the order of battle, a time series per side and per regiment, every casualty as it happened, events placed on the
map, and a ranked list of notable moments ("highlights") to choose call-outs from. Runs made before stats recording
existed are read from their position records instead (casualties then carry no cause and no attacker).
"""
import sys, os, re, json, glob, pickle, importlib, math
import numpy as np
sys.path.insert(0,'/home/claude')

FORMAT='arrowhead-stats/2'
COHESION=['steady','shaken','wavering','falling back','broken']
ROLES=['private','officer','courier','colour bearer','sergeant','musician','surgeon','stretcher-bearer','driver','pioneer','signalman']
KINDS=[('courier',r'courier sent|courier to .* hit|order lost'),
       ('colour_lost',r'Colour taken'),
       ('commander_down',r'commander down'),
       ('break',r'\bbreaks\b'),
       ('strike',r'strikes .* in the (front|flank|rear)'),
       ('charge',r'\bcharges\b'),
       ('formation',r'forms square|rally square|about face|stays in square'),
       ('morale',r'is wavering|is falling back|gives ground|halts and fires again|withdraws in order|advance stalls|follows .* back'),
       ('fire',r'opens fire|stands and fires|halts and opens fire'),
       ('move',r'moves onto|falls back to rally|presses forward|halts to dress|skirmishers fall back'),
       ('order',r': (ATTACK|HOLD|SUPPORT|MOVE|REINFORCE|WITHDRAW|REFUSE_FLANK|RELIEVE)\b|relieve')]
CAUSE_NAMES=['unknown','musket','rifle','lance','sabre','bayonet','roundshot','shell','canister','bled','trampled','sword','assegai']
KIND_NAMES=['killed','incapacitated','stunned','wounded','captured','died of wounds','recovered','unhorsed','evacuated']

def _clock(t0,t):
    s=int(round(t0+t)); return f'{s//3600:02d}:{s//60%60:02d}:{s%60:02d}'

# ================================================================================ reading a run
def _series_from_stats(run_dir):
    out=[]
    for f in sorted(glob.glob(os.path.join(run_dir,'stats_*.pkl'))): out+=pickle.load(open(f,'rb'))
    return out
def _casualties_from_files(run_dir):
    fs=sorted(glob.glob(os.path.join(run_dir,'cas_*.npy')))
    if not fs: return None
    a=[x for x in (np.load(f) for f in fs) if len(x)]
    return np.concatenate(a) if a else np.zeros((0,7))
def _wounds_from_files(run_dir,cas_files_rows):
    """wnd_NN.npy rows line up with cas_NN.npy rows (sim/wounds.py); runs made before wounds were recorded get -1 rows"""
    out=[]
    for f,n in cas_files_rows:
        g=f.replace('cas_','wnd_')
        a=np.load(g) if os.path.exists(g) else None
        if a is None or len(a)!=n: a=np.tile(np.array([-1,-1,-1,-1,0,0],np.int16),(n,1))
        out.append(a.reshape(-1,6))
    return np.concatenate(out) if out else np.zeros((0,6),np.int16)
def _from_records(W,run_dir):
    """older runs: per-second regiment rows and casualties worked out from the saved positions and conditions"""
    from battlesim.sim.world import World
    regs=W.regs; series=[]; cas=[]; prev=None; pcap=None
    offs=[np.nonzero((W.reg==k)&(W.role==1))[0] for k in range(len(regs))]
    for f in sorted(glob.glob(os.path.join(run_dir,'rec_*.pkl'))):
        for r in pickle.load(open(f,'rb')):
            t=float(r['t']); s=r['s'].astype(np.int16); al=s>=8; cd=s%8
            cap=np.zeros(len(s),bool); cap[r['cap']]=True
            P=np.stack([r['x'].astype(np.float32)/10,r['y'].astype(np.float32)/10],1)
            if prev is not None:
                for j in np.nonzero((s!=prev)|(cap!=pcap))[0]:
                    a0=prev[j]>=8; c0=prev[j]%8; a1=s[j]>=8; c1=s[j]%8
                    if cap[j] and not pcap[j]: k='captured'
                    elif a0 and not a1: k='killed' if c0==0 else 'died_of_wounds'
                    elif a1 and c0==0 and c1==1: k='wounded'
                    elif a1 and c0==0 and c1==2: k='incapacitated'
                    elif a1 and c0==0 and c1==3: k='stunned'
                    elif a1 and c0==3 and c1==0: k='recovered'
                    else: continue
                    cas.append((t,int(j),World.CASUALTY_KINDS.index(k),0,-1,float(P[j,0]),float(P[j,1])))
            prev=s.copy(); pcap=cap.copy()
            fit=al&(cd==0)&~cap; rows=np.full((len(regs),len(World.STAT_COLS)),np.nan,np.float32)
            forms=r.get('forms') or [u.mem.get('formation','line') for u in regs]; hs=r.get('h') or [tuple(u.mem['h']) for u in regs]
            for k,u in enumerate(regs):
                m=u.men; ff=m[fit[m]]
                rows[k,0]=len(ff); rows[k,1]=(~al[m]).sum(); rows[k,2]=(al[m]&((cd[m]==1)|(cd[m]==2))&~cap[m]).sum()
                rows[k,3]=(al[m]&(cd[m]==3)).sum(); rows[k,4]=cap[m].sum(); rows[k,5]=0
                st=r['states'][k]; rows[k,6]=World.STATE_NAMES.index(st) if st in World.STATE_NAMES else -1
                rows[k,7]=r['coh'][k] if 'coh' in r else np.nan
                rows[k,8]=World.FORM_NAMES.index(forms[k]) if forms[k] in World.FORM_NAMES else -1
                if len(ff):
                    Q=P[ff]; c=np.median(Q,0); rows[k,9:11]=c
                    if len(ff)>=3:
                        h=np.asarray(hs[k],float); h=h/max(np.linalg.norm(h),1e-9); l=np.array([-h[1],h[0]])
                        x=(Q-c)@l; y=(Q-c)@h; fr=np.percentile(y,90); a,b=np.percentile(x,[3,97])
                        rows[k,11:13]=c+l*a+h*fr; rows[k,13:15]=c+l*b+h*fr
                rows[k,15]=fit[offs[k]].sum()
            series.append((t,rows,None,None))
    return series,np.array(cas,np.float64).reshape(-1,7)

# ================================================================================ notable moments
# ================================================================================ wounds
from battlesim.sim.wounds import PARTS as WPARTS, WEAPONS as WWEAPONS, SEVERITY as WSEV, REGION_OF, describe as wdescribe, fate as wfate, F_FRACT, F_PEN, F_LOST, F_CONTUSION
WREGIONS=['head','neck','trunk','arm','leg']
def wound_tables(W,C,cman,wnd):
    """the wound of every casualty that is a wound (killed, down, stunned, walking wounded, died of wounds), with a
    short description and a projected outcome (statistical: amputation, death of wounds, recovery - not known for any
    one man), and per-side totals"""
    era=W.spec.get('era','musket_1860s'); rng=np.random.default_rng(12345)
    wounds=[]; wix=np.full(len(C),-1,int)
    S=[dict(wounds=0,killed=0,by_region={r:0 for r in WREGIONS},killed_by_region={r:0 for r in WREGIONS},by_part={},by_weapon={},
            by_side_of_body=dict(left=0,right=0),limbs_lost_in_action=0,bones_broken=0,through_body=0,bruised=0,
            projected=dict(amputations=0,died_of_wounds_later=0,recovered=0,returned_to_duty=0)) for _ in (0,1)]
    US={}                                                   # per unit: the same, shorter
    for i,(r,w) in enumerate(zip(C,wnd)):
        if w[0]<0: continue
        part=WPARTS[int(w[0])]; side=int(w[1]); weap=WWEAPONS[int(w[2])]; sev=WSEV[int(w[3])]; fl=int(w[4])
        txt=wdescribe(part,side,weap,sev,fl,era); fk,ftxt=wfate(part,side,weap,sev,fl,rng)
        wix[i]=len(wounds)
        wounds.append([part,side,weap,sev,bool(fl&F_FRACT),bool(fl&F_PEN),bool(fl&F_LOST),bool(fl&F_CONTUSION),int(w[5]),txt,fk,ftxt])
        sd=int(r[7]); q=S[sd] if sd in (0,1) else None
        if q is None or sev=='died of wounds': continue
        reg=REGION_OF[part]; q['wounds']+=1; q['by_region'][reg]+=1; q['by_part'][part]=q['by_part'].get(part,0)+1
        uq=US.setdefault(int(r[1]),dict(unit=int(r[1]),wounds=0,killed=0,by_region={k:0 for k in WREGIONS},limbs_lost_in_action=0,
                                        projected_amputations=0,projected_died_later=0))
        uq['wounds']+=1; uq['by_region'][reg]+=1; uq['killed']+=sev=='killed'; uq['limbs_lost_in_action']+=bool(fl&F_LOST)
        uq['projected_amputations']+=fk.startswith('amputated'); uq['projected_died_later']+=fk in ('died','amputated, died')
        q['by_weapon'][weap]=q['by_weapon'].get(weap,0)+1
        if side in (0,1): q['by_side_of_body']['left' if side==0 else 'right']+=1
        if sev=='killed': q['killed']+=1; q['killed_by_region'][reg]+=1
        q['limbs_lost_in_action']+=bool(fl&F_LOST); q['bones_broken']+=bool(fl&F_FRACT); q['through_body']+=bool(fl&F_PEN); q['bruised']+=bool(fl&F_CONTUSION)
        P=q['projected']
        if fk.startswith('amputated'): P['amputations']+=1
        if fk in ('died','amputated, died'): P['died_of_wounds_later']+=1
        if fk=='recovered' or fk=='amputated': P['recovered']+=1
        if fk=='returned to duty': P['returned_to_duty']+=1
    return wounds,wix,dict(sides=S,units=[US[k] for k in sorted(US)],note='projected = statistical outcome after the battle (surgeons\' records of the period), not known for any one man')
def wound_highlights(out,C,t0):
    """officers and colour bearers who are badly hit, and the first limb carried away on each side"""
    H=[]; U=out['units']; W_=out.get('wounds',[]); rows=out['casualties']; first_lost=set()
    ROLE_N={1:'officer',3:'colour bearer',2:'courier'}
    for r in rows:
        wi=r[10]
        if wi<0: continue
        w=W_[wi]; role=int(r[8]); sd=int(r[7]); u=U[int(r[1])]
        lost=w[6]; sev=w[3]
        if role in ROLE_N and (lost or sev=='killed' or w[4]):
            sc=0.75 if role==1 else 0.6
            H.append(dict(t=r[0],clock=_clock(t0,r[0]),t_end=None,kind='wound',score=sc,
                          title=f"{u['name']}: {ROLE_N[role]} {'killed' if sev=='killed' else 'hit'}",detail=w[9],side=sd,units=[u['id']],
                          x=r[4],y=r[5],values=dict(man=r[9],part=w[0],side_of_body=w[1],limb_lost=lost)))
        elif lost and sd not in first_lost:
            first_lost.add(sd)
            H.append(dict(t=r[0],clock=_clock(t0,r[0]),t_end=None,kind='wound',score=0.5,title=f"{u['name']}: a man {w[9]}",
                          detail=w[9],side=sd,units=[u['id']],x=r[4],y=r[5],values=dict(man=r[9],part=w[0],side_of_body=w[1],limb_lost=True)))
    return H
def highlights(out,C,places,t0):
    """a ranked list of moments worth a call-out; `score` (0-1) is a rough measure of how striking each one is.
    C columns: 0 t, 1 unit, 2 kind, 3 cause, 4 x, 5 y, 6 by_unit, 7 side, 8 role"""
    H=[]; U=out['units']; sides=out['battle']['sides']; frames=out['frames']
    def place(x,y):
        if x is None or not places: return ''
        dd,n=min((math.hypot(p['x']-x,p['y']-y),p['name']) for p in places)
        return f' near the {n}' if dd<350 else ''
    def add(t,kind,score,title,detail,side=None,units=(),x=None,y=None,t_end=None,**values):
        H.append(dict(t=round(float(t),1),clock=_clock(t0,t),t_end=(round(float(t_end),1) if t_end is not None else None),kind=kind,
                      score=round(float(score),2),title=title,detail=detail,side=(int(side) if side is not None else None),units=list(units),
                      x=(round(float(x),1) if x is not None else None),y=(round(float(y),1) if y is not None else None),values=values))
    L=C[np.isin(C[:,2],[0,1,3,4,5])] if len(C) else C        # losses: killed, incapacitated, wounded, captured, died of wounds
    # first casualty of each side
    for sd in (0,1):
        k=np.nonzero(L[:,7]==sd)[0] if len(L) else []
        if len(k):
            r=L[k[0]]; u=U[int(r[1])]
            add(r[0],'first_blood',0.55,f"First {sides[sd]['name']} casualty",f"{u['name']}{place(r[4],r[5])}",sd,[u['id']],r[4],r[5])
    # deadliest minute, overall and for each side
    for sd in (None,0,1):
        S=L if sd is None else L[L[:,7]==sd]
        if len(S)<10: continue
        ts=S[:,0]; j=np.searchsorted(ts,ts+60.0); n=j-np.arange(len(ts)); b=int(np.argmax(n)); cnt=int(n[b])
        w=S[b:b+cnt]; x,y=np.median(w[:,4:6],0); by=[int((w[:,7]==q).sum()) for q in (0,1)]
        title='Deadliest minute' if sd is None else f"Deadliest minute for the {sides[sd]['name']}"
        det=f"{cnt} men down in 60 seconds{place(x,y)}"+(f" ({sides[0]['name']} {by[0]}, {sides[1]['name']} {by[1]})" if sd is None else '')
        add(ts[b],'deadliest_minute',0.95 if sd is None else 0.8,title,det,sd,(),x,y,ts[b]+60,count=cnt,by_side=by)
    # the worst minute of single regiments
    worst=[]
    for ui in (np.unique(L[:,1]).astype(int) if len(L) else []):
        ts=L[L[:,1]==ui,0]
        if len(ts)<15: continue
        j=np.searchsorted(ts,ts+60.0); n=j-np.arange(len(ts)); b=int(np.argmax(n)); worst.append((int(n[b]),ui,ts[b]))
    for cnt,ui,tb in sorted(worst,reverse=True)[:5]:
        u=U[ui]; w=L[(L[:,1]==ui)&(L[:,0]>=tb)&(L[:,0]<tb+60)]; x,y=np.median(w[:,4:6],0)
        add(tb,'unit_worst_minute',min(0.9,0.4+2*cnt/max(u['strength'],1)),f"{u['name']}: {cnt} men lost in a minute",
            f"{cnt} of {u['strength']}{place(x,y)}",u['side'],[u['id']],x,y,tb+60,count=cnt)
    # regiments passing 25% and 50% losses
    if frames:
        F=out['unit_fields']; iu,ik,iw,ic,ix,iy=(F.index(k) for k in ('unit','killed','wounded','captured','x','y')); seen=set()
        for fr in frames:
            for row in fr['units']:
                u=U[row[iu]]; lost=row[ik]+row[iw]+row[ic]
                for th in (0.25,0.5):
                    if lost>=th*u['strength'] and (u['id'],th) not in seen and u['strength']>=50:
                        seen.add((u['id'],th))
                        add(fr['t'],'unit_losses',0.55 if th==0.25 else 0.75,f"{u['name']} has lost {int(th*100)}%",
                            f"{lost} of {u['strength']} men down",u['side'],[u['id']],row[ix],row[iy],share=th)
    # round numbers of losses for each side
    for sd in (0,1):
        ts=L[L[:,7]==sd,0] if len(L) else []
        for m in (100,250,500,1000,1500,2000,3000,4000,5000):
            if len(ts)>=m: add(ts[m-1],'milestone',0.45+0.05*math.log10(m),f"{sides[sd]['name']} losses pass {m:,}",
                               f"{m:,} {sides[sd]['name']} men killed, wounded or taken",sd,count=m)
    # officers hit
    for r in (L[L[:,8]==1][:40] if len(L) else []):
        u=U[int(r[1])]; k=KIND_NAMES[int(r[2])]
        add(r[0],'officer_down',0.7 if k in ('killed','died of wounds') else 0.6,f"Officer {k}: {u['name']}",
            f"a field officer of the {u['name']} is {k}{place(r[4],r[5])}",u['side'],[u['id']],r[4],r[5])
    # events from the log
    byid={u['id']:(i,u) for i,u in enumerate(U)}
    for e in out['events']:
        iu_,u=byid.get(e['unit'],(None,None)); nm=u['name'] if u else ''
        if e['kind']=='colour_lost': add(e['t'],'colour_lost',0.95,f"{nm}: colour lost",e['text'],e['side'],[e['unit']],e['x'],e['y'])
        elif e['kind']=='break': add(e['t'],'break',0.85,f"{nm} breaks",e['text'],e['side'],[e['unit']],e['x'],e['y'])
        elif e['kind']=='commander_down': add(e['t'],'commander_down',0.8,f"{nm}: commander down",e['text'],e['side'],[e['unit']],e['x'],e['y'])
        elif e['kind']=='formation' and 'square' in e['text']: add(e['t'],'formation',0.5,e['text'],e['text'],e['side'],[e['unit']],e['x'],e['y'])
        elif e['kind']=='morale' and ('gives ground' in e['text'] or 'wavering' in e['text']): add(e['t'],'morale',0.5,e['text'],e['text'],e['side'],[e['unit']],e['x'],e['y'])
        elif e['kind'] in ('charge','strike') and iu_ is not None:
            n=int(((L[:,6]==iu_)&(L[:,0]>=e['t'])&(L[:,0]<e['t']+60)).sum()) if len(L) else 0
            add(e['t'],e['kind'],0.6+min(0.3,n/200),e['text'],f"{e['text']}: {n} enemy down within a minute",e['side'],
                [e['unit']]+([e['other']] if e['other'] else []),e['x'],e['y'],inflicted=n)
    # how each side's men fell, and how many rounds it took
    if len(L):
        tl=float(L[-1,0])
        for sd in (0,1):
            S=L[L[:,7]==sd]
            if not len(S): continue
            causes={CAUSE_NAMES[i]:int((S[:,3]==i).sum()) for i in range(len(CAUSE_NAMES)) if (S[:,3]==i).any()}
            add(tl,'summary',0.4,f"{sides[sd]['name']} losses by cause",', '.join(f"{k} {v}" for k,v in sorted(causes.items(),key=lambda x:-x[1])),sd,causes=causes)
    if frames and 'rounds' in frames[-1]['sides'][0]:
        for sd in (0,1):
            sh=frames[-1]['sides'][sd]['rounds']; hi=frames[-1]['sides'][sd]['hits']
            if hi: add(frames[-1]['t'],'summary',0.45,f"{sides[sd]['name']}: {sh/hi:.0f} rounds fired per hit",f"{sh:,} rounds, {hi:,} hits",sd,rounds=sh,hits=hi)
    H.sort(key=lambda h:(-h['score'],h['t']))
    return H

# ================================================================================ checks against history
def history_checks(out,checks):
    """compare the run with sourced figures from the battle file (STATS_META['checks']):
    - dict(kind='side_losses', side=0, value=2900, upto='13:00', what=..., source=..., url=...)
    - dict(kind='unit_losses', unit='r42', value=287, ...)
    - dict(kind='event', regex='Kellermann.*charges', window=('17:15','17:45'), ...)  (did it happen, and when)
    The run's own figure goes in 'sim'; 'covered' says whether the run reached the time the figure refers to."""
    res=[]; frames=out['frames']; U=out['units']
    if not frames: return res
    last=frames[-1]; t0=sum(int(a)*b for a,b in zip(last['clock'].split(':'),(3600,60,1)))-last['t']
    def tsec(c): h,m=c.split(':')[:2]; return int(h)*3600+int(m)*60-t0
    F=out['unit_fields']; iu,ik,iw,ic=(F.index(k) for k in ('unit','killed','wounded','captured'))
    for ch in checks:
        r=dict(ch); upto=tsec(ch['upto']) if ch.get('upto') else None
        fr=last if upto is None else min(frames,key=lambda f:abs(f['t']-upto))
        r['covered']=upto is None or last['t']>=upto-30
        if ch['kind']=='side_losses': r['sim']=fr['sides'][ch['side']]['losses']
        elif ch['kind']=='unit_losses':
            ui=next(i for i,u in enumerate(U) if u['id']==ch['unit'])
            row=next((x for x in fr['units'] if x[iu]==ui),None); r['sim']=(row[ik]+row[iw]+row[ic]) if row else None
        elif ch['kind']=='event':
            hits=[e for e in out['events'] if re.search(ch['regex'],e['text'])]
            r['sim']=hits[0]['clock'] if hits else None
            if hits and ch.get('window'):
                a,b=(tsec(x) for x in ch['window']); r['in_window']=a<=hits[0]['t']<=b
        if isinstance(r.get('sim'),(int,float)) and isinstance(ch.get('value'),(int,float)) and ch['value']:
            r['ratio']=round(r['sim']/ch['value'],2)
        res.append(r)
    return res

# ================================================================================ build
def build(battle,run_dir=None,step_s=5.0):
    run_dir=run_dir or f'/home/claude/runs/{battle}'
    W=pickle.load(open(os.path.join(run_dir,'ckpt.pkl'),'rb'))
    from battlesim.core.environment import clock
    from battlesim.sim.world import World
    t0=clock(W.spec['start'])
    try: bmod=importlib.import_module(f'battlesim.battles.{battle}.battle'); bmeta=getattr(bmod,'STATS_META',{})
    except Exception: bmod=None; bmeta={}
    if not hasattr(W,'man_code'):
        # a run made before codes existed: rebuild them from the battle file (officers in the order they were created)
        for k,u in enumerate(W.regs): u.officers=list(np.nonzero((W.reg==k)&(W.role==1))[0])
        for u in W.units.values():
            if u.level not in ('regiment','battery') and u.mem.get('riders'): u.officers=[u.mem['riders'][0]-1]
            n=getattr(bmod,'NUMS',{}).get(u.id) if bmod else None
            if n is not None: u.mem['spec']['num']=n
        sl=[x.get('letter') for x in bmeta.get('sides',[])]
        W.spec['side_letters']=sl if sl and all(sl) else W.spec.get('side_letters')
        W.assign_codes(W.spec)
    units=list(W.units.values()); uidx={u.id:i for i,u in enumerate(units)}; regs=W.regs
    unit_of_reg=[uidx[u.id] for u in regs]
    U=[dict(id=u.id,code=getattr(u,'code',None),name=u.name,level=u.level,side=int(u.side),parent=(u.parent.id if u.parent else None),
            commander=getattr(u,'commander_name',''),arm=u.mem.get('arm','infantry') if u.level=='regiment' else None,
            strength=int(len(u.men)) if u.level=='regiment' else int(sum(len(r.men) for r in u.leaves()))) for u in units]
    sides=bmeta.get('sides') or [dict(name=f'Side {k}') for k in (0,1)]
    places=[dict(name=p[0],x=round(float(p[1]),1),y=round(float(p[2]),1)) for p in bmeta.get('places',[])]
    series=_series_from_stats(run_dir); cas=_casualties_from_files(run_dir)
    fs=sorted(glob.glob(os.path.join(run_dir,'cas_*.npy')))
    wnd=_wounds_from_files(run_dir,[(f,len(np.load(f).reshape(-1,7))) for f in fs]) if cas is not None else None
    if not series or cas is None:
        s2,c2=_from_records(W,run_dir)
        if not series: series=s2
        if cas is None: cas=c2
    if wnd is None or len(wnd)!=len(cas): wnd=np.tile(np.array([-1,-1,-1,-1,0,0],np.int16),(len(cas),1))
    if len(cas):
        o_=np.argsort(cas[:,0],kind='stable'); cas=cas[o_]; wnd=wnd[o_]
    # casualty rows as published: t, unit (index into units), kind, cause, x, y, by_unit (index or -1), side, role
    if len(cas):
        man=cas[:,1].astype(int)
        cu=np.array([unit_of_reg[W.reg[j]] if W.reg[j]>=0 else -1 for j in man])
        cby=np.array([unit_of_reg[int(b)] if b>=0 else -1 for b in cas[:,4]])
        C=np.stack([cas[:,0],cu,cas[:,2],cas[:,3],cas[:,5],cas[:,6],cby,W.side[man],W.role[man]],1)
        keep=C[:,1]>=0; C=C[keep]; cman=man[keep]; wnd=wnd[keep]
    else: C=np.zeros((0,9)); cman=np.zeros(0,int); wnd=np.zeros((0,6),np.int16)
    wounds,wix,wsum=wound_tables(W,C,cman,wnd)
    # time series every step_s
    frames=[]; nxt=-1e9; rside=np.array([u.side for u in regs])
    def f(v,nd=1): return None if v is None or np.isnan(v) else round(float(v),nd)
    for t,rows,shots,hits in series:
        if t+1e-6<nxt: continue
        nxt=t+step_s; fr=dict(t=round(t,1),clock=_clock(t0,t),sides=[],units=[])
        for sd in (0,1):
            q=rows[rside==sd]
            e=dict(fit=int(np.nansum(q[:,0])),killed=int(np.nansum(q[:,1])),wounded=int(np.nansum(q[:,2])),stunned=int(np.nansum(q[:,3])),
                   captured=int(np.nansum(q[:,4])),out_of_ranks=int(np.nansum(q[:,5])))
            e['losses']=e['killed']+e['wounded']+e['captured']
            if shots is not None: e['rounds']=int(shots[sd]); e['hits']=int(hits[sd])
            fr['sides'].append(e)
        for k in range(len(regs)):
            r_=rows[k]
            fr['units'].append([unit_of_reg[k],int(r_[0]),int(r_[1]),int(r_[2]),int(r_[4]),
                                World.STATE_NAMES[int(r_[6])] if r_[6]>=0 else None,
                                COHESION[int(r_[7])] if not np.isnan(r_[7]) else None,
                                World.FORM_NAMES[int(r_[8])] if r_[8]>=0 else None,f(r_[9]),f(r_[10]),
                                ([f(r_[11]),f(r_[12]),f(r_[13]),f(r_[14])] if not np.isnan(r_[11]) else None),
                                int(r_[15]) if not np.isnan(r_[15]) else None,int(r_[5]),f(r_[16],2),f(r_[17],2)])
        frames.append(fr)
    # events placed on the map (centre of the unit's men at that moment, from the per-second series)
    names=sorted([(u.name,u) for u in units],key=lambda x:-len(x[0])); st_t=np.array([s_[0] for s_ in series]) if series else np.zeros(0)
    events=[]
    for t,txt in W.Cmd.log:
        kind=next((k for k,rx in KINDS if re.search(rx,txt)),'note')
        who=next((u for n,u in names if txt.startswith(n)),None); other=None
        if who is not None: other=next((u for n,u in names if n in txt[len(who.name):] and u is not who),None)
        x=y=None
        if who is not None and len(st_t):
            rows=series[int(np.clip(np.searchsorted(st_t,t),0,len(st_t)-1))][1]
            pts=rows[[regs.index(r) for r in who.leaves()]][:,9:11]; pts=pts[~np.isnan(pts[:,0])]
            if len(pts): x,y=np.median(pts,0)
        events.append(dict(t=round(float(t),1),clock=_clock(t0,t),kind=kind,unit=who.id if who else None,side=int(who.side) if who else None,
                           other=other.id if other else None,x=f(x) if x is not None else None,y=f(y) if y is not None else None,text=txt))
    out=dict(format=FORMAT,
             battle=dict(name=W.spec.get('name'),date=W.spec['weather'].get('date'),start=W.spec['start'],end=W.spec['end'],
                         era=W.spec['era'],sides=sides,window=list(W.bounds)),
             coords='metres; x east, y south; same frame as the player and the audio events',
             places=places,references=bmeta.get('references',[]),notes=bmeta.get('notes',[]),units=U,
             unit_fields=['unit','fit','killed','wounded','captured','state','cohesion','formation','x','y','front','officers_fit',
                          'out_of_ranks','morale','fear'],
             step_s=step_s,frames=frames,events=events,
             casualty_fields=['t','unit','kind','cause','x','y','by_unit','side','role','man','wound'],
             casualty_kinds=KIND_NAMES,causes=CAUSE_NAMES,roles=ROLES,
             casualties=[[round(float(r[0]),2),int(r[1]),int(r[2]),int(r[3]),round(float(r[4]),1),round(float(r[5]),1),int(r[6]),int(r[7]),int(r[8]),
                          W.man_code[int(m_)],int(wi)] for r,m_,wi in zip(C,cman,wix)],
             wound_fields=['part','side','weapon','severity','bone_broken','penetrating','limb_lost','bruise','wound_no','text','fate','fate_text'],
             wound_parts=WPARTS,wound_regions=WREGIONS,wound_weapons=WWEAPONS,wound_severity=WSEV,wound_sides=['left','right'],
             wounds=wounds,wound_summary=wsum,
             camera=[dict(t=float(t),x=float(p[0]),y=float(p[1]),view_m=float(v)) for t,p,v in W.spec.get('camera',[])])
    # civilians: the series per frame from the records, and the end state from the saved world
    civ=getattr(W,'civ',None)
    if civ is not None and getattr(civ,'n',0):
        out['civilians']=civ.summary()
        cs=[]
        for f_ in sorted(glob.glob(os.path.join(run_dir,'rec_*.pkl'))):
            for r_ in pickle.load(open(f_,'rb'))[::max(1,int(step_s))]:
                if 'cs' in r_: cs.append([round(float(r_['t']),1)]+np.bincount(r_['cs'],minlength=5).tolist())
        out['civilians']['series_fields']=['t','calm','going to shelter','fleeing','in the cellar','killed']; out['civilians']['series']=cs
    out['highlights']=highlights(out,C,places,t0)
    out['highlights']+=wound_highlights(out,C,t0)
    out['highlights'].sort(key=lambda h:(-h['score'],h['t']))
    out['checks']=history_checks(out,bmeta.get('checks',[]))
    path=os.path.join(run_dir,'stats.json'); json.dump(out,open(path,'w'),separators=(',',':'))
    # every man: index (same order as the player's positions) -> his ID, side, unit and role
    from battlesim.eras.roles import SUBROLES
    sub=getattr(W,'sub',np.zeros(W.N,np.int8))
    men=dict(format='arrowhead-men/2',fields=['id','side','unit','role','subrole'],roles=ROLES,subroles=SUBROLES,
             men=[[W.man_code[i],int(W.side[i]),(unit_of_reg[W.reg[i]] if W.reg[i]>=0 else None),int(W.role[i]),int(sub[i])] for i in range(W.N)])
    json.dump(men,open(os.path.join(run_dir,'men.json'),'w'),separators=(',',':'))
    with open(os.path.join(run_dir,'stats_sides.csv'),'w') as fcsv:
        ks=('fit','killed','wounded','captured','losses')
        fcsv.write('t,clock,'+','.join(f'side{i}_{k}' for i in (0,1) for k in ks)+'\n')
        for fr in frames: fcsv.write(f"{fr['t']},{fr['clock']},"+','.join(str(fr['sides'][i][k]) for i in (0,1) for k in ks)+'\n')
    return path,out

if __name__=='__main__':
    battle=sys.argv[1]; rd=sys.argv[2] if len(sys.argv)>2 else None; st=float(sys.argv[3]) if len(sys.argv)>3 else 5.0
    p,o=build(battle,rd,st)
    print(p,len(o['frames']),'frames',len(o['casualties']),'casualties',len(o['events']),'events',len(o['highlights']),'highlights',os.path.getsize(p)//1024,'KB')
