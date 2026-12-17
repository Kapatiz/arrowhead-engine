"""DEMO (not historical in detail): bench scene 'guns_squares_1815' with recording on - a British foot battery in
front of two battalion squares; cuirassiers charge over the guns (Waterloo, the afternoon cavalry charges). The gunners
fire, run into the squares, and come back to their guns when the horsemen go off."""
import os, json
from battlesim.bench.scenes import scene, background
HERE=os.path.dirname(os.path.abspath(__file__))
def spec():
    s=scene('guns_squares_1815',0); s['record']=True; s['name']='Demo: guns and squares (1815)'
    s['seed']=int(os.environ.get('DEMO_SEED','7'))
    bg=os.path.join(HERE,'bg.png')
    if not os.path.exists(bg): background(s,bg,2.0)
    s['map'].update(background=bg,bg_ppm=2.0)
    cam=os.path.join(HERE,'camera.json')
    s['camera']=[tuple([a,tuple(b),c]) for a,b,c in json.load(open(cam))] if os.path.exists(cam) else CAMERA
    return s
STATS_META=dict(sides=[dict(name='Anglo-allied',letter='A',colour='#b3261e'),dict(name='French',letter='F',colour='#2f4f9a')])
CAMERA=[(0,(500,800),520),(480,(500,800),520)]
