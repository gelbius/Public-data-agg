import sys,json,math,numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
src=sys.argv[1] if len(sys.argv)>1 else 'final'; W,H=1080,1920; F='/usr/share/fonts/opentype/inter/'
f=lambda n,s: ImageFont.truetype(F+n+'.otf',s)
def big(s): return f('InterDisplay-SemiBold',s)
def med(s): return f('Inter-Medium',s)
WHITE=(255,255,255,255); SOFT=(206,220,236,255); BLUE=(140,205,255,255)
def base(s,glow):
    im=Image.open(f'{src}/r{s}.png').convert('RGBA').resize((W,H),Image.LANCZOS)
    if s in '34':   # US state borders, a separate layer
        l=Image.open(f'{src}/r{s}L.png').convert('RGBA'); l.putalpha(l.getchannel('A').point(lambda v:int(v*.85))); im.alpha_composite(l)
    rng=np.random.default_rng(11); bg=np.zeros((H,W,3),'f4'); n=520; x=rng.integers(1,W-1,n); y=rng.integers(1,H-1,n); b=rng.pareto(2.2,n).clip(0,3)*42+22
    bg[y,x]=b[:,None]*np.array([.9,.95,1.05]); big_=b>95; bg[y[big_],x[big_]+1]+=b[big_][:,None]*.5; bg[y[big_]+1,x[big_]]+=b[big_][:,None]*.5
    b=Image.fromarray(bg.clip(0,255).astype('u1')).convert('RGBA'); b.paste((2,4,9,255),(0,0,W,H),Image.new('L',(W,H),0))
    if glow:
        A=im.getchannel('A'); g=sum(np.asarray(A.filter(ImageFilter.GaussianBlur(r)),'f4')*k for r,k in((10,.5),(34,.35)))/255
        g=np.asarray(b.convert('RGB'),'f4')+g[...,None]*np.array([70,140,255.])*glow; b=Image.fromarray(g.clip(0,255).astype('u1')).convert('RGBA')
    b.alpha_composite(im); return b
def shade(im,y0,y1,k):  # soft dark band behind text
    y=np.arange(H); q=np.clip((y-y0+60)/260,0,1); a=q*q*(3-2*q)*np.clip((y1-y)/220,0,1)*k*255; o=Image.new('RGBA',(W,H),(0,0,0,0)); o.putalpha(Image.fromarray(np.repeat(a[:,None],W,1).astype('u1'))); im.alpha_composite(o)
def text(im,y,lines):   # [(string,font,colour,gap)]
    sh=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(sh); yy=y
    for t,ft,c,g in lines: d.text((W/2,yy),t,font=ft,fill=(0,0,0,190),anchor='ma'); yy+=g
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9))); d=ImageDraw.Draw(im); yy=y
    for t,ft,c,g in lines: d.text((W/2,yy),t,font=ft,fill=c,anchor='ma'); yy+=g
def label(im,p,q,t,sub=None,anchor='la',above=False):
    o=Image.new('RGBA',(W*2,H*2),(0,0,0,0)); d=ImageDraw.Draw(o); d.line([p[0]*2,p[1]*2,q[0]*2,q[1]*2],fill=(255,255,255,210),width=4); d.ellipse([p[0]*2-8,p[1]*2-8,p[0]*2+8,p[1]*2+8],fill=WHITE); im.alpha_composite(o.resize((W,H),Image.LANCZOS))
    d=ImageDraw.Draw(im); x=q[0]+(0 if above else 12); q=(q[0],q[1]-72) if above else q; kw=dict(anchor=anchor,stroke_width=3,stroke_fill=(5,12,22,150))
    d.text((x,q[1]-20),t,font=f('Inter-SemiBold',34),fill=WHITE,**kw)
    if sub: d.text((x,q[1]+24),sub,font=med(28),fill=SOFT,**kw)
def place(im,x,y,t,z=30,anchor='mm'): ImageDraw.Draw(im).text((x,y),t,font=f('Inter-SemiBold',z),fill=(214,240,255,255),anchor=anchor,stroke_width=3,stroke_fill=(5,12,22,170))
def note(im,t,y=1500): ImageDraw.Draw(im).text((W/2,y),t,font=med(27),fill=(165,182,202,255),anchor='ma',stroke_width=2,stroke_fill=(0,0,0,120))
P=lambda s: json.load(open(f'{src}/r{s}.json'))
def go(s):
    im=base(s,{'1':1.0,'7':1.0,'2':.55,'3':.28}.get(s,0))
    if s=='1': text(im,250,[('Earth looks like',big(92),WHITE,108),('a water planet.',big(92),WHITE,0)])
    if s=='2': text(im,250,[('What if we collected',big(92),WHITE,108),('all of it?',big(92),WHITE,0)])
    if s=='3':
        text(im,140,[('All of Earth’s water',med(46),BLUE,66),('860 miles wide',big(112),WHITE,140),('Oceans, ice, groundwater, lakes, rivers, vapor',med(34),SOFT,0)]); note(im,'Drops to scale. Mountains and trenches exaggerated 11x.',1740); p=P('3L')['Texas']; place(im,p[0]+4,p[1]-12,'Texas',26)
    if s=='4':
        shade(im,1190,1760,.55); text(im,1310,[('Liquid fresh water',med(46),BLUE,66),('170 miles wide',big(112),WHITE,140),('99% of it is underground',med(38),SOFT,0)])
        a,b=P('4')['all'],P('4')['fresh']; label(im,(a[0]+a[2]*.60,a[1]-a[2]*.45),(735,190),'All water','860 miles'); p=P('4L')['Missouri']; place(im,p[0]+75,p[1]+62,'Missouri',32)
    if s=='5':
        shade(im,1330,2300,.52); text(im,1420,[('Every freshwater lake and river',med(46),BLUE,66),('35 miles wide',big(112),WHITE,140),('New York City is 36 miles end to end',med(36),SOFT,0)]); note(im,'Drops and city to scale. Land and building heights exaggerated 8x.',1790)
        place(im,300,1262,'New York City',34)
    if s=='6':
        shade(im,1330,2300,.52); text(im,1420,[('All the water in the sky',med(46),BLUE,66),('18 miles wide',big(112),WHITE,140),('About an inch of rain, if it all fell at once',med(36),SOFT,0)]); note(im,'Drops and city to scale. Land and building heights exaggerated 8x.',1790)
        place(im,225,1215,'New York City',30); b=P('6')['lakes']; place(im,b[0],b[1]-b[2]-62,'Fresh lakes and rivers',32); place(im,b[0],b[1]-b[2]-24,'35 miles',27)
    if s=='7':
        text(im,250,[('About 1 drop',big(92),WHITE,108),('in every 15,000',big(92),WHITE,140),('is in a freshwater lake or river',med(46),BLUE,0)])
        # dot at its true rendered size; the line stops short of it, so nothing else reads as the drop
        x,y,r=P('7')['lakes']; q=8; x0,y0=int(x)-20,int(y)-20; cx,cy=(x-x0)*q,(y-y0)*q; o=Image.new('L',(40*q,40*q),0); ImageDraw.Draw(o).ellipse([cx-r*q,cy-r*q,cx+r*q,cy+r*q],fill=255); im.paste(Image.new('RGBA',(40,40),(225,245,255,255)),(x0,y0),o.resize((40,40),Image.BOX))
        ex,ey=W/2,1452; n=math.hypot(ex-x,ey-y); o=Image.new('RGBA',(W*2,H*2),(0,0,0,0)); ImageDraw.Draw(o).line([2*(x+(ex-x)*12/n),2*(y+(ey-y)*12/n),2*ex,2*ey],fill=WHITE,width=3); im.alpha_composite(o.resize((W,H),Image.LANCZOS))
        d=ImageDraw.Draw(im); d.text((W/2,1460),'That dot is every freshwater lake and river.',font=f('Inter-SemiBold',35),fill=WHITE,anchor='ma'); d.text((W/2,1506),'35 miles wide, to scale',font=f('Inter-SemiBold',30),fill=SOFT,anchor='ma'); note(im,'Data: USGS, NOAA, NASA, NYC Open Data, Natural Earth',1690)
    ImageDraw.Draw(im).text((W/2,66),'Earth’s water as drops, to scale',font=f('Inter-SemiBold',36),fill=(255,255,255,235),anchor='mm',stroke_width=2,stroke_fill=(5,12,22,120))
    im.convert('RGB').save(f'out/s{s}.png'); return im.convert('RGB')
if __name__=='__main__':
    S=['1','2','3','4','5','6','7']; sh=Image.new('RGB',(540*4+50,960*2+30),(18,22,28))
    for i,s in enumerate(S): sh.paste(go(s).resize((540,960),Image.LANCZOS),(10+i%4*550+(275 if i>3 else 0),10+i//4*970))
    sh.save('out/board.jpg',quality=90)
