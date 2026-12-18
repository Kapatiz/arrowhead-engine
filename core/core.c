// crowd core: integrate, uniform-grid separation, segment obstacles
#include <math.h>
#include <string.h>
#include <stdlib.h>

static int *cstart=0,*cidx=0,*ccell=0; static float *cx_=0,*cy_=0; static int cap_n=0,cap_c=0;

static void ensure(int n,int nc){
  if(n>cap_n){free(cidx);free(ccell);free(cx_);free(cy_);cidx=malloc(sizeof(int)*n);ccell=malloc(sizeof(int)*n);
    cx_=malloc(sizeof(float)*n);cy_=malloc(sizeof(float)*n);cap_n=n;}
  if(nc+1>cap_c){free(cstart);cstart=malloc(sizeof(int)*(nc+1));cap_c=nc+1;}
}

// returns number of overlapping pairs found (for stats)
int crowd_step(int n, float *px, float *py, float *vx, float *vy,
               const float *dvx, const float *dvy, const unsigned char *active, const unsigned char *pinned,
               float dt, float relax, float r, int iters, const float *rad,
               int nseg, const float *seg,
               float minx, float miny, float maxx, float maxy)
{
  // 1. velocity relaxation + integration
  for(int i=0;i<n;i++){
    if(!active[i]){vx[i]=vy[i]=0;continue;}
    vx[i]+= (dvx[i]-vx[i])*relax; vy[i]+= (dvy[i]-vy[i])*relax;
    if(!pinned[i]){px[i]+=vx[i]*dt; py[i]+=vy[i]*dt;}
  }
  float rmax=r; if(rad){for(int i=0;i<n;i++) if(rad[i]>rmax) rmax=rad[i];} float cell=2.0f*rmax; if(cell<2.0f) cell=2.0f;   // a cell under 2 m made a grid of millions of cells to clear every step
  int gw=(int)((maxx-minx)/cell)+1, gh=(int)((maxy-miny)/cell)+1, nc=gw*gh;
  ensure(n,nc);
  int pairs=0;
  for(int it=0;it<iters;it++){
    // 2. counting-sort grid
    memset(cstart,0,sizeof(int)*(nc+1));
    for(int i=0;i<n;i++){
      if(!active[i]){ccell[i]=-1;continue;}
      int gx=(int)((px[i]-minx)/cell), gy=(int)((py[i]-miny)/cell);
      if(gx<0)gx=0; if(gy<0)gy=0; if(gx>=gw)gx=gw-1; if(gy>=gh)gy=gh-1;
      ccell[i]=gy*gw+gx; cstart[ccell[i]+1]++;
    }
    for(int c=0;c<nc;c++) cstart[c+1]+=cstart[c];
    { static int *fill=0; static int capf=0; if(nc>capf){free(fill);fill=malloc(sizeof(int)*nc);capf=nc;}
      memcpy(fill,cstart,sizeof(int)*nc);
      for(int i=0;i<n;i++) if(ccell[i]>=0) cidx[fill[ccell[i]]++]=i; }
    // 3. separation (Jacobi accumulation)
    for(int i=0;i<n;i++){cx_[i]=0;cy_[i]=0;}
    for(int i=0;i<n;i++){
      if(ccell[i]<0) continue;
      int c=ccell[i], gx=c%gw, gy=c/gw;
      for(int oy=-1;oy<=1;oy++){ int yy=gy+oy; if(yy<0||yy>=gh) continue;
        for(int ox=-1;ox<=1;ox++){ int xx=gx+ox; if(xx<0||xx>=gw) continue;
          int cc=yy*gw+xx;
          for(int k=cstart[cc];k<cstart[cc+1];k++){ int j=cidx[k]; if(j<=i) continue;
            float dx=px[i]-px[j], dy=py[i]-py[j], d2=dx*dx+dy*dy;
            float rr2=rad? (rad[i]+rad[j]) : 2.0f*r; float d2min=rr2*rr2;
            if(d2<d2min && d2>1e-12f){
              float d=sqrtf(d2), ov=(rr2-d), ux=dx/d, uy=dy/d; pairs++;
              int pi=pinned[i], pj=pinned[j];
              if(pi&&pj) continue;
              float wi= pi?0.f:(pj?1.f:0.5f), wj= pj?0.f:(pi?1.f:0.5f);
              cx_[i]+=ux*ov*wi; cy_[i]+=uy*ov*wi; cx_[j]-=ux*ov*wj; cy_[j]-=uy*ov*wj;
            } else if(d2<=1e-12f && !pinned[i]){ cx_[i]+=0.01f*(float)((i*7919)%13-6); cy_[i]+=0.01f*(float)((i*104729)%11-5); }
          }}}
    }
    for(int i=0;i<n;i++) if(ccell[i]>=0 && !pinned[i]){px[i]+=cx_[i]*0.8f; py[i]+=cy_[i]*0.8f;}
    // 4. obstacles (segments, thickness r)
    for(int i=0;i<n;i++){
      if(!active[i]||pinned[i]) continue;
      for(int s=0;s<nseg;s++){
        const float *S=seg+4*s; float ax=S[0],ay=S[1],bx=S[2],by=S[3];
        float abx=bx-ax, aby=by-ay, apx=px[i]-ax, apy=py[i]-ay;
        float L2=abx*abx+aby*aby; float t= L2>0? (apx*abx+apy*aby)/L2 : 0; if(t<0)t=0; if(t>1)t=1;
        float qx=ax+abx*t, qy=ay+aby*t, dx=px[i]-qx, dy=py[i]-qy, d2=dx*dx+dy*dy;
        float rr=(rad?rad[i]:r)*0.75f;
        if(d2<rr*rr){ float d=sqrtf(d2)+1e-6f; float push=(rr-d)/d; px[i]+=dx*push; py[i]+=dy*push;
          float vn=(vx[i]*dx+vy[i]*dy)/d; if(vn<0){vx[i]-=vn*dx/d; vy[i]-=vn*dy/d;} }
      }
    }
  }
  return pairs;
}
