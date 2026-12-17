"""Polylines (roads, walls, objective lines, front lines) and small vector helpers."""
import numpy as np

def unit(v): v=np.asarray(v,float); return v/max(np.linalg.norm(v),1e-9)
def perp(v): return np.array([-v[1],v[0]])

class Polyline:
    """Arc-length parametrised polyline. project(P) -> (s, d): s along the line, d signed distance
    (positive on the LEFT of the drawing direction)."""
    def __init__(self,pts):
        self.P=np.asarray(pts,float); seg=np.diff(self.P,axis=0)
        self.L=np.linalg.norm(seg,axis=1); self.S=np.r_[0,np.cumsum(self.L)]; self.length=float(self.S[-1])
        self.T=seg/self.L[:,None]; self.N=np.stack([-self.T[:,1],self.T[:,0]],1)
    def project(self,P):
        P=np.atleast_2d(np.asarray(P,float)); best=np.full(len(P),1e18); s=np.zeros(len(P)); d=np.zeros(len(P))
        for k,(a,t,n,L) in enumerate(zip(self.P[:-1],self.T,self.N,self.L)):
            v=P-a; u=np.clip(v@t,0,L); q=a+np.outer(u,t); dd=np.linalg.norm(P-q,axis=1)
            m=dd<best; best[m]=dd[m]; s[m]=self.S[k]+u[m]; d[m]=np.sign(v[m]@n)*dd[m]
        return s,d
    def seg_index(self,s): return np.clip(np.searchsorted(self.S,np.asarray(s,float))-1,0,len(self.L)-1)
    def point(self,s,d=0.0):
        s=np.asarray(s,float); k=self.seg_index(np.clip(s,0,self.length)); u=np.clip(s,0,self.length)-self.S[k]
        p=self.P[k]+self.T[k]*u[...,None] if s.ndim else self.P[k]+self.T[k]*u
        return p+(self.N[k]*np.asarray(d,float)[...,None] if s.ndim else self.N[k]*d)
    def tangent(self,s): return self.T[self.seg_index(s)]
    def normal(self,s): return self.N[self.seg_index(s)]
    def sub(self,s0,s1,n=None):
        s0,s1=max(0,s0),min(self.length,s1); ks=[s for s in self.S if s0<s<s1]
        return Polyline([self.point(s0)]+[self.point(k) for k in ks]+[self.point(s1)])
