# New York City model: ground (colour + height) and building blocks, from open data. Writes tex/ny.png, ny16.png, ny.npy, nyc.npy (blocks), mid.*
# Steps: python city.py ground | blocks | states (US state outlines for the big drops: tex/states.json)
import numpy as np,json,glob,csv,sys,h5py
from PIL import Image,ImageDraw; from scipy.ndimage import gaussian_filter as G,zoom,map_coordinates
from texprep import ramp,dry,grid; Image.MAX_IMAGE_PIXELS=None; csv.field_size_limit(10**9)
W,E,S,N=-75.6,-72.8,39.6,41.7; w,h=4200,3150
step=sys.argv[1]
if step=='ground':
    t={k:np.nan_to_num(np.asarray(Image.open(f'ny/dem_{k}.tif'),'f4'),nan=0) for k in 'abcd'}; dem=np.vstack([np.hstack([t['a'],t['b']]),np.hstack([t['c'],t['d']])]); dem=np.where((dem<-50)|(dem>1500)|(np.abs(dem)<1e-6),0,dem)
    la=N-(np.arange(h)+.5)*(N-S)/h; lo=W+(np.arange(w)+.5)*(E-W)/w
    e90=np.concatenate([grid('tex/e90.nc'),grid('ny/e90n.nc')],1)   # 45..30, -90..-60, 240/deg
    La,Lo=np.meshgrid((45-la)*240-.5,(lo+90)*240-.5,indexing='ij'); bed=map_coordinates(e90,[La,Lo],order=1).astype('f4')
    dem=zoom(dem,(h/dem.shape[0],w/dem.shape[1]),order=1)[:h,:w]; m=Image.new('L',(w,h)); d=ImageDraw.Draw(m); q=lambda r:[((x-W)/(E-W)*w,(N-y)/(N-S)*h) for x,y in r]
    for x in json.load(open('ny/boro.geojson'))['features']:
        for p in x['geometry']['coordinates']:
            d.polygon(q(p[0]),fill=255); [d.polygon(q(r),fill=0) for r in p[1:]]
    city=np.asarray(m)/255.; land=np.maximum(G(((dem>.6)&(bed>-12)).astype('f4'),.7),city); z=np.where(land>.5,np.maximum(dem,1),np.minimum(G(bed,2),-6)); 
    # colour: Blue Marble (500 m) smoothly enlarged, shaded by fine relief
    bm=np.asarray(Image.open('tex/bmB1.jpg').crop((int((-84+90)*240),0,int((-70+90)*240),int(54.5*240))),'f4'); Lb,Lp=np.meshgrid((90-la)*240-.5,(lo+84)*240-.5,indexing='ij'); c=np.stack([map_coordinates(bm[...,i],[Lb,Lp],order=1) for i in range(3)],-1)
    L=255*(c/255)**.80; gy=L.mean(-1,keepdims=True); L=(gy+(L-gy)*.72)*[1.06,1.,.94]; L=L*.55+np.array([84,98,58.])*.45      # calm the photo's greys toward green
    hp=np.clip((dem-G(dem,14))/45,-1,1)[...,None]; L*=1+.22*hp
    fl=ramp(np.minimum(z,-1),[-4500,-3000,-1500,-200,0],[[140,127,105],[160,146,121],[176,161,133],[196,181,150],[201,186,154]])*.86*(1+.09*np.clip((bed-G(bed,20))/12,-1,1))[...,None]
    k=np.clip(G((land>.5).astype('f4'),.6),0,1)[...,None]; out=L*k+fl*(1-k); cc=G(city.astype('f4'),.6)[...,None]; out=out*(1-cc)+np.array([88,94,92.])*cc
    base=out; Image.fromarray(((z+12000)*2.7).clip(0,65535).astype('u2')).save('tex/ny16.png',compress_level=1); np.save('tex/ny.npy',z[::3,::3].astype('f4')); np.save('ny/city.npy',city.astype('u1')); 
    # middle ring: 500 m ground around it, to the horizon
    w0,e0,s0,n0=-84,-68,36,45; zz=e90[0:int((45-s0)*240),int((w0+90)*240):int((e0+90)*240)]; b=np.asarray(Image.open('tex/bmB1.jpg').crop((int((w0+90)*240),int((90-n0)*240),int((e0+90)*240),int((90-s0)*240))),'f4'); o=dry(b,zz,np.zeros_like(zz),(w0,e0,s0,n0)); sea=G((zz<0).astype('f4'),1)[...,None]; o=o*(1-.14*sea); Image.fromarray(np.uint8(o.clip(0,255))).save('tex/mid.png',compress_level=1); Image.fromarray(((zz+12000)*2.7).clip(0,65535).astype('u2')).save('tex/mid16.png',compress_level=1); np.save('tex/mid.npy',zz[::2,::2]); 
    # melt the detailed tile into the middle ring towards its edges, so no rectangle shows
    Lm,Lq=np.meshgrid((n0-la)*240-.5,(lo-w0)*240-.5,indexing='ij'); md=np.stack([map_coordinates(o[...,i],[Lm,Lq],order=1) for i in range(3)],-1)
    dx=np.minimum(lo-W,E-lo)[None]/.75; dy=np.minimum(la-S,N-la)[:,None]/.62; e=np.clip(np.minimum(dx,dy),0,1); e=(e*e*(3-2*e))[...,None]; e=e*(1-.35*(1-cc)*(land>.5)[...,None]); out=base*e+md*(1-e); Image.fromarray(np.uint8(out.clip(0,255))).save('tex/ny.png',compress_level=1)
if step=='blocks':
    C=90.; kx=111320*np.cos(np.radians(40.7)); ky=111132.; lo0,la0=-74.27,40.48; nx,ny=int(.60*kx/C),int(.45*ky/C); A=np.zeros((ny,nx)); H=np.zeros((ny,nx)); n=0; tall=0
    for f in sorted(glob.glob('ny/b/*.csv')):
        for r in csv.reader(open(f)):
            if len(r)<2 or not r[1].startswith('MULTI'): continue
            try: ht=float(r[0] or 0)*.3048
            except ValueError: continue
            p=np.array([[float(v) for v in q.split()] for q in r[1][r[1].index('(((')+3:].split(')')[0].split(',')]); x=(p[:,0]-lo0)*kx; y=(p[:,1]-la0)*ky; a=abs(np.sum(x[:-1]*y[1:]-x[1:]*y[:-1]))/2; i,j=int(y.mean()/C),int(x.mean()/C); n+=1
            if 0<=i<ny and 0<=j<nx and ht>0: A[i,j]+=a; H[i,j]+=a*ht; tall=max(tall,ht)
    i,j=np.where(A>250); hh=H[i,j]/A[i,j]; cov=np.clip(A[i,j]/C**2,0,1); np.save('tex/nyc.npy',np.c_[la0+(i+.5)*C/ky,lo0+(j+.5)*C/kx,hh,np.clip(np.sqrt(cov)*1.15,.45,.96)].astype('f8')); print('buildings',n,'blocks',len(i),'tallest %.0f m'%tall,'tallest block %.0f m'%hh.max())
if step=='states':   # lower 48, as lat/lon lines
    import shapefile
    f=shapefile.Reader(glob.glob('ny/st/*.shp')[0]); n=[x[0] for x in f.fields[1:]]; out={}
    for sr in f.iterShapeRecords():
        d=dict(zip(n,sr.record))
        if d['iso_a2']!='US' or d['name'] in('Alaska','Hawaii'): continue
        p=list(sr.shape.parts)+[len(sr.shape.points)]; L=[]
        for a,b in zip(p,p[1:]):
            q=np.array(sr.shape.points[a:b])[:,::-1]
            if np.ptp(q,0).max()<.35: continue   # skip tiny islands
            k=[q[0]]
            for x in q[1:]:   # thin to about .06 degree, and add points on long straight borders so they follow the globe
                g=np.hypot(*(x-k[-1]))
                if g>.06: m=int(np.ceil(g/.12)); k+=[k[-1]+(x-k[-1])*i/m for i in range(1,m+1)]
            L.append([[round(float(v),4) for v in x] for x in k+[q[0]]])
        out[d['name']]=L
    json.dump(out,open('tex/states.json','w')); print(len(out),'states')
