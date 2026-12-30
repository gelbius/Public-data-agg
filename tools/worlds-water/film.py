# assemble the film: frames + fading titles + cross-dissolves + soundtrack -> mp4   (film.py out.mp4 soundtrack.wav)
import json,subprocess,sys,numpy as np
from PIL import Image,ImageFilter
import comp as C
FPS=24; SH=[('1',96),('2',240),('3',144),('4',168),('5',168),('7',168)]; X=10; W,H=720,1280
B,Wt,S_,DIM=C.BLUE,C.WHITE,C.SOFT,(165,182,202,255)
T={'1':[(.10,1.1,250,[('Earth looks like',92,Wt,108),('a water planet.',92,Wt,0)])],
   '2':[(.04,.62,250,[('What if we collected',92,Wt,108),('all of it?',92,Wt,0)])],
   '3':[(.12,1.1,140,[('All of Earth’s water',46,B,66),('860 miles wide',112,Wt,140),('Oceans, ice, groundwater, lakes, rivers, vapor',34,S_,0)]),(.40,1.1,1740,[('Drops to scale. Mountains and trenches exaggerated 11x.',27,DIM,0)])],
   '4':[(.45,1.1,1310,[('Liquid fresh water',46,B,66),('170 miles wide',112,Wt,140),('99% of it is underground',38,S_,0)])],
   '5':[(.50,1.1,1310,[('Every lake and river',46,B,66),('35 miles wide',112,Wt,0)])],
   '7':[(.53,1.1,250,[('About 1 drop',92,Wt,108),('in every 15,000',92,Wt,140),('is in a lake or river',46,B,0)]),(.74,1.1,1690,[('Data: USGS, NOAA, NASA',27,DIM,0)])]}
G={'1':1.,'2':.6,'3':.28,'4':0,'5':0,'7':.8}
def layer(s):
    out=[]
    for a,b,y,ls in T[s]:
        im=Image.new('RGBA',(1080,1920),(0,0,0,0))
        if s in '45': C.shade(im,1190,1760,.55)
        C.text(im,y,[(t,C.med(z) if z<60 else C.big(z),c,g) for t,z,c,g in ls]); out.append((a,b,im.resize((W,H),Image.LANCZOS)))
    return out
fade=lambda t,a,b,d=.09: float(np.clip((t-a)/d,0,1)*np.clip((b-t)/d,0,1))
def alpha(im,k):
    im=im.copy(); im.putalpha(im.getchannel('A').point(lambda v:int(v*k))); return im
def frame(s,f,n,L,star):
    im=Image.open(f'anim/{s}/{f:04d}.png').convert('RGBA').resize((W,H),Image.LANCZOS); b=star.copy()
    if G[s] and not (s=='7' and f/(n-1)<.2):
        g=np.asarray(im.getchannel('A').filter(ImageFilter.GaussianBlur(12)),'f4')/255*.6; b=Image.fromarray((np.asarray(b.convert('RGB'),'f4')+g[...,None]*np.array([70,140,255.])*G[s]*(min(1,(f/(n-1)-.2)/.3) if s=='7' else 1)).clip(0,255).astype('u1')).convert('RGBA')
    b.alpha_composite(im); t=f/(n-1)
    for a,e,l in L:
        k=fade(t,a,e)
        if k>0: b.alpha_composite(alpha(l,k))
    if s=='7':   # the lakes-and-rivers drop: once it is only a few pixels wide, brighten it at its true rendered size and place
        from PIL import ImageDraw
        x,y,rr=[v*W/1080 for v in json.load(open(f'anim/7/{f:04d}.json'))['pos']['lakes']]; dot=2*rr; kd=float(np.clip((9-dot)/4,0,1)); k=float(np.clip((t-.60)/.09,0,1))
        if kd:
            q=8; x0,y0=int(x)-20,int(y)-20; cx,cy=(x-x0)*q,(y-y0)*q; o=Image.new('L',(40*q,40*q),0); ImageDraw.Draw(o).ellipse([cx-dot*q/2,cy-dot*q/2,cx+dot*q/2,cy+dot*q/2],fill=255); o=o.resize((40,40),Image.BOX)
            b.paste(Image.new('RGBA',(40,40),(225,245,255,255)),(x0,y0),o.point(lambda v:int(v*kd)))
        if k:   # the line stops short of the dot: nothing may circle or touch it, or it reads as the drop
            o=Image.new('RGBA',(W*2,H*2),(0,0,0,0)); d=ImageDraw.Draw(o); c=(255,255,255,int(255*k)); ex,ey=x-60,968; L_=np.hypot(ex-x,ey-y); gx,gy=x+(ex-x)*8/L_,y+(ey-y)*8/L_
            d.line([gx*2,gy*2,ex*2,ey*2],fill=c,width=2); d.text((W,ey*2+10),'That dot is every lake and river.',font=C.f('Inter-SemiBold',46),fill=c,anchor='ma'); d.text((W,ey*2+72),'35 miles wide, to scale',font=C.f('Inter-SemiBold',40),fill=(*S_[:3],int(255*k)),anchor='ma'); b.alpha_composite(o.resize((W,H),Image.LANCZOS))
    return np.asarray(b.convert('RGB'),'f4')
if __name__=='__main__':
    rng=np.random.default_rng(11); bg=np.zeros((H,W,3),'f4'); x=rng.integers(0,W,380); y=rng.integers(0,H,380); bg[y,x]=(rng.pareto(2.2,380).clip(0,3)*40+20)[:,None]; star=Image.fromarray(bg.clip(0,255).astype('u1')).convert('RGBA')
    p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',sys.argv[2],'-c:a','aac','-b:a','192k','-shortest','-c:v','libx264','-crf','18','-preset','slow','-pix_fmt','yuv420p','-movflags','+faststart',sys.argv[1]],stdin=subprocess.PIPE)
    tail=[]; N=0
    for s,n in SH:
        L=layer(s); last=s==SH[-1][0]
        for f in range(n):
            a=frame(s,f,n,L,star)
            if f<len(tail): k=(f+1)/(X+1); a=tail[f]*(1-k)+a*k
            if f==0: new=[]
            if f>=n-X and not last: new.append(a); continue
            p.stdin.write(a.clip(0,255).astype('u1').tobytes()); N+=1
        tail=new
    for _ in range(36): p.stdin.write(a.clip(0,255).astype('u1').tobytes()); N+=1
    p.stdin.close(); p.wait(); print(N/FPS,'seconds')
