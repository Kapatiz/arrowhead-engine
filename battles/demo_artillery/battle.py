"""DEMO (not historical): a French 6-pdr battery firing at a battalion 500 m away - guns drawn as rectangles."""
import os
from battlesim.bench.scenes import scene, background
HERE=os.path.dirname(os.path.abspath(__file__))
def spec():
    s=scene('artillery_open',0); s['record']=True; s['name']='Demo: artillery'
    bg=os.path.join(HERE,'bg.png')
    if not os.path.exists(bg): background(s,bg,2.0)
    s['map'].update(background=bg,bg_ppm=2.0)
    # battery at y=220, battalion at y=720: start on the guns, pull back to show both, then close on the battalion
    s['camera']=[(0,(500,228),180),(45,(500,228),180),(85,(500,712),260),(600,(500,712),260)]   # on the guns, then pan to the battalion
    return s
STATS_META=dict(sides=[dict(name='British',colour='#b3261e'),dict(name='French',colour='#2f4f9a')])
