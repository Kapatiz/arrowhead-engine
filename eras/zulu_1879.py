"""Era profile: the Anglo-Zulu War, 1879 (British infantry with the Martini-Henry; Zulu amabutho).

Inherits the 1860s profile (same mechanics: two-rank line, cover, morale) and replaces the weapons and the people.
Sources: research/rorkes_drift_sources.md, research/isandlwana_sources.md. Labels: SOURCED / DERIVED / ASSUMED.
"""
import os, sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from musket_1860s import *          # noqa: F401,F403  (drill, command, morale, fatigue defaults)
import numpy as np
import weapons_1862 as WP

NAME='zulu_1879'
YD=0.9144
DRILL={'british':'british_1879','zulu':'zulu'}

# ---- weapons. A man's weapon index: 0 Martini-Henry, 1 a Zulu firearm (old musket or Enfield; some captured
# Martinis), 2 none to fire (spear and shield only: ammunition 0)
WEAPON_IDS=['martini_henry','zulu_firearm','spear']
# Martini-Henry hits per round fired in battle, by range (Whitehouse, via Ian Knight 'Old Steady Shots'): about 15% at
# 100-300 yd, 5% at 300-700 yd, 2% at 700-1,400 yd - Knight thinks even the close figure may be optimistic. These are
# battle figures against Zulu masses, so no stress factor is applied; MH_FACTOR is fitted on the bench to the Rorke's
# Drift ammunition (about 29,000 rounds for 351 killed and about 500 wounded). Under 100 yd ASSUMED 0.18.
MH_HITS=[(0,0.18),(100*YD,0.15),(300*YD,0.15),(330*YD,0.05),(700*YD,0.05),(760*YD,0.02),(1400*YD,0.02),(1500*YD,0.0)]
MH_FACTOR=1.0
# Zulu firearms: "old flint-lock muskets ... not very skilled in using them, and had to use poor powder and homemade
# bullets" (Knight, PBS 'Day of the Zulu'); .577 Enfield slugs at Shiyane (Webley). ASSUMED: half the 1862 smoothbore's
# battle hit rate.
ZULU_GUN_X=0.5
def hits_per_round(w,d,target_frac):
    d=np.asarray(d,float)
    if w=='martini_henry':
        xs=[a for a,_ in MH_HITS]; ys=[b for _,b in MH_HITS]
        return np.interp(d,xs,ys)*MH_FACTOR*target_frac
    if w=='zulu_firearm': return WP.hits_per_round('smoothbore_69_buck_ball',d,target_frac)*ZULU_GUN_X
    return np.zeros_like(d)
# Rates in battle (Knight's estimates): volley 2-3 rounds a minute at long range, 4-5 closer; independent fire 6-7 at
# long range, 9-10 close. B Company kept 'a well sustained fire' (Chard). Bands by range of the nearest enemy:
RPM_BANDS=[(60.0,9.0),(300*YD,4.5),(1e9,2.5)]       # (up to m, rounds a minute): close independent, volley, long volley
RPM_BASE=2.5; RPM_CLOSE=9.0
RPM_FACTOR={'zulu_firearm':0.5/2.5}                 # ASSUMED: about one shot in two minutes
MISFIRE=dict(dry=0.01,rain=0.03)                    # drawn brass cartridge, ASSUMED
FOUL={}                                             # Knight: troubles came from the ammunition, not counted
ROUNDS_CARRIED=70                                   # 20 in each front pouch, 30 in the expense pouch (Knight)

# ---- killed and wounded. Gunshot: British at Rorke's Drift 4 shot dead, 10 shot wounded; Zulus 351 dead, about 500
# wounded (Rundgren via The Heritage Portal; Wikipedia). DERIVED killed share ~0.3 (the Zulu figure, 0.41, counts men
# killed after the fight)
HIT_SPLIT=dict(killed=0.30,incap=0.30,ko=0.05,walking=0.35)
# a stab with the iklwa kills more often: of 11 British stabbed at Rorke's Drift 8 died (Rundgren) - DERIVED x3.5 on
# the killed share (sim/behavior_musket.py wound())
ASSEGAI_KILL_X=3.5

# ---- the close fight (sim/behavior_zulu.py). The iklwa: a 2 ft shaft and a 1 ft blade, used with the shield to close
# and stab (the-past.com 'All you need to know about iklwas'); the bayonet on the Martini reaches further. ASSUMED:
# rates and chances per second, the barricade and loophole factors, tuned to the stabbed casualties at Rorke's Drift.
CLOSE=dict(reach_spear=1.6, reach_bayonet=2.0, stab_rate=0.35, stab_hit=0.30, bayonet_rate=0.35, bayonet_hit=0.35,
           over_wall=0.25, at_loophole=0.35, shield=0.85)

# ---- Zulu movement and the rush (sim/behavior_zulu.py)
# They came 'at a run' and were checked within 50 yd of the wall (Chard). Zulus ran 'at a steady pace through the long
# grass' in open order, sank into the grass and came on again (Gingindlovu, via Greene 33 Strategies); drew together
# only for the final rush (Knight). Speeds ASSUMED.
ZULU=dict(run=3.0, sprint=4.5, walk=1.3, spread=4.0,
          rush_m=50*YD,                 # SOURCED: checked within 50 yd
          recoil_loss=0.10,             # ASSUMED: share of a rushing body down in 60 s that sends it back to cover
          recoil_morale=0.45,           # ASSUMED
          regroup_s=(90.0,240.0),       # ASSUMED: lying in cover before going in again
          ready_morale=0.6,             # ASSUMED
          break_loss=0.55,              # ASSUMED: a regiment this far gone stops attacking
          gun_share=0.12)               # ASSUMED share of warriors with a firearm (no count found)
SKIRM_SHARE=0.0
EXPERIENCE={'veteran':1.0,'new-ish':1.25,'green':1.7,'zulu':1.0}
