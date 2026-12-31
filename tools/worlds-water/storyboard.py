# storyboard: every scene's still with titles, plus the row of four taken from the film itself. Usage: storyboard.py <output folder>
import os,sys; R=os.getcwd(); B=sys.argv[1]; sys.argv=[sys.argv[0],'final']
from PIL import Image
import film as F, comp as C
F.W,F.H=1080,1920; F.HEAD=F.headline(); star=Image.new('RGBA',(1080,1920),(0,0,0,255)); os.chdir('wk8'); im=Image.fromarray(F.frame('7',190,378,F.layer('7'),star).clip(0,255).astype('u1')); os.chdir(R); im.save('out/s7a.png')
P=['1','2','3','4','5','6','7a','7']; N=['1-water-planet','2-collecting-it','3-all-water','4-liquid-fresh','5-lakes-and-rivers','6-water-in-the-sky','7-all-four-drops','8-one-drop']
sh=Image.new('RGB',(540*4+50,960*2+30),(18,22,28))
for i,(s,n) in enumerate(zip(P,N)):
    p=im if s=='7a' else C.go(s); p.save(f'{B}/{n}.jpg',quality=90); sh.paste(p.resize((540,960),Image.LANCZOS),(10+i%4*550,10+i//4*970))
sh.save(f'{B}/storyboard.jpg',quality=90)
