"""DEMO (not historical in detail): the 1862 firefight bench scene with a farm family and farmhands caught beside it.
Most go to the cellar of the farmhouse when the shooting comes close; the rest run off away from it (sim/civilians.py)."""
import os, json
from battlesim.bench.scenes import scene, background
HERE=os.path.dirname(os.path.abspath(__file__))
def spec():
    s=scene('firefight_1862',0); s['record']=True; s['name']='Demo: civilians'
    s['seed']=int(os.environ.get('DEMO_SEED','7'))
    s['civilians']=[dict(n=8,pos=(700,700),home=(712,690),spread=12,stay_share=0.7),
                    dict(n=6,pos=(640,560),home=(712,690),spread=25,stay_share=0.5)]
    bg=os.path.join(HERE,'bg.png')
    if not os.path.exists(bg): background(s,bg,2.0)
    s['map'].update(background=bg,bg_ppm=2.0)
    s['camera']=[(0,(600,700),560),(600,(600,700),560)]
    return s
STATS_META=dict(sides=[dict(name='Union',letter='U',colour='#2f4f9a'),dict(name='Confederate',letter='C',colour='#b3261e')])
