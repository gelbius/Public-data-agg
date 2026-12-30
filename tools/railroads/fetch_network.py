"""Download the U.S. DOT North American Rail Network (lower 48) to <work>/narn.json.

Usage: python3 tools/railroads/fetch_network.py <work-folder>
"""
import json, sys, time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
U="https://services.arcgis.com/xOi1kZaI0eWDREZv/ArcGIS/rest/services/NTAD_North_American_Rail_Network_Lines/FeatureServer/0/query"
def q(p):
    for k in range(6):
        try:
            r=json.load(urllib.request.urlopen(U,urllib.parse.urlencode(p).encode(),timeout=90))
            if 'error' in r: raise Exception(r['error'])
            return r
        except Exception as e: err=e; time.sleep(2+k*3)
    raise err
W="COUNTRY='US' AND STATEAB NOT IN ('AK','HI')"
ids=sorted(q(dict(where=W,returnIdsOnly='true',f='json'))['objectIds']); print(len(ids),flush=True)
ch=[ids[i:i+1000] for i in range(0,len(ids),1000)]
def f(c):
    return q(dict(objectIds=','.join(map(str,c)),outFields='OBJECTID,NET,MILES,PASSNGR,STATEAB,RROWNER1',outSR=5070,maxAllowableOffset=60,geometryPrecision=0,returnGeometry='true',f='json'))['features']
out=[]
with ThreadPoolExecutor(6) as ex:
    for r in ex.map(f,ch): out+=r
json.dump(out,open(sys.argv[1] + '/narn.json', 'w')); print(len(out),len(ids))
