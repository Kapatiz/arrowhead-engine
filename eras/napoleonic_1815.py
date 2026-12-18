"""Era profile: 1815 (Waterloo campaign). Flintlock smoothbore muskets, line / column / square, cavalry charges.

Sourced
- British infantry fought in two ranks, French and most continental armies in three (napoleonguide; napolun).
- A square of ~500 men four ranks deep was under 20 m a side; colours and commander in the centre, a reserve inside
  (Wikipedia "Infantry square"). Volleys were often held until horses were ~30 m off (same).
- Changing from column to square took about 60 s; charging cavalry could close to contact in about 60 s
  (balagan.info citing Nafziger 1996 / Griffith 2007).
- Brown Bess trial: 53% hits at 100 yd, 30% at 200 yd, 23% at 300 yd (target practice; Wikipedia "Brown Bess").
  Trained soldiers fired two or three shots a minute (NPS); French 1777 musket misfired about 1 round in 6.
- Charges: walk, then trot, gallop, and a sprint only at the very end (smallbutimportantriots, quoting regulations:
  "the gallop being taken when within 50 yards"); a charge's top speed ~20 km/h (Wikipedia, citation needed).
- Crops at Quatre Bras "almost as tall as a man" / "over seven feet" (battle file).
PLACEHOLDER: everything not listed above, marked where it is set.
"""
import math, numpy as np
NAME='napoleonic_1815'
LEVELS=['army','corps','division','brigade','regiment','company']   # 'regiment' = battalion (infantry) or regiment (cavalry)
COMPANIES_PER_REGIMENT=10

# ---- infantry drill
FILE_SPACING=0.6; RANK_GAP=0.8                    # PLACEHOLDER (shoulder to shoulder)
RANKS_BY_NATION={'british':2,'french':3,'hanoverian':2,'brunswick':2,'netherlands':3,'nassau':3}
RANKS=2
SQUARE_RANKS=4                                     # Allied squares at Waterloo were four deep (sourced above)
COMMON_TIME=1.0; QUICK_TIME=1.3; DOUBLE_QUICK=2.0  # PLACEHOLDER m/s
# drill speeds by army (m/s: ordinary / quick / double). British: Dundas 1792, ordinary time 75 paces of 30 in a
# minute, quick time 108; French: reglement of 1791, pas ordinaire 76 and pas accelere 100 paces of 65 cm. The values
# (and the double paces) are those the audio hand-off v6 gives for its footsteps, so the feet and the picture agree.
NATION_PACE={'british':dict(ordinary=0.95,quick=1.37,double=1.90),'french':dict(ordinary=0.82,quick=1.08,double=1.57),
             'prussian':dict(ordinary=0.91,quick=1.31,double=1.46),
             'hanoverian':dict(ordinary=0.95,quick=1.37,double=1.90),'brunswick':dict(ordinary=0.95,quick=1.37,double=1.90),   # British-trained ASSUMED
             'netherlands':dict(ordinary=0.82,quick=1.08,double=1.57),'nassau':dict(ordinary=0.82,quick=1.08,double=1.57),     # French-style ASSUMED
             'other':dict(ordinary=0.95,quick=1.37,double=1.90)}
DRILL={'british':'napoleonic_british','french':'napoleonic_french','prussian':'prussian_1815','hanoverian':'napoleonic_british',
       'brunswick':'napoleonic_british','netherlands':'napoleonic_french','nassau':'napoleonic_french'}       # audio hand-off v6 drill names
ADV_SPEED=1.1; COLUMN_DISTANCE=4.0; DEPLOY_DISTANCE=250.0; INTERVAL=8.0
SUPPORT_GAP=80.0; BRIGADE_LINE_GAP=150.0
MOUNTED_SPEED=5.0
HQ_BEHIND={'regiment':12,'brigade':60,'division':200,'corps':400,'army':800}
STAFF_TIME={'army':300,'corps':120,'division':60,'brigade':30,'regiment':5}
VOICE_RANGE=60.0
MISREAD_P=dict(calm=0.02,under_fire=0.10)
REPORT_EVERY={'regiment':60,'brigade':120,'division':240}
SUCCESSION_DELAY=(30,120)
SPENT=dict(ammo=10,losses=0.35,engaged_min=60)

# ---- infantry fire (Brown Bess / Charleville)
TRIAL_HITS=[(0,0.62),(91,0.53),(183,0.30),(274,0.23),(400,0.0)]   # m, hit share in target practice (first point PLACEHOLDER)
BATTLE_FACTOR=0.009       # battle stress vs target practice. Fitted 2026-12-18 to two sourced figures: Griffith - a
                          # regiment's fire hit one or two men a minute in a firefight (via Grossman, On Killing) - and
                          # hundreds of rounds per hit (Vitoria ~800 rounds a casualty, Guibert 1 in 500, Napier 1 in 300;
                          # militaryhistoryvisualized). At 0.03 the bench firefight hit 5-8 men a minute (1% a shot);
                          # 0.009 gives about 0.3% a shot. (Was 0.06, halved when the line began firing standing.)
CAV_TARGET=2.6            # horse and rider as a mark, relative to a standing man (PLACEHOLDER). Doubled from 1.3 when
                          # BATTLE_FACTOR was halved, so fire against horsemen stays as tuned (44th, 42nd cases)
# skirmishers with smoothbore muskets picked out officers less than 1860s riflemen: at Waterloo officers and men went
# down in nearly equal shares (12 British battalions 16-19 June: officers 54.8% vs men 53.1%, Wikipedia OOB). The share
# is FITTED to that ratio on the bench (firefight_1815), not sourced as a number.
AIM_CONSP_SKIRM=0.08
FIRE_STANDING=True        # line infantry fired standing: the Reglement's men stand upright, platoon officer on the right
                          # flank (weaponsandwarfare, 'Infantry Tactics and Combat'); a two-rank volley needs no kneeling
                          # front rank (kneeling was the old three-rank practice). SOURCED (secondary)
# Baker rifle (95th, KGL light battalions; a battalion's 'rifles' share in the battle file). Ezekiel Baker put 32 of 34
# shots into a man-shaped target at 100 yd and 22 of 24 at 200 yd; at the Woolwich trial (Feb 1800) 11 of 12 shots went
# into a 6 ft circle at 300 yd; sighted for 100 and 200 yd, 'could be used with effect up to 300 yards' (Willoughby
# Verner, via American Rifleman 'The Baker Rifle at Waterloo'; Wikipedia 'Baker rifle'). The Ordnance board reckoned
# its effective range about 150 yd against under 100 for the musket (Blumberg, Warfare History Network).
# DERIVED: the inventor's scores x0.7, the ratio of ordinary soldiers to a well-handled rifle-musket at 100 yd in the
# 1855 trials (17/39 vs 30/48, eras/weapons_1862.py); 300 yd: 11/12 x the share of a 6 ft circle a man covers (~0.35,
# ASSUMED) x0.7. Beyond 300 yd ASSUMED nil. The man-shaped target makes these lower bounds against a formed line.
TRIAL_BY_WEAPON={'musket':TRIAL_HITS,
                 'rifle_baker':[(0,0.75),(91,0.66),(183,0.64),(274,0.23),(366,0.0)]}
def hits_per_round(w,d,target_frac):
    t=TRIAL_BY_WEAPON.get(w,TRIAL_HITS)
    d=np.asarray(d,float); xs=[a for a,_ in t]; ys=[b for _,b in t]
    return np.interp(d,xs,ys)*BATTLE_FACTOR*target_frac
WEAPON_IDS=['musket','rifle_baker']
RPM_BASE=1.0; RPM_CLOSE=1.25                        # NPS: two or three shots a minute at drill; in a firefight
                                                     # the battalions here fired about 1 a minute and hit 4 men a minute
                                                     # between two 500-man battalions, twice Griffith's 1.65 for two
                                                     # 400-man regiments (eras/weapons_1862.py [GRIF], which fits the
                                                     # 1860s rate at 0.3 a minute). Halved 2026-12-18 (was 2.0/2.5)
# a trained soldier fired three rounds a minute with the musket, a rifleman about two (Wikipedia 'Rifled musket'; Baker
# himself averaged two a minute, henrykrank 'A brief history of the Baker rifle'): the rifle loads at 2/3 the rate
RPM_FACTOR={'rifle_baker':2/3}                      # DERIVED
MISFIRE=dict(dry=1/6,rain=1/3)                      # 1777 French musket ~1 in 6; rain PLACEHOLDER
# the flint wears: British issue was one new flint to each 20 rounds (Wikipedia 'Flintlock mechanism'); a flint grew
# unreliable after about 10 shots and few worked past 30 (Shooting UK 'The gun that defeated Napoleon'); the British
# reckoned in 1834 one misfire in 6.5 shots all told (via civilwartalk 'Misfire rate'). So: misfires p_lo up to n_lo
# strikes, rising to p_hi at n_hi, the mean over a 20-strike flint = 1/6.5 (SOURCED mean, shape DERIVED from the
# 10/30 shot statements, p_hi ASSUMED). A man whose worn flint fails changes it (ASSUMED 30 s, a new flint screwed in).
FLINT=dict(n_lo=10,n_hi=20,p_lo=0.097,p_hi=0.35,p_max=0.8,change_at=20,change_s=30.0,rain_x=2.0)
# fouling: the musket ball was made much smaller than the bore so it went down a dirty barrel (Wikipedia 'Musket'); a
# rifle's patched ball did not - fouling 'made them steadily more difficult to load' (Wikipedia 'Rifled musket'). Onset
# and slowing as in the 1860s profile (eras/musket_1860s.py FOUL)
FOUL={'rifle_baker':15}; FOUL_HALF=25.0
FIRE_ARC_DEG=60.0         # formed troops fire within this angle of their front (PLACEHOLDER)
HOLD_FIRE_INF=90.0; HOLD_FIRE_CAV=35.0              # hold the volley until cavalry ~30 m (sourced); infantry PLACEHOLDER
HALT_M=80.0; HOLD_FIRE_M=90.0
EYE=(1.6,1.1,0.4); TGT_H=(1.5,1.0,0.4); POSTURE_TARGET=(1.0,0.6,0.3)
FEATURE_COVER=0.5
WOOD_HALT_M=40.0           # attackers going into a wood stop where they meet the defenders among the trees (ASSUMED)
WOOD_SKIRM_SHARE=0.3       # skirmishers first into a wood, supports behind (ASSUMED share)
HIT_SPLIT=dict(killed=0.22,incap=0.33,ko=0.10,walking=0.35)       # PLACEHOLDER
WOUND=dict(incap=dict(health=(0.25,0.6),bleed=(0.0,1/1500)),walking=dict(health=(0.80,0.95),bleed=(0.0,1/20000)),
           ko=dict(health=(0.75,0.90),bleed=(0.0,0.0)),clot_tau=1200.0,die_below=0.04)
FF_EXEMPT=4.0; SKIRM_SHARE=0.10; SKIRM_AHEAD=80.0; SPREAD_M=60.0
CHARGE_SPEED=DOUBLE_QUICK; CHARGE_RANGE=50.0

# ---- formations and how long they take to form (time emerges from how far each man walks; these are the extra delays)
ORDER_DELAY=(4.0,10.0)    # s for a colonel to see the danger and give the word (PLACEHOLDER; competence shortens it)
RALLY_SQUARE_RADIUS_PER_SQRT_MAN=0.45   # rally square: a dense clump around the colours (PLACEHOLDER)
SQUARE_STEADY=0.15        # morale bonus while formed in square facing cavalry (PLACEHOLDER)
CAV_SHOCK_LINE=0.020      # per second, men not in square with cavalry within 50 m (PLACEHOLDER)
REACT_M=350.0; REACT_GALLOP_M=500.0   # PLACEHOLDER: when a colonel answers cavalry he can see
HEAR_GALLOP_M=150.0       # galloping horses are heard at this range even when hidden by the rye (PLACEHOLDER)

# ---- cavalry
CAV=dict(
  walk=1.7, trot=3.6, gallop=5.6, sprint=7.0,      # m/s; gallop ~20 km/h (sourced, citation needed); others PLACEHOLDER
  gallop_at=150.0, sprint_at=46.0,                 # start galloping ~150 m out (PLACEHOLDER), sprint inside 50 yd (sourced)
  file=1.0, rank_gap=3.0, ranks=2, radius=0.55,    # knee-to-knee frontage per horse, rank distance (PLACEHOLDER)
  eye=2.5, target_h=2.2,                           # rider's eye / horse-and-rider target height (PLACEHOLDER)
  reach={'lancer':3.2,'cuirassier':2.0,'hussar':2.0,'chasseur':2.0,'dragoon':2.0},   # lance / sabre reach (PLACEHOLDER)
  strike_rate=0.05,                                # blows per second per engaged horseman (PLACEHOLDER)
  strike_vs_formed=0.05, strike_vs_loose=0.95, lancer_bonus_vs_formed=0.10,         # PLACEHOLDER
  bayonet_vs_horse=0.03, bayonet_at_face=0.2,                           # per second, a steady front-rank man against an adjacent horseman
                                                   # (kept: lowering it let horses into the squares - bench square_cav)
  refuse_dist=4.0,                                 # horses will not run onto a steady hedge of bayonets (PLACEHOLDER)
  armour_factor={'cuirassier':0.6},                # musket ball stopped by the cuirass at range (PLACEHOLDER)
  melee_vs_formed=15.0, melee_vs_loose=45.0, melee_break_loss=0.15, swirl_dist=5.0,   # PLACEHOLDER, tuned to sourced losses
  rally_back=250.0, rally_time=90.0, max_charges=4,
  # horses' wind (1 fresh, 0 spent) per second; below 'blown' a regiment can only trot and cannot charge. ASSUMED:
  # about two minutes of gallop and sprint blow a regiment; a quarter of an hour at the walk or halt restores it
  wind_gallop=0.004, wind_sprint=0.012, wind_melee=0.006, wind_rest=0.0012, blown=0.3,
  react_m=500.0,                                   # m: a waiting cavalry reserve goes for enemy horse within this (ASSUMED)
  meet_m=12.0)                                     # m: two bodies of horse meet - one gives way (_horse_meet)

# ---- morale and fatigue (shared mechanics; starting values copied from the 1860s profile, PLACEHOLDER for 1815)
EXPERIENCE={'veteran':1.0,'new-ish':1.25,'green':1.7,'lane':1.0}
BREAK=dict(attacker=0.30,defender=0.25,charging=0.40)
BREAK_LOSS=dict(attacker=0.45,defender=0.55)
GREEN_FALLBACK_LOSS=0.30
RECOVER=0.0015; CALM_AFTER=30.0
RALLY_RECOVER=(0.01,0.003); ROUT_TIME=60.0; RALLY_TIME=150.0
NEAR_MISS=0.0012; COMRADE_HIT=(0.008,0.02); CHARGE_SHOCK=0.03
COMMANDER_LOSS_SHOCK=0.08
FATIGUE=dict(run=1/240,march=1/3600,rest=-1/600,heat_from_c=27,heat_mult=1.8,slow_at_full=0.5)

CAV_STAY_SQUARE_M=800.0   # stay formed against cavalry while it is within this distance (PLACEHOLDER)

# men react to a new word of command one after another, not on the same frame (PLACEHOLDER values, behavioural)
REACTION=dict(turn_deg=35, colonel=(1.5,6.0), word_mps=12.0, man_median=0.8, man_sigma=0.55,
              acc_man=1.2, acc_horse=2.5, burst_gap=20.0, rout_mult=0.4)
SQUARE_STEADY=0.6     # break threshold multiplier for a formed square (PLACEHOLDER; the 42nd lost ~49% on the day and held)
SQUARE_RECOVER=0.004  # morale per second regained in a formed square while no horseman is within 60 m (PLACEHOLDER)
CAV_SURRENDER=0.02   # chance per check (every 16 steps) that a broken man with a horseman on him gives up (PLACEHOLDER;
                     # the 69th at Quatre Bras lost 150 killed and wounded and no missing - Wikipedia OOB)
STEADY_MORALE=0.35   # battalion mean morale above which its formed ranks count as steady against horsemen (PLACEHOLDER)
CAV_ROLLUP=0.03      # morale per second lost by every man of a battalion with horsemen in its flank or rear (PLACEHOLDER)

# a ball that misses its man flies on and may strike a man behind him (rear rank, file closers, a mounted officer):
# chance = aimed chance x k x (his size / target's size) x exp(-distance behind / decay_m), first man within corridor m
# of the line of fire, up to max_m behind. ASSUMED: spreads musketry losses in depth as accounts describe; k set so
# the rear rank is hit less often than the front rank.
PASS_ON=dict(k=0.5,corridor=0.35,max_m=40.0,decay_m=30.0)

# ---- national practice in the infantry fight
# British: hold fire until the enemy is very close, give one volley, then charge with the bayonet - "a common practice"
# by the evidence of memoirs (University of Southampton/FutureLearn 'Wellington and Waterloo'); Picton at Quatre Bras:
# a volley into the deploying French mass, then "Charge!" (Siborne's account). French attack columns came on to close
# range and began to deploy into line there (Picton's "deploying mass"; napoleonguide: the British volley came as the
# French moved from column to line). Distances ASSUMED.
NATION_PRACTICE={'british':dict(volley_m=50.0,charge_after_volley=(3.0,15.0)),
                 'french':dict(column_halt_m=40.0,deploy_on_halt=True,attack_in_column=True)}   # attack_in_column: Oman ch. IV
