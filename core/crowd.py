"""Fast crowd engine: C core for movement/separation/obstacles, numpy for behaviour."""
import ctypes, os, numpy as np, cv2
_lib=ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)),'libcrowd.so'))
_f=ctypes.POINTER(ctypes.c_float); _u=ctypes.POINTER(ctypes.c_ubyte)
_lib.crowd_step.restype=ctypes.c_int
_lib.crowd_step.argtypes=[ctypes.c_int,_f,_f,_f,_f,_f,_f,_u,_u,ctypes.c_float,ctypes.c_float,ctypes.c_float,ctypes.c_int,_f,
                          ctypes.c_int,_f,ctypes.c_float,ctypes.c_float,ctypes.c_float,ctypes.c_float]
def _p(a,t): return a.ctypes.data_as(t)

class Crowd:
    def __init__(self,n,bounds,radius=0.45,segments=()):
        self.n=n; self.bounds=[float(b) for b in bounds]; self.r=radius
        z=lambda: np.zeros(n,np.float32)
        # px and py are the two rows of one (2, n) array, so pos can be a view of it rather than a fresh copy each
        # time it is read (W.pos was read hundreds of times a step: np.stack was a tenth of the run at 36,000 men)
        self._P=np.zeros((2,n),np.float32); self.px=self._P[0]; self.py=self._P[1]
        self.vx,self.vy,self.dvx,self.dvy=z(),z(),z(),z()
        self.active=np.ones(n,np.uint8); self.pinned=np.zeros(n,np.uint8); self.rad=np.full(n,radius,np.float32)
        self.set_segments(segments)
    def set_segments(self,segs):
        self.seg=np.ascontiguousarray(np.array(segs,np.float32).reshape(-1,4)) if len(segs) else np.zeros((0,4),np.float32)
    @property
    def pos(self): return self._P.T
    def step(self,dt,relax=None,iters=1):
        relax=min(1.0,dt*4) if relax is None else relax
        x0,y0,x1,y1=self.bounds
        return _lib.crowd_step(self.n,_p(self.px,_f),_p(self.py,_f),_p(self.vx,_f),_p(self.vy,_f),_p(self.dvx,_f),_p(self.dvy,_f),
                               _p(self.active,_u),_p(self.pinned,_u),dt,relax,self.r,iters,_p(self.rad,_f),len(self.seg),_p(self.seg,_f),x0,y0,x1,y1)

class Mask:
    """Rasterised polygon(s) for O(1) 'is this point inside the wood?' lookups."""
    def __init__(self,polys,bounds,res=0.5):
        x0,y0,x1,y1=bounds; self.x0,self.y0,self.res=x0,y0,res
        W=int((x1-x0)/res)+1; H=int((y1-y0)/res)+1; m=np.zeros((H,W),np.uint8)
        for p in polys:
            q=((np.array(p)-[x0,y0])/res).round().astype(np.int32); cv2.fillPoly(m,[q],1)
        self.m=m
    def __call__(self,x,y):
        i=((np.asarray(y)-self.y0)/self.res).astype(int); j=((np.asarray(x)-self.x0)/self.res).astype(int)
        ok=(i>=0)&(j>=0)&(i<self.m.shape[0])&(j<self.m.shape[1])
        out=np.zeros(np.shape(x),bool); out[ok]=self.m[i[ok],j[ok]]>0; return out
