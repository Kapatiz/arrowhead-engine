"""Terrain: ground height, ground classes, linear features, buildings, line of sight, movement cost.

Battle-independent. A battle supplies a height grid H (metres), a ground-class grid G (ids below), building
polygons and line features. Weather changes the ground through `apply_weather` (wet ground -> mud, snow).

Sourced relations
- Slope speed: Tobler's hiking function W = 6*exp(-3.5*|S+0.05|) km/h.
- Crowd speed vs density: Weidmann (1993) v = 1.34*(1-exp(-1.913*(1/rho-1/5.4))) m/s.
Ground-class numbers (speed / cover / concealment / disruption / wet factor) are PLACEHOLDERS awaiting sources;
each is marked so it can be replaced without touching code.
"""
import math, numpy as np, cv2
from skimage.graph import MCP_Geometric

# id: name, dry speed factor, vegetation height (m), concealment (1/m inside vegetation), formation disruption (0-1),
#     cover (multiplier on hit chance), wet speed factor (rain turns it to mud), climbable (fences/walls cost time, not blocked)
GROUND={
 0:dict(name='open grass',  speed=1.00,veg=0.0,conceal=0.000,disrupt=0.00,cover=1.00,wet=0.85),
 1:dict(name='mud',         speed=0.45,veg=0.0,conceal=0.000,disrupt=0.60,cover=1.00,wet=0.40),
 2:dict(name='tall crops',  speed=0.80,veg=1.8,conceal=0.060,disrupt=0.25,cover=0.90,wet=0.70),
 3:dict(name='hedge',       speed=0.12,veg=2.0,conceal=0.500,disrupt=0.90,cover=0.55,wet=0.12),
 4:dict(name='ditch',       speed=0.50,veg=0.0,conceal=0.000,disrupt=0.40,cover=1.00,wet=0.35),
 5:dict(name='water',       speed=0.00,veg=0.0,conceal=0.000,disrupt=1.00,cover=1.00,wet=0.00),
 6:dict(name='road',        speed=1.10,veg=0.0,conceal=0.000,disrupt=0.00,cover=1.00,wet=0.95),
 7:dict(name='bridge',      speed=1.00,veg=0.0,conceal=0.000,disrupt=0.10,cover=1.00,wet=1.00),
 8:dict(name='woods',       speed=0.60,veg=8.0,conceal=0.040,disrupt=0.50,cover=0.70,wet=0.55),
 9:dict(name='plowed',      speed=0.75,veg=0.0,conceal=0.000,disrupt=0.20,cover=1.00,wet=0.45),
10:dict(name='orchard',     speed=0.90,veg=4.0,conceal=0.010,disrupt=0.20,cover=0.90,wet=0.80),
11:dict(name='rail fence',  speed=0.25,veg=1.4,conceal=0.050,disrupt=0.80,cover=0.80,wet=0.25),
12:dict(name='building',    speed=0.00,veg=6.0,conceal=1.000,disrupt=1.00,cover=0.30,wet=0.00),
13:dict(name='stubble',     speed=0.95,veg=0.0,conceal=0.000,disrupt=0.05,cover=1.00,wet=0.75),
14:dict(name='stone wall',  speed=0.20,veg=1.2,conceal=0.200,disrupt=0.85,cover=0.40,wet=0.20),
15:dict(name='rubble',      speed=0.35,veg=1.5,conceal=0.150,disrupt=0.70,cover=0.45,wet=0.30),   # city fighting (WWII)
16:dict(name='snow field',  speed=0.60,veg=0.0,conceal=0.000,disrupt=0.20,cover=1.00,wet=0.60),
# 1879: mealie-bag and biscuit-box barricades about 4 ft high (Rorke's Drift); bush and scrub. ASSUMED like the others
17:dict(name='barricade',   speed=0.04,veg=1.2,conceal=0.200,disrupt=0.90,cover=0.40,wet=0.04),
18:dict(name='bush',        speed=0.70,veg=2.0,conceal=0.150,disrupt=0.40,cover=0.90,wet=0.60),
# a farm or garden wall prepared for defence: about 6 ft, loopholes cut and firing steps behind it (Hougoumont garden
# wall - projecthougoumont.com; Oxford 'Waterloo 200'). It hides nothing (men look and fire through the loopholes) and
# cannot be climbed in a rush. ASSUMED like the others
19:dict(name='loopholed wall',speed=0.02,veg=0.0,conceal=0.000,disrupt=1.00,cover=0.30,wet=0.02),
}
# Cover against small-arms fire, by the line of fire (not the square a man stands on):
#   obst_h  - height (m) of protection an obstacle gives a man close behind it (within ~2.5 m, on the far side from
#             the shooter); a bank or the rim of a sunken road comes from the ground height map instead
#   perm    - share of balls that still get through what the obstacle covers (a hedge hides more than it stops)
#   area    - hit factor for a man standing inside woods / an orchard / rubble (trunks, debris between him and the fire)
# Cover stops bullets, concealment only hides (US Army basic soldier skills: "will not stop a bullet"; trees, walls,
# folds in the ground do). All heights and shares ASSUMED: stone field walls ~1.1 m, rail fences ~1.2 m with gaps.
COVER={3:dict(obst_h=1.5,perm=0.75), 11:dict(obst_h=1.2,perm=0.8), 12:dict(obst_h=3.0,perm=0.0),
       14:dict(obst_h=1.1,perm=0.0), 15:dict(obst_h=0.8,perm=0.3), 17:dict(obst_h=1.2,perm=0.0), 19:dict(obst_h=1.8,perm=0.15)}   # 17: 4 ft of mealie bags (Daily Mail, after Knight)
AREA_COVER={8:0.7, 10:0.9, 15:0.6, 18:0.9}
MAN_H=(1.75,1.10,0.35)          # standing, kneeling, lying - height a man presents (m), ASSUMED
V_FREE=1.34; RHO_MAX=5.4; GAMMA=1.913
def weidmann(rho):
    rho=np.maximum(rho,1e-3); return np.clip(1-np.exp(-GAMMA*(1/rho-1/RHO_MAX)),0,1)
def tobler_rel(S):
    return np.exp(-3.5*np.abs(S+0.05))/math.exp(-3.5*0.05)

class Terrain:
    def __init__(self,bounds,res,H,G,buildings=(),ground=None):
        self.x0,self.y0,self.x1,self.y1=bounds; self.res=res
        self.table=dict(GROUND); self.table.update(ground or {})
        self.H=H.astype(np.float32); self.G=G.astype(np.int16)
        gy,gx=np.gradient(self.H,res); self.gx,self.gy=gx.astype(np.float32),gy.astype(np.float32)
        self.buildings=[np.array(b,float) for b in buildings]
        self.wetness=0.0; self.snow=0.0
        self._build_luts(); self._fields={}
    def _lut(self,k):
        n=max(self.table)+1; return np.array([self.table.get(i,self.table[0])[k] for i in range(n)],np.float32)
    def _build_luts(self):
        G=self.G; dry=self._lut('speed')[G]; wet=self._lut('wet')[G]
        spd=dry*(1-self.wetness)+wet*self.wetness            # rain: ground towards its wet value
        spd=spd*(1-0.4*self.snow)                            # PLACEHOLDER: deep snow costs up to 40%
        self.SPD=spd.astype(np.float32); self.VEG=self._lut('veg')[G]; self.CON=self._lut('conceal')[G]
        self.DIS=self._lut('disrupt')[G]; self.COV=self._lut('cover')[G]
        n=max(max(self.table),max(COVER))+1
        oh=np.zeros(n,np.float32); pm=np.ones(n,np.float32); ar=np.ones(n,np.float32)
        for k,v in COVER.items(): oh[k]=v['obst_h']; pm[k]=v['perm']
        for k,v in AREA_COVER.items(): ar[k]=v
        self.OBH=oh[G]; self.PERM=pm[G]; self.AREA=ar[G]
        # solid obstacles (walls, barricades: little or nothing passes) block sight and fire beyond the few metres
        # next to the target that cover_factor deals with; widened 2 cells so sparse samples along a ray cannot
        # step over a wall
        sol=np.where(self.PERM<=0.2,self.OBH,0).astype(np.float32)
        self.SOLD=cv2.dilate(sol,np.ones((5,5),np.uint8)) if sol.any() else None
    def trample(self,pts,flatten_after=8,flat_code=13):
        """men passing through tall crops beat them down: a 1 m cell where flatten_after moving men have been counted
        (sampled every 2 s, so about 20 men crossing) becomes stubble
        (erenow Waterloo guide: rye as high as 6 ft had to be trampled down by the front ranks). Count ASSUMED."""
        if not hasattr(self,'_tr'): self._tr=np.zeros(self.G.shape,np.uint16)
        i,j=self._ij(pts[:,0],pts[:,1]); crop=self.G[i,j]==2
        if not crop.any(): return False
        np.add.at(self._tr,(i[crop],j[crop]),1)
        flat=(self._tr>=flatten_after)&(self.G==2)
        if flat.any():
            self.G[flat]=flat_code; self._build_luts(); return True      # routes kept: stubble is as easy going
        return False
    def apply_weather(self,wetness,snow):
        """wetness 0..1 (dry..saturated), snow 0..1 (none..deep); rebuilds speed tables when they change"""
        if abs(wetness-self.wetness)>0.02 or abs(snow-self.snow)>0.02:
            self.wetness,self.snow=wetness,snow; self._build_luts(); self._fields={}
    # ---- lookups
    def ground_code(self,P):
        """ground type code under each point (SURFACES keys)"""
        P=np.asarray(P,float).reshape(-1,2); i,j=self._ij(P[:,0],P[:,1]); return self.G[i,j].astype(int)
    def _ij(self,x,y):
        j=np.clip(((np.asarray(x)-self.x0)/self.res).astype(int),0,self.H.shape[1]-1)
        i=np.clip(((np.asarray(y)-self.y0)/self.res).astype(int),0,self.H.shape[0]-1); return i,j
    def height(self,x,y): i,j=self._ij(x,y); return self.H[i,j]
    def at(self,arr,x,y): i,j=self._ij(x,y); return arr[i,j]
    def ground_name(self,x,y): return self.table[int(self.at(self.G,x,y))]['name']
    def slope_along(self,x,y,dx,dy):
        i,j=self._ij(x,y); n=np.hypot(dx,dy)+1e-9; return (self.gx[i,j]*dx+self.gy[i,j]*dy)/n
    def cover_factor(self,pt,ps,man_h):
        """hit factor (0..1) for men at pt (N x 2) of height man_h (N) fired at from ps (N x 2): what stands between
        them close in front - ground rising higher than they stand (earth: stops everything), and on it a wall, hedge
        or fence (stops its share) - and what they stand in (trunks of woods)"""
        pt=np.asarray(pt,float); ps=np.asarray(ps,float); man_h=np.asarray(man_h,float)
        u=ps-pt; d=np.hypot(u[:,0],u[:,1])[:,None]; u=u/np.maximum(d,1e-6)
        z0=self.height(pt[:,0],pt[:,1])
        earth=np.zeros(len(pt),np.float32); top=np.zeros(len(pt),np.float32); perm=np.ones(len(pt),np.float32)
        # out to 5 m: a man in the second rank 4 m behind a 6 ft wall is as hidden from a firer 40 m off as the man at
        # the wall (flat fire passes the wall top before it could come down to him); was 3.5 m
        for r in (0.15,0.6,1.2,1.8,2.4,3.0,3.5,4.2,5.0):
            q=pt+u*np.minimum(r,d*0.5)
            i,j=self._ij(q[:,0],q[:,1])
            e=np.maximum(self.H[i,j]-z0,0); ob=self.OBH[i,j]
            earth=np.maximum(earth,e)
            t=e+ob; up=(ob>0)&(t>top)
            perm=np.where(up,self.PERM[i,j],perm); top=np.maximum(top,t)
        top=np.maximum(top,earth)
        above=np.clip(man_h-top,0,None)                                  # in plain view over everything
        band=np.clip(np.minimum(top,man_h)-earth,0,None)                 # behind the wall/hedge/fence only
        f=(above+band*perm)/np.maximum(man_h,1e-3)
        return np.clip(f,0,1)*self.at(self.AREA,pt[:,0],pt[:,1])
    def front_top(self,pt,ang):
        """height (m, above the man's own ground) of the bank, wall or hedge top within 3.5 m in front of men at pt
        facing ang (radians) - 0 in the open"""
        pt=np.asarray(pt,float); u=np.c_[np.cos(ang),np.sin(ang)]
        z0=self.height(pt[:,0],pt[:,1]); top=np.zeros(len(pt),np.float32)
        for r in (0.6,1.2,2.0,3.0):
            q=pt+u*r; i,j=self._ij(q[:,0],q[:,1])
            top=np.maximum(top,np.maximum(self.H[i,j]-z0,0)+self.OBH[i,j])
        return top
    def visibility_map(self,pts,threat_dir,man_h,eye=1.6,dist=150.0):
        """how visible men at pts are (0 hidden .. 1 in plain view) to an enemy dist m off in threat_dir: ground and
        buildings hide them, tall crops, hedges and woods screen them (concealment, not protection)"""
        pts=np.asarray(pts,float); obs=pts+np.asarray(threat_dir,float)[None]*dist
        blk,trans=self.los(obs,pts,eye,np.full(len(pts),man_h),n=30)
        return np.where(blk,0.0,trans)
    def cover_map(self,pts,threat_dir,man_h):
        """cover_factor at points pts against fire coming from direction threat_dir (unit vector towards the enemy)"""
        pts=np.asarray(pts,float); return self.cover_factor(pts,pts+np.asarray(threat_dir,float)[None]*200.0,np.full(len(pts),man_h))
    def move_factor(self,x,y,dx,dy):
        return self.at(self.SPD,x,y)*tobler_rel(self.slope_along(x,y,dx,dy))
    # ---- sight
    def los(self,pa,pb,ha,hb,n=24,vis_range=None):
        """line of sight between pa,pb (N x 2) with eye/target heights ha,hb above ground (scalars or arrays).
        returns (blocked by ground or buildings, transmittance through vegetation and haze/fog)"""
        t=np.linspace(0.04,0.96,n)
        P=pa[:,None,:]+(pb-pa)[:,None,:]*t[None,:,None]
        za=self.height(pa[:,0],pa[:,1])+ha; zb=self.height(pb[:,0],pb[:,1])+hb
        zl=za[:,None]*(1-t[None])+zb[:,None]*t[None]
        i,j=self._ij(P[...,0],P[...,1]); g=self.H[i,j]; veg=self.VEG[i,j]
        blocked=(g>zl).any(1)
        if getattr(self,'SOLD',None) is not None:
            # a wall well away from both men (not the one a man fires over, not the one in front of his target)
            L_=np.linalg.norm(pb-pa,axis=1)[:,None]; far=(t[None]*L_>7.0)&((1-t[None])*L_>7.0)
            blocked|=((g+self.SOLD[i,j]>zl)&far).any(1)
        inveg=(g+veg>zl)
        L=np.linalg.norm(pb-pa,axis=1)
        trans=np.exp(-(self.CON[i,j]*inveg).sum(1)*L/n)
        if vis_range is not None: trans=trans*np.exp(-L/max(vis_range,1.0))     # fog / dusk: contrast falls off with distance
        return blocked,trans
    def hidden_from(self,p,enemy_pts,eye=1.6,n=30):
        """True if no enemy point can see p (reverse slope / behind cover)"""
        if len(enemy_pts)==0: return True
        P=np.repeat(np.asarray(p,float)[None],len(enemy_pts),0)
        blk,_=self.los(P,np.asarray(enemy_pts,float),eye,1.5,n=n); return bool(blk.all())
    # ---- routes
    def route_field(self,key,goal_pts):
        if key in self._fields: return self._fields[key]
        spd=np.maximum(self.SPD,0)
        cost=np.where(spd>0,1.0/np.maximum(spd,1e-3),1e6).astype(np.float64)
        m=MCP_Geometric(cost); starts=[tuple(map(int,self._ij(p[0],p[1]))) for p in goal_pts]
        T,_=m.find_costs(starts); T=cv2.GaussianBlur(T.astype(np.float32),(0,0),1.0); gy,gx=np.gradient(T)
        self._fields[key]=(T,gx.astype(np.float32),gy.astype(np.float32)); return self._fields[key]
    def route_dir(self,key,x,y):
        T,gx,gy=self._fields[key]; i,j=self._ij(x,y)
        dx,dy=-gx[i,j],-gy[i,j]; n=np.hypot(dx,dy)+1e-9; return dx/n,dy/n,T[i,j]
    def building_segments(self):
        segs=[]
        for p in self.buildings:
            for a,b in zip(p,np.roll(p,-1,0)): segs.append([a[0],a[1],b[0],b[1]])
        return segs
