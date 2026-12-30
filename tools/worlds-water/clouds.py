# cloud layer from one day of NASA VIIRS true-colour imagery, minus the cloud-free Blue Marble ground
import numpy as np
from PIL import Image; from scipy.ndimage import gaussian_filter as G
Image.MAX_IMAGE_PIXELS=None
bm=np.asarray(Image.open('tex/bm.jpg').resize((4096,2048),Image.LANCZOS),'f4')
def cl(f):
    a=np.asarray(Image.open(f),'f4'); mn,mx=a.min(-1),a.max(-1); hole=G((mx<6).astype('f4'),2)>.05
    g=G(bm.min(-1),3); wh=mn-np.clip(g*1.15,0,200)              # brighter and whiter than bare ground
    c=np.clip((wh-60)/165,0,1)*np.clip(1.35-(mx-mn)/70,0,1); return np.where(hole,np.nan,c)
c=cl('tex/gibs_VIIRS_NOAA20_CorrectedReflectance_TrueColor.jpg')
for f in ('tex/g_2026-07-14.jpg','tex/g_2026-07-16.jpg'): c=np.where(np.isnan(c),cl(f),c)   # fill gaps with neighbouring days
T=cl('tex/gibs_MODIS_Terra_CorrectedReflectance_TrueColor.jpg'); c=np.where(np.isnan(T),c,np.minimum(c,G(np.nan_to_num(T),1.5)*1.25))   # glare differs between satellites, clouds mostly agree
print('unfilled',np.isnan(c).mean()); c=np.nan_to_num(c)
lat=np.linspace(90,-90,2048)[:,None]; c*=np.clip((82-np.abs(lat))/10,0,1)*np.clip((lat+62)/12,0,1)*.999+0   # no reliable winter/polar light
Image.fromarray(np.uint8(np.clip(c**1.35,0,1)*225)).save('tex/cloudL.png'); print(c.mean())
