"""Environment: daylight, fog, rain, wind, temperature, snow, and battle smoke.

A battle describes its weather as a timeline of keyframes; values are interpolated in between:
    weather = dict(lat=39.47, lon=-77.74, date='1862-09-17', utc_offset=-5.13,
                   keys=[dict(t='06:00', fog_vis=40, rain=0.3, cloud=1.0, wind=(1.0,0.5), temp_c=17), ...],
                   ground_wetness=0.2, snow=0.0)
- fog_vis : visibility in metres through fog/haze (large = clear). Sight contrast falls as exp(-d/vis).
- rain    : 0..1. Wets the ground over time; raises misfire chance (era profile) and cuts visibility.
- wind    : (east, south) m/s. Carries and thins powder smoke.
- temp_c  : heat speeds fatigue (fatigue model in sim/soldiers).
Daylight is computed from the sun's elevation (NOAA solar position equations), so dawn/dusk fighting and night are
handled without a battle having to describe them.
"""
import math, numpy as np, cv2, datetime as _dt

def clock(s):
    h,m=s.split(':'); return int(h)*3600+int(m)*60

def sun_elevation(lat,lon,date,t_local,utc_offset):
    """solar elevation in degrees (NOAA general solar position approximation)"""
    d=_dt.date.fromisoformat(date); doy=d.timetuple().tm_yday
    hr=t_local/3600.0-utc_offset                       # UTC hours
    g=2*math.pi/365*(doy-1+(hr-12)/24)
    eqt=229.18*(0.000075+0.001868*math.cos(g)-0.032077*math.sin(g)-0.014615*math.cos(2*g)-0.040849*math.sin(2*g))
    decl=0.006918-0.399912*math.cos(g)+0.070257*math.sin(g)-0.006758*math.cos(2*g)+0.000907*math.sin(2*g)-0.002697*math.cos(3*g)+0.00148*math.sin(3*g)
    tst=hr*60+eqt+4*lon                                # true solar time, minutes
    ha=math.radians(tst/4-180)
    la=math.radians(lat)
    cz=math.sin(la)*math.sin(decl)+math.cos(la)*math.cos(decl)*math.cos(ha)
    return math.degrees(math.asin(max(-1,min(1,cz))))

def light_visibility(elev):
    """how far a man can be made out by daylight alone (m). PLACEHOLDER curve: full day above +6 deg,
    civil twilight (0..-6 deg) falls to ~300 m, nautical (-6..-12) to ~50 m, night ~25 m."""
    if elev>=6: return 5000.0
    if elev>=0: return 300+4700*(elev/6)
    if elev>=-6: return 50+250*(elev+6)/6
    if elev>=-12: return 25+25*(elev+12)/6
    return 25.0

class Environment:
    def __init__(self,spec,bounds,smoke_cell=2.0):
        self.spec=spec; self.keys=sorted(spec.get('keys',[dict(t='12:00')]),key=lambda k: clock(k['t']))
        self.t0=clock(spec.get('start','00:00'))
        x0,y0,x1,y1=bounds; self.bounds=bounds; self.cell=smoke_cell
        self.smoke=np.zeros((int((y1-y0)/smoke_cell),int((x1-x0)/smoke_cell)),np.float32)
        self.dust=np.zeros_like(self.smoke)          # dust raised by feet, hooves, wheels and gun blasts (see add_dust)
        self.wetness=float(spec.get('ground_wetness',0.0)); self.snow=float(spec.get('snow',0.0))
        self.update(0.0,0.0)
    def _interp(self,k,tl,default):
        ks=[(clock(x['t']),x[k]) for x in self.keys if k in x]
        if not ks: return default
        if tl<=ks[0][0]: return ks[0][1]
        for (a,va),(b,vb) in zip(ks,ks[1:]):
            if tl<=b:
                u=(tl-a)/max(b-a,1)
                return tuple(np.add(np.multiply(va,1-u),np.multiply(vb,u))) if isinstance(va,(tuple,list)) else va*(1-u)+vb*u
        return ks[-1][1]
    def update(self,T,dt):
        """T = seconds since battle start"""
        tl=self.t0+T; s=self.spec
        self.time_local=tl
        self.fog_vis=float(self._interp('fog_vis',tl,20000.0))
        self.rain=float(self._interp('rain',tl,0.0))
        self.cloud=float(self._interp('cloud',tl,0.0))
        self.wind=np.array(self._interp('wind',tl,(0.0,0.0)),float)
        self.temp_c=float(self._interp('temp_c',tl,18.0))
        self.sun=sun_elevation(s.get('lat',0),s.get('lon',0),s.get('date','2000-06-21'),tl,s.get('utc_offset',0))
        light=light_visibility(self.sun)*(1-0.35*self.cloud*(self.sun<10))
        rainvis=3000/(0.3+3*self.rain) if self.rain>0 else 1e5       # PLACEHOLDER: heavy rain ~1 km
        self.vis_range=min(light,self.fog_vis,rainvis)
        # rain wets the ground; sun and wind dry it (PLACEHOLDER rates: ~1 h of heavy rain to saturate, ~6 h to dry)
        if dt>0:
            self.wetness=float(np.clip(self.wetness+dt*(self.rain/3600-(1-self.rain)*(0.2+0.8*(self.sun>10))/21600),0,1))
    # ---- smoke: deposited by firing, carried and thinned by wind, decays (PLACEHOLDER half-life ~13 s in still air)
    def add_smoke(self,x,y,amount):
        x0,y0,_,_=self.bounds; j=np.clip(((x-x0)/self.cell).astype(int),0,self.smoke.shape[1]-1)
        i=np.clip(((y-y0)/self.cell).astype(int),0,self.smoke.shape[0]-1); np.add.at(self.smoke,(i,j),amount)
    def step_smoke(self,dt):
        w=self.wind; sm=self.smoke*math.exp(-dt*(1/18+0.02*np.linalg.norm(w)))
        sm=cv2.warpAffine(sm,np.float32([[1,0,w[0]*dt/self.cell],[0,1,w[1]*dt/self.cell]]),(sm.shape[1],sm.shape[0]),borderValue=0)
        self.smoke=cv2.GaussianBlur(sm,(0,0),0.55)
    # ---- dust: columns on dry roads raised clouds that betrayed them at a distance ('the moving of a column far away
    # could be traced by it' - Fourteenmile Creek marker; a rain-wet road 'prevented a column of dust from giving away
    # the men' - Encyclopedia Virginia, 'Weather during the Civil War'). Settles faster than powder smoke; rates ASSUMED.
    def add_dust(self,x,y,amount):
        if self.rain>0.05 or self.wetness>0.6 or self.snow>0: amount=amount*max(0.0,1-max(self.wetness,self.rain*3))
        x0,y0,_,_=self.bounds; j=np.clip(((x-x0)/self.cell).astype(int),0,self.dust.shape[1]-1)
        i=np.clip(((y-y0)/self.cell).astype(int),0,self.dust.shape[0]-1); np.add.at(self.dust,(i,j),amount)
    def step_dust(self,dt):
        w=self.wind; d=self.dust*math.exp(-dt*(1/8+0.02*np.linalg.norm(w)))
        d=cv2.warpAffine(d,np.float32([[1,0,w[0]*dt/self.cell],[0,1,w[1]*dt/self.cell]]),(d.shape[1],d.shape[0]),borderValue=0)
        self.dust=cv2.GaussianBlur(d,(0,0),0.7)
    def smoke_at(self,x,y):
        x0,y0,_,_=self.bounds; j=np.clip(((x-x0)/self.cell).astype(int),0,self.smoke.shape[1]-1)
        i=np.clip(((y-y0)/self.cell).astype(int),0,self.smoke.shape[0]-1); return self.smoke[i,j]
    def sight_transmission(self,pa,pb,n=6):
        """fraction of contrast left after smoke along the sight line"""
        t=np.linspace(0.1,0.9,n); P=pa[:,None]+(pb-pa)[:,None]*t[None,:,None]
        d=np.linalg.norm(pb-pa,axis=1); s=self.smoke_at(P[...,0],P[...,1]).sum(1)*d/n
        if hasattr(self,'dust'):
            x0,y0,_,_=self.bounds; j=np.clip(((P[...,0]-x0)/self.cell).astype(int),0,self.dust.shape[1]-1)
            i=np.clip(((P[...,1]-y0)/self.cell).astype(int),0,self.dust.shape[0]-1); s=s+0.6*self.dust[i,j].sum(1)*d/n   # dust hides less than smoke (ASSUMED)
        return np.exp(-0.05*s)
