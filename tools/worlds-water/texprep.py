import h5py,numpy as np
from PIL import Image; Image.MAX_IMAGE_PIXELS=None
from scipy.ndimage import gaussian_filter as G, zoom
def grid(p,s=1):
    f=h5py.File(p); z=f['z'][::s,::s].astype('f4'); 
    if f['lat'][0]<f['lat'][-1]: z=z[::-1]
    return z
def ramp(z,zs,cs):
    cs=np.array(cs,float); return np.stack([np.interp(z,zs,cs[:,i]) for i in range(3)],-1)
def lakes(W,E,S,N,w,h):
    import shapefile; from PIL import ImageDraw
    im=Image.new('L',(w,h)); d=ImageDraw.Draw(im)
    for f in ('lakes','lakes_north_america'):
        for sh in shapefile.Reader(f'tex/{f}/ne_10m_{f}.shp').iterShapes():
            if sh.shapeType==0: continue
            ps=list(sh.parts)+[len(sh.points)]
            for a,b in zip(ps,ps[1:]):
                q=[((x-W)/(E-W)*w,(N-y)/(N-S)*h) for x,y in sh.points[a:b]]
                area=sum(q[i-1][0]*q[i][1]-q[i][0]*q[i-1][1] for i in range(len(q)))
                if len(q)>2: d.polygon(q,fill=255 if area>0 else 0)
    return np.asarray(im)/255.
def dry(rgb,surf,ice,box=(-180,180,-90,90)):
    """remove water & ice colour. rgb float 0-255, surf elev m, ice thickness m"""
    r,g,b=[rgb[...,i] for i in range(3)]
    wat=np.clip((b-1.02*np.maximum(r,g))/12,0,1)            # lakes in the photo
    wat=np.maximum(wat,G(lakes(*box,surf.shape[1],surf.shape[0]).astype('f4'),.8)*1.6)
    wat=np.maximum(wat,(surf<0)&(b>r)); wat=np.maximum(wat,surf<-15)
    wat=np.clip(G(wat.astype('f4'),1.0),0,1)[...,None]
    floor=ramp(np.where(surf<0,surf,-40),[-9000,-6000,-4500,-3000,-1500,-200,0],
        [[70,60,52],[112,100,84],[140,127,105],[160,146,121],[176,161,133],[196,181,150],[201,186,154]])
    mx,mn=rgb.max(-1),rgb.min(-1); sat=(mx-mn)/np.maximum(mx,1)
    lat=np.linspace(box[3],box[2],surf.shape[0])[:,None]
    snow=np.clip((mx-125)/40,0,1)*np.clip((.22-sat)/.08,0,1)*np.maximum(np.abs(lat)>44,surf>2200)
    snow=np.clip(G(snow.astype('f4'),1.5)*2.5,0,1)[...,None]
    L=255*(rgb/255)**.80; gy=L.mean(-1,keepdims=True); L=gy+(L-gy)*.72; L=L*[1.06,1.0,.94]   # lift and mute the photo
    rock=np.array([112,102,88.])*(.9+.2*np.clip(surf/2500,0,1))[...,None]
    rgb=L*(1-snow)+rock*snow
    out=rgb*(1-wat)+floor*wat
    i=np.clip(ice/80,0,1)[...,None]; out=out*(1-i)+np.array([128,117,103.])*i
    return out
if __name__=='__main__':
    s=2; surf=grid('tex/surf.nc',s); bed=grid('tex/bed.nc',s); ice=surf-bed
    print(surf.shape,surf.min(),surf.max(),ice.min(),ice.max())
    bm=Image.open('tex/bm21.jpg').resize(surf.shape[::-1],Image.LANCZOS); a=np.asarray(bm,'f4')
    Image.fromarray(np.uint8(np.clip(dry(a,surf,ice),0,255))).save('tex/dry.png',compress_level=1)
    bm.save('tex/wet.png',compress_level=1)
    np.save('tex/surf.npy',surf[::2,::2]); np.save('tex/bed.npy',bed[::2,::2])
    Image.fromarray(((bed+12000)*2.7).clip(0,65535).astype('u2')).save('tex/bed16.png',compress_level=1)
    Image.fromarray(((surf+12000)*2.7).clip(0,65535).astype('u2')).save('tex/surf16.png',compress_level=1)
    Image.open('tex/dry.png').resize((1600,800)).save('out/dry_prev.jpg')
