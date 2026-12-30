# close-up patch lat 31..44, lon -98..-80 at 15 arc-sec (every 2nd = 30s mesh; full-res colour)
import h5py,numpy as np
from PIL import Image; Image.MAX_IMAGE_PIXELS=None
from texprep import dry,grid
W,E,S,N=-98,-80,31,44
z=np.concatenate([grid('tex/e105.nc'),grid('tex/e90.nc')],1)      # 45..30, -105..-75, 240/deg
i=lambda la:int((45-la)*240); j=lambda lo:int((lo+105)*240)
z=z[i(N):i(S),j(W):j(E)]
a=Image.open('tex/bmA1.jpg').crop((int((W+180)*240),int((90-N)*240),21600,int((90-S)*240)))
b=Image.open('tex/bmB1.jpg').crop((0,int((90-N)*240),int((E+90)*240),int((90-S)*240)))
c=np.concatenate([np.asarray(a,'f4'),np.asarray(b,'f4')],1); print(z.shape,c.shape,z.min(),z.max())
d=dry(c,z,np.zeros_like(z),(W,E,S,N))
# darken only small reservoirs; big basins (Great Lakes, coast) keep the global colour so no seam shows
from texprep import lakes; from scipy.ndimage import gaussian_filter as G
w=np.maximum(lakes(W,E,S,N,z.shape[1],z.shape[0]),z<-15).astype('f4'); big=np.clip((G(w,28)-.12)/.2,0,1); big=G(np.maximum(big,0),6)
d*=(1-.36*np.clip(G(w,1)*1.6,0,1)*(1-big))[...,None]
Image.fromarray(np.uint8(d.clip(0,255))).save('tex/patch.png',compress_level=1)
Image.fromarray(((z+12000)*2.7).clip(0,65535).astype('u2')).save('tex/patch16.png',compress_level=1)
np.save('tex/patch.npy',z[::2,::2]); Image.open('tex/patch.png').resize((1080,780)).save('out/patch_prev.jpg')
