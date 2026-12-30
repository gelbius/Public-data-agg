"""Draw the World's Water film in Blender (Cycles). Run from the work folder:
  blender -b -P still.py -- <scene> <percent> <samples>                  one still
  blender -b -P still.py -- <scene> <percent> <samples> anim <frames>    moving shot
Scenes: 1 blue Earth, 2 collecting, 3 all water, 4 liquid fresh, 5 lakes and rivers, 7 one drop.
Drop sizes come from USGS volumes (dia() below) and are true to scale. Relief is exaggerated 11x (8x close up)."""
import bpy,sys,json,math,numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view as w2c
import os; D=os.environ.get('WATER_WORK',os.getcwd()).rstrip('/')+'/'   # work folder holding tex/ and out/
a=sys.argv[sys.argv.index('--')+1:]; S=a[0]; PCT=float(a[1]); SPP=int(a[2]); ANIM=len(a)>3 and a[3]=='anim'; NF=int(a[4]) if ANIM else 0; ONLY=[int(x) for x in a[5].split(',')] if len(a)>5 else None
RE=6371.0; dia=lambda km3:(6*km3/math.pi)**(1/3)
R={'all':dia(1386e6)/2/RE,'fresh':dia(10633450)/2/RE,'lakes':dia(93113)/2/RE}
POS={'all':(40,-105),'fresh':(37.7,-93.0),'lakes':(36.9,-89.9)}
CLOSE=S in('4','5'); PULL=ANIM and S=='7'; K=8 if CLOSE or S=='7' else 11; W=S in('1','7')   # PULL: last shot starts on scene 5's close view and pulls back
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
    if CLOSE or PULL: r=r-.004*((la[:,None]>31.15)&(la[:,None]<43.85)&(lo[None]>-97.85)&(lo[None]<-80.15))
    return r
g=globe('earth',elev,(4 if PCT<50 else 2) if ANIM else 2,rad); g.data.materials.append(ground('g','wet.png' if W else 'dry.png','surf16.png' if W else 'bed16.png',.55,.045 if not CLOSE else .02))
if CLOSE or PULL:
    z=np.load(D+'tex/patch.npy'); z=z[::2,::2] if ANIM and PCT<50 else z; n,m=z.shape; la=44-(np.arange(n)+.5)*13/n; lo=-98+(np.arange(m)+.5)*18/m
    V,U=np.meshgrid((la-31)/13,(lo+98)/18,indexing='ij'); o=gridmesh('patch',la,lo,1+z*K/1000/RE,(U,V)); o.data.materials.append(ground('p','patch.png','patch16.png',.6,.02))
    if PULL: # as the camera leaves, the detailed ground melts into the globe's own colour, so no edge ever shows
        uv=np.stack([(lo[None]+180)/360+0*la[:,None],(la[:,None]+90)/180+0*lo[None]],-1).reshape(-1,2).astype('f4'); me=o.data; vi=np.empty(len(me.loops),'i4'); me.loops.foreach_get('vertex_index',vi); me.uv_layers.new(name='G').data.foreach_set('uv',uv[vi].ravel())
        t=o.data.materials[0].node_tree; p=next(x for x in t.nodes if x.type=='BSDF_PRINCIPLED'); um=t.nodes.new('ShaderNodeUVMap'); um.uv_map='G'; u0=t.nodes.new('ShaderNodeUVMap'); u0.uv_map='UV'
        for x in [x for x in t.nodes if x.type=='TEX_IMAGE']: t.links.new(u0.outputs[0],x.inputs[0])
        def im(f): x=t.nodes.new('ShaderNodeTexImage'); x.image=bpy.data.images.load(D+'tex/'+f,check_existing=True); t.links.new(um.outputs[0],x.inputs[0]); return x.outputs[0]
        def mx(a,b): x=t.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; t.links.new(a,x.inputs[6]); t.links.new(b,x.inputs[7]); x.inputs[0].default_value=0; return x
        gw=mx(im('dry.png'),im('wet.png')); HOOK['wet2']=gw.inputs[0]; pg=mx(next(x for x in t.nodes if x.type=='TEX_IMAGE' and x.image.name.startswith('patch.png')).outputs[0],gw.outputs[2]); HOOK['far']=pg.inputs[0]; t.links.new(pg.outputs[2],p.inputs['Base Color'])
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
    put('all'); put('fresh')
    if S=='5': put('lakes')
if S=='7': put('lakes')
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
if S=='5': close(P['lakes'],116,15,.070,60,.08,.10); sunp=(5,-60)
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
sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGBA'; sc.render.filepath=D+f'out/r{S}.png'
def proj():
    bpy.context.view_layer.update(); js={}
    for k in P:
        p=OB[k].matrix_world.translation.copy(); rr=R[k]*OB[k].scale[0]; c=w2c(sc,co,p); u=co.matrix_world.to_quaternion()@Vector((0,1,0)); c2=w2c(sc,co,p+u*rr); js[k]=[c.x*1080,(1-c.y)*1920,(c2.y-c.y)*1920]
    return js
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
    if S=='5':
        k=seg(t,.18,.62); rest('lakes',mix(37.6,36.9,k),mix(-92.4,-89.9,k)); OB['lakes'].hide_render=k<=0; c_=seg(t,0,.66)
        F=ll(37.7,-93,1+h(37.7,-93)*K/1000/RE+R['fresh']); G_=ll(36.9,-89.9,1+h(36.9,-89.9)*K/1000/RE+R['lakes']); close(F.lerp(G_,c_),mix(122,116,c_),mix(17,15,c_),math.exp(mix(math.log(.27),math.log(.07),c_)),60,mix(.05,.08,c_),.10)
    if S=='7':
        t=min(1,t*1.09); HOOK['air'].default_value=seg(t,.28,.62); lev=-6200*(1-seg(t,.20,.60)); setlev(lev); HOOK['wet'].default_value=HOOK['wet2'].default_value=seg(t,.38,.62); HOOK['cloud'].default_value=.6*seg(t,.42,.70); HOOK['far'].default_value=seg(t,.30,.44)
        k=seg(t,.03,.74); orbit(26,-80,800,.06); pe=co.location.copy(); G_=P['lakes']; close(G_,116,15,.070,60); d0=(co.location-G_).normalized(); d1=(pe-G_).normalized()
        n=G_.normalized(); head=(d0-n*d0.dot(n)).normalized()*-1; w=d0.angle(d1); dr=(d0*math.sin((1-k)*w)+d1*math.sin(k*w))/math.sin(w); dist=math.exp(mix(math.log(.07),math.log((pe-G_).length),k)); co.location=G_+dr*dist
        def look(f,up): from mathutils import Matrix; r_=f.cross(up).normalized(); return Matrix((r_,r_.cross(f),-f)).transposed().to_quaternion()
        qa=look(-dr,n+head); qb=look(-dr,Vector((0,0,1))); qd=qa.slerp(qb,seg(t,.12,.66)); co.rotation_euler=qd.slerp(look(-co.location.normalized(),Vector((0,0,1))),seg(t,.40,.74)).to_euler()
        cam.lens=mix(60,85,k); cam.shift_x=mix(.08,0,k); cam.shift_y=mix(.10,.06,k)
        v_=ll(mix(5,28,k),mix(-60,-28,k)); so.rotation_euler=v_.to_track_quat('Z','Y').to_euler(); atm.sun.inputs[1].default_value=v_; L.energy=mix(4.2,4.6,k); b[0].inputs[1].default_value=mix(.16,.10,k)
    return x
if ANIM:
    HY=np.load(D+'tex/hyps.npy')
    sc.render.use_persistent_data=True; import os,time; os.makedirs(D+f'anim/{S}',exist_ok=True)
    for f in (ONLY or range(NF)):
        fn=D+f'anim/{S}/{f:04d}'
        if not ONLY and os.path.exists(fn+'.json'): continue
        t0=time.time(); js=upd(f/(NF-1)); js['pos']=proj(); cy.seed=f; sc.render.filepath=fn+'.png'; bpy.ops.render.render(write_still=True); json.dump(js,open(fn+'.json','w')); print('FRAME',f,round(time.time()-t0,1),flush=True)
    sys.exit()
bpy.context.view_layer.update(); js={}
for k,p in P.items():
    c=w2c(sc,co,p); u=co.matrix_world.to_quaternion()@Vector((0,1,0)); c2=w2c(sc,co,p+u*R[k]); js[k]=[c.x*1080,(1-c.y)*1920,(c2.y-c.y)*1920]
json.dump(js,open(D+f'out/r{S}.json','w')); print('POS',S,js); bpy.ops.render.render(write_still=True)
