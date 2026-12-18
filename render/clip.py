"""Time-lapse GIF of a battlesim run.

    python3 -m battlesim.render.clip <battle> <run_dir> <out.gif> [t_from] [t_to]

Camera keyframes come from the battle file (spec['camera'] = [(t, (x, y), view_width_m), ...]).
Captions come from the command log (orders received at brigade level and up, breaks, charges, flank moves,
misread orders, commanders falling). Officers are drawn larger; couriers riding with orders are visible.
"""
import sys, os, glob, pickle, math, subprocess, importlib, numpy as np, cv2, cairocffi as cairo
sys.path.insert(0,'/home/claude')
from battlesim.render import style

KEEP=('breaks','charges','enemy flank','misunderstands','follows','commander down','order lost','counterattack',
      'relieve','REINFORCE','SUPPORT - support','ATTACK - attack','opens fire','WITHDRAW',
      'is wavering','gives ground','halts and fires again','withdraws in order','forms square','rally square','about face',
      'presses forward','halts and opens fire','skirmishers fall back','halts to dress','advance stalls','Colour taken',
      'stands and fires','stays in square','falls back to rally',
      'gunners run for the squares','run back to their guns','refuge under the carriages','gives way before the bayonets',
      'old line','enemy on its','is surprised by','makes for the cover','charge is checked','volley')

def captions(log_path,t0):
    out=[]
    for line in open(log_path):
        tm,txt=line.strip().split('  ',1); h,m=map(int,tm.split(':')); t=(h*60+m)*60-t0
        if 'courier sent' in txt: continue
        if any(k in txt for k in KEEP):
            if txt.endswith(': ATTACK') or txt.endswith(': SUPPORT') or txt.endswith(': HOLD'): continue
            if 'opens fire' in txt and out and 'opens fire' in out[-1][1]: continue
            out.append((t,txt))
    return out

def main():
    battle,run,outp=sys.argv[1:4]; tfrom=float(sys.argv[4]) if len(sys.argv)>4 else 0; tto=float(sys.argv[5]) if len(sys.argv)>5 else 1e9
    spec=importlib.import_module(f'battlesim.battles.{battle}.battle').spec()
    W=pickle.load(open(os.path.join(run,'ckpt.pkl'),'rb')); side=W.side; role=W.role; reg=W.reg
    M0=getattr(W,'mounted0',None)
    ARM0=((np.asarray(W.arm)==1)|(M0 if M0 is not None else np.zeros(W.N,bool))).astype(np.int8)
    ARM0[role==8]=0                                                   # drivers: a man on a drawn horse
    t0=W._t0(); caps=captions(os.path.join(run,'log.txt'),t0)
    bg=cv2.imread(spec['map']['background']); PPM=spec['map']['bg_ppm']; WIN=spec['map']['window']; BG0=WIN[:2]
    GW,GH=int(os.environ.get('GW','576')),int(os.environ.get('GH','324'))
    K=spec['camera']
    def cam(t):
        for (a,c0,w0),(b,c1,w1) in zip(K,K[1:]):
            if t<=b:
                x=(t-a)/(b-a); e=x*x*(3-2*x); return np.array(c0)+(np.array(c1)-np.array(c0))*e, w0+(w1-w0)*e
        return np.array(K[-1][1]),K[-1][2]
    step=float(os.environ.get('EVERY','6'))
    frames=[]; last_smoke=None; last_dust=None; nxt=tfrom
    for f in sorted(glob.glob(os.path.join(run,'rec_*.pkl'))):
        for r in pickle.load(open(f,'rb')):
            if 'smoke' in r: last_smoke=r['smoke']
            if 'dust' in r: last_dust=r['dust']
            if r['t']>=nxt and tfrom<=r['t']<=tto:
                r['smoke_']=last_smoke; r['dust_']=last_dust; frames.append(r); nxt=r['t']+step
    print(len(frames),'frames')
    p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{GW}x{GH}','-r','10','-i','-',
        '-vf','split[a][b];[a]palettegen=max_colors=64:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle',outp],stdin=subprocess.PIPE)
    follow=os.environ.get('FOLLOW'); fw=float(os.environ.get('VIEW','250')); fc=None
    if follow: fr=[u for u in W.regs if u.name==follow][0].men
    for f in frames:
        c,wm=cam(f['t'])
        if follow:
            al=f['s'][fr]>=8; pc_=np.median(np.c_[f['x'][fr][al],f['y'][fr][al]]/10.0,0) if al.any() else (fc if fc is not None else c)
            fc=pc_ if fc is None else fc*0.85+pc_*0.15; c=fc; wm=fw
        s=GW/wm; a=s/PPM
        img=cv2.warpAffine(bg,np.float32([[a,0,GW/2+(BG0[0]-c[0])*s],[0,a,GH/2+(BG0[1]-c[1])*s]]),(GW,GH),flags=cv2.INTER_AREA if a<1 else cv2.INTER_LINEAR,borderValue=(200,206,190))
        buf=np.dstack([img,np.full((GH,GW),255,np.uint8)]).copy()
        surf=cairo.ImageSurface.create_for_data(memoryview(buf.reshape(-1)),cairo.FORMAT_ARGB32,GW,GH); ctx=cairo.Context(surf)
        ctx.translate(GW/2,GH/2); ctx.scale(s,s); ctx.translate(-c[0],-c[1])
        px=f['x']/10.0; py=f['y']/10.0; face=f['f'].astype(np.float32)/127*np.pi; alive=f['s']>=8; cond=(f['s']%8).astype(np.int8)
        hold=np.zeros(len(px),bool)
        forms=f.get('forms',['line']*len(f['states']))
        for k,stt in enumerate(f['states']):
            if stt in ('ADV','FIRE','HOLD','CHARGE') and forms[k] not in ('square','rally','rear_about') and not (getattr(W,'arm',None) is not None and W.regs[k].mem.get('arm')=='cavalry'):
                m=reg==k; hh=f['h'][k]; hold|=m
                face=np.where(m&alive&(cond==0)&~np.isin(np.arange(len(px)),f['flash']),math.atan2(hh[1],hh[0]),face)
        vis=(np.abs(px-c[0])<wm*0.6)&(np.abs(py-c[1])<wm*0.6)
        post=f['p'].copy(); post[role>0]=0
        if getattr(W,'roles',None) is not None and W.roles.dead_horses: style.draw_dead_horses(ctx,s,W.roles.dead_horses,f['t'])
        armd=ARM0.copy()
        if 'unh' in f and len(f['unh']): armd[f['unh']]=0           # troopers whose horse is down walk back on foot
        # everyone but officers and couriers is drawn as a man; horsemen as long triangles (drivers sit on drawn horses)
        style.draw_all(ctx,s,px,py,face,side,alive,cond,vis&(role!=1)&(role!=2),post,f.get('hp'),armd)
        # bodies thrown by a burst since the last frame: a faint arc from where the man stood to where he fell (a GIF
        # frame spans several seconds, longer than a flight, so the path is drawn instead of the man in the air)
        for fl in getattr(W,'flights',[]):
            ft,k,x0,y0,x1,y1,apex,dur=fl[:8]; z0=fl[8] if len(fl)>8 else 0.0
            if (apex<0.05 and z0<0.05) or not (f['t']-step<ft<=f['t']): continue
            apex=max(apex,z0*0.5)
            ctx.set_source_rgba(0.08,0.08,0.08,0.55); ctx.set_line_width(max(0.12,0.9/s))
            ctx.move_to(x0,y0); ctx.curve_to(x0+(x1-x0)/3,y0+(y1-y0)/3-2.5*apex,x0+2*(x1-x0)/3,y0+2*(y1-y0)/3-2.5*apex,x1,y1); ctx.stroke()
        if 'vx' in f and len(f['vx']): style.draw_train(ctx,s,f['vx'],f['vy'],f['vf'],f['vk'],f['vs'],f['vh'],f['vp'])
        if 'gx' in f and len(f['gx']):
            style.draw_guns(ctx,s,f['gx'],f['gy'],f['gf'],f['gs'],f['gk'])
            for gi in f.get('gflash',[]):                       # muzzle flash
                a=float(f['gf'][gi])/127*math.pi; mx=f['gx'][gi]/10+math.cos(a)*3.2; my=f['gy'][gi]/10+math.sin(a)*3.2
                ctx.arc(mx,my,max(1.2,4.0/s),0,2*math.pi); ctx.set_source_rgba(1,0.85,0.35,1); ctx.fill()
        # civilians: gray (in the cellar = not drawn; killed = dark gray dot)
        if 'cx' in f and len(f['cx']):
            cxp=f['cx']/10.0; cyp=f['cy']/10.0; cf=f['cf'].astype(np.float32)/127*np.pi; cs=f['cs']
            up_=np.nonzero(cs<=2)[0]
            if len(up_): style.draw(ctx,s,cxp,cyp,cf,up_,(0.55,0.55,0.55),1.0,1.0)
            for i in np.nonzero(cs==4)[0]:
                ctx.arc(cxp[i],cyp[i],max(0.3,1.2/s),0,2*math.pi); ctx.set_source_rgba(0.25,0.25,0.25,1); ctx.fill()
        # officers (larger) and riders
        for sd in (0,1):
            idx=np.nonzero(vis&alive&(cond<2)&((role==1)|(role==2))&(side==sd))[0]
            style.draw(ctx,s,px,py,face,idx,style.SIDE[sd],1.0,1.45)
        surf.flush()
        if f.get('dust_') is not None:                     # dust: a thin tan haze, under the powder smoke
            Dg=f['dust_'].astype(np.float32)/40.0; gc=4.0; A2=s*gc; o=np.array([GW/2,GH/2])+(np.array([WIN[0]+gc/2-c[0],WIN[1]+gc/2-c[1]]))*s
            dens=cv2.warpAffine(Dg,np.float32([[A2,0,o[0]],[0,A2,o[1]]]),(GW,GH),flags=cv2.INTER_LINEAR,borderValue=0)
            al=np.clip(1-np.exp(-1.2*dens),0,0.6)[...,None]
            buf[...,:3]=(buf[...,:3]*(1-al)+np.array([120,160,190],np.float32)*al).astype(np.uint8)   # BGRA buffer: tan
        if f.get('smoke_') is not None:
            Sg=f['smoke_'].astype(np.float32)/40.0; gc=4.0; A2=s*gc; o=np.array([GW/2,GH/2])+(np.array([WIN[0]+gc/2-c[0],WIN[1]+gc/2-c[1]]))*s
            dens=cv2.warpAffine(Sg,np.float32([[A2,0,o[0]],[0,A2,o[1]]]),(GW,GH),flags=cv2.INTER_LINEAR,borderValue=0)
            al=np.clip(1-np.exp(-1.6*dens),0,0.8)[...,None]
            buf[...,:3]=(buf[...,:3]*(1-al)+np.array([224,226,228],np.float32)*al).astype(np.uint8)
        for i in f['flash']:
            if not vis[i]: continue
            ctx.arc(px[i]+math.cos(face[i])*0.7,py[i]+math.sin(face[i])*0.7,max(0.35,2.0/s),0,2*math.pi); ctx.set_source_rgba(1,0.8,0.3,1); ctx.fill()
        surf.flush()
        t=f['t']; h,m=divmod(int((t+t0)/60),60)
        cap=[x for x in caps if x[0]<=t and t-x[0]<90]
        c2=cairo.Context(surf); c2.select_font_face('DejaVu Sans',0,1)
        lines=[(f'{h}:{m:02d}',26,20)]
        for k,(tc,txt) in enumerate(cap[-2:][::-1]):
            hh,mm=divmod(int((tc+t0)/60),60); lines.append((f'{hh}:{mm:02d}  {txt}'[:70],GH-14-18*k,13))
        for txt,y,fs in lines:
            c2.set_font_size(fs); c2.move_to(14,y); c2.text_path(txt); c2.set_source_rgb(1,1,1); c2.set_line_width(3.5); c2.stroke_preserve(); c2.set_source_rgb(0,0,0); c2.fill()
        surf.flush(); p.stdin.write(np.ascontiguousarray(buf[...,:3]).tobytes())
    p.stdin.close(); p.wait(); print(outp,round(os.path.getsize(outp)/1e6,1),'MB')
if __name__=='__main__': main()
