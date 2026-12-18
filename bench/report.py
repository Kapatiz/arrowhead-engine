"""Compare bench runs with the targets. Each target says where it comes from; thresholds that sources do not give as
numbers are marked PLACEHOLDER (they only turn a sourced description into a pass/fail line)."""
import json, sys, numpy as np

def _inf(r): return [g for g in r['regs'] if g['arm']!='cavalry']
def _cav(r): return [g for g in r['regs'] if g['arm']=='cavalry']
def _down(g): return (g['n']-g['fit'])/max(g['n'],1)

TARGETS={
 'farm_fight_1815':[
   ('a battalion holding a walled farm is not driven out by twice its number within 20 minutes of the first shot',lambda r: _held_for(r,0,1200),0.6,
    'La Haye Sainte: about 400 KGL held nearly five hours against repeated attacks until their ammunition ran out (historynewsnetwork, Simms; Wikipedia); Hougoumont held nine hours (warfarehistorynetwork). Gemioncourt (a militia battalion) was lost, retaken and lost (Wikipedia). Window and odds ASSUMED'),
   ('behind the walls it loses far fewer men than the attackers (ratio <=0.5)',lambda r: _cover_ratio(r) is not None and _cover_ratio(r)<=0.5,0.6,
    'Hougoumont: the first assault from the wood cost the French about 1,500 men to the Guards firing from behind the garden wall (Oxford Waterloo 200; weaponsandwarfare). Ratio ASSUMED'),],
 'post_reserve_1815':[
   ('the brigadier feeds his reserve into the post before the garrison gives way',lambda r: _fed_before_break(r),0.6,
    'Hougoumont was reinforced again and again while the attacks went on - the Coldstream, then Adam\'s and H. Halkett\'s men (napoleon-series \'Hougoumont\'; warhistory.org); La Haye Sainte got several hundred more men (erenow, Barbero). Pass rate ASSUMED'),
   ('the reinforced post holds 25 minutes after the first shot against three battalions',lambda r: _held_for(r,0,1500),0.6,
    'Hougoumont held all day against the better part of two divisions, fed with fresh companies (warfarehistorynetwork). Window and odds ASSUMED'),],
 'post_retake_1815':[
   ('when the garrison is driven out the reserve is sent to retake the post within 2 minutes',lambda r: _retake_sent(r,120),0.6,
    'Hougoumont: three companies of the Coldstream held in reserve behind the farm were sent at once against the French who had got in at the north gate (napoleon-series \'Hougoumont\'; HistoryNet). Delay ASSUMED'),
   ('the post is taken back at least once',lambda r: any(e[1]==0 for e in r.get('post_events',[])),0.6,
    'Gemioncourt was lost, retaken and lost; Bossu Wood was cleared and retaken by the Guards (Wikipedia Quatre Bras; De Bas & Wommersom). Pass rate ASSUMED'),],
 'farm_keep_1815':[
   ('pressed on its outer wall, the garrison goes back behind the inner barricade',lambda r: bool((_reg(r,'(farm)') or {}).get('fell_inner')),0.6,
    'Rorke\'s Drift: about 18:00 the defenders drew back from the hospital end behind the biscuit-box wall across the yard (Chard\'s report; Wikipedia). Pass rate ASSUMED'),
   ('with its inner line it still holds the farm 25 minutes after the first shot (alone, against three battalions)',lambda r: _held_for(r,0,1500),0.6,
    'Rorke\'s Drift held from the inner line until the Zulus drew off; La Haye Sainte and Hougoumont gave up orchard and garden and held the buildings (Wikipedia; napoleon-series). Window ASSUMED'),],
 'post_ammo_1815':[
   ('a cart of cartridges reaches the garrison when it runs short',lambda r: any('ammunition reaches' in x for _,x in r.get('log',[])),0.6,
    'Hougoumont: the north gate was kept open for ammunition (warhistory.org); a driver of the Royal Waggon Train took a tumbril of musket ammunition to the farm late in the day (ageofrevolution.org; Wikipedia). Pass rate ASSUMED'),
   ('with its ammunition made up it holds the farm 20 minutes after the first shot',lambda r: _held_for(r,0,1200),0.6,
    'Hougoumont held all day, resupplied (Wikipedia; warfarehistorynetwork). Window ASSUMED'),],
 'post_noammo_1815':[
   ('with no ammunition coming, the garrison is driven out before the end',lambda r: not _held_for(r,0,1500),0.6,
    'La Haye Sainte: about 400 KGL held nearly five hours and fell between 18:00 and 18:30 when their ammunition ran out (erenow/Barbero; Wikipedia). Pass rate ASSUMED'),],
 'wood_fight_1815':[
   ('a battalion holding a wood is not driven out by twice its number within 15 minutes of the first shot',lambda r: _held_for(r,0,900),0.6,
    'Bossu Wood: the Nassauers held the wood from about 14:00 until Jerome cleared it after 16:15 (napoleon-series ch. 3; Wikipedia). Hougoumont copse: lost to the first attack of a whole division (weaponsandwarfare). Window and odds ASSUMED'),
   ('the fight among the trees is at short range (attackers\' median shot under 60 m)',lambda r: (r.get('shot_d') or [None,None])[1] is not None and r['shot_d'][1]<=60,0.6,
    'woods were fought for in skirmish order by small groups (thenapoleonicwars.net, Waterloo and Ligny examples - weak); Jerome sent his skirmishers into the Hougoumont wood (napoleon-series). Range ASSUMED'),],
 'cover_hold_1862':[
   ('the regiment takes post along the wall in front of its line (>=70% of men in cover)',lambda r: _side(r,0).get('in_cover',0)>=0.7,0.7,
    'Fredericksburg: Confederate infantry in the sunken road behind the stone wall (NPS); Hardee: take advantage of any cover. Share ASSUMED'),
   ('behind the wall it loses far less than the attackers (ratio <=0.35)',lambda r: _cover_ratio2(r) is not None and _cover_ratio2(r)<=0.35,0.6,
    'Fredericksburg, Marye\'s Heights: about 8,000 Union vs 1,000-1,500 Confederate casualties (battlefields.org; NPS). Band ASSUMED (no artillery here)'),],
 'cover_attack_wall_1862':[
   ('the attackers stop at the wall on their way and fire from it (>=50% in cover)',lambda r: _side(r,1).get('in_cover',0)>=0.5,0.5,
    'Gettysburg 1 July: the 6th Wisconsin paused at the fence along the pike and fired. Share ASSUMED'),],
 'conceal_crops_1815':[
   ('under artillery fire it goes back into the tall crops and lies down out of sight (>=70% hidden)',lambda r: _side(r,0).get('hidden',0)>=0.7,0.7,
    "Quatre Bras: tall crops and the Bossu wood made infantry hard targets for the French guns (weaponsandwarfare, 'Kellermann's attack'); crops over seven feet (Waterloo Association). Share ASSUMED"),],
 'reverse_slope_1815':[
   ('under artillery fire alone the battalion goes back behind the crest (>=70% hidden from the guns)',lambda r: _side(r,0).get('hidden',0)>=0.7,0.7,
    'Waterloo: Wellington had the infantry move to the reverse slope and lie down (warfarehistorynetwork; erenow battlefield guide). Share ASSUMED'),],
 'cav_reserve_1815':[
   ('a fresh reserve beats blown, scattered horse (the blown regiment gives way first)',lambda r: _first_rally(r)==0,0.7,
    'Waterloo: the Union Brigade, horses blown and men scattered, overwhelmed by a countercharge of fresh French lancers and cuirassiers (warfarehistorynetwork; Warlord; history-hit). Pass rate ASSUMED'),
   ('the losers of the cavalry fight lose more men than the winners',lambda r: _down_side(r,0)>_down_side(r,1),0.7,
    'du Picq: the losses fall in the flight; Union Brigade losses at Waterloo. Direction sourced, margin not'),
 ],
 'flank_attack_1862':[
   ('struck in the flank while fighting to its front, the regiment gives way within 8 minutes of the flank fire',lambda r: _gives_after(r,0,1,480),0.6,
    'Antietam, West Woods: Sedgwick\'s division, hit in the flank, lost 2,200 of 5,300 men in about twenty minutes and fell back (NPS; battlefields.org). Window ASSUMED'),
   ('it loses men faster once the flank fire starts than before (rate x2 or more)',lambda r: _rate_ratio(r,0,1)>=2.0,0.6,
    'West Woods (NPS): torn by fire from three directions; du Picq / McQuie: the flank decides. Ratio ASSUMED'),
 ],
 'guns_squares_1815':[
   ('the gunners are in the squares (or under the carriages) while the horsemen are among the guns (>=70%)',lambda r: (r.get('gun_shelter') or 0)>=0.7,0.7,
    'Waterloo: the guns fired canister as the cavalry approached, then the gunners retired into the squares (Waterloo Association); Lippitt 1865: refuge under the carriages. Share ASSUMED'),
   ('they come back and fire again after the horsemen go off',lambda r: bool(r.get('gun_resume')),0.6,
    'Waterloo: the gunners returned to their guns between the charges (Waterloo Association; Warlord). Pass rate PLACEHOLDER'),
   ('few gunners are cut down (<=15% of the crews down)',lambda r: (r.get('gun_crew_down') if r.get('gun_crew_down') is not None else 1)<=0.15,0.6,
    'Waterloo: the French horsemen could not hurt the gunners sheltering in the squares and did not spike or carry off the guns (Waterloo Association). Band ASSUMED'),
 ],
 'column_vs_line_1815':[
   ('the column is checked and driven back',lambda r: any(s in ('ROUT','RETIRE','GIVE') for _,s in _col(r)['states']),0.6,
    "Picton at Quatre Bras: volley into the deploying mass, then the charge (Siborne's account); Waterloo, d'Erlon's columns recoiled (projecthougoumont; napoleonguide). Share ASSUMED"),
   ('the line charges after its fire',lambda r: _lin(r)['charges']>0,0.5,"Picton's 'Charge!' after the volley (Siborne); share ASSUMED"),
   ('the column loses more than the line (x1.5)',lambda r: (_col(r)['n']-_col(r)['fit'])>=1.5*max(1,_lin(r)['n']-_lin(r)['fit']),0.6,
    'the line overlapped the column and more muskets bore on it (projecthougoumont); ratio ASSUMED'),],

 'artillery_open':[
   ('officers lose no more than about 1.7 times as the men do under artillery (ratio <=1.7)',lambda r: _offratio(r) is None or _offratio(r)<=1.7,0.6,
    "Wikipedia Waterloo-campaign OOB: Wellington's battalions 16-18 June, officers 54.8% vs men 53.1% down (ratio ~1.0); 27th Inniskilling at Waterloo, in square under the cannonade: 17 of 18 officers vs 427 of 729 men (ratio 1.6, royal-irish.com); Peninsular War, British officers vs men killed+wounded per average strength 0.96 vs 0.59 (ratio 1.6, napoleon-series). Upper bound = the highest sourced ratio, rounded up"),],
 'succession_square':[
   ('square holds though three commanders fall in three minutes',lambda r: not _inf(r)[0]['routed'],0.7,
    '42nd at Quatre Bras: Macara killed, command passed through Dick and Davidson to Campbell within minutes; it held (britishempire.co.uk; british-medals.co.uk)'),],
 'lane_misread':[
   ('the regiment beside the one that misread goes back too (Hobson asked, was told yes)',lambda r: _next_went(r),0.6,
    "Rodes, O.R. 19/1 p.1037-38 (share of runs ASSUMED)"),
   ('the whole brigade can leave the road (>=80% of men), as Rodes reports',lambda r: _left(r)>=0.8,0.3,
    "Rodes: not more than 40 men stayed. One documented case: the sim should reproduce it in some runs, not force it (share ASSUMED)"),],
 'lane_hold':[
   ('without the misreading the brigade mostly stays (<=40% go back)',lambda r: _left(r)<=0.4,0.7,
    'the Confederates held the Sunken Road for about three hours before the collapse (NPS); threshold ASSUMED'),],
 'square_cav':[
   ('steady square holds',lambda r: not _inf(r)[0]['routed'],0.9,
    'Wikipedia, Battle of Garcia Hernandez: breaking a steady square was rare; Muir p.130: cavalry would not charge home on steady well-formed infantry'),
   ('horses do not ride into the square (<=5 inside at once)',lambda r: _inf(r)[0]['inside_max']<=5,0.8,'Muir p.130 (threshold PLACEHOLDER)'),
   ('infantry losses low (<=10%)',lambda r: _down(_inf(r)[0])<=0.10,0.8,'qualitative only; threshold PLACEHOLDER'),
 ],
 'line_cav_flank':[
   ('battalion caught in line is broken',lambda r: _inf(r)[0]['routed'],0.7,
    'napoleonguide.com (troops caught in the open by horsemen usually suffered horrendous casualties); 69th at Quatre Bras'),
   ('heavy loss (>=20%)',lambda r: _down(_inf(r)[0])>=0.20,0.6,'69th at Quatre Bras ~28% of 533 (Wikipedia OOB) ; threshold PLACEHOLDER'),
 ],
 'rally_cav':[
   ('rally square mostly survives',lambda r: not _inf(r)[0]['routed'],0.6,'42nd at Quatre Bras (one case; share PLACEHOLDER)'),
   ('horsemen pay for getting close (>=30 down)',lambda r: _cav(r)[0]['n']-_cav(r)[0]['fit']>=30,0.6,'42nd: lancers inside bayoneted or taken (threshold PLACEHOLDER)'),
 ],
 'rear_about':[
   ('rear rank about mostly holds',lambda r: not _inf(r)[0]['routed'],0.6,'44th at Quatre Bras (one case; share PLACEHOLDER)'),
   ('loss moderate (5-35%)',lambda r: 0.05<=_down(_inf(r)[0])<=0.35,0.6,'44th: ~138 of 463 down over the whole day (Wikipedia OOB); band PLACEHOLDER'),
 ],
 'firefight_1815':[
   ('a regiment\'s fire hits about one or two men a minute (0.5-3 on each side while the firefight lasts)',lambda r: _hpm(r) is not None and all(0.5<=x<=3.0 for x in _hpm(r)),0.6,
    'Griffith (Battle Tactics of the Civil War, via Grossman, On Killing): a Napoleonic or Civil War regiment of 200-1,000 men firing at an exposed enemy regiment hit only one or two men a minute; firefights went on until exhaustion or nightfall. Band around his figure ASSUMED'),
   ('the lines open fire at short range (50-150 m)',lambda r: _line_dist(r) is not None and 50<=_line_dist(r)<=150,0.8,
    'short-range musketry (Wikipedia, Napoleonic tactics); band PLACEHOLDER'),
   ('hundreds of rounds per casualty (50-1000)',lambda r: _rpc(r) is not None and 50<=_rpc(r)<=1000,0.8,
    'Vitoria: hundreds of rounds per casualty (militaryhistoryvisualized; Guibert ~1 in 500); close firefights at the low end'),
   ('officers about as exposed as their men or up to 1.7 times (ratio 0.6-1.7)',lambda r: _expo(r,0.6,1.7),0.7,
    "Wikipedia Waterloo-campaign OOB, 12 British battalions 16-19 June: ratio 0.57-1.35, median 1.05; Peninsular War, British officers vs men killed+wounded per average strength: ratio 1.6 (napoleon-series 'British Casualties, Peninsular War'); 27th at Waterloo 1.6 (royal-irish.com). Band = the span of the sourced ratios"),
   ('decided by one side giving way, not mutual destruction (loser <=45% down)',lambda r: _loser_ok(r),0.8,
    'Muir: morale decided infantry fights; threshold PLACEHOLDER'),
 ],
 'firefight_1862':[
   ('a regiment\'s fire hits about one or two men a minute (0.5-3 on each side while the firefight lasts)',lambda r: _hpm(r) is not None and all(0.5<=x<=3.0 for x in _hpm(r)),0.6,
    'Griffith (Battle Tactics of the Civil War, via Grossman, On Killing): a Napoleonic or Civil War regiment of 200-1,000 men firing at an exposed enemy regiment hit only one or two men a minute; firefights went on until exhaustion or nightfall. Band around his figure ASSUMED'),
   ('firefight range about 100 yards (median 50-150 m)',lambda r: _med_dist(r) is not None and 50<=_med_dist(r)<=150,0.8,
    'Hess, Civil War Infantry Tactics: average combat range just under 100 yards'),
   ('long, indecisive firefight (>=5 min of firing)',lambda r: _fire_minutes(r)>=5,0.7,'Griffith, Battle Tactics of the Civil War: firefights that rarely achieved decisive results'),
   ('officers more exposed than their men, about as Fox found (ratio 1.1-1.8)',lambda r: _expo(r,1.1,1.8),0.7,
    'Fox, Regimental Losses ch. IV: killed+wounded officers 27% vs men 21% at Gettysburg, 21.3% vs 17.9% at Shiloh; killed 1:16 vs 1:28 war-wide'),
 ],
 'assault_wall_1862':[
   ('attackers stop and fire instead of closing',lambda r: not any(g['charges']>0 and not g['routed'] for g in r['regs'] if g['side']==1) ,0.7,
    'Griffith; Buechler, Civil War History 1961: bayonet seldom used; threshold PLACEHOLDER'),
   ('defenders behind the wall lose far less (ratio <=0.35)',lambda r: _cover_ratio(r) is not None and _cover_ratio(r)<=0.35,0.7,
    "Fredericksburg, Marye's Heights: ~8,000 Union vs 1,000-1,500 Confederate casualties (battlefields.org; NPS); band ASSUMED"),
 ],
}
VISUAL=[
 ('battalions do not start moving all in the same second (peak share <=0.35)','sync_peak_share',lambda v: v<=0.35),
 ('men take several seconds to set off (start spread IQR >=1.5 s)','start_iqr_s',lambda v: v>=1.5),
]

def _left(r,side=1):
    """share of a side's infantry (by men) that went back or ran at some point"""
    g=[x for x in _inf(r) if x['side']==side]; n=sum(x['n'] for x in g)
    return sum(x['n'] for x in g if any(s in ('RETIRE','ROUT') for _,s in x['states']))/max(n,1)
def _flank_t(r,k):
    """when the k-th regiment of side 1 (the flanker) first fires"""
    rs=[g for g in r['regs'] if g['side']==1]
    if len(rs)<=k: return None
    t=[t for t,s in rs[k]['states'] if s=='FIRE']
    return t[0] if t else None
def _gives_after(r,sd,k,win):
    t0=_flank_t(r,k)
    if t0 is None: return False
    g=[g for g in r['regs'] if g['side']==sd][0]
    return any(t0<=t<=t0+win for t,s in g['states'] if s in ('GIVE','ROUT','RETIRE','WITHDRAW'))
def _rate_ratio(r,sd,k):
    t0=_flank_t(r,k); g=[g for g in r['regs'] if g['side']==sd][0]
    ct=r.get('cas_t',{}).get(g['name'])
    if t0 is None or not ct: return 0.0
    ct=np.array(ct); f0=[t for t,s in g['states'] if s=='FIRE']
    if not f0: return 0.0
    a=((ct>=f0[0])&(ct<t0)).sum()/max(t0-f0[0],60.0); b=((ct>=t0)&(ct<t0+300)).sum()/300.0
    return float(b/max(a,1e-3))
def _first_rally(r):
    """the side whose cavalry first goes back to rally (-1 if none)"""
    best=None
    for g in _cav(r):
        t=[t for t,s in g['states'] if s=='RALLY']
        if t and (best is None or t[0]<best[0]): best=(t[0],g['side'])
    return best[1] if best else -1
def _down_side(r,sd):
    g=[x for x in r['regs'] if x['side']==sd]; return sum(x['n']-x['fit'] for x in g)/max(sum(x['n'] for x in g),1)
def _reg(r,key):
    g=[x for x in r['regs'] if key in x['name']]; return g[0] if g else None
def _gave_t(g):
    t=[t for t,s in g['states'] if s in ('ROUT','RETIRE','GIVE')]; return min(t) if t else None
def _fed_before_break(r):
    g=_reg(r,'(farm)'); res=_reg(r,'Reserve')
    if not g or not res: return False
    fed=[t for t,k in res.get('tasks',[]) if k=='REINFORCE']; gt=_gave_t(g)
    return bool(fed) and (gt is None or fed[0]<gt)
def _retake_sent(r,win):
    g=_reg(r,'(farm)'); res=_reg(r,'Reserve')
    if not g or not res: return False
    gt=_gave_t(g)
    if gt is None: return True
    at=[t for t,k in res.get('tasks',[]) if k=='ATTACK' and t>=gt]
    return bool(at) and at[0]-gt<=win
def _held_for(r,sd,win):
    if r['t_first_shot'] is None: return True
    ends=[t for g in _inf(r) if g['side']==sd for t,s in g['states'] if s in ('ROUT','RETIRE','GIVE')]
    return not ends or min(ends)-r['t_first_shot']>=win
def _side(r,sd):
    g=[x for x in _inf(r) if x['side']==sd]; return g[0] if g else {}
def _cover_ratio2(r):
    d=_side(r,0); a=_side(r,1)
    if not d or not a: return None
    ld=(d['n']-d['fit'])/max(d['n'],1); la=(a['n']-a['fit'])/max(a['n'],1)
    return ld/max(la,1e-6) if la>0 else None
def _per_shot(r):
    g=_inf(r)[0]; return (g['n']-g['fit'])/max(r.get('art_shots',0),1)
def _offratio(r):
    e=list(r.get('exposure',{}).values())
    return None if not e or e[0]['enl_down']<=0 else e[0]['off_down']/e[0]['enl_down']
def _col(r): return [g for g in _inf(r) if g['side']==1][0]
def _lin(r): return [g for g in _inf(r) if g['side']==0][0]
def _next_went(r):
    g={x['name'][:4]:x for x in _inf(r) if x['side']==1}
    return '5th ' in g and any(s=='RETIRE' for _,s in g['5th ']['states'])
def _expo(r,lo,hi):
    v=[e['ratio'] for e in r.get('exposure',{}).values()]
    return bool(v) and lo<=float(np.mean(v))<=hi
def _line_dist(r):
    d=[g.get('line_fire_dist') for g in _inf(r) if g.get('line_fire_dist') is not None]
    return float(min(d)) if d else None
def _rpc(r):
    h=sum(r['hits']); s=sum(r['shots']); return s/h if h else None
def _loser_ok(r):
    inf=_inf(r); lost=[g for g in inf if g['routed']]
    if not lost: return True
    return all(_down(g)<=0.45 for g in lost)
def _med_dist(r):
    d=[x for t,x in r['centre_dist'] if r['t_first_shot'] is not None and t>=r['t_first_shot']]
    return float(np.median(d)) if d else None
def _fire_minutes(r):
    if r['t_first_shot'] is None: return 0.0
    ends=[t for g in _inf(r) for t,s in g['states'] if s in ('ROUT','RETIRE') and t>r['t_first_shot']]
    return ((min(ends) if ends else r['T'])-r['t_first_shot'])/60
def _hpm(r):
    """men hit a minute on each side while the firefight lasts (first shot to the first unit going back or running)"""
    if r['t_first_shot'] is None: return None
    t0=r['t_first_shot']; m=_fire_minutes(r)
    if m<=0: return None
    t1=t0+m*60; out=[]
    for sd in (0,1):
        n=0
        for g in _inf(r):
            if g['side']!=sd: continue
            ct=np.array(r.get('cas_t',{}).get(g['name'],[]),float)
            n+=int(((ct>=t0)&(ct<=t1)).sum())
        out.append(n/m)
    return out
def _cover_ratio(r):
    d=[g for g in r['regs'] if g['side']==0]; a=[g for g in r['regs'] if g['side']==1]
    ld=sum(g['n']-g['fit'] for g in d); la=sum(g['n']-g['fit'] for g in a)
    return ld/la if la else None

def report(path):
    runs=[json.loads(l) for l in open(path)]
    by={}
    for r in runs: by.setdefault(r['scene'],[]).append(r)
    out=[f'# Bench report: {path.split("/")[-1]}','',f'{len(runs)} runs','']
    for sc,rs in by.items():
        out.append(f'## {sc} ({len(rs)} seeds)')
        for name,fn,need,src in TARGETS.get(sc,[]):
            ok=[bool(fn(r)) for r in rs]; share=np.mean(ok)
            out.append(f"- {'PASS' if share>=need else 'FAIL'} {name}: {sum(ok)}/{len(ok)} (need {need:.0%})  [{src}]")
        for g_i,g in enumerate(rs[0]['regs']):
            downs=[_down(r['regs'][g_i]) for r in rs]; caps=[r['regs'][g_i]['captured'] for r in rs]; rt=sum(r['regs'][g_i]['routed'] for r in rs)
            out.append(f"  - {g['name']}: down {np.mean(downs):.0%} (range {min(downs):.0%}-{max(downs):.0%}), captured avg {np.mean(caps):.0f}, routed {rt}/{len(rs)}")
        sp=[g.get('sync_peak_share') for r in rs for g in _inf(r) if g.get('sync_peak_share') is not None]
        iq=[g.get('start_iqr_s') for r in rs for g in _inf(r) if g.get('start_iqr_s') is not None]
        rg=[r['ragged_m'] for r in rs if r['ragged_m'] is not None]
        extra=[]
        if sp: extra.append(f'sync peak share {np.median(sp):.2f}')
        if iq: extra.append(f'start IQR {np.median(iq):.1f}s')
        if rg: extra.append(f'ragged {np.median(rg):.2f} m')
        if sum(sum(r['shots']) for r in rs): extra.append(f"rounds/casualty {np.median([_rpc(r) for r in rs if _rpc(r)]):.0f}" if any(_rpc(r) for r in rs) else 'no hits')
        if any(r['dist_first_shot'] for r in rs): extra.append(f"first shot at {np.median([r['dist_first_shot'] for r in rs if r['dist_first_shot']]):.0f} m")
        ld=[_line_dist(r) for r in rs if _line_dist(r) is not None]
        if ld: extra.append(f"lines open fire at {np.median(ld):.0f} m")
        st=[g.get('stragglers',0)+g.get('carriers',0) for r in rs for g in _inf(r)]
        if st: extra.append(f"out of ranks at end {np.mean(st):.0f}")
        out.append('  - '+', '.join(extra)); out.append('')
    allg=[g for r in runs for g in _inf(r)]
    out.append('## Visual criteria (all scenes; not from sources)')
    for name,key,fn in VISUAL:
        v=[g[key] for g in allg if g.get(key) is not None]
        if v: out.append(f"- {'PASS' if fn(float(np.median(v))) else 'FAIL'} {name}: median {np.median(v):.2f}")
    txt='\n'.join(out); open(path.replace('.jsonl','.md'),'w').write(txt); return txt

if __name__=='__main__': print(report(sys.argv[1]))
