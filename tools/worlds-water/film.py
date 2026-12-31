# assemble the film: frames + fading titles + cross-dissolves + soundtrack -> mp4   (film.py out.mp4 soundtrack.wav)
import json,subprocess,sys,numpy as np
from PIL import Image,ImageFilter
import comp as C
FPS=24; SH=[('1',96),('2',240),('3',144),('4',168),('5',168),('6',126),('7',378)]; X=10; W,H=720,1280
B,Wt,S_,DIM=C.BLUE,C.WHITE,C.SOFT,(165,182,202,255)
NOTE='Drops and city to scale. Land and building heights exaggerated 8x.'
T={'1':[(.10,1.1,250,[('Earth looks like',92,Wt,108),('a water planet.',92,Wt,0)])],
   '2':[(.04,.62,250,[('What if we collected',92,Wt,108),('all of it?',92,Wt,0)])],
   '3':[(.12,1.1,140,[('All of Earth’s water',46,B,66),('860 miles wide',112,Wt,140),('Oceans, ice, groundwater, lakes, rivers, vapor',34,S_,0)]),(.40,1.1,1740,[('Drops to scale. Mountains and trenches exaggerated 11x.',27,DIM,0)])],
   '4':[(.45,1.1,1310,[('Liquid fresh water',46,B,66),('170 miles wide',112,Wt,140),('99% of it is underground',38,S_,0)])],
   '5':[(.42,1.1,1420,[('Every freshwater lake and river',46,B,66),('35 miles wide',112,Wt,140),('New York City is 36 miles end to end',36,S_,0)]),(.42,1.1,1790,[(NOTE,27,DIM,0)])],
   '6':[(.36,.97,1420,[('All the water in the sky',46,B,66),('18 miles wide',112,Wt,140),('About an inch of rain, if it all fell at once',36,S_,0)]),(.36,.97,1790,[(NOTE,27,DIM,0)])],
   # last scene, in frames / 377: stop 1 (56-100), stop 2 (152-236), then out to the whole Earth
   '7':[(50/377,108/377,1420,[('Liquid fresh water',46,B,66),('5x as wide',112,Wt,140),('as all fresh lakes and rivers, with 114x the water',36,S_,0)]),
        (146/377,246/377,1420,[('All of Earth’s water',46,B,66),('5x as wide again',112,Wt,140),('with 130x the water',36,S_,0)]),
        (296/377,1.1,250,[('About 1 drop',92,Wt,108),('in every 15,000',92,Wt,140),('is in a freshwater lake or river',46,B,0)]),(335/377,1.1,1690,[('Data: USGS, NOAA, NASA, NYC Open Data, Natural Earth',27,DIM,0)])]}
G={'1':1.,'2':.6,'3':.28,'4':0,'5':0,'6':0,'7':.8}
def layer(s):
    out=[]
    for a,b,y,ls in T[s]:
        im=Image.new('RGBA',(1080,1920),(0,0,0,0))
        if s=='4': C.shade(im,1190,1760,.55)
        if (s in '56' and y<1700) or (s=='7' and y==1420): C.shade(im,1330,2300,.52)
        C.text(im,y,[(t,C.med(z) if z<60 else C.big(z),c,g) for t,z,c,g in ls]); out.append((a,b,im.resize((W,H),Image.LANCZOS)))
    return out
fade=lambda t,a,b,d=.09: float(np.clip((t-a)/d,0,1)*np.clip((b-t)/d,0,1))
def alpha(im,k):
    im=im.copy(); im.putalpha(im.getchannel('A').point(lambda v:int(v*k))); return im
def headline():   # stays on screen for the whole film: names what is being shown
    im=Image.new('RGBA',(1080*2,1920*2),(0,0,0,0)); from PIL import ImageDraw
    ImageDraw.Draw(im).text((1080,2*66),'Earth’s water as drops, to scale',font=C.f('Inter-SemiBold',72),fill=(255,255,255,235),anchor='mm',stroke_width=5,stroke_fill=(5,12,22,120)); return im.resize((W,H),Image.LANCZOS)
HEAD=headline()
STILL={'5':135,'6':58}   # from here on the camera rests: average neighbouring frames below the drops, so the city does not sparkle
def src(s,f):   # scene 6: the vapor drop now stays put, so its resting frames repeat; scene 7: one clean frame stands for each stop
    if s=='6' and f>111: return f-50
    if s=='7': return 78 if 56<=f<=100 else 190 if 152<=f<=236 else min(f,323)
    return f
def pic(s,f,n):
    im=Image.open(f'anim/{s}/{src(s,f):04d}.png').convert('RGBA').resize((W,H),Image.LANCZOS); f0=STILL.get(s,n)
    if f<f0: return im
    a=np.mean([np.asarray(Image.open(f'anim/{s}/{src(s,i):04d}.png').convert('RGBA').resize((W,H),Image.LANCZOS),'f4') for i in range(max(f0,f-3),min(n-1,f+3)+1)],0)
    m=np.clip((np.arange(H)/H*1920-990)/40,0,1)[:,None,None]; return Image.fromarray((np.asarray(im,'f4')*(1-m)+a*m+.5).clip(0,255).astype('u1'),'RGBA')
def frame(s,f,n,L,star):
    im=pic(s,f,n); b=star.copy()
    t=f/(n-1); J=lambda q: json.load(open(f'anim/{q}/{src(q[0],f):04d}.json'))['pos']
    if s in '34':   # US state borders, rendered as their own layer; they fade in over scene 3
        l=Image.open(f'anim/{s}L/{f:04d}.png').convert('RGBA'); im=im.copy(); im.alpha_composite(alpha(l,.85*(min(1,max(0,(t-.12)/.2)) if s=='3' else 1)))
    if s=='7' and 20<f<252:   # state borders again, for both stops
        l=Image.open(f'anim/7L/{src(s,f):04d}.png').convert('RGBA').resize((W,H),Image.LANCZOS); im=im.copy(); im.alpha_composite(alpha(l,.8*min(1,(f-20)/25,(252-f)/16)))
    if G[s] and not (s=='7' and f<255):
        g=np.asarray(im.getchannel('A').filter(ImageFilter.GaussianBlur(12)),'f4')/255*.6; b=Image.fromarray((np.asarray(b.convert('RGB'),'f4')+g[...,None]*np.array([70,140,255.])*G[s]*(min(1,(f-255)/50) if s=='7' else 1)).clip(0,255).astype('u1')).convert('RGBA')
    b.alpha_composite(im); t=f/(n-1)
    for a,e,l in L:
        k=fade(t,a,e,.03 if s=='7' else .09)
        if k>0: b.alpha_composite(alpha(l,k))
    lab=[]   # small map labels: x, y in 1080 units, text, size, opacity
    if s=='3': p=J('3L')['Texas']; lab=[(p[0]+4,p[1]-12,'Texas',26,fade(t,.30,1.2))]
    if s=='4': p=J('4L')['Missouri']; lab=[(p[0]+75,p[1]+62,'Missouri',32,fade(t,.45,1.2))]
    if s in '56': p=J(s); lab=[(p['nyc'][0]+200,p['nyc'][1]+(0 if s=='5' else 20),'New York City',34 if s=='5' else 30,fade(t,.10,1.2) if s=='5' else 1)]
    if s=='6': q_=p['lakes']; k=fade(t,.36,.97); lab+=[(q_[0],q_[1]-q_[2]-62,'Fresh lakes and rivers',32,k),(q_[0],q_[1]-q_[2]-24,'35 miles',27,k)]
    lead=[]   # thin leader lines: from, to, opacity
    if s=='7' and f<250:
        p=J('7'); a,b_,c_,d_=[p[q] for q in('all','fresh','lakes','vapor')]; tt=lambda x,y,nm,mi,z,k: [(x,y,nm,z,k),(x,y+z*1.22,mi,round(z*.88),k)]
        k=min(1,max(0,(f-48)/10))*min(1,max(0,(110-f)/10))
        if k: lab+=tt(b_[0],b_[1]-20,'Liquid fresh water','170 miles',36,k)+tt(c_[0]-10,c_[1]-c_[2]-66,'Fresh lakes and rivers','35 miles',30,k)+tt(d_[0]-20,d_[1]+d_[2]+44,'Water in the sky','18 miles',30,k)
        k=min(1,max(0,(f-144)/12))*min(1,max(0,(248-f)/12))
        if k:
            lab+=tt(a[0],a[1]-20,'All water','860 miles',44,k)+tt(b_[0]+22,b_[1]-b_[2]-70,'Liquid fresh','170 miles',30,k)+tt(c_[0]-190,c_[1]+110,'Fresh lakes and rivers','35 miles',30,k)+tt(d_[0]-92,d_[1]+186,'Water in the sky','18 miles',30,k)
            lead=[((c_[0]-100,c_[1]+92),(c_[0]-c_[2]*.8,c_[1]+c_[2]*1.1),k),((d_[0]+2,d_[1]+164),(d_[0]+1,d_[1]+d_[2]+7),k)]
    for (x0,y0),(x1,y1),k in lead:
        from PIL import ImageDraw
        o=Image.new('RGBA',(W*2,H*2),(0,0,0,0)); q=2*W/1080; d=ImageDraw.Draw(o); d.line([x0*q,y0*q,x1*q,y1*q],fill=(5,12,22,200),width=6); d.line([x0*q,y0*q,x1*q,y1*q],fill=(255,255,255,255),width=3); b.alpha_composite(alpha(o.resize((W,H),Image.LANCZOS),k))
    for x,y,tx,z,k in lab:
        if k<=0: continue
        from PIL import ImageDraw
        o=Image.new('RGBA',(W*2,H*2),(0,0,0,0)); q=2*W/1080; ImageDraw.Draw(o).text((x*q,y*q),tx,font=C.f('Inter-SemiBold',round(z*q)),fill=(214,240,255,255),anchor='mm',stroke_width=4,stroke_fill=(5,12,22,170)); b.alpha_composite(alpha(o.resize((W,H),Image.LANCZOS),k))
    if s=='7':   # the lakes-and-rivers drop: once it is only a few pixels wide, brighten it at its true rendered size and place
        from PIL import ImageDraw
        x,y,rr=[v*W/1080 for v in J('7')['lakes']]; dot=2*rr; kd=float(np.clip((9-dot)/4,0,1)); k=float(np.clip((f-309)/14,0,1))
        if kd:
            q=8; x0,y0=int(x)-20,int(y)-20; cx,cy=(x-x0)*q,(y-y0)*q; o=Image.new('L',(40*q,40*q),0); ImageDraw.Draw(o).ellipse([cx-dot*q/2,cy-dot*q/2,cx+dot*q/2,cy+dot*q/2],fill=255); o=o.resize((40,40),Image.BOX)
            b.paste(Image.new('RGBA',(40,40),(225,245,255,255)),(x0,y0),o.point(lambda v:int(v*kd)))
        if k:   # the line stops short of the dot: nothing may circle or touch it, or it reads as the drop
            o=Image.new('RGBA',(W*2,H*2),(0,0,0,0)); d=ImageDraw.Draw(o); c=(255,255,255,int(255*k)); ex,ey=W/2,968; L_=np.hypot(ex-x,ey-y); gx,gy=x+(ex-x)*8/L_,y+(ey-y)*8/L_
            d.line([gx*2,gy*2,ex*2,ey*2],fill=c,width=2); d.text((W,ey*2+10),'That dot is every freshwater lake and river.',font=C.f('Inter-SemiBold',46),fill=c,anchor='ma'); d.text((W,ey*2+72),'35 miles wide, to scale',font=C.f('Inter-SemiBold',40),fill=(*S_[:3],int(255*k)),anchor='ma'); b.alpha_composite(o.resize((W,H),Image.LANCZOS))
    b.alpha_composite(HEAD)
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
