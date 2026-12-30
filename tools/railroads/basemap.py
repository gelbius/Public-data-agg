"""Base map for dashboard 05: state outlines, lakes, neighbours (Natural Earth, public domain) and city dots.

Usage: python3 tools/railroads/basemap.py <work-folder>   (run after prepare.py; <work-folder>/ne/ holds the unzipped layers and
       ne_10m_populated_places_simple.geojson)
"""
import gzip,json,sys
from pathlib import Path
import numpy as np,pyogrio,shapely
from pyproj import Transformer
from scipy.spatial import cKDTree
d=sys.argv[1].rstrip('/')+'/ne/'; box=shapely.box(-140,14,-52,62)
def polys(g,tol,minA=0):
    out=[]
    for p in g.explode(index_parts=False).geometry:
        if p is None or p.is_empty or p.geom_type!='Polygon' or p.area<minA: continue
        q=shapely.simplify(p,tol)
        for r in [q.exterior,*q.interiors]:
            c=np.round(np.array(r.coords)/1000,1)
            if len(c)>3: out.append(c.ravel().tolist())
    return out
a=pyogrio.read_dataframe(d+'ne_10m_admin_1_states_provinces_lakes.shp'); us=a[(a.iso_a2=='US')&~a.postal.isin(['AK','HI'])].copy(); us.geometry=us.geometry.make_valid(); us=us.to_crs(5070)
c=pyogrio.read_dataframe(d+'ne_50m_admin_0_countries_lakes.shp'); c=c[c.ADM0_A3.isin(['CAN','MEX','CUB','BHS'])].copy(); c.geometry=c.geometry.make_valid().intersection(box); c.geometry=c.geometry.segmentize(1); c=c.to_crs(5070)
l=pyogrio.read_dataframe(d+'ne_10m_lakes.shp'); l.geometry=l.geometry.make_valid(); l=l[l.intersects(box)&(l.scalerank<=1)].copy(); l=l.to_crs(5070)
OUT=Path(__file__).resolve().parents[2]/'data'/'railroads'; m=json.load(open(OUT/'network.json')); raw=np.frombuffer(gzip.open(OUT/'rails.bin').read(),np.uint8)
nl,n=m['lines'],m['verts']; u=lambda o:np.cumsum(raw[o:o+n].astype(np.int64)+256*raw[o+n:o+2*n].astype(np.int64))%65536
P=np.c_[u(6*nl)*m['q']+m['x0'],u(6*nl+2*n)*m['q']+m['y0']]; tt=u(6*nl+4*n)/m['tq']+m['t0']; k=raw[6*nl+6*n:]<2
s=np.c_[P,P,tt][k]; tr=cKDTree(P[k]); tf=Transformer.from_crs(4326,5070,always_xy=True)
C=[('Boston',-71.06,42.36,'r'),('New York',-74.0,40.72,'r'),('Baltimore',-76.61,39.29,'r'),('Charleston',-79.94,32.79,'r'),('Atlanta',-84.39,33.75,'l'),('Chicago',-87.63,41.88,'l'),('St. Louis',-90.2,38.63,'l'),('New Orleans',-90.07,29.95,'b'),('Omaha',-95.94,41.26,'l'),('Denver',-104.99,39.74,'r'),('Salt Lake City',-111.89,40.76,'b'),('San Francisco',-122.42,37.77,'l'),('Los Angeles',-118.24,34.05,'l'),('Seattle',-122.33,47.6,'l'),('Houston',-95.36,29.76,'b'),('Minneapolis',-93.27,44.98,'l'),('Miami',-80.19,25.77,'l'),('Pittsburgh',-80.0,40.44,'l')]
cs=[]
for n,x,y,al in C:
    X,Y=tf.transform(x,y); i=tr.query_ball_point([X,Y],16000 if n!='San Francisco' else 25000); t=float(s[i,4].min()); print(n,round(t,1)); cs.append([n,round(X/1000,1),round(Y/1000,1),round(t,1),al])
# smaller places, biggest first, for when the reader zooms in
W=json.load(open(d+'ne_10m_populated_places_simple.geojson'))['features']; big={c[0] for c in C}
W=sorted((f['properties'] for f in W if f['properties']['adm0_a3']=='USA' and f['properties']['adm1name'] not in ('Alaska','Hawaii')),key=lambda p:-p['pop_max']); more=[]
for p in W:
    X,Y=tf.transform(p['longitude'],p['latitude'])
    if p['name'] in big or p['pop_max']<20000 or any(np.hypot(X/1000-c[1],Y/1000-c[2])<18 for c in cs+more): continue
    i=tr.query_ball_point([X,Y],12000)
    if i: more.append([p['name'],round(X/1000,1),round(Y/1000,1),round(float(s[i,4].min()),1)])
print(len(more),'smaller places')
pins={k:[round(v/1000,1) for v in tf.transform(*p)] for k,p in dict(quincy=(-71.03,42.25),mauch=(-75.74,40.86),balt=(-76.61,39.29),ellicott=(-76.79,39.27),charleston=(-79.94,32.79),hamburg=(-81.97,33.48),rock=(-90.57,41.52),promontory=(-112.55,41.62),goldcreek=(-112.93,46.58)).items()}
json.dump(dict(states=polys(us,900,2e7),land=polys(c,3000,1e8),lakes=polys(l,900,1e8),cities=cs,places=more,pins=pins),open(OUT/'base.json','w'),separators=(',',':'))
