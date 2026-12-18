"""Era profile: American Civil War infantry, 1861-65 (rifle-musket and smoothbore, two-rank line).

Everything the engine needs to know about HOW this period fought. A different period gets its own file with the
same names (see ww2_1942.py). Values marked PLACEHOLDER are estimates waiting for a source; change them here only.
"""
import os, sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import weapons_1862 as WP

NAME='musket_1860s'
LEVELS=['army','corps','division','brigade','regiment','company']       # top to bottom
COMPANIES_PER_REGIMENT=10                                               # Hardee/Casey: ten companies

# ---- drill (Hardee's Rifle and Light Infantry Tactics, 1855; Casey 1862)
FILE_SPACING=0.65          # elbow-to-elbow file width, m (PLACEHOLDER: ~26 in per file)
RANK_GAP=0.9               # distance between the two ranks, m (PLACEHOLDER: 13 in back-to-breast + body depth)
RANKS=2
COMMON_TIME=1.07           # Hardee: 90 steps/min of 28 in
QUICK_TIME=1.30            # Hardee: 110 steps/min of 28 in
DOUBLE_QUICK=2.31          # Hardee: 165 steps/min of 33 in
ADV_SPEED=QUICK_TIME       # advance in quick time (Hardee); ground slows it through move_factor. Was 1.15 PLACEHOLDER;
                           # set to the drill rate so the footsteps of the audio engine (hand-off v6) match the picture
DRILL={'union':'civil_war','confederate':'civil_war'}
COLUMN_DISTANCE=6.0        # closed column of companies: distance between company lines, m (PLACEHOLDER)
DEPLOY_DISTANCE=600.0      # brigades deploy from column into line about this far from the objective (PLACEHOLDER)
INTERVAL=4.0               # gap kept between neighbouring regiments in line, m (PLACEHOLDER)
SUPPORT_GAP=60.0           # a waiting second line of the same brigade lies this far behind the first (PLACEHOLDER)
BRIGADE_LINE_GAP=150.0     # successive brigade lines of a division attack (PLACEHOLDER; French's three lines)
MOUNTED_SPEED=4.5          # staff officer / courier across fields at a canter, m/s (PLACEHOLDER)
HQ_BEHIND={'regiment':15,'brigade':80,'division':250,'corps':600,'army':1500}   # where commanders place themselves (PLACEHOLDER)

# ---- command (PLACEHOLDERS: no systematic source; tuned to be plausible)
STAFF_TIME={'army':600,'corps':300,'division':120,'brigade':45,'regiment':15}  # s to turn a received order into orders below
VOICE_RANGE=40.0           # m: orders passed by voice inside this range, otherwise by courier
MISREAD_P=dict(calm=0.02,under_fire=0.12)     # chance an order is misunderstood
REPORT_EVERY={'regiment':60,'brigade':120,'division':300}   # s between routine status reports upward
SUCCESSION_DELAY=(60,240)  # s before the next senior officer takes over after a commander falls
SPENT=dict(ammo=8,losses=0.35,engaged_min=45)  # a unit reports itself spent: median rounds, loss share, minutes engaged

# ---- weapons, fire, posture
WEAPONS=WP.WEAPONS; COMBAT=WP.COMBAT
def hits_per_round(w,d,target_frac): return WP.hits_per_round(w,d,target_frac)
WEAPON_IDS=['rifle_musket','smoothbore_69_buck_ball']
RPM_BASE=WP.COMBAT['sustained_rpm']; RPM_CLOSE=1.0
MISFIRE=dict(dry=0.01,rain=0.08)              # percussion cap, PLACEHOLDER
# fouling. In the 1855 Springfield trials, after fifteen shots the bore was coated with hard residue that had to be
# softened before the next would load (Benton, via Babits 'Fouled muskets revisited', Civil War News Feb 2017); men
# drove their rammers against trees and fences (5th N.J. at Second Manassas, 1st Ga. in the Seven Days, 2nd R.I. at
# First Manassas, ibid.), and at Sharpsburg 'It takes hard pounding to get the bullets down, and our firing is becoming
# slow' (Dawes, 6th Wis., ibid.). Onset 15 rounds SOURCED; the slowing ASSUMED: the rate halves FOUL_HALF rounds later.
FOUL={'rifle_musket':15,'smoothbore_69_buck_ball':15}; FOUL_HALF=25.0
HALT_M=95.0                # attackers halted where they could see the defenders within ~100 m (Griffith)
HOLD_FIRE_M=100.0          # defenders in cover held fire to ~100 m, then volleyed (Bloody Lane O.R.s)
EYE=(1.6,1.1,0.4); TGT_H=(1.5,1.0,0.4); POSTURE_TARGET=(1.0,0.5,0.25)   # standing/kneeling/prone (PLACEHOLDER)
FEATURE_COVER=0.5          # men holding a sunken road / wall: hit factor from the front (PLACEHOLDER)
HIT_SPLIT=dict(killed=0.20,incap=0.30,ko=0.10,walking=0.40)   # PLACEHOLDER from ACW killed:wounded ~1:4
# health 1 = unhurt, 0 = dead. A wound sets health and a bleeding rate; bleeding slows as wounds clot or are bound.
# A man whose health runs out dies of his wounds. (PLACEHOLDER numbers: tuned so some badly wounded die within the hour)
WOUND=dict(incap=dict(health=(0.25,0.6),bleed=(0.0,1/1500)),walking=dict(health=(0.80,0.95),bleed=(0.0,1/20000)),
           ko=dict(health=(0.75,0.90),bleed=(0.0,0.0)),clot_tau=1200.0,die_below=0.04)
FF_EXEMPT=5.0              # m in front of a shooter where friends do not block (rear rank fires past the front rank)
SKIRM_SHARE=0.06; SKIRM_AHEAD=50.0
CHARGE_SPEED=DOUBLE_QUICK; CHARGE_RANGE=70.0
SPREAD_M=120.0             # men spread their aim along the enemy line in front (PLACEHOLDER)

# ---- morale (PLACEHOLDERS; behaviour-tuned)
EXPERIENCE={'veteran':1.0,'new-ish':1.25,'green':1.7,'lane':1.0}
BREAK=dict(attacker=0.30,defender=0.25,charging=0.40)
BREAK_LOSS=dict(attacker=0.45,defender=0.55)
GREEN_FALLBACK_LOSS=0.25
RECOVER=0.0015             # per second, once calm
CALM_AFTER=30.0            # s without fire landing within ~3 m / a comrade hit within 10 m before men steady (PLACEHOLDER)
RALLY_RECOVER=(0.01,0.003) # per second near / away from the colors
ROUT_TIME=75.0; RALLY_TIME=180.0
NEAR_MISS=0.0012; COMRADE_HIT=(0.008,0.02); CHARGE_SHOCK=0.03
COMMANDER_LOSS_SHOCK=0.08  # morale drop in the unit when its commander falls (PLACEHOLDER)

# ---- fatigue (PLACEHOLDER: running tires men; heat makes it worse)
FATIGUE=dict(run=1/240,march=1/3600,rest=-1/600,heat_from_c=27,heat_mult=1.8,slow_at_full=0.5)

REACTION=dict(turn_deg=35, colonel=(2.0,8.0), word_mps=12.0, man_median=0.8, man_sigma=0.55,
              acc_man=1.2, acc_horse=2.5, burst_gap=20.0, rout_mult=0.4)

# a ball that misses its man flies on and may strike a man behind him (rear rank, file closers, a mounted officer):
# chance = aimed chance x k x (his size / target's size) x exp(-distance behind / decay_m), first man within corridor m
# of the line of fire, up to max_m behind. ASSUMED: spreads musketry losses in depth as accounts describe; k set so
# the rear rank is hit less often than the front rank.
PASS_ON=dict(k=0.5,corridor=0.35,max_m=40.0,decay_m=30.0)
