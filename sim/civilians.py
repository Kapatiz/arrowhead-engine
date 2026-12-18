"""Civilians: townspeople and farm families caught on a battlefield. Drawn gray. They are not soldiers: no side, nobody
aims at them, they do not block or fight; they are kept apart from the World's soldier arrays.

SOURCED (research/civilians_sources.md):
- civilians were swept up in the fighting: some fled, some stayed behind (NPS 'Civilians at Gettysburg');
- military guards warned citizens to take to their cellars; most obeyed, at least while shelling went on, and those
  with poor cellars joined relatives or neighbours (American Heritage); families sought safety in their cellars
  (HMDB, Gettysburg marker 'uncertainty and dread');
- only a few civilians were hurt; one, Jennie Wade, was killed by a stray bullet inside a house that more than 150
  bullets struck (NPS; HMDB).
ASSUMED: the share who stay (stay_share 0.7), the distances that frighten them, walking and running speeds, how long
it stays quiet before they come out again, and the chance of a stray ball finding a civilian in the open.

Battle file: spec['civilians'] = [dict(n=8, pos=(x, y), home=(x, y), spread=10, stay_share=0.7, flee_to=(x, y)), ...]
`home` is the door of their house (inside it they are hidden); `flee_to` where those who run make for (default:
straight away from the fighting to the map edge).
"""
import math, numpy as np
from scipy.spatial import cKDTree

CALM, SHELTER, FLEE, HIDDEN, DEAD = 0, 1, 2, 3, 4
STATES = ['calm', 'going to shelter', 'fleeing', 'in the cellar', 'killed']
DANGER_MEN_M = 350.0      # soldiers firing this close frighten them (ASSUMED)
DANGER_MOVE_M = 150.0     # soldiers marching this close (ASSUMED)
DANGER_GUN_M = 900.0      # a gun firing this close (ASSUMED)
QUIET_S = 600.0           # this long without danger and they come out again (ASSUMED)
WALK, RUN = 1.2, 2.4      # m/s (ASSUMED)
STRAY_P = 2e-5            # per second, a civilian in the open within 150 m of firing men is hit by a stray ball (ASSUMED)
HOUSE_P = 0.1             # the same inside a house, relative to the open: balls went through walls and doors - more
                          # than 150 struck Jennie Wade's sister's house and one killed her in the kitchen (NPS). ASSUMED

class Civilians:
    def __init__(self, W):
        self.W = W; groups = W.spec.get('civilians', []); rng = W.rng
        P, H, F, S = [], [], [], []
        for g in groups:
            n = int(g.get('n', 5)); p = np.array(g['pos'], float); sp = float(g.get('spread', 8.0))
            home = np.array(g.get('home', g['pos']), float); ft = g.get('flee_to')
            for k in range(n):
                P.append(p + rng.normal(0, sp, 2)); H.append(home + rng.normal(0, 1.5, 2))
                F.append(np.array(ft, float) if ft is not None else np.array([np.nan, np.nan]))
                S.append(rng.random() < float(g.get('stay_share', 0.7)))
        self.n = len(P)
        self.pos = np.array(P, float).reshape(-1, 2); self.home = np.array(H, float).reshape(-1, 2)
        self.flee_to = np.array(F, float).reshape(-1, 2); self.stayer = np.array(S, bool)
        self.state = np.zeros(self.n, np.int8); self.face = rng.uniform(-math.pi, math.pi, self.n)
        self.quiet_since = np.zeros(self.n); self.wander = self.pos.copy()
        self.casualties = []

    def _danger(self, T):
        """danger point for each civilian (nan where none) - the nearest soldiers in action or a gun firing"""
        W = self.W; pos = self.pos; out = np.full((self.n, 2), np.nan)
        lf = getattr(W, 'last_fire_t', np.full(W.N, -1e9))
        for sel, R in ((W.alive & (W.cond == 0) & ((T - lf) < 20), DANGER_MEN_M),              # men firing
                       (W.alive & (W.cond == 0) & (np.hypot(W.C.vx, W.C.vy) > 0.6), DANGER_MOVE_M)):   # men coming on
            act = np.nonzero(sel)[0]
            if not len(act): continue
            d, i = cKDTree(W.pos[act]).query(pos, distance_upper_bound=R)
            ok = np.isfinite(d) & np.isnan(out[:, 0]); out[ok] = W.pos[act[i[ok]]]
        art = getattr(W, 'art', None)
        if art is not None and getattr(art, 'g', None):
            gp = np.array([g['pos'] for g in art.g if T - g.get('last_shot', -1e9) < 30])
            if len(gp):
                d, i = cKDTree(gp).query(pos, distance_upper_bound=DANGER_GUN_M)
                ok = np.isfinite(d) & np.isnan(out[:, 0]); out[ok] = gp[i[ok]]
        return out

    def step(self, T, dt):
        if self.n == 0: return
        W = self.W; rng = W.rng; live = self.state != DEAD
        dz = self._danger(T); danger = ~np.isnan(dz[:, 0]) & live
        self.quiet_since[danger] = T
        # who does what
        go_in = danger & self.stayer & np.isin(self.state, [CALM, FLEE])
        self.state[go_in] = SHELTER
        run = danger & ~self.stayer & (self.state == CALM)
        self.state[run] = FLEE
        out_ = (self.state == HIDDEN) & ((T - self.quiet_since) > QUIET_S)
        self.state[out_] = CALM
        back = (self.state == FLEE) & ((T - self.quiet_since) > QUIET_S)
        self.state[back] = CALM
        # moving
        tgt = self.pos.copy(); spd = np.zeros(self.n)
        c = self.state == CALM
        if c.any():
            ci = np.nonzero(c)[0]
            arrived = np.hypot(*(self.wander[ci] - self.pos[ci]).T) < 1.0
            pick = ci[arrived & (rng.random(len(ci)) < 0.05 * dt)]
            if len(pick): self.wander[pick] = self.home[pick] + rng.normal(0, 8, (len(pick), 2))
            tgt[c] = self.wander[c]; spd[c] = WALK * 0.6
        s = self.state == SHELTER
        tgt[s] = self.home[s]; spd[s] = RUN
        f = self.state == FLEE
        if f.any():
            away = self.pos[f] - np.where(np.isnan(dz[f]), self.pos[f] - 1, dz[f])
            away /= np.maximum(np.linalg.norm(away, axis=1)[:, None], 1e-6)
            ft = self.flee_to[f]; has = ~np.isnan(ft[:, 0])
            tgt[f] = np.where(has[:, None], ft, self.pos[f] + away * 50.0); spd[f] = RUN
        d = tgt - self.pos; L = np.hypot(d[:, 0], d[:, 1])
        step = np.minimum(L, spd * dt)[:, None] * d / np.maximum(L, 1e-6)[:, None]
        # keep out of the way of soldiers (step aside within 3 m)
        if W.N:
            dq, iq = cKDTree(W.pos).query(self.pos, distance_upper_bound=3.0); near = np.isfinite(dq)
            if near.any():
                rep = self.pos[near] - W.pos[iq[near]]; rep /= np.maximum(np.linalg.norm(rep, axis=1)[:, None], 1e-6)
                step[near] += rep * 0.8 * dt
        mv = np.hypot(step[:, 0], step[:, 1]) > 1e-3
        self.face[mv] = np.arctan2(step[mv, 1], step[mv, 0])
        self.pos[live] += step[live]
        self.state[s & (L < 1.5)] = HIDDEN
        # a stray ball now and then finds someone in the open near the firing
        firing = np.nonzero(W.alive & ((T - getattr(W, 'last_fire_t', np.full(W.N, -1e9))) < 2))[0]
        if len(firing):
            opn = np.nonzero(live)[0]
            if len(opn):
                dq, _ = cKDTree(W.pos[firing]).query(self.pos[opn], distance_upper_bound=150.0)
                p = STRAY_P * dt * 10 * np.where(self.state[opn] == HIDDEN, HOUSE_P, 1.0)
                hit = opn[np.isfinite(dq) & (rng.random(len(opn)) < p)]
                for h in hit:
                    self.state[h] = DEAD; self.casualties.append((T, int(h), float(self.pos[h, 0]), float(self.pos[h, 1])))
                    W.Cmd.log.append((T, 'a civilian is killed by a stray ball' + (' inside a house' if self.state[h] == DEAD and self.prev_hidden(h) else '')))

    def prev_hidden(self, h):
        return bool(np.hypot(*(self.pos[h] - self.home[h])) < 2.0)
    def summary(self):
        """for the statistics: how many of each state, and who was killed when"""
        return dict(total=int(self.n), states=dict(zip(STATES, np.bincount(self.state, minlength=5).tolist())),
                    killed=[dict(t=round(t, 1), x=round(x, 1), y=round(y, 1)) for t, _, x, y in self.casualties])
    def record(self):
        return dict(cx=np.round(self.pos[:, 0] * 10).astype(np.int32), cy=np.round(self.pos[:, 1] * 10).astype(np.int32),
                    cs=self.state.copy(), cf=np.round(self.face / math.pi * 127).astype(np.int8))
