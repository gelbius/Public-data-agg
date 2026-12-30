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
   '7':[(.30,1.1,250,[('About 1 drop',92,Wt,108),('in every 15,000',92,Wt,140),('is in a lake or river',46,B,0)]),(.72,1.1,1640,[('Data: USGS, NOAA, NASA',27,DIM,0)])]}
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
    if G[s]:
        g=np.asarray(im.getchannel('A').filter(ImageFilter.GaussianBlur(12)),'f4')/255*.6; b=Image.fromarray((np.asarray(b.convert('RGB'),'f4')+g[...,None]*np.array([70,140,255.])*G[s]).clip(0,255).astype('u1')).convert('RGBA')
    b.alpha_composite(im); t=f/(n-1)
    for a,e,l in L:
        k=fade(t,a,e)
        if k>0: b.alpha_composite(alpha(l,k))
    if s=='7' and t>.62:
        from PIL import ImageDraw
        p=json.load(open(f'anim/7/{f:04d}.json'))['pos']['lakes']; k=int(255*min(1,(t-.62)/.1)); o=Image.new('RGBA',(W*2,H*2),(0,0,0,0)); d=ImageDraw.Draw(o); q=2*W/1080; x,y=p[0]*q,p[1]*q
        d.ellipse([x-30,y-30,x+30,y+30],outline=(255,255,255,k),width=4); d.line([x-21,y+21,x-200,y+520],fill=(255,255,255,k),width=3); d.text((x-200,y+535),'Every lake and river, to scale',font=C.f('Inter-SemiBold',46),fill=(255,255,255,k)); b.alpha_composite(o.resize((W,H),Image.LANCZOS))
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
