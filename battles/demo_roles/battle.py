"""DEMO (not historical in detail): bench scene 'lane_hold' with recording on - a Union brigade attacks a brigade in
a sunken road. Shows the men who are not in the ranks: musicians who go back to work as stretcher-bearers, the
dressing stations behind each line where the walking wounded gather, stretcher pairs, the colour guard round the
colours, pioneers behind the regiments."""
import os, json
from battlesim.bench.scenes import scene, background
HERE=os.path.dirname(os.path.abspath(__file__))
def spec():
    s=scene('lane_hold',0); s['record']=True; s['name']='Demo: roles (lane_hold)'
    s['seed']=int(os.environ.get('DEMO_SEED','7'))
    bg=os.path.join(HERE,'bg.png')
    if not os.path.exists(bg): background(s,bg,2.0)
    s['map'].update(background=bg,bg_ppm=2.0)
    cam=os.path.join(HERE,'camera.json')
    s['camera']=[tuple([a,tuple(b),c]) for a,b,c in json.load(open(cam))] if os.path.exists(cam) else CAMERA
    return s
STATS_META=dict(sides=[dict(name='Union',letter='U',colour='#2f4f9a'),dict(name='Confederate',letter='C',colour='#b3261e')])
CAMERA=[(0,(560,560),720),(780,(560,560),720)]
