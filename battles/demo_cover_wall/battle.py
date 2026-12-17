"""DEMO (not historical): bench scene 'cover_hold_1862' with recording on - cover and concealment."""
import os
from battlesim.bench.scenes import scene, background
HERE=os.path.dirname(os.path.abspath(__file__))
def spec():
    s=scene('cover_hold_1862',0); s['record']=True; s['name']='Demo: cover_hold_1862'
    bg=os.path.join(HERE,'bg.png')
    if not os.path.exists(bg): background(s,bg,2.0)
    s['map'].update(background=bg,bg_ppm=2.0)
    s['camera']=[(0,(500,560),700),(60,(500,600),300),(330,(500,600),300),(900,(500,600),300)]
    return s
