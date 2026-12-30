"""Turn two public railroad maps into the small files dashboard 05 loads. Not part of the daily build.

Usage: python3 tools/railroads/prepare.py <work-folder>      (needs numpy, scipy, shapely, pyogrio, geopandas)

<work-folder> must hold:
  atack/      the unzipped 1826-1911 railroad shapefile from my.vanderbilt.edu/jeremyatack/data-downloads
  narn.json   written by fetch_network.py

Writes data/railroads/rails.bin (every line, with build time and today's status) and network.json (facts about it).

The historical map dates most lines only to the survey they first appear in. Between surveys, lines grow outward
from track that already exists, at the pace of the official yearly mileage. That order is an estimate.
"""
import csv,glob,gzip,json,sys
from pathlib import Path
import numpy as np,pyogrio,shapely
from shapely.strtree import STRtree
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra,connected_components
WORK=Path(sys.argv[1]); OUT=Path(__file__).resolve().parents[2]/'data'/'railroads'; MI=1609.344; rng=np.random.default_rng(7)
# ---- official route mileage (Census, Historical Statistics): Q15 to 1889, then Q287
rows=[r for r in csv.DictReader(open(OUT/'mileage.csv')) if not (r['series']=='Q15' and int(r['year'])>=1890) and not (r['series']=='Q287' and int(r['year'])==1890)]
S=[[1827.0,0]]+sorted([int(r['year'])+(1.0 if r['as_of']=='12-31' else .5),int(r['miles'])] for r in rows)
S=np.array(S,float); offc=lambda t:np.interp(t,S[:,0],S[:,1])
# ---- load historical lines
g=pyogrio.read_dataframe(glob.glob(str(WORK/'atack'/'*.shp'))[0]).to_crs(5070)
g=g[~g.geometry.isna()].explode(index_parts=False).reset_index(drop=True)
g=g[g.length>1].reset_index(drop=True)
raw=g.length.sum()/MI
geo=shapely.segmentize(shapely.simplify(g.geometry.values,140),1600)
nv=shapely.get_num_coordinates(geo); XY=shapely.get_coordinates(geo); off0=np.r_[0,np.cumsum(nv)]
lid=np.repeat(np.arange(len(geo)),nv); N=len(XY)
a=np.arange(N-1); a=a[lid[a]==lid[a+1]]; b=a+1; L=np.hypot(*(XY[a]-XY[b]).T)
print('lines',len(geo),'verts',N,'segs',len(a),'miles raw/simplified',round(raw),round(L.sum()/MI))
# ---- build window for every line
snaps=[1826,1830,1835,1840,1845,1850,1852,1854,1856,1858,1861,1863,1868,1872,1877,1881,1889,1893,1898,1903,1911]
prev={y:p for p,y in zip(snaps,snaps[1:])}
name=g.RRname.fillna('').values; ino=g.InOpBy.values; ex=g.ExactDate.values
win=[]
for n,y,e in zip(name,ino,ex):
    if 'Transcontinental' in n:
        k='CP' if 'Central' in n else 'UP'
        if y>=1868: w=(1868.0,1869.36,k)
        else: w=(float(y),y+1.0,k)
    elif n.startswith('Northern Pacific') and y==1883: w=(1882.0,1883.69,'NP')
    elif 0<e<=y: w=(float(max(e,1827)),max(e,1827)+1.0,'')
    elif y in prev: w=(prev[y]+1.0,y+1.0,'')
    else: w=(float(y),y+1.0,'')
    win.append(w)
keys=sorted(set(win),key=lambda w:(w[1],w[0],w[2])); kid={k:i for i,k in enumerate(keys)}
lk=np.array([kid[w] for w in win]); vk=lk[lid]
# ---- graph: along-line edges + tiny joins between lines
tree=cKDTree(XY); pr=tree.query_pairs(260,output_type='ndarray'); pr=pr[lid[pr[:,0]]!=lid[pr[:,1]]]
print('joins',len(pr)); pl=np.hypot(*(XY[pr[:,0]]-XY[pr[:,1]]).T)+1
I=np.r_[a,pr[:,0]];J=np.r_[b,pr[:,1]];W=np.r_[np.maximum(L,1),pl]
# transcontinental crews: distance along the whole line from where each crew started
chain={}
for tag,seeds in dict(UP=[(-1e9,'max')],CP=[(0,'min')],NP=[(0,'max'),(0,'min')]).items():
    ks=[i for i,k in enumerate(keys) if k[2]==tag]; me=np.where(np.isin(vk,ks))[0]; P_=XY[me]; n=len(me)
    loc=np.full(N,-1); loc[me]=np.arange(n); m=(loc[a]>=0)
    # bridge data gaps with a spanning tree so progress is continuous
    pp=cKDTree(P_).query_pairs(400,output_type='ndarray'); ii=np.r_[loc[a[m]],pp[:,0]]; jj=np.r_[loc[b[m]],pp[:,1]]
    while True:
        ww=np.hypot(*(P_[ii]-P_[jj]).T)+1; G=coo_matrix((ww,(ii,jj)),shape=(n,n)).tocsr(); G=G.maximum(G.T); nc,cc=connected_components(G,directed=False)
        if nc==1: break
        z=cc==np.bincount(cc).argmin(); o_=np.where(~z)[0]; dz,iz=cKDTree(P_[o_]).query(P_[z]); q_=dz.argmin(); ii=np.r_[ii,np.where(z)[0][q_]]; jj=np.r_[jj,o_[iz[q_]]]
    ends=[P_[:,0].argmax() if e=='max' else P_[:,0].argmin() for _,e in seeds]
    chain[tag]=np.full(N,np.nan); chain[tag][me]=dijkstra(G,directed=False,indices=ends).min(0); print(tag,round(np.nanmax(chain[tag])/MI),'mi')
T=np.full(N,np.nan); mile=np.zeros(N); np.add.at(mile,a,L/2); np.add.at(mile,b,L/2)
for ki,(t0,t1,tag) in enumerate(keys):
    me=np.where(vk==ki)[0]; done=~np.isnan(T)&(T<=t1)
    if tag: done&=np.array([True])
    loc=np.full(N,-1); loc[me]=np.arange(len(me)); n=len(me)
    m=(loc[I]>=0)&(loc[J]>=0); G=coo_matrix((W[m],(loc[I[m]],loc[J[m]])),shape=(n,n)).tocsr(); G=G.maximum(G.T)
    nc,cc=connected_components(G,directed=False)
    src=np.zeros(n,bool)
    if done.any():
        dt=cKDTree(XY[done]); d0,_=dt.query(XY[me]); src=d0<300
    else: d0=-XY[me][:,0]
    has=np.zeros(nc,bool); has[cc[src]]=True
    if tag=='UP' and t0==1865: # start at Omaha end (east)
        src[:]=False; has[:]=False; d0=-XY[me][:,0]
    if tag=='CP' and t0==1863: src[:]=False; has[:]=False; d0=XY[me][:,0]
    o=np.lexsort((d0,cc)); first=o[np.r_[True,cc[o][1:]!=cc[o][:-1]]]; first=first[~has[cc[first]]]; src[first]=True
    dist,_,root=dijkstra(G,directed=False,indices=np.where(src)[0],min_only=True,return_predecessors=True)
    dist=np.where(np.isfinite(dist),dist,0); root=np.where(root<0,np.arange(n),root)
    md=np.zeros(n); np.maximum.at(md,root,dist); M=md[root]
    if tag:
        D_=chain[tag][me]; lo_,hi_=D_.min(),D_.max(); T[me]=t0+(t1-t0)*(D_-lo_)/max(hi_-lo_,1); continue
    ref=max(np.quantile(md[md>0],.985) if (md>0).any() else 1,30e3)
    dur=np.clip(M/ref,.05,1); st=rng.random(n)[root]*(1-dur); u=st+dur*dist/np.maximum(M,1)
    # pace: cumulative miles follow the official national curve inside this window
    q=np.argsort(u); cm=np.cumsum(mile[me][q]); f=(cm-cm[0])/max(cm[-1]-cm[0],1e-9)
    tt=np.linspace(t0,t1,200); oc=offc(tt); oc=(oc-oc[0])/max(oc[-1]-oc[0],1e-9)
    if oc[-1]<=0 or np.any(np.diff(oc)<0): oc=np.linspace(0,1,200)
    r=np.empty(n); r[q]=np.interp(f,oc+np.linspace(0,1e-6,200),tt); T[me]=r
assert not np.isnan(T).any()
# ---- still in service? compare with the federal 2026 network
F=json.load(open(WORK/'narn.json')); act=[];main=[]
nm={}
for f in F:
    at=f['attributes']; nm[at['NET']]=nm.get(at['NET'],0)+(at['MILES'] or 0)
    for p in f.get('geometry',{}).get('paths',[]):
        if len(p)>1:
            l=shapely.LineString(p)
            if at['NET'] in 'MIOSY': act.append(l)
            if at['NET'] in 'MI': main.append(l)
def dist_to(P,ls):
    t=STRtree(ls); i,d=t.query_nearest(P,return_distance=True,all_matches=False); r=np.full(len(P),1e9); r[i[0]]=d; return r
# finer test on un-simplified geometry for the headline share
full=g.geometry.values; Lf=shapely.length(full); K=np.maximum(1,np.ceil(Lf/400).astype(int)); li=np.repeat(np.arange(len(full)),K)
fr=(np.arange(K.sum())-np.repeat(np.cumsum(K)-K,K)+.5)/np.repeat(K,K); P=shapely.line_interpolate_point(full[li],fr*Lf[li]); wt=(Lf/K)[li]
dd=dist_to(P,act)
share={tol:round(float(wt[dd<tol].sum()/wt.sum()),4) for tol in (100,300,500,1000)}; print('share of 1911 miles in service by match distance',share)
A=(dist_to(shapely.points(XY),act)<450).astype(float)
print('seg-weighted active',(L*(A[a]+A[b])/2).sum()/L.sum())
# ---- new since 1911: main/industrial lines far from any 1911 track
ml=shapely.segmentize(shapely.simplify(shapely.line_merge(shapely.unary_union(shapely.multilinestrings([main])) if False else shapely.multilinestrings(main)),140),1600)
ml=np.array([x for x in shapely.get_parts(ml)]); mx=shapely.get_coordinates(ml); mi_=np.repeat(np.arange(len(ml)),shapely.get_num_coordinates(ml))
far=dist_to(shapely.points(mx),list(full))>1500
c=np.arange(len(mx)-1); c=c[(mi_[c]==mi_[c+1])&far[c]&far[c+1]]; nl=np.hypot(*(mx[c]-mx[c+1]).T).sum()/MI
print('post-1911 miles',round(nl),{k:round(v) for k,v in nm.items()})
# ---- pack for the browser: one gzip file, every array as wrap-around uint16 deltas split into bytes
X0,Y0,Q,TQ=-2400000,200000,75,500
nk=np.unique(c); brk=np.r_[True,np.diff(nk)>1]; runs=np.split(nk,np.where(brk)[0][1:]); newl=[mx[r[0]:r[-1]+2] for r in runs]
vx=np.r_[XY[:,0],np.concatenate([n[:,0] for n in newl])]; vy=np.r_[XY[:,1],np.concatenate([n[:,1] for n in newl])]
vt=np.r_[T,np.full(sum(map(len,newl)),1912.)]; fl=np.r_[A.astype(np.uint8),np.full(sum(map(len,newl)),2,np.uint8)]
cnt=np.r_[nv,[len(n) for n in newl]].astype(np.uint16)
names=sorted({x for x in name if x.strip()}); ni={x:i+1 for i,x in enumerate(names)}
lname=np.r_[[ni.get(x,0) for x in name],np.zeros(len(newl))].astype(np.uint16)
ws=sorted({(round(k[0],2),round(k[1],2)) for k in keys}); wi={w:i for i,w in enumerate(ws)}
lwin=np.r_[[wi[(round(w[0],2),round(w[1],2))] for w in win],np.full(len(newl),65535)].astype(np.uint16)
q=lambda v,o,s:np.round((v-o)*s).astype(np.int64)
def d16(v): v=np.diff(v,prepend=0).astype(np.int64)%65536; v=v.astype('<u2').view(np.uint8); return v[0::2].tobytes()+v[1::2].tobytes()
parts=[d16(cnt.astype(np.int64)),d16(lname.astype(np.int64)),d16(lwin.astype(np.int64)),d16(q(vx,X0,1/Q)),d16(q(vy,Y0,1/Q)),d16(q(vt,1826,TQ)),fl.tobytes()]
with gzip.GzipFile(OUT/'rails.bin','wb',compresslevel=9,mtime=0) as f:
    for p_ in parts: f.write(p_)
json.dump(dict(lines=len(cnt),verts=len(vx),x0=X0,y0=Y0,q=Q,t0=1826,tq=TQ,names=names,windows=ws,
  share_by_metres=share,miles_1911=round(raw),main_miles=round(nm['M']),industrial_miles=round(nm['I']),new_since_1911_miles=round(nl),
  status_miles={k:round(v) for k,v in nm.items()}),open(OUT/'network.json','w'),separators=(',',':'))
print('packed',len(cnt),'lines',len(vx),'vertices',(OUT/'rails.bin').stat().st_size//1024,'KB')
