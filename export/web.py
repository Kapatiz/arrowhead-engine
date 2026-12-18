"""Export a run for the browser player (battlesim/web/player.html), set up for the audio engine (hand-off v6).

    python3 -m battlesim.export.web <battle> <run_dir> <out_dir> [t_from] [t_to] [every_s]

Writes into out_dir:
  data.b64.txt - gzip binary (base64): frames (men, guns, limbers and caissons), every sound event
  meta.json    - men and regiments, the audio SCENE (terrain heightmap, surfaces, walls, buildings, zones,
                 weather), call names, volley groups, battle phases, camera keyframes, captions
  bg.jpg       - map background
  player.html  - the player; battle-audio.js (from battlesim/web/) is pasted in unchanged as its first script
Positions are metres, x = east, y = south. The audio engine gets them shifted so the map's top-left corner is (0, 0).
"""
import sys, os, glob, json, gzip, pickle, importlib, base64, math, numpy as np, cv2
sys.path.insert(0, '/home/claude')
from battlesim.core.geometry import Polyline
from battlesim.eras.roles import SUBROLES

SND = ('musket', 'rifle', 'cannon', 'explosion', 'impact', 'shout', 'debris', 'shell', 'clash', 'bugle', 'drum', 'ricochet')
SHOUTS = ('', 'charge', 'cheer', 'orders', 'panic', 'battle_cry')
STATES = ('WAIT', 'ADV', 'FIRE', 'HOLD', 'GIVE', 'RETIRE', 'CHARGE', 'MELEE', 'ROUT', 'RALLY', 'LIMBERED', 'UNLIMBERING', 'IN_ACTION')
SURF = {1: 'mud', 2: 'corn', 5: 'water', 6: 'road', 7: 'road', 8: 'forest', 9: 'plowed', 10: 'orchard', 13: 'grass', 15: 'rubble', 16: 'snow'}
WALL = {3: dict(material='foliage', height=1.8, absorb=0.4),       # hedge (absorb 0.4: the hand-off's estimate)
        11: dict(material='fence', height=1.2, absorb=0.15),       # rail fence
        14: dict(material='stone', height=1.1)}                    # stone wall
VOLLEY_GAP = 0.8      # s: shots of one regiment this close together belong to one volley
VOLLEY_MIN = 8        # shots needed to call it a volley


def b64(a): return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()


def _poly(c, x0, y0, eps):
    c = cv2.approxPolyDP(c, eps, True)[:, 0, :].astype(float)
    return (c + 0.5).round(1).tolist()


def scene(spec, bm, W):
    """the audio SCENE: everything that blocks, bounces or colours sound, in map coordinates shifted to (0, 0)"""
    m = spec['map']; x0, y0, x1, y1 = m['window']; G = np.asarray(m['G']); H = np.asarray(m['H'], np.float32)
    cell = 4
    Hs = cv2.resize(H, (H.shape[1] // cell, H.shape[0] // cell), interpolation=cv2.INTER_AREA)
    base = float(np.floor(Hs.min()))
    terrain = dict(base=0, cell=cell, heightmap=dict(x0=0, y0=0, cell=cell, cols=int(Hs.shape[1]), rows=int(Hs.shape[0]),
                                                     data_b64=b64(np.round((Hs - base) * 10).astype(np.int16)), data_scale=0.1))
    surfaces = []
    for code, typ in SURF.items():
        mk = (G == code).astype(np.uint8)
        if not mk.any(): continue
        cs, _ = cv2.findContours(mk, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in cs:
            if cv2.contourArea(c) < 80: continue
            surfaces.append(dict(poly=_poly(c, x0, y0, 3.0), type=typ))
    walls = []
    for code, props in WALL.items():
        mk = (G == code).astype(np.uint8)
        if not mk.any(): continue
        cs, _ = cv2.findContours(mk, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in cs:
            if len(c) < 2: continue
            (cx, cy), (w, h), a = cv2.minAreaRect(c)
            if max(w, h) >= 4 * max(1.0, min(w, h)):            # a thin straight run: one segment along it
                L = max(w, h) / 2; ang = math.radians(a if w >= h else a + 90)
                p1 = (cx - L * math.cos(ang) + 0.5, cy - L * math.sin(ang) + 0.5); p2 = (cx + L * math.cos(ang) + 0.5, cy + L * math.sin(ang) + 0.5)
                walls.append(dict(x1=round(p1[0], 1), y1=round(p1[1], 1), x2=round(p2[0], 1), y2=round(p2[1], 1), **props))
            else:
                P = _poly(c, x0, y0, 1.5)
                for a_, b_ in zip(P, P[1:] + P[:1]):
                    walls.append(dict(x1=a_[0], y1=a_[1], x2=b_[0], y2=b_[1], **props))
    buildings = []
    named = []
    for b in (spec.get('named_buildings') or getattr(bm, 'NAMED_BUILDINGS', None) or []):
        try: named.append((str(b[0]), float(b[1]) - x0, float(b[2]) - y0))
        except Exception: pass
    mk = (G == 12).astype(np.uint8)
    if mk.any():
        cs, _ = cv2.findContours(mk, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for k, c in enumerate(cs):
            if cv2.contourArea(c) < 6: continue
            P = _poly(c, x0, y0, 1.0); ctr = np.mean(P, 0)
            label = min(named, key=lambda q: (q[1] - ctr[0]) ** 2 + (q[2] - ctr[1]) ** 2)[0] if named else f'building {k + 1}'
            house = 'house' in label.lower() or 'farm' in label.lower()
            # heights and materials are not in the map yet: ASSUMED farm buildings (battle files can override)
            buildings.append(dict(id=f'b{k}', label=label, poly=P, height=7 if house else 6, wall='stone' if house else 'brick',
                                  floor='wood', roof=True, ceiling=2.8, contents='furnished' if house else 'soft'))
    zones = []
    if hasattr(bm, 'LANE'):
        P = Polyline(bm.LANE); L = P.length
        left = [P.point(s, 5.0) for s in np.linspace(0, L, 30)]; right = [P.point(s, -5.0) for s in np.linspace(L, 0, 30)]
        zones.append(dict(poly=[[round(float(p[0] - x0), 1), round(float(p[1] - y0), 1)] for p in left + right], env='sunken_road'))
    for s_ in surfaces:
        if s_['type'] == 'forest': zones.append(dict(poly=s_['poly'], env='forest'))
    for z in spec.get('audio_zones', []): zones.append(z)
    weather = weather_of((spec['weather'].get('keys') or [{}])[0])
    return dict(name=spec['name'], size=dict(w=x1 - x0, h=y1 - y0), terrain=terrain, ground='grass', surfaces=surfaces,
                walls=walls, buildings=buildings, zones=zones, outdoorEnv='open_field', weather=weather,
                ambience=dict(type='countryside', time='night' if spec.get('night') else 'day'))


def weather_of(k):
    """one weather key of the battle file -> the audio engine's weather object"""
    wind = k.get('wind', (0.0, 0.0)); ws = float(math.hypot(*wind))
    frm = round((math.degrees(math.atan2(-wind[0], wind[1])) + 360) % 360) if ws > 0 else 0      # compass bearing it blows from
    return dict(temperature=k.get('temp_c', 15), humidity=0.6 if k.get('rain', 0) <= 0 else 0.95,   # humidity ASSUMED
                wind=dict(speed=round(ws, 1), **{'from': frm}), rain=float(k.get('rain', 0.0)))


def phases(T, snd, states, t_to):
    """advance | march | tension | charge | silence | aftermath, from what the troops are doing and how much is fired"""
    out = []
    shots = snd[snd[:, 1] <= 2, 0] if len(snd) else np.zeros(0)          # musket, rifle and cannon shots
    for f, t in enumerate(T):
        s = [STATES[k] if 0 <= k < len(STATES) else '' for k in states[f]]
        rate = ((shots > t - 30) & (shots <= t)).sum() / 30.0
        if 'CHARGE' in s: ph = 'charge'
        elif t >= t_to - 120 and rate < 2: ph = 'aftermath'
        elif rate < 0.2 and 'ADV' not in s: ph = 'silence'
        elif 'ADV' in s and rate < 3: ph = 'advance'
        else: ph = 'tension'
        inten = float(min(1.0, rate / 40.0))
        if out and out[-1]['phase'] == ph: out[-1]['t1'] = float(t); out[-1]['intensity'] = max(out[-1]['intensity'], inten)
        else: out.append(dict(t0=float(t), t1=float(t), phase=ph, intensity=inten))
    for a_, b_ in zip(out, out[1:]): a_['t1'] = b_['t0']
    return out


def volleys(snd):
    """group the shots of one regiment fired close together into volleys: group id per event (-1 = single shot)"""
    grp = np.full(len(snd), -1, np.int32); out = []
    if not len(snd): return grp, out
    shot = np.nonzero(snd[:, 1] <= 1)[0]
    for r in np.unique(snd[shot, 6]):
        if r < 0: continue
        idx = shot[snd[shot, 6] == r]; idx = idx[np.argsort(snd[idx, 0])]
        i = 0
        while i < len(idx):
            j = i
            while j + 1 < len(idx) and snd[idx[j + 1], 0] - snd[idx[i], 0] <= VOLLEY_GAP: j += 1
            if j - i + 1 >= VOLLEY_MIN:
                g = len(out); grp[idx[i:j + 1]] = g
                out.append(dict(t=float(snd[idx[i], 0]), n=int(j - i + 1), rag=round(max(0.2, float(snd[idx[j], 0] - snd[idx[i], 0])), 2)))
            i = j + 1
    return grp, out


def main():
    battle, run, out = sys.argv[1:4]
    t_from = float(sys.argv[4]) if len(sys.argv) > 4 else 0; t_to = float(sys.argv[5]) if len(sys.argv) > 5 else 1e9
    every = float(sys.argv[6]) if len(sys.argv) > 6 else 2.0
    os.makedirs(out, exist_ok=True)
    bm = importlib.import_module(f'battlesim.battles.{battle}.battle'); spec = bm.spec()
    W = pickle.load(open(os.path.join(run, 'ckpt.pkl'), 'rb'))
    frames = []; nxt = t_from; unh_t = np.full(W.N, np.inf, np.float32)
    for f in sorted(glob.glob(os.path.join(run, 'rec_*.pkl'))):
        for r in pickle.load(open(f, 'rb')):
            if 'unh' in r and len(r['unh']):
                u = r['unh']; unh_t[u] = np.minimum(unh_t[u], r['t'])
            if r['t'] >= nxt and t_from <= r['t'] <= t_to: frames.append(r); nxt = r['t'] + every
    arrs = []
    for f in sorted(glob.glob(os.path.join(run, 'snd_*.npy'))):
        a = np.load(f).astype(np.float32)
        if a.size == 0: continue
        if a.shape[1] == 4: a = np.c_[a, np.full((len(a), 2), np.nan), np.full(len(a), -1), np.zeros(len(a))]   # runs before v6
        arrs.append(a)
    snd = np.concatenate(arrs) if arrs else np.zeros((0, 8), np.float32)
    snd = snd[(snd[:, 0] >= frames[0]['t']) & (snd[:, 0] <= frames[-1]['t'])]
    snd = snd[np.argsort(snd[:, 0], kind='stable')]
    x0, y0 = spec['map']['window'][:2]
    N = W.N; F = len(frames); R = len(W.regs)
    T = np.array([f['t'] for f in frames], np.float32)
    big = max(abs(b) for b in spec['map']['window']) >= 3200
    XY = np.int32 if big else np.int16
    X = np.stack([f['x'] for f in frames]).astype(XY); Y = np.stack([f['y'] for f in frames]).astype(XY)
    FA = np.stack([f['f'] for f in frames]).astype(np.int8); S = np.stack([f['s'] for f in frames]).astype(np.int8)
    P = np.stack([f['p'] for f in frames]).astype(np.int8)
    HP = np.stack([f.get('hp', np.where(f['s'] >= 8, 255, 0)) for f in frames]).astype(np.uint8)
    RS = np.array([[STATES.index(s) if s in STATES else -1 for s in f['states']] for f in frames], np.int8).reshape(F, R)
    G = len(frames[0].get('gx', [])); V = len(frames[0].get('vx', []))
    gpart = []
    if G:
        gpart = [np.stack([f['gx'] for f in frames]).astype(np.int32), np.stack([f['gy'] for f in frames]).astype(np.int32),
                 np.stack([f['gf'] for f in frames]).astype(np.int8), np.stack([f['gk'] for f in frames]).astype(np.int8),
                 frames[0]['gs'].astype(np.int8)]
    vpart = []
    if V:
        vpart = [np.stack([f['vx'] for f in frames]).astype(np.int32), np.stack([f['vy'] for f in frames]).astype(np.int32),
                 np.stack([f['vf'] for f in frames]).astype(np.int8), np.stack([f['vh'] for f in frames]).astype(np.int8),
                 frames[0]['vk'].astype(np.int8), frames[0]['vs'].astype(np.int8), frames[0]['vp'].astype(np.int8)]
    Cn = len(frames[0].get('cx', []))
    cpart = []
    if Cn:   # civilians (sim/civilians.py): state 0 calm, 1 going to shelter, 2 fleeing, 3 in the cellar (hidden), 4 killed
        cpart = [np.stack([f['cx'] for f in frames]).astype(np.int32), np.stack([f['cy'] for f in frames]).astype(np.int32),
                 np.stack([f['cf'] for f in frames]).astype(np.int8), np.stack([f['cs'] for f in frames]).astype(np.int8)]
    grp, vg = volleys(snd)
    dirs = np.where(np.isfinite(snd[:, 4]), np.round(((snd[:, 4] + np.pi) % (2 * np.pi) - np.pi) / np.pi * 127), -128).astype(np.int8) if len(snd) else np.zeros(0, np.int8)
    hgt = np.where(np.isfinite(snd[:, 5]), np.round(snd[:, 5] * 10), 255).clip(0, 255).astype(np.uint8) if len(snd) else np.zeros(0, np.uint8)
    sub = getattr(W, 'sub', np.zeros(N, np.int8)).astype(np.int8)
    m0 = getattr(W, 'mounted0', np.asarray(W.arm) == 1).astype(np.uint8)
    parts = [T, X, Y, FA, S, P, HP, RS, W.side.astype(np.int8), W.role.astype(np.int8), W.reg.astype(np.int16), sub, m0, unh_t,
             snd[:, 0].astype(np.float32), np.round(snd[:, 2] * 10).astype(np.int32), np.round(snd[:, 3] * 10).astype(np.int32),
             dirs, hgt, snd[:, 1].astype(np.uint8), snd[:, 6].astype(np.int16), snd[:, 7].astype(np.uint8), grp] + gpart + vpart + cpart
    blob = b''.join(np.ascontiguousarray(a).tobytes() for a in parts)
    open(os.path.join(out, 'data.b64.txt'), 'w').write(base64.b64encode(gzip.compress(blob, compresslevel=9)).decode())
    E = importlib.import_module({'musket_1860s': 'battlesim.eras.musket_1860s', 'napoleonic_1815': 'battlesim.eras.napoleonic_1815'}.get(spec.get('era'), 'battlesim.eras.musket_1860s'))
    drill = getattr(E, 'DRILL', {})
    nations = spec.get('nations') or (['union', 'confederate'] if spec.get('era') == 'musket_1860s' else ['british', 'french'])
    regs = []
    for u in W.regs:
        nat = u.mem['spec'].get('nation') or nations[u.side]
        regs.append(dict(name=u.name, side=int(u.side), code=getattr(u, 'code', ''), nation=nat, arm=u.mem.get('arm', 'infantry'),
                         drill=drill.get(nat, 'civil_war' if spec.get('era') == 'musket_1860s' else 'napoleonic_british'),
                         brigade=u.parent.name if u.parent else ''))
    states_idx = RS
    meta = dict(battle=spec['name'], era=spec.get('era'), start_clock=spec['start'], t0_clock_s=W._t0(), frames=F, men=N, guns=G, vehicles=V, civilians=Cn, civilian_states=['calm','going to shelter','fleeing','in the cellar','killed'],
                events=int(len(snd)), xy_bytes=4 if big else 2, window=list(spec['map']['window']), origin=[x0, y0], bg_ppm=1.0,
                sound_types=list(SND), shouts=list(SHOUTS), sound_names=list(getattr(W, 'sound_names', [''])),
                states=list(STATES), subroles=SUBROLES, regiments=regs, volleys=vg, drums=bool(spec.get('drums', False)),
                phases=phases(T, snd, states_idx, t_to if t_to < 1e9 else float(T[-1])),
                camera=[dict(t=float(t), x=float(c[0]), y=float(c[1]), view_m=float(w)) for t, c, w in spec['camera']],
                dead_horses=[[round(a, 1), round(b, 1), round(c, 1), round(d, 2)] for a, b, c, d in getattr(getattr(W, 'roles', None), 'dead_horses', [])],
                horse_len=2.743, scene=scene(spec, bm, W),
                layout='float32 T[F]; int16|int32 X[F*N] Y[F*N] (dm); int8 face[F*N] (/127*pi); int8 state[F*N] (alive*8+cond); '
                       'int8 posture[F*N]; uint8 health[F*N]; int8 regState[F*R]; int8 side[N] role[N]; int16 reg[N]; int8 sub[N]; '
                       'uint8 mounted0[N]; float32 unhorsedAt[N]; float32 evT[E]; int32 evX[E] evY[E] (dm); int8 evDir[E] (-128 none); '
                       'uint8 evH[E] (dm, 255 none); uint8 evKind[E]; int16 evReg[E]; uint8 evSub[E]; int32 evGroup[E]; '
                       '[int32 GX[F*G] GY[F*G]; int8 GF[F*G] GK[F*G]; int8 gside[G]]; [int32 VX[F*V] VY[F*V]; int8 VF[F*V] VH[F*V]; int8 vkind[V] vside[V] vpairs[V]]; [int32 CX[F*C] CY[F*C] (dm); int8 CF[F*C] CS[F*C] (civilians, drawn gray)]')
    from battlesim.core.environment import clock
    meta['weather_changes'] = [dict(t=float(clock(k['t']) - W._t0()), weather=weather_of(k)) for k in (spec['weather'].get('keys') or [])[1:]]
    from battlesim.render.clip import captions
    lp = os.path.join(run, 'log.txt')
    meta['captions'] = [dict(t=float(t), text=txt) for t, txt in (captions(lp, W._t0()) if os.path.exists(lp) else [])]
    # bodies thrown by a shell burst or knocked along by a roundshot (World.throw): t, man, x0, y0, x1, y1, apex m, duration s
    # (plus z0, the height a fall starts from - a rider leaving the saddle - and ta, his time in the air)
    meta['flights'] = [[round(fl[0], 2), int(fl[1])] + [round(float(v), 2) for v in fl[2:8]] + [round(float(fl[8]), 2) if len(fl) > 8 else 0.0,
                       round(float(fl[9]), 3) if len(fl) > 9 else 0.0] for fl in getattr(W, 'flights', [])]
    json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'))
    bg = cv2.imread(spec['map']['background']); ppm = spec['map']['bg_ppm']
    bg = cv2.resize(bg, None, fx=1.0 / ppm, fy=1.0 / ppm, interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(out, 'bg.jpg'), bg, [cv2.IMWRITE_JPEG_QUALITY, 82])
    # the page: battle-audio.js pasted in unchanged as the first script, if the audio chat's file is here
    here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'web')
    page = open(os.path.join(here, 'player.html')).read()
    ba = os.path.join(here, 'battle-audio.js')
    if os.path.exists(ba):
        page = page.replace('<script src="battle-audio.js"></script>', '<script>\n' + open(ba).read() + '\n</script>', 1)
    open(os.path.join(out, 'player.html'), 'w').write(page)
    print(F, 'frames', N, 'men', len(snd), 'events', len(vg), 'volleys', len(meta['scene']['walls']), 'walls',
          len(meta['scene']['surfaces']), 'surfaces', len(meta['scene']['buildings']), 'buildings',
          {k: round(os.path.getsize(os.path.join(out, k)) / 1e6, 2) for k in ('data.b64.txt', 'meta.json', 'bg.jpg')},
          'battle-audio.js', 'inlined' if os.path.exists(ba) else 'NOT FOUND (page loads it from the same folder)')


if __name__ == '__main__': main()
