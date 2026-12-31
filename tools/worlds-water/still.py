"""Draw the World's Water film in Blender (Cycles). Run from the work folder:
  blender -b -P still.py -- <scene> <percent> <samples>                  one still
  blender -b -P still.py -- <scene> <percent> <samples> anim <frames>    moving shot
Scenes: 1 blue Earth, 2 collecting, 3 all water, 4 liquid fresh, 5 lakes and rivers, 6 water vapor, 7 one drop.
Drop sizes come from USGS volumes (dia() below) and are true to scale. Relief is exaggerated 11x (8x close up)."""
import bpy,sys,json,math,numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view as w2c
import os; D=os.environ.get('WATER_WORK',os.getcwd()).rstrip('/')+'/'   # work folder holding tex/ and out/
a=sys.argv[sys.argv.index('--')+1:]; S=a[0]; PCT=float(a[1]); SPP=int(a[2]); ANIM=len(a)>3 and a[3]=='anim'; NF=int(a[4]) if ANIM else 0; ONLY=[int(x) for x in a[5].split(',')] if len(a)>5 else None
RE=6371.0; dia=lambda km3:(6*km3/math.pi)**(1/3)
R={'all':dia(1386e6)/2/RE,'fresh':dia(10633450)/2/RE,'lakes':dia(93113)/2/RE,'vapor':dia(12900)/2/RE}
POS={'all':(40,-105),'fresh':(37.7,-93.0),'lakes':(40.96,-74.37),'vapor':(41.29,-73.93)}   # the two small drops sit just behind New York City, side by side
CLOSE=S in('4','5','6'); NY=S in('5','6'); PULL=ANIM and S=='7'; K=8 if CLOSE or S=='7' else 11; W=S in('1','7')   # PULL: last shot starts on scene 6's New York view and pulls back
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; HOOK={}
def ll(la,lo,r=1): la,lo=math.radians(la),math.radians(lo); return Vector((math.cos(la)*math.cos(lo),math.cos(la)*math.sin(lo),math.sin(la)))*r
elev=np.load(D+('tex/surf.npy' if W else 'tex/bed.npy'))
def h(la,lo,z=elev):
    n,m=z.shape; return float(z[int((90-la)/180*n)%n,int((lo+180)/360*m)%m])
# ---------- mesh helpers
def gridmesh(name,la,lo,r,uv):
    n,m=len(la),len(lo); La,Lo=np.meshgrid(np.radians(la),np.radians(lo),indexing='ij')
    co=np.stack([r*np.cos(La)*np.cos(Lo),r*np.cos(La)*np.sin(Lo),r*np.sin(La)],-1).reshape(-1,3).astype('f4')
    i=np.arange((n-1)*m).reshape(n-1,m)[:,:-1].ravel(); f=np.stack([i,i+m,i+m+1,i+1],1).astype('i4')
    me=bpy.data.meshes.new(name); me.vertices.add(len(co)); me.vertices.foreach_set('co',co.ravel())
    me.loops.add(f.size); me.loops.foreach_set('vertex_index',f.ravel()); me.polygons.add(len(f))
    me.polygons.foreach_set('loop_start',np.arange(0,f.size,4,dtype='i4'))
    u=me.uv_layers.new(name='UV'); U=np.stack(uv,-1).reshape(-1,2).astype('f4'); u.data.foreach_set('uv',U[f.ravel()].ravel())
    me.update(calc_edges=True); me.shade_smooth(); o=bpy.data.objects.new(name,me); sc.collection.objects.link(o); return o
def globe(name,z,step,rad):
    z=z[step//2::step,step//2::step]; n,m=z.shape
    z=np.concatenate([z,z[:,:1]],1); la=90-(np.arange(n)+.5)*180/n; lo=-180+(np.arange(m+1)+.5)*360/m
    V,U=np.meshgrid((la+90)/180,(lo+180)/360,indexing='ij'); return gridmesh(name,la,lo,rad(z,la,lo),(U,V))
# ---------- materials
class N:
    def __init__(s,name):
        s.m=bpy.data.materials.new(name); s.m.use_nodes=True; s.t=s.m.node_tree; s.t.nodes.clear(); s.out=s.n('ShaderNodeOutputMaterial')
    def n(s,k,**kw):
        x=s.t.nodes.new(k)
        for p,v in kw.items(): setattr(x,p,v)
        return x
    def l(s,a,b): s.t.links.new(a,b)
    def img(s,f,data=False):
        x=s.n('ShaderNodeTexImage'); x.image=bpy.data.images.load(D+'tex/'+f,check_existing=True); x.extension='EXTEND' if f.startswith('patch') else 'REPEAT'
        if data: x.image.colorspace_settings.name='Non-Color'
        return x
    def math(s,op,a,b=0.,clamp=False):
        x=s.n('ShaderNodeMath',operation=op,use_clamp=clamp)
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)): x.inputs[i].default_value=v
            else: s.l(v,x.inputs[i])
        return x.outputs[0]
def ground(name,col,hgt,bump,dist):
    q=N(name); p=q.n('ShaderNodeBsdfPrincipled'); p.inputs['Roughness'].default_value=.95; p.inputs['Specular IOR Level'].default_value=.12
    c=q.img(col).outputs[0]; b=q.n('ShaderNodeBump'); b.inputs['Strength'].default_value=bump; b.inputs['Distance'].default_value=dist
    if ANIM and S in('2','7') and name=='g':
        m=q.n('ShaderNodeMix',data_type='RGBA'); q.l(q.img('dry.png').outputs[0],m.inputs[6]); q.l(q.img('wet.png').outputs[0],m.inputs[7]); m.inputs[0].default_value=0; c=m.outputs[2]; HOOK['wet']=m.inputs[0]
    hh=q.img(hgt,1).outputs[0]
    q.l(c,p.inputs['Base Color']); q.l(hh,b.inputs['Height']); q.l(b.outputs[0],p.inputs['Normal']); q.l(p.outputs[0],q.out.inputs[0]); return q.m
def drop():
    q=N('drop'); g=q.n('ShaderNodeBsdfGlass'); g.inputs['IOR'].default_value=1.33; g.inputs['Roughness'].default_value=0; g.inputs['Color'].default_value=(.50,.80,.98,1)
    d=q.n('ShaderNodeBsdfPrincipled'); d.inputs['Roughness'].default_value=.02; d.inputs['IOR'].default_value=1.45
    lw=q.n('ShaderNodeLayerWeight'); lw.inputs[0].default_value=.5; r=q.n('ShaderNodeValToRGB'); q.l(lw.outputs['Facing'],r.inputs[0]); e=r.color_ramp.elements
    e[0].color=(.015,.17,.42,1); e[1].color=(.10,.42,.75,1); x=e.new(.55); x.color=(.006,.07,.24,1); q.l(r.outputs[0],d.inputs['Base Color'])
    mx=q.n('ShaderNodeMixShader'); mx.inputs[0].default_value=.42; q.l(g.outputs[0],mx.inputs[1]); q.l(d.outputs[0],mx.inputs[2]); q.l(mx.outputs[0],q.out.inputs[0]); return q.m
def mist():
    q=N('mist'); d=q.n('ShaderNodeBsdfPrincipled'); d.inputs['Roughness'].default_value=.1; d.inputs['Base Color'].default_value=(.18,.55,.90,1); d.inputs['Emission Color'].default_value=(.25,.62,1,1); d.inputs['Emission Strength'].default_value=.55
    q.l(d.outputs[0],q.out.inputs[0]); return q.m
def ocean(level):
    q=N('ocean'); p=q.n('ShaderNodeBsdfPrincipled'); p.inputs['Roughness'].default_value=.42; p.inputs['Specular IOR Level'].default_value=.22
    dep=q.math('SUBTRACT',(level+12000)*2.7/65535,q.img('bed16.png',1).outputs[0]); HOOK['lev']=dep.node.inputs[0]; dep=q.math('MULTIPLY',dep,65535/2.7/6000,True)
    r=q.n('ShaderNodeValToRGB'); e=r.color_ramp.elements; e[0].color=(.05,.30,.36,1); e[1].color=(.004,.022,.075,1); x=e.new(.08); x.color=(.018,.13,.24,1); x=e.new(.45); x.color=(.007,.045,.13,1)
    q.l(dep,r.inputs[0]); q.l(r.outputs[0],p.inputs['Base Color']); q.l(p.outputs[0],q.out.inputs[0]); return q.m
def ball(la,lo,r,mat,alt=None,loc=None,seg=96):
    p=loc or ll(la,lo,1+h(la,lo)*K/1000/RE+r if alt is None else alt)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg,ring_count=seg//2,radius=r,location=p); o=bpy.context.object; o.data.shade_smooth(); o.data.materials.append(mat); LAST[0]=o; return p
LAST=[None]
def shell(r,mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=256,ring_count=128,radius=r); o=bpy.context.object; o.data.shade_smooth(); o.data.materials.append(mat); return o
# ---------- world pieces
def rad(z,la,lo):
    r=1+z*K/1000/RE
    if NY or PULL: r=r-.004*((la[:,None]>36.15)&(la[:,None]<44.85)&(lo[None]>-83.85)&(lo[None]<-68.15))
    elif CLOSE: r=r-.004*((la[:,None]>31.15)&(la[:,None]<43.85)&(lo[None]>-97.85)&(lo[None]<-80.15))
    return r
g=globe('earth',elev,(4 if PCT<50 else 2) if ANIM else 2,rad); g.data.materials.append(ground('g','wet.png' if W else 'dry.png','surf16.png' if W else 'bed16.png',.55,.045 if not CLOSE else .02))
def tile(name,W0,E0,S0,N0,bump,sink=None,lift=0):   # one rectangle of detailed ground
    z=np.load(D+f'tex/{name}.npy'); n,m=z.shape; la=N0-(np.arange(n)+.5)*(N0-S0)/n; lo=W0+(np.arange(m)+.5)*(E0-W0)/m; r=1+z*K/1000/RE+lift
    if sink: r=r-.0006*((la[:,None]>sink[2]+.03)&(la[:,None]<sink[3]-.03)&(lo[None]>sink[0]+.03)&(lo[None]<sink[1]-.03))
    V,U=np.meshgrid((la-S0)/(N0-S0),(lo-W0)/(E0-W0),indexing='ij'); o=gridmesh(name,la,lo,r,(U,V)); o.data.materials.append(ground(name,name+'.png',name+'16.png',*bump)); return o
def blocks(): # New York's real buildings, averaged into 90 m blocks: columns lat, lon, height m, side share
    b=np.load(D+'tex/nyc.npy'); z=np.load(D+'tex/ny.npy'); n,m=z.shape; g=z[((41.7-b[:,0])/2.1*n).astype(int),((b[:,1]+75.6)/2.8*m).astype(int)].clip(0)
    dy=45/111132*b[:,3]; dx=45/(111320*math.cos(math.radians(40.7)))*b[:,3]; co=[]
    for up in (0,1):
        for sx,sy in((-1,-1),(1,-1),(1,1),(-1,1)):
            la,lo=np.radians(b[:,0]+sy*dy),np.radians(b[:,1]+sx*dx); q=1.00004+(g+up*b[:,2]-(1-up)*8)*K/1000/RE; co.append(np.stack([q*np.cos(la)*np.cos(lo),q*np.cos(la)*np.sin(lo),q*np.sin(la)],-1))
    co=np.stack(co,1).reshape(-1,3).astype('f4'); k=np.arange(len(b))[:,None,None]*8; f=(k+np.array([[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]])).reshape(-1,4).astype('i4')
    me=bpy.data.meshes.new('nyc'); me.vertices.add(len(co)); me.vertices.foreach_set('co',co.ravel()); me.loops.add(f.size); me.loops.foreach_set('vertex_index',f.ravel()); me.polygons.add(len(f)); me.polygons.foreach_set('loop_start',np.arange(0,f.size,4,dtype='i4')); me.update(calc_edges=True); me.shade_flat()
    o=bpy.data.objects.new('nyc',me); sc.collection.objects.link(o); q=N('nyc'); p=q.n('ShaderNodeBsdfPrincipled'); p.inputs['Base Color'].default_value=(.60,.56,.50,1); p.inputs['Roughness'].default_value=.8; HOOK['town']=p.inputs['Base Color']; q.l(p.outputs[0],q.out.inputs[0]); me.materials.append(q.m); return o
if NY or PULL:
    TI=[tile('mid',-84,-68,36,45,(.6,.02),(-75.6,-72.8,39.6,41.7)),tile('ny',-75.6,-72.8,39.6,41.7,(.5,.004),lift=.00004),blocks()]; nyz=np.load(D+'tex/ny.npy')
    h0=h
    def h(la,lo,z=nyz):
        if not (39.6<la<41.7 and -75.6<lo<-72.8): return h0(la,lo)
        n,m=z.shape; return float(z[int((41.7-la)/2.1*n),int((lo+75.6)/2.8*m)])
elif CLOSE:
    z=np.load(D+'tex/patch.npy'); z=z[::2,::2] if ANIM and PCT<50 else z; n,m=z.shape; la=44-(np.arange(n)+.5)*13/n; lo=-98+(np.arange(m)+.5)*18/m
    V,U=np.meshgrid((la-31)/13,(lo+98)/18,indexing='ij'); o=gridmesh('patch',la,lo,1+z*K/1000/RE,(U,V)); o.data.materials.append(ground('p','patch.png','patch16.png',.6,.02))
if PULL: # as the camera leaves, the detailed ground melts into the globe's own colour, so no edge ever shows
    FAR=[]
    for o,(W0,E0,S0,N0) in zip(TI[:2],((-84,-68,36,45),(-75.6,-72.8,39.6,41.7))):
        me=o.data; a_=np.empty(len(me.loops)*2,'f4'); me.uv_layers['UV'].data.foreach_get('uv',a_); a_=a_.reshape(-1,2); g_=np.stack([(W0+a_[:,0]*(E0-W0)+180)/360,(S0+a_[:,1]*(N0-S0)+90)/180],1).astype('f4'); me.uv_layers.new(name='G').data.foreach_set('uv',g_.ravel())
        t=me.materials[0].node_tree; p=next(x for x in t.nodes if x.type=='BSDF_PRINCIPLED'); um=t.nodes.new('ShaderNodeUVMap'); um.uv_map='G'; u0=t.nodes.new('ShaderNodeUVMap'); u0.uv_map='UV'; old=p.inputs['Base Color'].links[0].from_socket
        for x in [x for x in t.nodes if x.type=='TEX_IMAGE']: t.links.new(u0.outputs[0],x.inputs[0])
        def im(f): x=t.nodes.new('ShaderNodeTexImage'); x.image=bpy.data.images.load(D+'tex/'+f,check_existing=True); t.links.new(um.outputs[0],x.inputs[0]); return x.outputs[0]
        def mx(a,b): x=t.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; t.links.new(a,x.inputs[6]); t.links.new(b,x.inputs[7]); x.inputs[0].default_value=0; return x
        gw=mx(im('dry.png'),im('wet.png')); pg=mx(old,gw.outputs[2]); t.links.new(pg.outputs[2],p.inputs['Base Color']); FAR.append((pg.inputs[0],gw.inputs[0]))
dm=drop(); P={}; OB={}
def put(k): P[k]=ball(*POS[k],R[k],dm,seg=160); OB[k]=LAST[0]; return P[k]
level={'1':0,'7':0,'2':-3000}.get(S)
if level is not None:
    m=ocean(level); lat=np.linspace(90,-90,721); lon=np.linspace(-180,180,1441); V,U=np.meshgrid((lat+90)/180,(lon+180)/360,indexing='ij')
    o=gridmesh('sea',lat,lon,1,(U,V)); o.scale=[1+level*K/1000/RE]*3; HOOK['sea']=o; o.data.materials.append(m)
if W or (ANIM and S=='2'): # clouds
    q=N('cloud'); t=q.n('ShaderNodeBsdfTransparent'); d=q.n('ShaderNodeBsdfDiffuse'); d.inputs[0].default_value=(.95,.97,1,1); mx=q.n('ShaderNodeMixShader')
    q.l(q.math('MULTIPLY',q.img('cloudL.png',1).outputs[0],.95 if S=='1' else .6,True),mx.inputs[0]); HOOK['cloud']=mx.inputs[0].links[0].from_node.inputs[1]
    if PULL: # keep a small clear patch of sky over the drop so it can be followed all the way out
        ge=q.n('ShaderNodeNewGeometry'); ds=q.n('ShaderNodeVectorMath',operation='DISTANCE'); q.l(ge.outputs['Position'],ds.inputs[0]); ds.inputs[1].default_value=ll(*POS['lakes'],1.0065); q.l(q.math('MULTIPLY',mx.inputs[0].links[0].from_socket,q.math('MULTIPLY',q.math('SUBTRACT',ds.outputs['Value'],.05),16,True)),mx.inputs[0])
    q.l(t.outputs[0],mx.inputs[1]); q.l(d.outputs[0],mx.inputs[2]); q.l(mx.outputs[0],q.out.inputs[0])
    lat=np.linspace(90,-90,361); lon=np.linspace(-180,180,721); V,U=np.meshgrid((lat+90)/180,(lon+180)/360,indexing='ij'); o=gridmesh('cl',lat,lon,1.0065,(U,V)); o.data.materials.append(q.m)
# atmosphere: glow on the limb, thinner when the planet is dry
if not CLOSE:
    q=N('atm'); lw=q.n('ShaderNodeLayerWeight'); lw.inputs[0].default_value=.5; f=q.math('SUBTRACT',1,lw.outputs['Facing']); f=q.math('POWER',f,1.0) # 0 at limb of shell
    f=q.math('MULTIPLY',q.math('POWER',q.math('MULTIPLY',f,3.2,True),2.2),q.math('SUBTRACT',1.0,q.math('MULTIPLY',q.math('SUBTRACT',1,lw.outputs['Facing']),1.35,True),True))
    geo=q.n('ShaderNodeNewGeometry'); dot=q.n('ShaderNodeVectorMath',operation='DOT_PRODUCT'); q.l(geo.outputs['Normal'],dot.inputs[0]); q.sun=dot
    lit=q.math('ADD',q.math('MULTIPLY',dot.outputs['Value'],.75),.35,True)
    e=q.n('ShaderNodeEmission'); e.inputs[0].default_value=(.22,.50,1,1); am=q.math('MULTIPLY',q.math('MULTIPLY',f,lit),1.0 if W else .22); HOOK['air']=am.node.inputs[1]; q.l(am,e.inputs[1])
    t=q.n('ShaderNodeBsdfTransparent'); ad=q.n('ShaderNodeAddShader'); q.l(t.outputs[0],ad.inputs[0]); q.l(e.outputs[0],ad.inputs[1])
    lp=q.n('ShaderNodeLightPath'); mx=q.n('ShaderNodeMixShader'); t2=q.n('ShaderNodeBsdfTransparent'); q.l(lp.outputs['Is Camera Ray'],mx.inputs[0]); q.l(t2.outputs[0],mx.inputs[1]); q.l(ad.outputs[0],mx.inputs[2])
    bf=q.n('ShaderNodeMixShader'); t3=q.n('ShaderNodeBsdfTransparent'); q.l(geo.outputs['Backfacing'],bf.inputs[0]); q.l(mx.outputs[0],bf.inputs[1]); q.l(t3.outputs[0],bf.inputs[2]); q.l(bf.outputs[0],q.out.inputs[0]); atm=q; shell(1.05,q.m)
if S=='3': put('all')
if CLOSE:
    if not NY: put('all'); put('fresh')
    if S in('5','6'): put('lakes')
    if S=='6': put('vapor')
if S=='7': [put(k) for k in ('lakes','vapor','fresh','all')]
if S=='2':
    rng=np.random.default_rng(4); tgt=ll(36,-92,1.27); ball(0,0,R['all']*.74,dm,loc=tgt,seg=160); HOOK['gather']=LAST[0]; DR=[]; bpy.ops.mesh.primitive_uv_sphere_add(segments=20,ring_count=10,radius=1,location=(0,0,0)); base=bpy.context.object; base.data.shade_smooth(); base.data.materials.append(mist()); sc.collection.objects.unlink(base); T=np.array(tgt.normalized()); c=0
    seas=[(28,-60),(12,-125),(0,-30),(45,-40),(-25,-20),(-20,-100),(25,-140),(58,-45),(5,-95),(20,-88)]
    while c<(2600 if ANIM else 3200):
        s0=seas[rng.integers(len(seas))]; la=s0[0]+rng.normal()*2.2; lo=s0[1]+rng.normal()*2.8; u=rng.beta(1.1,1.0)
        A=np.array(ll(la,lo)); w=math.acos(np.clip(A@T,-1,1)); v=u**1.25; dr=(math.sin((1-v)*w)*A+math.sin(v*w)*T)/math.sin(w)
        alt=1+.24*(1-(1-u)**2.0)+rng.normal()*.012*(1-u)+.004; ob=bpy.data.objects.new('d',base.data); ob.location=dr*alt; ob.scale=[float(np.clip(rng.lognormal(-6.35,.55),.0007,.0065))]*3; sc.collection.objects.link(ob); DR.append((ob,A,rng.random(),ob.scale[0],rng.normal())); c+=1
# ---------- camera: subsatellite point, globe width in px, vertical position; or close-up
cam=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co; cam.sensor_fit='HORIZONTAL'; cam.sensor_width=36; cam.clip_start=.0005
def orbit(la,lo,px,dy=0,lens=85):
    d=1/math.sin(math.atan(px/1080*18/lens)); co.location=ll(la,lo,d); co.rotation_euler=(-co.location).to_track_quat('-Z','Y').to_euler(); cam.lens=lens; cam.shift_y=dy
    # north up
    f=-co.location.normalized(); r=f.cross(Vector((0,0,1))).normalized(); u=r.cross(f); from mathutils import Matrix; co.rotation_euler=Matrix((r,u,-f)).transposed().to_euler()
def close(target,az,el,dist,lens,sx=0,sy=0,up=0):
    n=target.normalized(); e=Vector((0,0,1)).cross(n).normalized(); no=n.cross(e); a,b=math.radians(az),math.radians(el)
    dr=(e*math.sin(a)+no*math.cos(a))*math.cos(b)+n*math.sin(b); co.location=target+dr*dist; f=-dr; r=f.cross(n).normalized(); u=r.cross(f)
    from mathutils import Matrix; co.rotation_euler=Matrix((r,u,-f)).transposed().to_euler(); cam.lens=lens; cam.shift_x=sx; cam.shift_y=sy
sunp=(28,-28)
if S=='1': orbit(18,-62,1010,.10)
if S=='2': orbit(20,-76,1010,.10)
if S=='3': orbit(24,-86,1240,.12)
if S=='7': orbit(26,-80,600,.06)
if S=='4': close(P['fresh'],122,17,.27,60,.05,.10); sunp=(5,-60)
def nycam(k):   # k=0: city and the lakes-and-rivers drop; k=1: wider, with the vapor drop too
    a,b=(40.80,-74.16),(40.93,-74.00); m=lambda x,y:x+(y-x)*k; T_=ll(m(a[0],b[0]),m(a[1],b[1]),1); close(T_,134,m(27,25),math.exp(m(math.log(.0320),math.log(.0440))),85,0,.055); return T_
if S in('5','6'): nycam(int(S)-5); sunp=(2,-42)
# the line-up: all four drops in one row beside New York, each at the same distance from the camera, so their sizes on screen compare truthfully
HOME=ll(40.96,-74.37); AZ=134; MI=1/RE*1.609344 if RE>5000 else 1/RE
def ground(a,b):   # unit direction of the spot a miles right of and b miles behind the lakes drop, as the camera sees it
    n=HOME; e=Vector((0,0,1)).cross(n).normalized(); no=n.cross(e); z_=math.radians(AZ); back=-(e*math.sin(z_)+no*math.cos(z_)); right=back.cross(n); v=right*a+back*b; w_=v.length*MI
    return (n*math.cos(w_)+v.normalized()*math.sin(w_)).normalized() if w_>1e-9 else n.copy()
def deg(v): v=v.normalized(); return math.degrees(math.asin(v.z)),math.degrees(math.atan2(v.y,v.x))
def view(v):   # v=0 New York and the two small drops, 1 the liquid fresh drop too, 2 all four
    nycam(1); T0=nycam(1); A=[(T0,25,math.log(.0440),.055),(ground(-88,-12)*1.0,21,math.log(STG[0]),.10),(ground(-490,-40)*1.0,17,math.log(STG[1]),STG[2])]; i=min(1,int(v)); k=v-i; a,b=A[i],A[i+1]
    w_=a[0].angle(b[0]); T_=(a[0]*math.sin((1-k)*w_)+b[0]*math.sin(k*w_))/math.sin(w_); close(T_,AZ,a[1]+(b[1]-a[1])*k,math.exp(a[2]+(b[2]-a[2])*k),85,0,a[3]+(b[3]-a[3])*k); return T_
STG=(.186,.665,.20)
if S=='7':
    def place(k_,a,v):   # slide the drop back until it is exactly as far from the camera as the lakes drop
        view(v); q_=co.rotation_euler.to_quaternion()@Vector((0,0,-1)); z0=(P['lakes']-co.location).dot(q_); lo_,hi_=-60.,400.
        for _ in range(30):
            m_=(lo_+hi_)/2; g_=ground(a,m_); la_,lo2=deg(g_); p_=g_*(1+h(la_,lo2)*K/1000/RE+R[k_]); 
            if (p_-co.location).dot(q_)<z0: lo_=m_
            else: hi_=m_
        P[k_]=p_; OB[k_].location=p_; HOMES[k_]=(la_,lo2); print('PLACE',k_,round(la_,2),round(lo2,2),'back',round(m_))
    HOMES={}; place('fresh',-140,1); place('all',-580,2); orbit(26,-80,600,.06)
sv=ll(*sunp); L=bpy.data.lights.new('s','SUN'); L.energy=4.6 if not CLOSE else 4.2; L.angle=.02; L.color=(1,.965,.90); so=bpy.data.objects.new('s',L); so.rotation_euler=sv.to_track_quat('Z','Y').to_euler(); sc.collection.objects.link(so)
if not CLOSE: atm.sun.inputs[1].default_value=sv
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; t=w.node_tree; t.nodes.clear(); o=t.nodes.new('ShaderNodeOutputWorld'); lp=t.nodes.new('ShaderNodeLightPath')
b=[t.nodes.new('ShaderNodeBackground') for _ in range(2)]; b[0].inputs[0].default_value=(.45,.62,1,1); b[0].inputs[1].default_value=.10 if not CLOSE else .16; b[1].inputs[0].default_value=(.40,.66,1,1); b[1].inputs[1].default_value=.55
tc=t.nodes.new('ShaderNodeTexCoord'); nz=t.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=2.6; nz.inputs['Detail'].default_value=5; t.links.new(tc.outputs['Generated'],nz.inputs['Vector'])
cr=t.nodes.new('ShaderNodeValToRGB'); e=cr.color_ramp.elements; e[0].position=.40; e[0].color=(.02,.07,.17,1); e[1].position=.72; e[1].color=(.85,.95,1,1); x=e.new(.54); x.color=(.12,.33,.60,1); t.links.new(nz.outputs[0],cr.inputs[0]); t.links.new(cr.outputs[0],b[1].inputs[0]); b[1].inputs[1].default_value=1.0
ad=t.nodes.new('ShaderNodeMath'); ad.operation='MAXIMUM'; t.links.new(lp.outputs['Is Glossy Ray'],ad.inputs[0]); t.links.new(lp.outputs['Is Transmission Ray'],ad.inputs[1]); mx=t.nodes.new('ShaderNodeMixShader'); t.links.new(ad.outputs[0],mx.inputs[0]); t.links.new(b[0].outputs[0],mx.inputs[1]); t.links.new(b[1].outputs[0],mx.inputs[2]); t.links.new(mx.outputs[0],o.inputs[0])
sc.render.engine='CYCLES'; cy=sc.cycles; cy.device='CPU'; cy.samples=SPP; cy.use_denoising=True;
if ANIM: cy.denoising_quality='BALANCED'; cy.denoising_prefilter='FAST'; cy.adaptive_threshold=.04; cy.adaptive_min_samples=6; cy.diffuse_bounces=2; cy.glossy_bounces=4; cy.transmission_bounces=6
cy.max_bounces=8 if ANIM else 10; cy.transparent_max_bounces=12; cy.caustics_refractive=False; cy.caustics_reflective=False
sc.render.film_transparent=True; sc.render.resolution_x=1080; sc.render.resolution_y=1920; sc.render.resolution_percentage=int(PCT);
if ANIM: sc.render.resolution_x,sc.render.resolution_y,sc.render.resolution_percentage=round(1080*PCT/100/2)*2,round(1920*PCT/100/2)*2,100
if 'THREADS' in os.environ: sc.render.threads_mode='FIXED'; sc.render.threads=int(os.environ['THREADS'])
sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=.35
sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGBA'; sc.render.filepath=D+f'out/r{S}'+('L' if 'LINES' in os.environ else '')+'.png'
def proj():
    bpy.context.view_layer.update(); js={}
    for k in P:
        p=OB[k].matrix_world.translation.copy(); rr=R[k]*OB[k].scale[0]; c=w2c(sc,co,p); u=co.matrix_world.to_quaternion()@Vector((0,1,0)); c2=w2c(sc,co,p+u*rr); js[k]=[c.x*1080,(1-c.y)*1920,(c2.y-c.y)*1920]
    for k,p in MARK.items(): c=w2c(sc,co,p); js[k]=[c.x*1080,(1-c.y)*1920,0]
    return js
MARK={'nyc':ll(40.38,-74.10,1)} if NY else {}
LINES=os.environ.get('LINES')   # e.g. LINES=Texas : draw only US state borders, that state brighter; everything else just hides them
LN=[]
if LINES:
    import glob
    def tube(name,pts,rad_,col,op):
        cu=bpy.data.curves.new(name,'CURVE'); cu.dimensions='3D'; cu.bevel_depth=rad_; cu.bevel_resolution=1
        for q in pts:
            sp=cu.splines.new('POLY'); sp.points.add(len(q)-1); co_=[]
            for la,lo in q: n,m=elev.shape; i,j=int((90-la)/180*n),int((lo+180)/360*m); w_=2 if CLOSE else 6; e=float(elev[i-w_:i+w_+1,j-w_:j+w_+1].max()); v=ll(la,lo,1+max(e,0)*K/1000/RE+rad_*1.2); co_+=[*v,1]
            sp.points.foreach_set('co',co_)
        o=bpy.data.objects.new(name,cu); LN.append((o,rad_)); sc.collection.objects.link(o); q=N(name); e=q.n('ShaderNodeEmission'); e.inputs[0].default_value=(*col,1); t_=q.n('ShaderNodeBsdfTransparent'); mx_=q.n('ShaderNodeMixShader'); mx_.inputs[0].default_value=op; q.l(t_.outputs[0],mx_.inputs[1]); q.l(e.outputs[0],mx_.inputs[2]); q.l(mx_.outputs[0],q.out.inputs[0]); cu.materials.append(q.m)
    for o in list(sc.objects):
        if o.type=='MESH': o.is_holdout=True
        if o.type=='MESH' and any(m.name.startswith(('atm','cloud')) for m in o.data.materials if m): o.hide_render=True
    sb=json.load(open(D+'tex/states.json')); wd=.00020 if CLOSE else .0009
    tube('st',[q for k_,v in sb.items() if k_!=LINES for q in v],wd,(1,1,1),.55); tube('hi',sb[LINES],wd*2.1,(.62,.86,1),1) if S!='7' else tube('hi',sb[LINES],wd,(1,1,1),.55); cen=np.mean([p for q in sb[LINES] for p in q],0); HI=ll(*cen,1+h(*cen)*K/1000/RE); MARK[LINES]=HI
    sc.view_settings.view_transform='Standard'; sc.view_settings.look='None'; sc.view_settings.exposure=0; cy.samples=12; cy.use_denoising=False; cy.max_bounces=0; cy.transparent_max_bounces=8
E=lambda x: (lambda x:x*x*(3-2*x))(min(1,max(0,x)))
def seg(t,a_,b_): return E((t-a_)/(b_-a_))
mix=lambda a_,b_,k:a_+(b_-a_)*k
def suncam(lon):
    v_=ll(28,lon+46); so.rotation_euler=v_.to_track_quat('Z','Y').to_euler(); atm.sun.inputs[1].default_value=v_
def setlev(l): HOOK['lev'].default_value=(l+12000)*2.7/65535; HOOK['sea'].scale=[1+l*K/1000/RE]*3
def rest(k,la,lo,sc_=1): OB[k].location=ll(la,lo,1+h(la,lo)*K/1000/RE+R[k]*sc_); OB[k].scale=[sc_]*3
def upd(t):
    x={}
    if S=='1': orbit(18,mix(-40,-62,t),mix(930,1010,t),.10); suncam(mix(-40,-62,t)-12)
    if S=='2':
        lo=mix(-62,-76,E(t)); orbit(mix(18,20,E(t)),lo,1010,.10); suncam(mix(-74,-74,t)); lev=-6200*seg(t,.10,.86)**1.0; setlev(lev)
        HOOK['wet'].default_value=1-seg(t,.02,.22); HOOK['cloud'].default_value=.95*(1-seg(t,0,.20))
        frac=float(np.interp(-lev,-HY[0],1-HY[1])); go=HOOK['gather']; k=seg(t,.84,.98); rr=R['all']*max(frac,1e-4)**(1/3); go.scale=[rr/(R['all']*.74)]*3
        a0=ll(36,-92,1.27); b0=ll(40,-105,1+h(40,-105)*K/1000/RE+R['all']); go.location=a0.lerp(b0,k); x['frac']=frac
        Tn=np.array(a0.normalized())
        for ob,A,ph,s0,n in DR:
            st=.08+ph*.62; u=(t-st)/.30
            if u<=0 or u>=1: ob.scale=[0,0,0]; continue
            w=math.acos(np.clip(A@Tn,-1,1)); v=u**1.25; dr=(math.sin((1-v)*w)*A+math.sin(v*w)*Tn)/math.sin(w); al=1+.27*(1-(1-u)**2)+n*.012*(1-u)+.002; ob.location=dr*al; ob.scale=[s0*min(1,u*6)*(1-.35*u)*1.25]*3
    if S=='3': k=E(t); orbit(mix(20,24,k),mix(-76,-86,k),mix(1010,1240,k),mix(.10,.12,k)); suncam(-74)
    if S=='4':
        k=seg(t,.12,.62); rest('fresh',mix(39.6,37.7,k),mix(-102.6,-93.0,k)); OB['fresh'].hide_render=k<=0; F=ll(37.7,-93,1+h(37.7,-93)*K/1000/RE+R['fresh']); close(F,mix(132,122,E(t)),mix(22,17,E(t)),mix(.42,.27,E(t)),60,.05,.10)
    fall=lambda a_,b_: (1-min(1,max(0,(t-a_)/(b_-a_))))**2.2; lift=lambda k_,up: setattr(OB[k_],'location',P[k_]+P[k_].normalized()*up)
    if S=='5': nycam(-.42*(1-E(min(1,t*1.25)))); lift('lakes',.050*fall(0,.42))
    if S=='6': nycam(seg(t,0,.40)); lift('vapor',.055*(fall(.04,.33)+max(0,(t-.80)/.16)**2.2))   # the vapor drop comes down from the sky, rests, and goes back up
    if S=='7':   # one continuous pull-back with two stops: + liquid fresh, + all water, then the whole Earth
        f_=t*(NF-1); g=lambda a_,b_: seg(f_,a_,b_); c=min(1,max(0,(f_-236)/98))
        HOOK['air'].default_value=seg(c,.20,.60); lev=-6200*(1-seg(c,.10,.58)); setlev(lev); wt=seg(c,.32,.60); fa=g(12,54); HOOK['wet'].default_value=wt; HOOK['cloud'].default_value=.6*seg(c,.36,.68)
        for a_,b_ in FAR: a_.default_value=fa; b_.default_value=wt
        tw=seg(c,.02,.22); TI[1].scale=TI[2].scale=[1-.00004*g(100,140)]*3; TI[2].hide_render=tw>=1; HOOK['town'].default_value=[mix(x_,y_,tw) for x_,y_ in zip((.60,.56,.50),(.16,.19,.10))]+[1]
        # the water goes home: the big drop shrinks by exactly the share of ocean refilled, the others soak away; the lakes drop stays
        frac=float(np.interp(-lev,-HY[0],1-HY[1])); sc_=max(0,frac)**(1/3) if c<.58 else 0
        for k_,s_ in (('all',sc_),('fresh',(1-seg(c,.16,.50))**.5),('vapor',(1-seg(c,.10,.40))**.5)):
            OB[k_].hide_render=s_<.02; rest(k_,*(HOMES[k_] if k_ in HOMES else POS[k_]),max(s_,.001))
        k=seg(c,0,.88); v0=g(8,56)+g(100,152); orbit(26,-80,800,.06); pe=co.location.copy(); G_=view(v0); sy0=cam.shift_y
        if LINES: 
            for o_ in LN: o_[0].data.bevel_depth=.00042*(co.location-G_).length
        if c>0:
            G_=view(2); d0=(co.location-G_).normalized(); s0=(co.location-G_).length; d1=(pe-G_).normalized(); n=G_.normalized(); head=(d0-n*d0.dot(n)).normalized()*-1; w=d0.angle(d1); dr=(d0*math.sin((1-k)*w)+d1*math.sin(k*w))/math.sin(w); co.location=G_+dr*math.exp(mix(math.log(s0),math.log((pe-G_).length),k))
            def look(f,up): from mathutils import Matrix; r_=f.cross(up).normalized(); return Matrix((r_,r_.cross(f),-f)).transposed().to_quaternion()
            qa=look(-dr,n+head); qb=look(-dr,Vector((0,0,1))); qd=qa.slerp(qb,seg(c,.05,.72)); co.rotation_euler=qd.slerp(look(-co.location.normalized(),Vector((0,0,1))),seg(c,.25,.85)).to_euler()
        cam.lens=85; cam.shift_x=0; cam.shift_y=mix(sy0,.06,k)
        v_=ll(mix(2,28,k),mix(-42,-28,k)); so.rotation_euler=v_.to_track_quat('Z','Y').to_euler(); atm.sun.inputs[1].default_value=v_; L.energy=mix(4.2,4.6,k); b[0].inputs[1].default_value=mix(.16,.10,k)
    return x
if ANIM:
    HY=np.load(D+'tex/hyps.npy')
    sc.render.use_persistent_data=True; import os,time; OUTD=D+f'anim/{S}'+('L' if LINES else ''); os.makedirs(OUTD,exist_ok=True)
    for f in (ONLY or range(NF)):
        fn=OUTD+f'/{f:04d}'
        if not ONLY and os.path.exists(fn+'.json'): continue
        t0=time.time(); js=upd(f/(NF-1)); js['pos']=proj(); cy.seed=f; sc.render.filepath=fn+'.png'; bpy.ops.render.render(write_still=True); json.dump(js,open(fn+'.json','w')); print('FRAME',f,round(time.time()-t0,1),flush=True)
    sys.exit()
bpy.context.view_layer.update(); js={}
for k,p in P.items():
    c=w2c(sc,co,p); u=co.matrix_world.to_quaternion()@Vector((0,1,0)); c2=w2c(sc,co,p+u*R[k]); js[k]=[c.x*1080,(1-c.y)*1920,(c2.y-c.y)*1920]

if LINES: c=w2c(sc,co,HI); js[LINES]=[c.x*1080,(1-c.y)*1920]
json.dump(js,open(D+f'out/r{S}'+('L' if LINES else '')+'.json','w')); print('POS',S,js); bpy.ops.render.render(write_still=True)
