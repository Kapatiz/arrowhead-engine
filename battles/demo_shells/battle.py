"""DEMO (not historical): a French howitzer battery shelling a British battalion - men struck by a burst close by are
thrown (sim/artillery.py _throw)."""
import os
from battlesim.bench.scenes import scene, background
HERE=os.path.dirname(os.path.abspath(__file__))
def _guns(n,kind):
    if isinstance(n,dict):
        if n.get('level')=='battery': n['gun_type']=kind; n['name']='French howitzer battery'
        for v in n.values(): _guns(v,kind)
    elif isinstance(n,list):
        for v in n: _guns(v,kind)
def spec():
    s=scene('artillery_open',0); s['record']=True; s['name']='Demo: shells'
    _guns(s,'how6in')
    bg=os.path.join(HERE,'bg.png')
    if not os.path.exists(bg): background(s,bg,2.0)
    s['map'].update(background=bg,bg_ppm=2.0)
    s['camera']=[(0,(515,721),45),(600,(515,721),45)]      # close on the battalion
    return s
STATS_META=dict(sides=[dict(name='British',colour='#b3261e'),dict(name='French',colour='#2f4f9a')])
