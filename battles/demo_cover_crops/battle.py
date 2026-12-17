"""DEMO (not historical): bench scene 'conceal_crops_1815' with recording on - cover and concealment."""
import os
from battlesim.bench.scenes import scene, background
HERE=os.path.dirname(os.path.abspath(__file__))
def spec():
    s=scene('conceal_crops_1815',0); s['record']=True; s['name']='Demo: conceal_crops_1815'
    bg=os.path.join(HERE,'bg.png')
    if not os.path.exists(bg): background(s,bg,2.0)
    s['map'].update(background=bg,bg_ppm=2.0)
    s['camera']=[(0,(500,560),700),(15,(500,680),260),(600,(500,690),260)]
    return s
