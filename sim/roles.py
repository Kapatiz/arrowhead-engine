"""Roles: the men on the field who are not rankers or gunners - musicians, surgeons, stretcher-bearers, the colour
guard, pioneers, ammunition carriers, trumpeters - and what each does in battle. Numbers and sources: eras/roles.py.

Built in two steps: RoleBuilder works while the armies are put together (World._build_forces) and takes these men
out of their regiment's strength where they were enlisted men of its companies; Roles then runs every step.

What they do (each rule's source is on the table value it uses):
- musicians: Civil War musicians go back to the dressing station when the regiment comes under fire and work as
  stretcher-bearers; British bandsmen do the same; drummers who stay stand with the colours (in a square, inside it);
  French drummers march inside the column and beat the charge; light-company buglers follow the skirmishers;
  cavalry trumpeters ride by their commander. Calls are recorded as events for the audio engine.
- the wounded: each regiment has a dressing station a few hundred yards back in the most sheltered spot; walking
  wounded go there, are dressed (bleeding slowed), wait, then go on to the rear; comrades who carry a man off carry
  him there. Stretcher pairs fetch men who are down behind the line or out of the enemy's reach.
- the colour guard stands round the colours and is first to take them up; a colour is taken when it lies with
  enemy on it and no friend close.
- pioneers stay back until their regiment advances on a fence with no enemy close, then go ahead and level it.
- ammunition: when a regiment runs low the colonel sends men back to the brigade's wagons; they return with boxes
  and hand cartridges out along the line.
- horses: a hit on a mounted man may strike his horse instead; a trooper whose horse is down walks back to the rear,
  an officer goes on on foot, a team loses a horse.
"""
import math, numpy as np
from scipy.spatial import cKDTree
from battlesim.eras.roles import table as role_table, by_nation, SUB

FIT, WALKW, INCAP, KO = 0, 1, 2, 3
PRIVATE, OFFICER, RIDER, COLORS, NCO, MUSICIAN, MEDIC, BEARER, DRIVER, PIONEER, SIGNAL = range(11)
ROLE_NAMES = ['private', 'officer', 'courier', 'colour bearer', 'sergeant', 'musician', 'surgeon',
              'stretcher-bearer', 'driver', 'pioneer', 'signalman']
IN_RANKS, STRAGGLE, CARRY, CARRIED = 0, 1, 2, 3
HORSE_SHARE = 0.5      # share of hits on a mounted man that strike the horse (Mercer's troop lost 140 of 200 horses at
                       # Waterloo, Gutenberg 62571; 7,000 horses killed there - Wikipedia)        ASSUMED value
HIGHLAND = ('highland', 'highlanders', '42nd', '79th', '92nd')


def _unit(v):
    v = np.asarray(v, float); n = float(np.hypot(*v)); return v / n if n > 1e-9 else np.array([0.0, 1.0])


class RoleBuilder:
    def __init__(self, era, spec):
        self.T = role_table(era); self.era = era; self.spec = spec
        self.on = spec.get('roles', True)
        self.sub = {}; self.mounted = set()
        self.nations = spec.get('nations') or (['union', 'confederate'] if era == 'musket_1860s' else ['british', 'french'])

    def nation(self, node, side):
        n = node.get('nation') or self.nations[side]
        return n if n in ('british', 'french', 'union', 'confederate') else 'other'

    # ------------------------------------------------------------------ how many, taken out of the strength
    def regiment_counts(self, node, side, ncoy, arm, n):
        T = self.T; nat = self.nation(node, side)
        out = dict(mus=[], band=0, pio=0, guard=0, med=(0, 0, 0), nat=nat, colours=node.get('colours', None))
        if not self.on or node.get('no_roles'): out['colours'] = out['colours'] or 0; return out, 0
        if arm == 1:
            cv = T['cavalry']; size = cv['squadron_men'] if cv['per'] == 'squadron' else cv['company_men']
            out['mus'] = [('trumpeter', max(1, int(round(n / size))) * cv['trumpeters'])]
            out['colours'] = out['colours'] or 0
            return out, out['mus'][0][1]
        M = by_nation(T['musicians'], nat)
        if ncoy:
            if 'voltigeur_kind' in M:
                nv = max(1, ncoy // 6)
                out['mus'] = [(M['kinds'][0], M['per_company'] * (ncoy - nv)), (M['voltigeur_kind'], M['per_company'] * nv)]
            elif len(M['kinds']) >= 2:
                tot = ncoy * M['per_company']
                if M.get('share_cap'): tot = min(tot, max(2, int(round(n * M['share_cap']))))
                out['mus'] = [(k, tot // len(M['kinds']) + (1 if j < tot % len(M['kinds']) else 0)) for j, k in enumerate(M['kinds'])]
            else:
                out['mus'] = [(M['kinds'][0], ncoy * M['per_company'])]
            if M.get('light_bugler') and ncoy >= 8: out['mus'].append(('bugler', M['light_bugler']))
            nm = (node.get('name', '') + ' ' + str(node.get('traits', ''))).lower()
            if M.get('pipers_highland') and (node.get('highland') or any(k in nm for k in HIGHLAND)):
                out['mus'].append(('piper', M['pipers_highland']))
            out['band'] = M.get('band', 0) if n > 300 else 0
        P = by_nation(T['pioneers'], nat)
        if 'brigade_share' in P: out['pio'] = int(round(n * P['brigade_share']))
        elif 'per_grenadier_coy' in P: out['pio'] = P['per_grenadier_coy'] * max(1, ncoy // 6) if ncoy else 0
        else: out['pio'] = P.get('n', 0) if ncoy >= 6 else 0
        C = T['colours']
        if out['colours'] is None:
            d = C.get('default'); out['colours'] = (d.get(nat, 1) if isinstance(d, dict) else 0)
        if out['colours']:
            g = by_nation(C, nat); out['guard'] = g.get('guard', 0) if isinstance(g, dict) else C.get('guard', 0)
            if 'guard' in C and not isinstance(by_nation(C, nat).get('guard', None), int): out['guard'] = C['guard']
        md = by_nation(T['medical'], nat); out['med'] = (md.get('surgeon', 0), md.get('assistant', 0), md.get('steward', 0))
        take = sum(k for _, k in out['mus']) + out['band'] + out['pio'] + out['guard']
        if take > 0.25 * n: take = 0; out.update(mus=[], band=0, pio=0, guard=0)     # tiny scene units keep their men
        return out, take

    # ------------------------------------------------------------------ the men
    def _add(self, add_man, p, side, r, role, ex, sub, mounted=False):
        i = add_man(float(p[0]), float(p[1]), side, r, role, 0, ex, 0, 0)
        self.sub[i] = SUB[sub]
        if mounted: self.mounted.add(i)
        return i

    def make_regiment(self, un, node, side, r, c, h, l, off, add_man, ex, cnt):
        T = self.T; R = dict(mus=[], mus_kind=[], band=[], pio=[], guard=[], med=[], nat=cnt['nat'])
        un.mem['roles'] = R
        if not self.on: return
        rear = float(-off[:, 1].min()) if len(off) else 2.0
        k = 0
        for kind, nk in cnt['mus']:
            for j in range(nk):
                p = c - h * (rear + T['music_behind'] + 1.0 * (k % 2)) + l * ((k // 2) - nk / 4.0) * 0.9
                R['mus'].append(self._add(add_man, p, side, r, MUSICIAN, ex, kind, mounted=(kind == 'trumpeter')))
                R['mus_kind'].append(kind); k += 1
        aid = c - h * 250.0
        for j in range(cnt['band']):
            R['band'].append(self._add(add_man, aid + l * (j - cnt['band'] / 2) * 1.2, side, r, BEARER, ex, 'bandsman'))
        for j in range(cnt['pio']):
            R['pio'].append(self._add(add_man, c - h * (rear + 12.0) + l * (j - cnt['pio'] / 2) * 1.0, side, r, PIONEER, ex,
                                      'sapper' if cnt['nat'] == 'french' else 'pioneer'))
        sub = 'colour guard'
        g = by_nation(T['colours'], cnt['nat'])
        if isinstance(g, dict) and g.get('sub'): sub = g['sub']
        for j in range(cnt['guard']):
            R['guard'].append(self._add(add_man, c - h * (1.0 + 0.9 * (j // 3)) + l * ((j % 3) - 1) * 0.7, side, r, NCO, ex, sub))
        s, a, st = cnt['med']
        for j, sb in enumerate(['surgeon'] * s + ['assistant surgeon'] * a + ['hospital steward'] * st):
            R['med'].append(self._add(add_man, aid + l * (j * 1.5) + h * 2.0, side, r, MEDIC, ex, sb))

    def battery_men(self, un, node, side, r, gun_pos, h, l, add_man, ex):
        """drivers for every team, and the battery's buglers/trumpeters"""
        T = self.T; A = T['artillery']; HL = T['horse_len']; tr = []
        un.mem['train'] = tr
        if not self.on or node.get('offmap'): return
        gt = node.get('gun_type', '')
        heavy = gt in ('br9',) and node.get('horse_artillery', False)
        hl = A['horses'].get('limber_heavy', A['horses']['limber']) if (gt in ('br9',)) else A['horses']['limber']
        hc = A['horses'].get('caisson_horse', A['horses']['caisson']) if node.get('horse_artillery') else A['horses']['caisson']
        ncais = A.get('caissons_per_gun', {}).get(gt, 1) if 'caissons_per_gun' in A else 1
        ncais = int(node.get('caissons_per_gun', ncais))
        for g, gp in enumerate(gun_pos):
            te = gp - h * 1.8
            lead = te - h * A['limber_gap']
            vs = [('limber', hl, lead)]
            for q in range(ncais):
                vs.append(('caisson', hc, lead - h * A['caisson_gap'] + l * (q - (ncais - 1) / 2) * 3.5))
            for kind, nh, ld in vs:
                pairs = max(1, nh // 2); drv = []
                for pp in range(pairs):
                    p = ld - h * (HL * (pp + 0.5)) + l * 0.55
                    drv.append(self._add(add_man, p, side, r, DRIVER, ex, 'driver', mounted=True))
                tr.append(dict(kind=kind, gun=g, horses=nh, alive_h=nh, drivers=drv, lead=np.array(ld, float),
                               face=math.atan2(h[1], h[0]), pairs=pairs))
        nm = A.get('musicians', 0)
        un.mem['bat_mus'] = [self._add(add_man, np.mean(gun_pos, 0) - h * 12 + l * (j * 1.5), side, r, MUSICIAN, ex,
                                       A.get('mus_kind', 'bugler'), mounted=True) for j in range(nm)]


class Roles:
    def __init__(self, W):
        self.W = W; self.T = role_table(W.spec.get('era', 'musket_1860s')); T = self.T
        self.on = W.spec.get('roles', True)
        N = W.N
        self.claimed = np.full(N, -1, np.int32)       # casualty -> bearer pair index fetching him
        self.at_aid = np.full(N, -1.0)                # time a wounded man reached his station
        self.dressed = np.zeros(N, bool)
        self.pairs = []                               # stretcher pairs
        self.events = []                              # (t, kind, name, x, y, dir)
        self.dead_horses = []                         # (x, y, angle)
        self.unhorsed = np.zeros(N, bool)
        self.engaged = np.zeros(len(W.regs), bool)
        self.last_state = [None] * len(W.regs)
        self.ammo_trips = []
        self.leveled = 0.0
        sides_rear = np.array(W.spec.get('rear', [[0, 0], [0, 0]]), float)
        self.rear = sides_rear
        if not self.on: return
        # dressing stations: a few hundred yards back, in the most sheltered spot from the enemy
        self.aid = {}
        en_c = {}
        for sd in (0, 1):
            m = np.nonzero((W.side == 1 - sd) & (W.role == PRIVATE))[0]
            en_c[sd] = np.median(W.pos[m], 0) if len(m) else None
        for un in W.regs:
            if un.mem.get('arm') == 'artillery' or un.mem['spec'].get('offmap'): continue
            R = un.mem.get('roles')
            if not R: continue
            sp = un.mem['spec']
            if sp.get('aid_station') is not None: p = np.array(sp['aid_station'], float)
            else: p = self._site(un, en_c[un.side])
            self.aid[un.rid] = p
            for k, i in enumerate(R['med'] + R['band']):
                W.C.px[i], W.C.py[i] = p + np.array([((k % 4) - 1.5) * 1.6, (k // 4) * 1.6 + 2.0])
        self.AID = np.full((len(W.regs) + 1, 2), np.nan)
        for r, p in self.aid.items(): self.AID[r] = p
        # bearers: musicians who become bearers when the regiment is engaged, bandsmen and ambulance men at once
        self.bearer_pool = {}
        for un in W.regs:
            R = un.mem.get('roles')
            if not R: continue
            M = by_nation(T['musicians'], R['nat'])
            pool = list(R['band'])
            if M.get('battle') == 'bearers': pool += list(R['mus'])
            self.bearer_pool[un.rid] = pool
        self.mus_duty = {}      # man -> 'post' | 'bearer'
        # World.step clears every man's wanted move each step; the role men are steered every 4th step, so what they
        # were last told is put back on the steps in between (drivers are steered by the artillery every step)
        self.ctl = np.isin(W.role, (MUSICIAN, MEDIC, BEARER, PIONEER))
        for un in W.regs:
            for x in (un.mem.get('roles') or {}).get('guard', []): self.ctl[x] = True
        self.acw_colours = not hasattr(W.behavior, '_colours')
        if self.acw_colours: self.ctl |= W.role == COLORS
        self.rwant = np.zeros((N, 2), np.float32); self.rspeed = np.zeros(N, np.float32)

    # ------------------------------------------------------------------ where the dressing station goes
    def _site(self, un, enemy):
        W = self.W; T = self.T; h = _unit(un.mem['h']); l = np.array([-h[1], h[0]]); c = np.asarray(un.mem['c'], float)
        best = None; bs = -1e9
        x0, y0, x1, y1 = W.bounds
        for back in np.linspace(T['aid_band'][0], T['aid_band'][1], 5):
            for lat in np.linspace(-T['aid_lateral'], T['aid_lateral'], 7):
                p = c - h * back + l * lat
                if not (x0 + 10 < p[0] < x1 - 10 and y0 + 10 < p[1] < y1 - 10): continue
                if W.TER.at(W.TER.AREA, np.array([p[0]]), np.array([p[1]]))[0] < 0.2: continue      # not inside a building
                score = -0.002 * back - 0.003 * abs(lat)
                if enemy is not None:
                    blk, tr = W.TER.los(np.array([enemy]), np.array([p]), 1.6, np.array([1.0]), n=24, vis_range=W.ENV.vis_range)
                    score += 1.0 if blk[0] else (1.0 - float(tr[0])) * 0.8
                    score -= 0.3 * float(W.TER.height(np.array([p[0]]), np.array([p[1]]))[0] - W.TER.height(np.array([c[0]]), np.array([c[1]]))[0]) / 5.0
                if score > bs: bs = score; best = p
        return best if best is not None else c - h * T['aid_band'][0]

    def aid_goal(self, r):
        return self.aid.get(int(r)) if self.on and r is not None and r >= 0 else None

    # ------------------------------------------------------------------ a hit on a mounted man
    def horse_hit(self, j, T):
        """True if the shot struck the horse instead of the man (the man is then unhurt)"""
        W = self.W
        if not self.on or self.unhorsed[j]: return False
        mounted = bool(W.mounted[j]) or (W.arm[j] == 1)
        if not mounted or W.rng.random() > HORSE_SHARE: return False
        ang = float(W.face[j]); self.dead_horses.append((float(T), float(W.pos[j, 0]), float(W.pos[j, 1]), ang))
        W.on_sound('impact', *W.pos[j])
        if W.role[j] == DRIVER:
            for v in self._vehicles():
                if j in v['drivers']:
                    v['alive_h'] = max(0, v['alive_h'] - 1); break
            return True
        self.unhorsed[j] = True; W.mounted[j] = False
        if W.arm[j] == 1:
            # the trooper is out of the fight (often hurt in the fall): he walks back to his regiment's surgeon like a
            # walking wounded man, though unhurt (health stays full)
            W.arm[j] = 0; W.C.rad[j] = 0.22; W.cond[j] = WALKW
        W.on_casualty(j, 'unhorsed')
        return True

    def _vehicles(self):
        art = getattr(self.W, 'art', None)
        return art.train if art is not None and hasattr(art, 'train') else []

    # ------------------------------------------------------------------ every step
    def step(self, T):
        if not self.on: return
        W = self.W
        self._carry_positions()
        k = self.ctl & W.alive & (W.cond == FIT) & ~W.captured & (W.act == IN_RANKS)
        if W.step_n % 4:
            W.want[k] = self.rwant[k]; W.speed[k] = self.rspeed[k]          # keep on as last told
            self._wounded(T)
            if self.acw_colours: self._colours(T)
            return
        self._wounded(T)
        self._engagement(T)
        self._musicians(T)
        self._medics()
        self._bearers(T)
        self._guard(T)
        self._pioneers(T)
        self._ammo(T)
        if self.acw_colours: self._colours(T)
        k = self.ctl & W.alive & (W.cond == FIT) & ~W.captured & (W.act == IN_RANKS)
        self.rwant[k] = W.want[k]; self.rspeed[k] = W.speed[k]

    def _engagement(self, T):
        W = self.W; trees = None
        for un in W.regs:
            st = un.mem.get('state', 'WAIT')
            if st != self.last_state[un.rid]:
                self._calls(un, st, T); self.last_state[un.rid] = st
            if not self.engaged[un.rid]:
                if st in ('FIRE', 'HOLD', 'CHARGE', 'MELEE', 'GIVE', 'ROUT') or un.mem.get('enemy_d', 1e9) < 300: self.engaged[un.rid] = True
                elif W.step_n % 16 == 0:
                    m = un.men[W.fit(un.men)]
                    if len(m):
                        if trees is None:
                            en = np.nonzero(W.alive & (W.cond == FIT) & (W.role == PRIVATE) & ~W.captured)[0]
                            trees = {sd: (cKDTree(W.pos[en[W.side[en] != sd]]) if (W.side[en] != sd).any() else None) for sd in (0, 1)}
                        tr = trees[un.side]
                        d = tr.query(np.median(W.pos[m], 0))[0] if tr is not None else 1e9
                        if d < 350 or float(W.supp[m].mean()) > 0.05: self.engaged[un.rid] = True

    def _calls(self, un, st, T):
        """bugle and trumpet calls, played from the musician's position when the order is given"""
        W = self.W; R = un.mem.get('roles') or {}
        mus = [(m, k) for m, k in zip(R.get('mus', []), R.get('mus_kind', [])) if W.alive[m] and W.cond[m] <= WALKW and not W.captured[m]]
        nat = R.get('nat', 'other'); army = {'union': 'union', 'confederate': 'confederate'}.get(nat, nat)
        cav = un.mem.get('arm') == 'cavalry'
        name = None; who = None
        if cav:
            name = {'CHARGE': 'cavalry_charge', 'ADV': 'cavalry_advance', 'RALLY': 'cavalry_rally', 'RETIRE': 'cavalry_retire',
                    'ROUT': None}.get(st)
            who = [m for m, k in mus if k == 'trumpeter']
        else:
            bug = [m for m, k in mus if k in ('bugler', 'cornet')]
            if bug and W.skirm[un.men].any():
                name = {'ADV': 'skirmish_advance', 'RETIRE': 'skirmish_retire', 'GIVE': 'skirmish_retire', 'FIRE': 'commence_firing'}.get(st)
                who = bug
            if not name and st == 'CHARGE' and by_nation(self.T['musicians'], nat).get('beat_charge'):
                name = 'pas_de_charge'; who = [m for m, k in mus if k == 'drummer']
        if name and who:
            m = who[0]
            self.events.append((T, 'bugle' if name != 'pas_de_charge' else 'drum', f'{army}_{name}', float(W.pos[m, 0]), float(W.pos[m, 1]), float(W.face[m])))
            W.on_sound('bugle' if name != 'pas_de_charge' else 'drum', float(W.pos[m, 0]), float(W.pos[m, 1]), dir=float(W.face[m]), h=2.4 if W.mounted[m] else 1.5, reg=un.rid, sub=f'{army}_{name}')

    # ------------------------------------------------------------------ musicians
    def _musicians(self, T):
        W = self.W; pos = W.pos
        for un in W.regs:
            R = un.mem.get('roles')
            if not R or not R['mus']: continue
            M = by_nation(self.T['musicians'], R['nat']); st = un.mem.get('state', 'WAIT'); fm = un.mem.get('formation', 'line')
            h = _unit(un.mem['h']); l = np.array([-h[1], h[0]]); c = np.asarray(un.mem['c'], float)
            to_bearers = M.get('battle') == 'bearers' and self.engaged[un.rid]
            ok = [m for m in R['mus'] if W.alive[m] and W.cond[m] == FIT and not W.captured[m]]
            if not ok: continue
            if to_bearers: continue                         # handled with the stretcher pairs
            m = np.array(ok); n = len(m)
            if st == 'ROUT':
                d = self.rear[un.side] - pos[m]; L = np.hypot(d[:, 0], d[:, 1])[:, None]
                W.want[m] = d / np.maximum(L, 1e-6); W.speed[m] = 2.2; continue
            fr = un.men[W.fit(un.men)]
            if not len(fr): continue
            y = (pos[fr] - c) @ h; back = float(-np.percentile(y, 3)) if len(y) else 2.0
            if un.mem.get('arm') == 'cavalry':
                o = un.officers[0] if un.officers and W.alive[un.officers[0]] else None
                base = pos[o] if o is not None else c
                tgt = base[None, :] + l[None, :] * (1.8 + np.arange(n)[:, None] * 1.4) - h[None, :] * 1.0
            elif fm in ('square', 'rally'):
                tgt = c[None, :] + l[None, :] * (np.arange(n)[:, None] - n / 2) * 0.7 + h[None, :] * 0.8
            elif fm == 'column' and M.get('battle') == 'column':
                # inside the column, behind the leading division
                tgt = c[None, :] - h[None, :] * min(back * 0.45, 8.0) + l[None, :] * (np.arange(n)[:, None] - n / 2) * 0.7
            else:
                tgt = c[None, :] - h[None, :] * (back + self.T['music_behind']) + l[None, :] * (np.arange(n)[:, None] - n / 2) * 0.9
            kinds = np.array([R['mus_kind'][R['mus'].index(x)] for x in m])
            bug = kinds == 'bugler'
            if bug.any() and W.skirm[un.men].any():
                sk = un.men[W.skirm[un.men] & W.fit(un.men)]
                if len(sk): tgt[bug] = np.median(pos[sk], 0) - h * 12.0
            pip = kinds == 'piper'
            if pip.any():
                cols = [x for x in un.mem.get('colours', []) if W.alive[x]]
                if cols: tgt[pip] = pos[cols[0]] + l * 1.8 - h * 0.5
            d = tgt - pos[m]; L = np.hypot(d[:, 0], d[:, 1])
            W.want[m] = d / np.maximum(L, 1e-6)[:, None]; W.speed[m] = np.minimum(np.where(L > 3, 1.8, 1.2), L * 1.2)

    def _medics(self):
        W = self.W
        for un in W.regs:
            R = un.mem.get('roles'); p = self.aid.get(un.rid)
            if not R or p is None: continue
            for k, i in enumerate(R['med']):
                if not (W.alive[i] and W.cond[i] == FIT) or W.captured[i]: continue
                q = p + np.array([((k % 3) - 1) * 1.5, 1.5]); d = q - W.pos[i]; L = float(np.hypot(*d))
                W.want[i] = d / max(L, 1e-6); W.speed[i] = min(1.4, L)

    # ------------------------------------------------------------------ stretcher pairs
    def _bearers(self, T):
        W = self.W; Tb = self.T; pos = W.pos; rng = W.rng
        # form pairs from each regiment's pool (musicians join once their regiment is engaged)
        for un in W.regs:
            pool = self.bearer_pool.get(un.rid)
            if not pool: continue
            R = un.mem['roles']; M = by_nation(Tb['musicians'], R['nat'])
            avail = [m for m in pool if W.alive[m] and W.cond[m] == FIT and not W.captured[m] and self.mus_duty.get(m) != 'bearer'
                     and (W.role[m] == BEARER or (M.get('battle') == 'bearers' and self.engaged[un.rid]))]
            while len(avail) >= 2:
                a, b = avail.pop(0), avail.pop(0); self.mus_duty[a] = self.mus_duty[b] = 'bearer'
                self.pairs.append(dict(a=a, b=b, rid=un.rid, side=un.side, state='idle', who=-1, t=0.0))
        if not self.pairs: return
        en = np.nonzero(W.alive & (W.cond == FIT) & (W.side >= 0) & (W.role == PRIVATE) & ~W.captured)[0]
        etree = {sd: cKDTree(pos[en[W.side[en] != sd]]) if (W.side[en] != sd).any() else None for sd in (0, 1)}
        down = np.nonzero(W.alive & (W.cond == INCAP) & ~W.captured & (W.act != CARRIED) & (self.claimed < 0) & (self.at_aid < 0))[0]
        if len(down):
            # behind his own line and not right under the enemy's muskets, or anywhere with no enemy near
            de = np.full(len(down), 1e9)
            for sd in (0, 1):
                k = W.side[down] == sd
                if k.any() and etree[sd] is not None: de[k] = etree[sd].query(pos[down[k]])[0]
            behind = np.zeros(len(down), bool); rr = W.reg[down]
            for r in np.unique(rr[rr >= 0]):
                u = W.regs[r]; hh = _unit(u.mem['h']); fm = u.men[W.fit(u.men)]
                if not len(fm): continue
                front = float(np.percentile((pos[fm] - u.mem['c']) @ hh, 90)); k = rr == r
                behind[k] = ((pos[down[k]] - u.mem['c']) @ hh) <= front - Tb['bearer_behind']
            down = down[(behind & (de > Tb['bearer_near'])) | (de > Tb['bearer_far'])]
            cav = np.nonzero(W.alive & (W.cond == FIT) & (W.arm == 1) & ~W.captured)[0]
            if len(down) and len(cav):
                for sd in (0, 1):
                    ec = cav[W.side[cav] != sd]
                    if len(ec):
                        k = W.side[down] == sd
                        if k.any(): down = down[~k | (cKDTree(pos[ec]).query(pos[down])[0] > Tb['bearer_cav'])]
        for P in self.pairs:
            a, b = P['a'], P['b']
            okA = W.alive[a] and W.cond[a] == FIT and not W.captured[a]
            okB = W.alive[b] and W.cond[b] == FIT and not W.captured[b]
            st = self.aid.get(P['rid'])
            if st is None: continue
            if not (okA and okB):
                if P['who'] >= 0: self.claimed[P['who']] = -1; W.act[P['who']] = IN_RANKS
                P['state'] = 'broken'; P['who'] = -1
                for x, ok in ((a, okA), (b, okB)):
                    if ok: self._go(x, st, 1.2)
                continue
            if P['state'] in ('idle', 'broken'):
                P['state'] = 'idle'
                if len(down):
                    cand = down[W.side[down] == P['side']]
                    if len(cand):
                        d = np.hypot(*(pos[cand] - st).T); cand = cand[d < Tb['bearer_reach']]
                        if len(cand):
                                x = cand[np.argmin(np.hypot(*(pos[cand] - st).T))]
                                P.update(state='fetch', who=int(x), t=T); self.claimed[x] = 1
                                down = down[down != x]
                if P['state'] == 'idle':
                    self._go(a, st + np.array([-0.6, 3.0]), 1.0); self._go(b, st + np.array([0.6, 3.0]), 1.0)
                    continue
            x = P['who']
            if P['state'] == 'fetch':
                if not W.alive[x] or W.captured[x] or W.cond[x] != INCAP:
                    self.claimed[x] = -1; P.update(state='idle', who=-1); continue
                da = self._go(a, pos[x] + np.array([0.0, -0.7]), Tb['bearer_walk']); db = self._go(b, pos[x] + np.array([0.0, 0.7]), Tb['bearer_walk'])
                if da < 1.5 and db < 1.5:
                    P.update(state='load', t=T + rng.uniform(*Tb['bearer_load']))
            elif P['state'] == 'load':
                self._go(a, pos[x] + np.array([0.0, -0.7]), 0.5); self._go(b, pos[x] + np.array([0.0, 0.7]), 0.5)
                if T >= P['t']: P['state'] = 'carry'; W.act[x] = CARRIED
            elif P['state'] == 'carry':
                if not W.alive[x]: W.act[x] = IN_RANKS; self.claimed[x] = -1; P.update(state='idle', who=-1); continue
                d1 = self._go(a, st + np.array([-0.6, 0.0]), Tb['bearer_carry']); self._go(b, st + np.array([0.6, 0.0]), Tb['bearer_carry'])
                if d1 < 3.0:
                    W.act[x] = IN_RANKS; self.at_aid[x] = T; self._dress(x); self.claimed[x] = -1
                    W.on_casualty(x, 'evacuated')
                    P.update(state='idle', who=-1)

    def _carry_positions(self):
        W = self.W
        for P in self.pairs:
            if P['state'] == 'carry' and P['who'] >= 0 and W.alive[P['a']] and W.alive[P['b']]:
                m = (W.pos[P['a']] + W.pos[P['b']]) / 2; x = P['who']
                W.C.px[x] = m[0]; W.C.py[x] = m[1]

    def _go(self, i, p, v):
        W = self.W; d = np.asarray(p, float) - W.pos[i]; L = float(np.hypot(*d))
        W.want[i] = d / max(L, 1e-6); W.speed[i] = min(v, L * 1.5); W.C.pinned[i] = 0
        return L

    def _dress(self, x):
        W = self.W
        if not self.dressed[x]:
            W.bleed[x] *= self.T['dressing_bleed_mult']; self.dressed[x] = True

    # ------------------------------------------------------------------ walking wounded
    def _wounded(self, T):
        """walking wounded go to their dressing station, are dressed, wait, then go on to the rear (every step)"""
        W = self.W; pos = W.pos
        if W.step_n % 16 == 0 and self.aid:
            inc = np.nonzero(W.alive & (W.cond == INCAP) & (self.at_aid < 0) & (W.act != CARRIED) & (W.reg >= 0))[0]
            if len(inc):
                st = self.AID[W.reg[inc]]; ok = np.isfinite(st[:, 0])
                near = ok & (np.hypot(*(pos[inc] - np.nan_to_num(st)).T) < 8.0)
                for i in inc[near]: self.at_aid[i] = T; self._dress(i)
        ww = np.nonzero(W.alive & (W.cond == WALKW))[0]
        if not len(ww): return
        cap = W.captured[ww]
        goal = self.rear[np.where(cap, 1 - W.side[ww], W.side[ww]).astype(int)].copy()
        spd = np.where(cap, 1.0, 0.7)
        st = self.AID[np.maximum(W.reg[ww], 0)]; has = (~cap) & (W.reg[ww] >= 0) & np.isfinite(st[:, 0])
        if has.any():
            k = np.nonzero(has)[0]; i = ww[k]; s_ = st[k]
            arrived = (self.at_aid[i] < 0) & (np.hypot(*(pos[i] - s_).T) < 6.0)
            for x in i[arrived]: self.at_aid[x] = T; self._dress(x)
            wait = self.T['aid_dwell'][0] + (self.T['aid_dwell'][1] - self.T['aid_dwell'][0]) * ((i * 7919) % 100) / 100.0
            going = self.at_aid[i] < 0; waiting = (~going) & (T - self.at_aid[i] < wait)
            goal[k[going]] = s_[going] + W.jit[i[going]] * 2.0
            goal[k[waiting]] = s_[waiting] + W.jit[i[waiting]] * 3.0; spd[k[waiting]] = 0.4
        d = goal - pos[ww]; L = np.hypot(d[:, 0], d[:, 1])
        W.want[ww] = d / np.maximum(L, 1e-6)[:, None]; W.speed[ww] = np.where(L > 1.0, spd, 0.0); W.C.pinned[ww] = 0

    # ------------------------------------------------------------------ the colour guard
    def _guard(self, T):
        W = self.W; pos = W.pos
        for un in W.regs:
            R = un.mem.get('roles')
            if not R or not R['guard']: continue
            cols = [x for x in un.mem.get('colours', []) if W.alive[x] and W.cond[x] == FIT and not W.captured[x]]
            g = [x for x in R['guard'] if W.alive[x] and W.cond[x] == FIT and not W.captured[x]]
            h = _unit(un.mem['h']); l = np.array([-h[1], h[0]])
            # a fallen colour: the guard takes it up first
            for k, x in enumerate(un.mem.get('colours', [])):
                if (W.alive[x] and W.cond[x] == FIT and not W.captured[x]) or un.mem.get(f'colour_{k}_lost'): continue
                if g:
                    d = np.hypot(*(pos[g] - pos[x]).T); j = int(np.argmin(d))
                    if d[j] < 6.0:
                        nb = g.pop(j); W.role[nb] = COLORS; un.mem['colours'][k] = nb; R['guard'].remove(nb)
                        if getattr(W, 'leaders', None) is not None: W.leaders.kind[nb] = 4
                        W.Cmd.log.append((T, f'{un.name}: the colour guard takes up the fallen colour'))
                        cols.append(nb)
            if not cols or not g: continue
            c0 = pos[cols[0]] if len(cols) == 1 else pos[cols].mean(0)
            if self.T['colours'].get('layout') == 'casey':
                slots = [(-0.65, 0.0), (0.65, 0.0), (-0.65, -0.9), (0.0, -0.9), (0.65, -0.9), (-0.65, -2.5), (0.0, -2.5), (0.65, -2.5)]
                if len(cols) == 2: slots = [(-1.3, 0.0), (1.3, 0.0)] + slots[2:]
            else:
                slots = [(-1.0, -0.6), (1.0, -0.6), (0.0, -1.4), (-1.6, -1.4)]
            for k, x in enumerate(g):
                sx, sy = slots[k % len(slots)]
                p = c0 + l * sx + h * sy; d = p - pos[x]; L = float(np.hypot(*d))
                W.want[x] = d / max(L, 1e-6); W.speed[x] = min(1.8, L * 1.5)

    # ------------------------------------------------------------------ Civil War colours (1815: sim/behavior_napoleonic)
    def _colours(self, T):
        """the colour-bearers stand in the front rank at the centre of the line (Casey art. 43-44); in a rout they
        go back with the men"""
        W = self.W; pos = W.pos
        for un in W.regs:
            cols = un.mem.get('colours', [])
            if not cols: continue
            h = _unit(un.mem['h']); l = np.array([-h[1], h[0]]); c = np.asarray(un.mem['c'], float)
            st = un.mem.get('state', 'WAIT')
            fr = un.men[W.fit(un.men)]
            front = float(np.percentile((pos[fr] - c) @ h, 90)) if len(fr) > 3 else 0.0
            for k, x in enumerate(cols):
                if not (W.alive[x] and W.cond[x] == FIT) or W.captured[x]: continue
                if st == 'ROUT':
                    d = self.rear[un.side] - pos[x]; L = float(np.hypot(*d)); W.want[x] = d / max(L, 1e-6); W.speed[x] = 2.2; continue
                p = c + h * front + l * (k - (len(cols) - 1) / 2) * 1.3
                d = p - pos[x]; L = float(np.hypot(*d)); W.want[x] = d / max(L, 1e-6); W.speed[x] = min(2.0, L * 1.5)

    # ------------------------------------------------------------------ pioneers
    def _pioneers(self, T):
        W = self.W; pos = W.pos; TER = W.TER
        FENCE = (3, 11)
        for un in W.regs:
            R = un.mem.get('roles')
            if not R or not R['pio']: continue
            pio = [x for x in R['pio'] if W.alive[x] and W.cond[x] == FIT and not W.captured[x]]
            if not pio: continue
            h = _unit(un.mem['h']); l = np.array([-h[1], h[0]]); c = np.asarray(un.mem['c'], float)
            st = un.mem.get('state', 'WAIT')
            job = un.mem.get('pio_job')
            if job is None and st == 'ADV' and W.step_n % 16 == 0:
                fr = un.men[W.fit(un.men)]
                en = np.nonzero(W.alive & (W.cond == FIT) & (W.side != un.side) & (W.role == PRIVATE))[0]
                far = (not len(en)) or (len(fr) and cKDTree(pos[en]).query(np.median(pos[fr], 0))[0] > 250)
                if far and len(fr):
                    front = c + h * float(np.percentile((pos[fr] - c) @ h, 90))
                    for ahead in (15.0, 30.0, 45.0, 60.0):
                        pts = front[None, :] + h[None, :] * ahead + l[None, :] * np.linspace(-1, 1, 9)[:, None] * 0.5 * max(10.0, un.mem.get('half_n', 40) * 0.6)
                        g = TER.at(TER.G, pts[:, 0], pts[:, 1]) if hasattr(TER, 'G') else np.zeros(len(pts))
                        hit = np.isin(g, FENCE)
                        if hit.any():
                            un.mem['pio_job'] = dict(pts=pts[hit], t=T); job = un.mem['pio_job']; break
            if job is not None:
                pts = job['pts']; work = 0
                for k, x in enumerate(pio):
                    p = pts[k % len(pts)] - h * 0.8; d = self._go(x, p, 2.0)
                    if d < 2.0: work += 1
                job['done'] = job.get('done', 0.0) + work * 4 * W.DT * self.T['pioneers'].get('level_rate', 0.5)
                if job['done'] >= 4.0 * len(pts):
                    for p in pts: self._level(p, h, l)
                    self.leveled += 4.0 * len(pts); un.mem['pio_job'] = None
                    W.Cmd.log.append((T, f'{un.name}: pioneers level the fence ahead'))
                continue
            # otherwise they follow behind the regiment (inside it when it forms square)
            fr = un.men[W.fit(un.men)]
            back = float(-np.percentile((pos[fr] - c) @ h, 3)) if len(fr) else 2.0
            inside = un.mem.get('formation') in ('square', 'rally')
            for k, x in enumerate(pio):
                p = (c + l * (k - len(pio) / 2) * 0.6 - h * 1.5) if inside else (c - h * (back + 14.0) + l * (k - len(pio) / 2) * 1.2)
                self._go(x, p, 1.4 if st != 'ROUT' else 2.2)

    def _level(self, p, h, l):
        """a stretch of fence about 4 m long is pulled down: the cells become open ground"""
        TER = self.W.TER
        if not hasattr(TER, 'G'): return
        for s in np.linspace(-2.0, 2.0, 9):
            q = p + l * s
            for t in (-0.5, 0.0, 0.5):
                qq = q + h * t; i, j = TER._ij(np.array([qq[0]]), np.array([qq[1]]))
                if TER.G[i[0], j[0]] in (3, 11): TER.G[i[0], j[0]] = 13
        if hasattr(TER, '_build_luts'): TER._build_luts()

    # ------------------------------------------------------------------ ammunition carriers
    def _ammo(self, T):
        W = self.W; Tb = self.T; pos = W.pos
        if W.step_n % 32 == 0:
            for un in W.regs:
                if un.mem.get('arm') != 'infantry' or un.mem.get('ammo_trip'): continue
                if un.mem['spec'].get('ammo_supply', True) is False: continue    # no wagons to send to (La Haye Sainte's rifle rounds)
                m = un.men[W.fit(un.men)]
                if len(m) < 20 or float(np.median(W.ammo[m])) > Tb['ammo_call']: continue
                if un.mem.get('state') == 'ROUT': continue
                h = _unit(un.mem['h']); c = np.asarray(un.mem['c'], float)
                br = un.parent
                pt = c - h * Tb['ammo_point_behind'] if br is None else np.asarray(br.mem.get('ammo_point', c - h * Tb['ammo_point_behind']), float)
                ncoy = max(1, len(un.mem.get('coys', [])) or len(m) // 40)
                # the men sent back are those furthest to the rear of the companies
                y = (pos[m] - c) @ h; pick = m[np.argsort(y)[:Tb['ammo_detail'] * ncoy]]
                W.act[pick] = STRAGGLE; W.act_goal[pick] = pt
                un.mem['ammo_trip'] = dict(men=pick, pt=pt, state='out', t=T)
                for x in pick: W.sub[x] = SUB['ammunition carrier']
                W.Cmd.log.append((T, f'{un.name}: men sent back for ammunition'))
        for un in W.regs:
            tr = un.mem.get('ammo_trip')
            if not tr: continue
            men = [x for x in tr['men'] if W.alive[x] and W.cond[x] == FIT and not W.captured[x]]
            if not men: un.mem['ammo_trip'] = None; continue
            if tr['state'] == 'out':
                d = np.hypot(*(pos[men] - tr['pt']).T)
                if (d < 8).mean() > 0.5: tr['state'] = 'back'; tr['t'] = T
            elif tr['state'] == 'back':
                c = np.asarray(un.mem['c'], float); h = _unit(un.mem['h'])
                for x in men: W.act[x] = STRAGGLE; W.act_goal[x] = c - h * 3.0
                d = np.hypot(*(pos[men] - (c - h * 3.0)).T)
                back_ = (d < 10).mean() > 0.5
                if back_ or T - tr['t'] > 900:
                    # a party that has not got back after 15 minutes brings nothing: the men are lost, straggling or
                    # held up (before, its rounds were handed out anyway on the timeout)
                    m = un.men[W.fit(un.men)] if back_ else np.zeros(0, int)
                    if not back_: W.Cmd.log.append((T, f'{un.name}: the ammunition party does not come back'))
                    if len(m):
                        rounds = Tb['ammo_box'] * max(1, len(men) // 2)
                        give = np.full(len(m), rounds // len(m)); W.ammo[m] = np.minimum(W.ammo[m] + give, 80)
                    for x in men: W.act[x] = IN_RANKS; W.sub[x] = 0
                    if back_: W.Cmd.log.append((T, f'{un.name}: ammunition brought up'))
                    un.mem['ammo_trip'] = None

    # ------------------------------------------------------------------ for the recorder and exports
    def frame(self):
        return dict(dh=np.array(self.dead_horses, np.float32).reshape(-1, 3))
