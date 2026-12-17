"""DEMO (not historical): the bench scene 'firefight_1815' with recording on, for showing the behaviour rules in a GIF."""
import os
from battlesim.bench.scenes import scene, background
HERE=os.path.dirname(os.path.abspath(__file__))
def spec():
    s=scene('firefight_1815',0); s['record']=True; s['name']='Demo: firefight_1815'
    bg=os.path.join(HERE,'bg.png')
    if not os.path.exists(bg): background(s,bg,2.0)
    s['map'].update(background=bg,bg_ppm=2.0)
    s['camera']=CAMERA
    return s
STATS_META=dict(sides=[dict(name='British',colour='#b3261e'),dict(name='French',colour='#2f4f9a')])
CAMERA=[(0,(500,700),620),(150,(500,700),380),(240,(500,700),300),(720,(500,700),300)]
