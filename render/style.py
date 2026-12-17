"""Standard look for units across every scene.

- Size: a unit is UNIT_LEN metres long in the world, so it scales naturally with the camera.
- Close up (on-screen length >= TRI_PX): notched triangle pointing where the unit faces.
- Far away (on-screen length <= DOT_PX): a dot.  In between the two crossfade, so nothing pops.
- Wounded: the side's colour, faded and darkened (walking wounded).
- Down (incapacitated, or knocked out until they get up): a darker wounded shade, not moving.
- Fallen: black.
"""
import math, numpy as np
UNIT_LEN=1.1          # metres
TRI_PX=9.0            # at or above this many pixels long -> triangle
DOT_PX=5.0            # at or below -> dot
DOT_MIN_R=1.15        # px, smallest dot radius
SIDE={0:(63/255,90/255,134/255), 1:(162/255,60/255,45/255)}      # French blue, British red
_DARK=np.array([0.20,0.19,0.18])
def wounded(rgb):
    c=np.array(rgb); grey=c.mean()
    c=c*0.55+grey*0.20+_DARK*0.25            # desaturate + darken
    return tuple(np.clip(c*0.92+0.04,0,1))
def downed(rgb):
    c=np.array(wounded(rgb)); return tuple(np.clip(c*0.78+_DARK*0.12,0,1))   # darker still: down on the ground
FALLEN=(0.07,0.07,0.07)
# notched-triangle outline in units of UNIT_LEN (tip at +x)
_TRI=np.array([[12.5,0],[-9.5,-10],[-4.5,0],[-9.5,10]])/22.0
def lod(s):
    """s = screen pixels per metre -> (triangle alpha, dot alpha, dot radius in metres)"""
    L=UNIT_LEN*s
    ta=float(np.clip((L-DOT_PX)/(TRI_PX-DOT_PX),0,1))
    r_px=max(DOT_MIN_R,0.32*L)
    return ta,1-ta,r_px/s
def draw(ctx,s,px,py,face,idx,rgb,alpha=1.0,size=1.0,stretch=1.0):
    """Draw units idx with colour rgb.  ctx must already be in world (metre) coordinates."""
    if len(idx)==0: return
    ta,da,r=lod(s); r=r*size
    if da>0.01:
        for i in idx:
            x,y=float(px[i]),float(py[i]); ctx.move_to(x+r,y); ctx.arc(x,y,r,0,2*math.pi)
        ctx.set_source_rgba(*rgb,alpha*da); ctx.fill()
    if ta>0.01:
        L=UNIT_LEN*size
        for i in idx:
            c,s_=math.cos(face[i])*L,math.sin(face[i])*L; x,y=float(px[i]),float(py[i])
            pts=[(x+p[0]*stretch*c-p[1]*s_, y+p[0]*stretch*s_+p[1]*c) for p in _TRI]
            ctx.move_to(*pts[0]); [ctx.line_to(*q) for q in pts[1:]]; ctx.close_path()
        ctx.set_source_rgba(*rgb,alpha*ta); ctx.fill()
def shade(rgb,h):
    """wounded: between the side's colour (h=1) and black (h=0); darker as the man bleeds out"""
    return tuple(float(c)*h+FALLEN[k]*(1-h) for k,c in enumerate(rgb))
def draw_all(ctx,s,px,py,face,side,alive,cond,vis,post=None,hp=None,arm=None):
    """hp: health 0..1 (or 0..255). Fit men full colour; wounded shaded toward black by health; fallen black.
    Drawn bottom-up: fallen, then wounded (darkest first), then fit."""
    n=len(px)
    if post is None: post=np.zeros(n,np.int8)
    if hp is None: h=np.where(alive&(cond==0),1.0,np.where(alive,0.6,0.0))
    else: h=np.asarray(hp,float); h=h/255.0 if h.max()>1.5 else h
    fallen=np.nonzero(~alive&vis)[0]
    draw(ctx,s,px,py,face,fallen,FALLEN,0.92)
    arm=np.zeros(n,np.int8) if arm is None else np.asarray(arm)
    hurt=alive&vis&((cond>0)|(h<0.985))
    bins=np.clip((h*10).astype(int),0,9)
    for b in range(10):
        for sd in (0,1):
            idx=np.nonzero(hurt&(bins==b)&(side==sd))[0]
            if len(idx):
                cv=arm[idx]==1 if arm is not None else np.zeros(len(idx),bool)
                draw(ctx,s,px,py,face,idx[~cv],shade(SIDE[sd],(b+0.5)/10),1.0,0.86 if b<6 else 1.0)
                if cv.any(): draw(ctx,s,px,py,face,idx[cv],shade(SIDE[sd],(b+0.5)/10),1.0,1.15,2.0)
    fit=alive&vis&~hurt
    arm=np.zeros(n,np.int8) if arm is None else arm
    for sd in (0,1):
        for p_,sz in ((2,0.72),(1,0.86),(0,1.0)):
            draw(ctx,s,px,py,face,np.nonzero(fit&(side==sd)&(post==p_)&(arm==0))[0],SIDE[sd],1.0,sz)
        draw(ctx,s,px,py,face,np.nonzero(fit&(side==sd)&(arm==1))[0],SIDE[sd],1.0,1.15,2.0)     # horsemen: long triangles

def draw_guns(ctx,s,gx,gy,gf,gs,gk,length=3.6,width=1.6):
    """guns as rectangles (barrel + carriage footprint), coloured by side; silent/abandoned/disabled guns darker"""
    import math
    for x,y,f,sd,k in zip(gx,gy,gf,gs,gk):
        a=float(f)/127*math.pi; ctx.save(); ctx.translate(float(x)/10,float(y)/10); ctx.rotate(a)
        r,g,b=SIDE[int(sd)]
        if k>=2: r,g,b=r*0.45,g*0.45,b*0.45
        elif k==1: r,g,b=r*0.75,g*0.75,b*0.75
        ctx.rectangle(-length/2,-width/2,length,width); ctx.set_source_rgb(r,g,b); ctx.fill_preserve()
        ctx.set_source_rgb(0.08,0.08,0.08); ctx.set_line_width(max(0.12,0.8/s)); ctx.stroke()
        ctx.move_to(length/2,0); ctx.line_to(length/2+1.2,0); ctx.set_line_width(max(0.25,1.2/s)); ctx.stroke()   # muzzle
        ctx.restore()

HORSE=(0.42,0.31,0.21); DEAD_HORSE=(0.17,0.14,0.11)
def _horse(ctx,x,y,a,rgb,alpha=1.0,L=2.2,Wd=0.62):
    ctx.save(); ctx.translate(x,y); ctx.rotate(a); ctx.scale(L/2,Wd/2); ctx.arc(0,0,1,0,2*math.pi); ctx.restore()
    ctx.set_source_rgba(*rgb,alpha); ctx.fill()
def draw_dead_horses(ctx,s,DH,t):
    """horses killed so far, lying where they fell (t, x, y, angle)"""
    for (tt,x,y,a) in DH:
        if tt<=t: _horse(ctx,x,y,a+0.6,DEAD_HORSE,0.95)
def draw_train(ctx,s,vx,vy,vf,vk,vs,vh,vp,horse_len=2.743):
    """limbers and caissons: the team of horses in pairs ahead of the carriage (a small rectangle) - the near horse
    of each pair carries the driver, drawn as a man; carriages in the side's colour, darkened"""
    for x,y,f,k,sd,nh,npair in zip(vx,vy,vf,vk,vs,vh,vp):
        x=float(x)/10; y=float(y)/10; a=float(f)/127*math.pi; u=(math.cos(a),math.sin(a)); l=(-u[1],u[0])
        left=int(nh)
        for p in range(int(npair)):
            cx=x-u[0]*horse_len*(p+0.5); cy=y-u[1]*horse_len*(p+0.5)
            for side_ in (1,-1):
                if left<=0: break
                _horse(ctx,cx+l[0]*0.55*side_,cy+l[1]*0.55*side_,a,HORSE); left-=1
        back=horse_len*int(npair)+0.3
        ln=1.5 if k==0 else 3.0
        cx=x-u[0]*(back+ln/2); cy=y-u[1]*(back+ln/2)
        r,g,b=SIDE[int(sd)]
        ctx.save(); ctx.translate(cx,cy); ctx.rotate(a); ctx.rectangle(-ln/2,-0.95,ln,1.9)
        ctx.set_source_rgb(r*0.62,g*0.62,b*0.62); ctx.fill_preserve(); ctx.set_source_rgb(0.08,0.08,0.08); ctx.set_line_width(max(0.1,0.7/s)); ctx.stroke()
        ctx.move_to(ln/2,0); ctx.line_to(ln/2+back-0.3,0); ctx.set_line_width(max(0.08,0.5/s)); ctx.stroke()      # the pole
        ctx.restore()

