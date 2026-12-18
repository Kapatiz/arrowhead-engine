"""Run a battle:  python3 -m battlesim.sim.run <battle> <wall_seconds> [outdir]
Resumes from <outdir>/ckpt.pkl if present; writes rec_NN.pkl chunks and log.txt."""
import sys, os, pickle, importlib, time
sys.path.insert(0,'/home/claude')
from battlesim.sim.world import World
ERAS={'musket_1860s':('battlesim.eras.musket_1860s','battlesim.command.doctrine_musket:Doctrine','battlesim.sim.behavior_musket:Behavior'),
      'napoleonic_1815':('battlesim.eras.napoleonic_1815','battlesim.command.doctrine_musket:Doctrine','battlesim.sim.behavior_napoleonic:Behavior'),
      'zulu_1879':('battlesim.eras.zulu_1879','battlesim.command.doctrine_musket:Doctrine','battlesim.sim.behavior_zulu:Behavior')}
def _cls(s): m,c=s.split(':'); return getattr(importlib.import_module(m),c)
def build(battle):
    spec=importlib.import_module(f'battlesim.battles.{battle}.battle').spec()
    em,dc,bc=ERAS[spec['era']]
    return World(spec,importlib.import_module(em),_cls(dc),_cls(bc),seed=int(spec.get('seed',7)))
def main():
    battle=sys.argv[1]; budget=float(sys.argv[2]); out=sys.argv[3] if len(sys.argv)>3 else f'/home/claude/runs/{battle}'
    os.makedirs(out,exist_ok=True); ck=os.path.join(out,'ckpt.pkl')
    W=pickle.load(open(ck,'rb')) if os.path.exists(ck) else build(battle)
    n0=len(W.Cmd.log); t0=time.time()
    while time.time()-t0<budget and W.T<W._end():
        W.run_for(min(budget-(time.time()-t0),budget))
    W.save_chunk(out); pickle.dump(W,open(ck,'wb'))
    with open(os.path.join(out,'log.txt'),'a') as f:
        for t,txt in W.Cmd.log[n0:]:
            h,m=divmod(int(t/60+W._t0()/60),60); f.write(f'{h}:{m:02d}  {txt}\n')
    print(f'T={W.T:.0f}s  wall {time.time()-t0:.0f}s  {W.summary()}')
    if W.T>=W._end(): print('DONE')
    # statistics are recorded for every run: refresh stats.json (UI / live-statistics chat) each time
    if os.environ.get('NO_STATS')!='1':
        try:
            from battlesim.export.stats import build as build_stats
            p,o=build_stats(battle,out); print(f"stats: {p} ({len(o['casualties'])} casualties, {len(o['highlights'])} highlights)")
        except Exception as e: print('stats export failed:',e)
if __name__=='__main__': main()
