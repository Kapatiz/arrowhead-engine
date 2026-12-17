"""Infantry small arms, Antietam 1862.  Every number carries its source; PLACEHOLDER marks a value with none.

Sources
 [R1855] American Rifleman, "U.S. Model 1855 Springfield": 48 regulars, one round each, 72x22 in target:
         30/48 hits at 100 yd, 30/48 at 200 yd, 7/48 at 300 yd.  Fort Duncan (1st US Arty): 17/39 at 100 yd.
 [HESS]  E. J. Hess, The Rifle Musket in Civil War Combat (2008): rifle musket sighted for 300 yd is dangerous
         to ~75 yd, then passes over a man's head until ~240 yd; second danger zone ~240-350 yd.
         Average combat range just under 100 yd (39 examples, 94 yd).
 [GRIF]  P. Griffith, Battle Tactics of the Civil War (1989): average opening range 104 yd in 1861-62;
         "typical" open-ground firefight of two 400-man regiments, spring 1862: ~1.65 casualties per minute
         (as summarised by ACWGC forum from Griffith, Battle in the Civil War).
 [ROSE]  Rosecrans after Stones River (quoted in Rusling, Men and Things I Saw): ~2,000,000 musket rounds,
         13,832 hit  -> ~145 rounds per man hit.
 [NPS]   NPS Antietam: .69 smoothbore effective range ~100 yd; Irish Brigade poured buck and ball at 30 paces,
         then fought until its ammunition was exhausted.  North Woods archaeology: Confederates relied more on
         .69 smoothbores than expected.
 [BOX]   Cartridge box held 40 rounds (NRA Family; also CivilWarTalk). Planning rate ~2 rds/min, 3 for good
         soldiers in drill (Rifle musket, Wikipedia; NRA Family).
"""
import numpy as np
YD=0.9144

# --- trial accuracy against a 6 ft x 22 in target, well-handled weapon, no stress [R1855] ---
TRIAL_RIFLE = dict(range_m=np.array([0,100,200,300])*YD, p=np.array([0.80,30/48,30/48,7/48]))   # 0 yd value PLACEHOLDER
TRIAL_RIFLE_POOR = dict(range_m=np.array([0,100])*YD, p=np.array([0.70,17/39]))                    # Fort Duncan [R1855]

WEAPONS = {
 'rifle_musket': dict(
     name='Rifle musket (.58 Springfield / .577 Enfield)',
     trial=TRIAL_RIFLE,
     sight_m=300*YD,                       # danger-space geometry from [HESS] (sight set for 300 yd)
     danger=[(0,75*YD),(240*YD,350*YD)],   # [HESS]
     overshoot_gap_pass=0.25,              # PLACEHOLDER: share of shots in the "over-the-head" gap that still hit
                                           # (men aim low, misjudge range, use the battle sight)
     rof_drill=3.0, rof_planning=2.0,      # rounds/min [BOX]
     projectiles=[('ball',1,1.0)],
     max_useful_m=500*YD),
 'smoothbore_69_buck_ball': dict(
     name='.69 smoothbore, buck and ball',
     # [NPS] effective ~100 yd; smoothbore trial curve shape borrowed from Hughes 'Firepower' French trials
     trial=dict(range_m=np.array([0,75,150,225])*1.0, p=np.array([0.75,0.60,0.40,0.25])),  # Hughes (Napoleonic) - stand-in shape
     sight_m=None, danger=[(0,1e9)], overshoot_gap_pass=1.0,
     rof_drill=3.0, rof_planning=2.0,
     projectiles=[('ball',1,1.0),('buck',3,0.35)],   # 3 buckshot per cartridge (116th PA lot description); buck hit factor PLACEHOLDER
     buck_max_m=60.0,                                  # PLACEHOLDER: buckshot useful only at close range
     max_useful_m=200*YD),
}

COMBAT = dict(
    box_rounds=40,                 # [BOX]
    sustained_rpm=None,            # calibrated below: share of time a man is actually loading/firing
    stress_factor=None,            # calibrated below: trial accuracy -> combat accuracy
    open_fire_mean_m=104*YD,       # [GRIF] 1861-62 opening range (validation target)
)

def trial_p(w,d):
    t=WEAPONS[w]['trial']; return np.interp(d,t['range_m'],t['p'],right=0.0)

def danger_factor(w,d):
    """fraction of aimed shots that pass at a height able to hit a standing man [HESS]"""
    W=WEAPONS[w]; inside=np.zeros_like(np.asarray(d,float),bool)
    for a,b in W['danger']: inside|=(d>=a)&(d<=b)
    return np.where(inside,1.0,W['overshoot_gap_pass'])

def hits_per_round(w,d,target_frac=1.0,stress=None):
    """expected men hit per round fired at a formed line at range d (m).
    target_frac: fraction of the trial target presented (lying/kneeling/behind cover < 1)"""
    s=COMBAT['stress_factor'] if stress is None else stress
    W=WEAPONS[w]; p=0.0
    for kind,n,f in W['projectiles']:
        pk=trial_p(w,d)*f*danger_factor(w,d)
        if kind=='buck': pk=pk*(np.asarray(d)<=W['buck_max_m'])
        p=p+n*pk
    return p*s*target_frac

def calibrate():
    """Two benchmarks:  [ROSE] ~145 rounds per hit (battle average)  and  [GRIF] 1.65 cas/min for two
    400-man regiments in the open at the 1861-62 opening range.  Solve for stress factor and sustained rate."""
    d=COMBAT['open_fire_mean_m']
    base=hits_per_round('rifle_musket',d,stress=1.0)
    stress=(1/145)/base
    rpm=1.65/(800*(1/145))
    COMBAT['stress_factor']=float(stress); COMBAT['sustained_rpm']=float(rpm)
    return dict(range_m=round(d,1),trial_hit=round(float(base),3),stress_factor=round(stress,4),
                sustained_rpm=round(rpm,3),minutes_to_empty_box=round(40/rpm,0))
calibrate()

if __name__=='__main__':
    print(calibrate())
    for w in WEAPONS:
        print(w,[ (r, round(float(hits_per_round(w,r*YD)),4)) for r in (30,60,100,150,200,300)])
