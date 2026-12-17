"""DEMO (not historical in detail): bench scene 'lane_misread' with recording on - a brigade in a sunken road, its right
regiment misreads 'throw back your flank' as 'withdraw' and the regiment beside it asks and goes too (Rodes's report,
Antietam). Shows company officers (front-right of each company), sergeants behind as file closers, and the word of
command passing along them."""
import os
from battlesim.bench.scenes import scene, background
HERE=os.path.dirname(os.path.abspath(__file__))
def spec():
    s=scene('lane_misread',0); s['record']=True; s['name']='Demo: leaders (lane_misread)'
    s['seed']=int(os.environ.get('DEMO_SEED','7'))
    bg=os.path.join(HERE,'bg.png')
    if not os.path.exists(bg): background(s,bg,2.0)
    s['map'].update(background=bg,bg_ppm=2.0)
    s['camera']=CAMERA
    return s
STATS_META=dict(sides=[dict(name='Union',letter='U',colour='#2f4f9a'),dict(name='Confederate',letter='C',colour='#b3261e')])
CAMERA=[(0,(560,560),720),(200,(560,560),720),(260,(690,600),240),(420,(690,600),240),(520,(660,650),330),(780,(660,650),330)]
