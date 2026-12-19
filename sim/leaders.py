"""Leaders below the colonel, and what leaders do.

Company officers and sergeants are men on the map (role OFFICER / NCO). They are built from the era table in
eras/leaders.py and taken out of the regiment's strength (returns count officers and men). Each step they:
  - stand where the drill book puts them: captain front-right of his company, the others as file closers behind;
    in front when the company charges or wavers; inside a square; with the men when they run
  - steady the men round them (more when they stay on their feet while the men are down)
  - catch men slipping out of the ranks (sim/human.py asks watchers())
  - pass the word of command on (world._reaction asks word_delay()): a shout carries less far the more firing there
    is close by; a company whose leaders are out of earshot does not hear the command, and its men move only when
    the men beside them do, or when the colonel sees it and sends the word again (Rodes, O.R. 19/1: the 6th Alabama
    "not hearing the command" did not move with the others)
  - fall: the men who see it are shaken, and the next man takes over once he finds out
Colonels also watch the battalions beside them: one marching off under orders is asked why, and the answer may be
taken to mean everyone (Rodes's report: Lightfoot's misunderstood order, Hobson's question, the brigade left the road).
Companies are blocks of the regiment's current front (right to left = A, B, C ...); who belongs to which block is
re-read every couple of seconds from where the men are. That keeps companies whole through any formation change.
"""
import math, numpy as np
from scipy.spatial import cKDTree
from battlesim.eras.leaders import table

FIT, WALKW, INCAP, KO = 0, 1, 2, 3
PRIVATE, OFFICER, RIDER, COLORS, NCO = 0, 1, 2, 3, 4
STAND, KNEEL, PRONE = 0, 1, 2
LETTERS = 'ABCDEFGHIKLMNOPQ'          # companies lettered without J (US usage)


def plan(L, n_total, nation='british'):
    """split a regiment's strength into rankers and company leaders: (n_rankers, [(officers, sergeants), ...])"""
    nc = L.get('companies_by_nation', {}).get(nation, L['companies'])
    nc = int(max(1, min(nc, n_total // 8)))                 # a small detachment has fewer companies (ASSUMED)
    per = n_total / nc
    # officers: one to men_per_officer of the whole strength, less the three field officers; at least one a company
    tot = int(max(nc, round(n_total / L['men_per_officer']) - 3))
    offs = [min(L['officers_per_company_max'], tot // nc + (1 if j < tot % nc else 0)) for j in range(nc)]
    ns = int(np.clip(round(per / L['men_per_sergeant']), 1, L['sergeants_per_company']))
    out = [(no, ns) for no in offs]
    return n_total - sum(a + b for a, b in out), out


def blocks(P, c, h, l, kind, nc):
    """company index (0 = A, the right) for men at positions P, from the regiment's centre and axes"""
    n = len(P)
    if n == 0: return np.zeros(0, int)
    d = P - c
    if kind == 'column':
        key = -(d @ h)                                       # leading company first
    elif kind in ('square', 'rally'):
        ang = np.arctan2(d @ l, d @ h)                       # round the square from the front
        key = (ang + 2 * np.pi) % (2 * np.pi)
    else:
        key = -(d @ l)                                       # right first
    order = np.argsort(key, kind='stable'); out = np.empty(n, int)
    out[order] = np.minimum(np.arange(n) * nc // n, nc - 1)
    return out



def _pct(x, qs):
    """np.percentile (linear) for a few quantiles of a small array, one sort: np.percentile's overhead was a quarter
    of the run time when called four times per company per step"""
    s = np.sort(x); n = len(s); out = []
    for q in qs:
        i = q / 100.0 * (n - 1); lo = int(i); hi = min(lo + 1, n - 1); f = i - lo
        out.append(float(s[lo] + (s[hi] - s[lo]) * f))
    return out

class Leaders:
    def __init__(self, W):
        self.W = W; self.L = table(W.spec.get('era', 'musket_1860s'))
        L = self.L
        self.kind = np.zeros(W.N, np.int8)                   # 0 none 1 field officer 2 company officer 3 sergeant 4 colours
        for un in W.regs:
            for o in un.officers: self.kind[o] = 1
            for o in un.mem.get('colours', []): self.kind[o] = 4
            for cy in un.mem.get('coys', []):
                for o in cy['off']: self.kind[o] = 2
                for o in cy['sgt']: self.kind[o] = 3
        self.was_fit = np.ones(W.N, bool)
        # noise: shots per second, smoothed, on a 20 m grid
        x0, y0, x1, y1 = W.bounds; self.g0 = np.array([x0, y0], float); self.gc = 20.0
        self.noise = np.zeros((int((y1 - y0) / self.gc) + 3, int((x1 - x0) / self.gc) + 3), np.float32)
        self.flash_seen = -1.0; self.gun_seen = -1.0
        self.burst = {}                                      # regiment -> (burst time, node ids, node hear times)
        self.deaf = np.zeros(W.N, bool); self.deaf_t = np.zeros(W.N)
        self.next_conform = 0.0; self.next_blocks = 0.0
        self.log = []

    # ------------------------------------------------------------------ queries used elsewhere
    def leaders_of(self, un):
        out = list(un.officers) + list(un.mem.get('colours', []))
        for cy in un.mem.get('coys', []):
            out += cy['off'] + cy['sgt'] + ([cy['informal']] if cy.get('informal', -1) >= 0 else [])
        return out

    def watchers(self, un):
        W = self.W
        return [o for o in self.leaders_of(un) if W.alive[o] and W.cond[o] == FIT and not W.captured[o]]

    def up(self, i):
        W = self.W; return bool(W.alive[i] and W.cond[i] <= WALKW and not W.captured[i])

    def slow(self, side, T=None):
        """how much slower a leader of this side decides after the hours he has been awake (Belenky): x1.0 rested"""
        W = self.W; L = self.L
        h = float((W.spec.get('hours_awake') or [0.0, 0.0])[side]) + (W.T if T is None else T) / 3600.0
        h = min(h, L['awake_cap_h'])
        return 1.0 / max(0.25, 1.0 - L['awake_loss_per_day'] * h / 24.0)

    def voice_at(self, P):
        """how far a shout carries at points P (m), given the firing close by"""
        L = self.L; ij = np.floor((np.atleast_2d(P) - self.g0) / self.gc).astype(int) + 1
        ny, nx = self.noise.shape; i = np.clip(ij[:, 1], 1, ny - 2); j = np.clip(ij[:, 0], 1, nx - 2)
        s = np.zeros(len(i), np.float32)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1): s += self.noise[i + di, j + dj]
        return np.maximum(L['voice_min'], L['voice_quiet'] / (1.0 + s / L['noise_half']))

    # ------------------------------------------------------------------ per step
    def step(self, T):
        W = self.W; DT = W.DT
        self._noise(T, DT)
        if T >= self.next_blocks:
            self._blocks(); self.next_blocks = T + 2.0
        self._losses(T)
        self._place(T)
        if W.step_n % 4 == 0: self._influence(T, 4 * DT)
        self._herd(T)
        if T >= self.next_conform:
            self._neighbours(T); self.next_conform = T + self.L['conform_check']

    def _noise(self, T, DT):
        W = self.W; L = self.L
        self.noise *= math.exp(-DT / L['noise_tau'])
        add = []
        for (tf, q) in reversed(W.flash):
            if tf <= self.flash_seen: break
            add.append(W.pos[q])
        if W.flash: self.flash_seen = max(self.flash_seen, W.flash[-1][0])
        w = [1.0] * len(add)
        gf = getattr(W, 'gun_flash', [])
        for (tf, gi) in reversed(gf):
            if tf <= self.gun_seen: break
            add.append(W.art.g[gi]['pos']); w.append(L['cannon_loud'])
        if gf: self.gun_seen = max(self.gun_seen, gf[-1][0])
        if add:
            ij = np.floor((np.array(add) - self.g0) / self.gc).astype(int) + 1
            ny, nx = self.noise.shape
            ok = (ij[:, 0] >= 0) & (ij[:, 0] < nx) & (ij[:, 1] >= 0) & (ij[:, 1] < ny)
            np.add.at(self.noise, (ij[ok, 1], ij[ok, 0]), np.array(w, np.float32)[ok] / L['noise_tau'])

    def _blocks(self):
        W = self.W
        for un in W.regs:
            cys = un.mem.get('coys')
            if not cys: continue
            m = un.men[W.ranks(un.men) & ~W.skirm[un.men]]
            k = blocks(W.pos[m], W.unit_centre(un) if len(m) else un.mem['c'], un.mem['h'], un.mem['l'],
                       un.mem.get('formation', 'line'), len(cys))
            for j, cy in enumerate(cys): cy['men'] = m[k == j]

    # ------------------------------------------------------------------ losses and succession
    def _losses(self, T):
        W = self.W; L = self.L
        fit = W.alive & (W.cond == FIT) & ~W.captured
        gone = np.nonzero(self.was_fit & ~fit & (self.kind > 0))[0]
        back = np.nonzero(~self.was_fit & fit & (self.kind > 0))[0]
        self.was_fit = fit.copy()
        for o in gone:
            r = W.reg[o]
            if r < 0: continue
            un = W.regs[r]; k = self.kind[o]
            if k in (2, 3):
                rad, drop = L['shock']['company' if k == 2 else 'sergeant']
                m = un.men; d = np.hypot(*(W.pos[m] - W.pos[o]).T); sees = m[(d < rad) & fit[m]]
                n_recent = [t for t in un.mem.get('coy_losses', []) if T - t < 120]
                W.morale[sees] -= drop * W.expf[sees] * 0.5 ** min(len(n_recent), 4)
                un.mem['coy_losses'] = n_recent + [T]
            for cy in un.mem.get('coys', []):
                if cy['cmd'] == o:
                    cy['cmd'] = -1; self._successor(un, cy, T, o)
        for o in back:                                       # a stunned leader comes round: he takes his place again
            r = W.reg[o]
            if r < 0: continue
            for cy in W.regs[r].mem.get('coys', []):
                if (o in cy['off'] or o in cy['sgt']) and cy['cmd'] < 0: cy['cmd'] = o; cy['from'] = T

    def _successor(self, un, cy, T, fallen):
        """next officer of the company, else the senior sergeant; he takes over once he knows"""
        W = self.W; L = self.L
        cand = [o for o in cy['off'] + cy['sgt'] if o != fallen and W.alive[o] and W.cond[o] == FIT and not W.captured[o]]
        if not cand:
            cy['next'] = None
            # no officer or sergeant left: the steadiest old soldier of the company starts calling the men together
            m = cy.get('men', np.zeros(0, int)); m = m[W.alive[m] & (W.cond[m] == FIT)] if len(m) else m
            if len(m) and cy.get('informal', -1) < 0:
                score = W.nerve[m] / W.expf[m]
                j = int(m[np.argmax(score)]); cy['informal'] = j; self.kind[j] = 5
                self.log.append((T, f'{un.name}: a private steps up in {cy["letter"]} company'))
            return
        nxt = cand[0]; d = float(np.hypot(*(W.pos[nxt] - W.pos[fallen])))
        lag = W.rng.uniform(*L['succession_seen']) if d < 30 else W.rng.uniform(*L['succession_told']) + d / W.E.REACTION.get('word_mps', 12.0)
        lag *= self.slow(un.side, T)
        cy['next'] = (nxt, T + lag)

    def promote(self, un, T):
        """every field officer of a regiment is down: the senior captain takes the regiment (Hardee: captains by
        seniority command the right, left, right-centre ... companies)"""
        W = self.W; cys = un.mem.get('coys', [])
        if not cys: return None
        nc = len(cys); order = []
        lo, hi = 0, nc - 1
        while lo <= hi:
            order.append(lo)
            if hi != lo: order.append(hi)
            lo += 1; hi -= 1
        for j in order:
            cy = cys[j]
            for o in cy['off']:
                if W.alive[o] and W.cond[o] == FIT and not W.captured[o]:
                    cy['off'] = [x for x in cy['off'] if x != o]; self.kind[o] = 1
                    if cy['cmd'] == o: cy['cmd'] = -1; self._successor(un, cy, T, o)
                    un.officers.append(o)
                    self.log.append((T, f'{un.name}: Captain of {cy["letter"]} company takes command'))
                    return o
        return None

    # ------------------------------------------------------------------ where they stand
    def _place(self, T):
        W = self.W; L = self.L; pos = W.pos; O_ = []; P_ = []; V_ = []; Y_ = []
        for un in W.regs:
            cys = un.mem.get('coys')
            if not cys: continue
            mem = un.mem; h = mem['h']; l = mem['l']; fm = mem.get('formation', 'line'); st = mem.get('state')
            cs = mem.get('cohesion_state', 0); cen = W.unit_centre(un) if len(un.men) else mem['c']
            for cy in cys:
                if cy.get('next') and T >= cy['next'][1]:
                    o = cy['next'][0]; cy['next'] = None
                    if W.alive[o] and W.cond[o] == FIT and not W.captured[o]:
                        cy['cmd'] = o; cy['from'] = T
                        if o in cy['sgt']: self.log.append((T, f'{un.name}: a sergeant takes {cy["letter"]} company'))
                m = cy.get('men', np.zeros(0, int))
                team = [o for o in cy['off'] + cy['sgt'] if W.alive[o] and W.cond[o] <= WALKW and not W.captured[o]]
                if not team: continue
                if len(m) == 0:
                    for o in team: W.want[o] = 0; W.speed[o] = 0
                    continue
                P = pos[m]; a = (P - cen) @ l; b = (P - cen) @ h
                # the line of the front and rear ranks, not the man who has stepped furthest out of it
                right, left = _pct(a, (97, 3)); front, rear = _pct(b, (75, 10))
                mid = (right + left) / 2
                cmd = cy['cmd'] if cy['cmd'] in team else None
                closers = [o for o in team if o != cmd]
                tg = {}
                if st in ('ROUT',):
                    cm = P.mean(0)
                    for k, o in enumerate(team): tg[o] = cm + l * (k - len(team) / 2) * 1.5
                elif fm in ('square', 'rally'):
                    cm = P.mean(0); inner = cen + (cm - cen) * 0.55
                    for k, o in enumerate(team): tg[o] = inner + l * (k - len(team) / 2) * 1.2
                elif fm == 'rear_about':
                    # rear rank turned about: both ranks face out, so the officers and sergeants go between them
                    team_ = [cmd] + closers if cmd is not None else closers
                    for k, o in enumerate(team_):
                        aa = left + (k + 0.5) / len(team_) * (right - left)
                        tg[o] = cen + l * aa + h * ((front + rear) / 2)
                else:
                    charge = st == 'CHARGE'
                    steady_them = cs >= 2 and st in ('FIRE', 'HOLD', 'WAIT', 'GIVE')
                    if cmd is not None:
                        if charge and L['lead_from_front_in_charge']:
                            tg[cmd] = cen + l * mid + h * (front + 2.0)          # out in front, leading
                        elif steady_them:
                            tg[cmd] = cen + l * mid + h * front                  # into the front rank by the middle of his men
                        else:
                            tg[cmd] = cen + l * (right + 0.4) + h * front        # front rank, right of his company (drill)
                    if L.get('second_officer_front') and cmd is not None and not charge:
                        two = [o for o in closers if o in cy['off']][:1]          # the lieutenant: right of the 2nd platoon
                        for o in two: tg[o] = cen + l * mid + h * front
                        closers = [o for o in closers if o not in two]
                    nc_ = len(closers)
                    for k, o in enumerate(closers):
                        aa = left + (k + 0.5) / nc_ * (right - left)
                        tg[o] = cen + l * aa + h * (rear - L['closers_behind'])
                lying = bool(st == 'WAIT' and len(m) and (W.post[m] == PRONE).mean() > 0.5)
                vmax = 2.0 if st in ('ROUT', 'CHARGE') else 1.6
                for o, p in tg.items():
                    O_.append(o); P_.append(p); V_.append(vmax); Y_.append(lying)
        # every officer and sergeant at once (was one at a time: half of this routine in a large battle)
        if O_:
            O_ = np.array(O_); P_ = np.array(P_, float); V_ = np.array(V_); Y_ = np.array(Y_, bool)
            d = P_ - pos[O_]; Ld = np.hypot(d[:, 0], d[:, 1])
            W.want[O_] = d / np.maximum(Ld, 1e-6)[:, None]
            W.speed[O_] = np.minimum(V_, Ld)
            # on their feet while the men fight (example); down on one knee with them while the battalion lies under
            # artillery fire with nothing to do (the officers' losses in Wellington's battalions over 16-18 June were
            # about the men's rate - Wikipedia OOB; posture itself ASSUMED)
            W.post[O_] = np.where(Y_, KNEEL, STAND if L['stand_when_men_down'] else W.post[O_])

    # ------------------------------------------------------------------ presence
    def _influence(self, T, dt):
        """how much leadership each man has close by: W.lead (0 none .. ~1.5 an officer on his feet beside him while
        the men are down). sim/human.py uses it to take some of the sting out of fire and to speed recovery; it does not
        add up leader by leader - one good officer close by is what counts."""
        W = self.W; L = self.L
        if not hasattr(W, 'lead'): W.lead = np.zeros(W.N, np.float32)
        W.lead[:] = 0
        up = np.nonzero(W.alive & (W.cond == FIT) & ~W.captured & (W.reg >= 0) & (W.role == PRIVATE))[0]
        if len(up) == 0: return
        lead = np.nonzero((self.kind > 0) & W.alive & (W.cond == FIT) & ~W.captured & (W.reg >= 0))[0]
        if len(lead) == 0: return
        tr = cKDTree(W.pos[up]); names = {1: 'field', 2: 'company', 3: 'sergeant', 4: 'colours', 5: 'informal'}
        # each man's company as a number, and each company leader's: a lookup instead of np.isin per leader
        coy_of = {}; coy_id = np.full(W.N, -1, np.int32); gid = 0
        for un in W.regs:
            for j, cy in enumerate(un.mem.get('coys', [])):
                mm = cy.get('men', np.zeros(0, int))
                if len(mm): coy_id[mm] = gid
                for o in cy['off'] + cy['sgt'] + ([cy['informal']] if cy.get('informal', -1) >= 0 else []):
                    coy_of[o] = gid
                gid += 1
        routed = np.array([u.mem.get('state') == 'ROUT' for u in W.regs] + [False])
        for kk in (1, 2, 3, 4, 5):
            ls = lead[self.kind[lead] == kk]
            if len(ls) == 0: continue
            rad, wgt = L['influence'][names[kk]]
            # all leaders of this kind at once, the leader-man pairs as one array (was a loop per leader over Python
            # neighbour lists: a quarter of the step in a large battle)
            pr = cKDTree(W.pos[ls]).sparse_distance_matrix(tr, rad, output_type='ndarray')
            if len(pr) == 0: continue
            li = ls[pr['i']]; ix = up[pr['j']]
            keep = (W.reg[ix] == W.reg[li]) & (ix != li) & ~routed[W.reg[li]]
            if kk in (2, 3, 5):
                cl = np.array([coy_of.get(int(o), -1) for o in ls])[pr['i']]
                keep &= (cl < 0) | (coy_id[ix] == cl)
            li = li[keep]; ix = ix[keep]
            if len(ix) == 0: continue
            # an officer on his feet among men who are down and under fire: his example counts for more
            ul, inv = np.unique(li, return_inverse=True)
            cnt = np.bincount(inv); down = np.bincount(inv, weights=(W.post[ix] > STAND)) / cnt
            sup = np.bincount(inv, weights=W.supp[ix]) / cnt
            ex = (W.post[ul] == STAND) & (down > 0.5) & (sup > 0.05)
            g = np.where(ex, wgt * L['example_mult'], wgt).astype(np.float32)[inv]
            np.maximum.at(W.lead, ix, g)

    # ------------------------------------------------------------------ the word of command
    def word_delay(self, r, men, T, t_go):
        """seconds from now until each of `men` (regiment r) hears the new command; inf = did not hear"""
        W = self.W; L = self.L; un = W.regs[r]
        if not un.mem.get('coys'):
            offs = [o for o in un.officers if self.up(o)]
            if not offs: return np.zeros(len(men))
            d = np.hypot(*(W.pos[men][:, None, :] - W.pos[offs][None, :, :]).transpose(2, 0, 1)).min(1)
            return max(0.0, t_go - T) + d / W.E.REACTION.get('word_mps', 12.0)
        key = round(float(W.reg_go[r]), 3)                  # one relay per new word of command
        b = self.burst.get(r)
        if b is None or b[0] != key:
            b = (key,) + self._relay(un, T, t_go); self.burst[r] = b
        _, nodes, ht = b
        out = np.full(len(men), np.inf)
        if len(nodes) == 0: return np.zeros(len(men))
        wm = W.E.REACTION.get('word_mps', 12.0)
        P = W.pos[men]; rv = self.voice_at(P)
        D = np.hypot(*(P[:, None, :] - W.pos[nodes][None, :, :]).transpose(2, 0, 1))
        t = ht[None, :] + D / wm
        t[D > rv[:, None]] = np.inf
        out = t.min(1) - T
        self.deaf[men] = ~np.isfinite(out); self.deaf_t[men] = T
        return np.maximum(out, 0.0)

    def _relay(self, un, T, t_go):
        """when each leader of the regiment hears the colonel's new command (Dijkstra over shouting distance)"""
        W = self.W; L = self.L; rng = W.rng
        nodes = [o for o in self.leaders_of(un) if self.up(o) and self.kind[o] in (1, 2, 3, 5)]
        if not nodes: return np.zeros(0, int), np.zeros(0)
        nodes = np.array(nodes, int); P = W.pos[nodes]; n = len(nodes)
        rv = self.voice_at(P); wm = W.E.REACTION.get('word_mps', 12.0)
        D = np.hypot(*(P[:, None, :] - P[None, :, :]).transpose(2, 0, 1))
        src = [k for k, o in enumerate(nodes) if un.officers and o == un.officers[0]]
        ht = np.full(n, np.inf)
        s0 = src[0] if src else int(np.argmin(np.hypot(*(P - W.unit_centre(un)).T)))
        ht[s0] = max(T, t_go)
        done = np.zeros(n, bool)
        for _ in range(n):
            cand = np.where(~done, ht, np.inf); k = int(np.argmin(cand))
            if not np.isfinite(cand[k]): break
            done[k] = True
            reach = (~done) & (D[k] <= rv)                                  # the listener's din decides
            t_new = ht[k] + D[k] / wm + rng.uniform(*L['relay_delay'], n)
            ht = np.where(reach & (t_new < ht), t_new, ht)
        # drums carry further (an era with drums in battle only)
        if L.get('drums_in_battle'):
            dr = L['drum_range'] * np.where(self.voice_at(P) < L['voice_quiet'] * 0.5, 0.5, 1.0)
            c = W.unit_centre(un); far = np.hypot(*(P - c).T) <= dr
            ht = np.where(far, np.minimum(ht, max(T, t_go) + rng.uniform(3.0, 5.0, n)), ht)
        # whoever did not hear: the colonel (if he is up) sees it after a while and rides over or sends the word
        miss = ~np.isfinite(ht)
        if miss.any() and un.officers and self.up(un.officers[0]):
            ride = np.hypot(*(P[miss] - W.pos[un.officers[0]]).T) / W.E.MOUNTED_SPEED
            ht[miss] = max(T, t_go) + rng.uniform(*L['reissue']) + ride
            self.log.append((T, f'{un.name}: {int(miss.sum())} leaders did not hear the command'))
        return nodes, ht

    def _herd(self, T):
        """men who did not hear: they go when most of the men round them have gone"""
        W = self.W
        if W.step_n % 4 or not hasattr(W, 'waiting'): return
        d = np.nonzero(self.deaf & W.waiting & ~np.isfinite(W.react_t))[0]
        if len(d) == 0: return
        mov = np.nonzero(W.alive & (W.cond <= WALKW) & ~W.waiting & (W.reg >= 0))[0]
        if len(mov) == 0: return
        tr = cKDTree(W.pos[mov]); tr_all = cKDTree(W.pos)
        n_mov = tr.query_ball_point(W.pos[d], 6.0, return_length=True)
        n_all = np.maximum(tr_all.query_ball_point(W.pos[d], 6.0, return_length=True) - 1, 1)
        go = d[(n_mov / n_all >= self.L['herd_share']) | (T - self.deaf_t[d] > self.L['deaf_give_up'])]
        if len(go):
            W.react_t[go] = T + W.E.REACTION.get('man_median', 0.8) * W.alert[go] * W.rng.uniform(0.6, 1.6, len(go))
            self.deaf[go] = False

    # ------------------------------------------------------------------ neighbours
    def _neighbours(self, T):
        """a colonel who sees the battalion beside him going back under orders asks why; the answer can be taken to
        mean everyone (Rodes's report). A shaken battalion may simply go back with a neighbour that is running."""
        W = self.W; L = self.L; rng = W.rng
        inf = [u for u in W.regs if u.mem.get('arm') == 'infantry' and W.unit_strength(u) > 0]
        for un in inf:
            mem = un.mem
            if mem.get('state') in ('RETIRE', 'ROUT', 'RALLY') or not un.officers or not self.up(un.officers[0]): continue
            if mem.get('formation') in ('square', 'rally'): continue
            # a battalion that has just gone back itself does not start the question again
            if un.order is not None and un.order.kind == 'WITHDRAW' and T - mem.get('order_t', -1e9) < 300: continue
            c = W.unit_centre(un); h = mem['h']; in_line = mem.get('state') in ('HOLD', 'FIRE', 'WAIT', 'GIVE')
            for nb in inf:
                if nb is un or nb.side != un.side: continue
                nst = nb.mem.get('state')
                if nst not in ('RETIRE', 'ROUT', 'GIVE'): continue
                dv = W.unit_centre(nb) - c
                if np.hypot(*dv) > L['neighbour_r'] or abs(float(dv @ h)) > 60.0: continue    # beside us, not ahead/behind
                seen = mem.setdefault('seen_going', {})
                ordered = nb.order is not None and nb.order.kind == 'WITHDRAW' and 'relieved' not in (nb.order.note or '')
                if nst == 'RETIRE' and ordered and in_line and nb.parent is un.parent and nb.id not in seen:
                    seen[nb.id] = T
                    if rng.random() < L['ask_p']:
                        # a colonel who misread his own order believes it and says so; one with a clear order of his own
                        # says it is only for him - usually
                        pe = L['scope_error_p'] if getattr(nb.order, 'misread', False) else L['scope_error_clear_p']
                        if rng.random() < pe:
                            from battlesim.command.hierarchy import Order
                            o = Order('WITHDRAW', un.id, nb.id, note=f'told by {nb.name} that the brigade is withdrawing')
                            o.misread = bool(getattr(nb.order, 'misread', False)); o.issued_t = T
                            W.doctrine.accept(W, W.Cmd, un, o, T)
                            W.Cmd.log.append((T, f'{un.name} asks {nb.name} and goes back too'))
                            break
                        W.Cmd.log.append((T, f'{un.name} asks {nb.name}: holds')); seen[nb.id] = 1e9
                    continue
                if nst == 'RETIRE' and ordered and in_line and seen.get(nb.id, 0) < 1e9:
                    nst = 'GIVE'                                  # he did not ask: it looks like the line is going
                if nst in ('ROUT', 'GIVE') and in_line:
                    p = L['conform_p'][min(mem.get('cohesion_state', 0), 4)]
                    if rng.random() < p:
                        from battlesim.command.hierarchy import Order
                        o = Order('WITHDRAW', un.id, un.id, note=f'goes back with {nb.name}'); o.issued_t = T
                        W.doctrine.accept(W, W.Cmd, un, o, T)
                        W.Cmd.log.append((T, f'{un.name} goes back with {nb.name}'))
                        break
