import json,math,time,urllib.request
T=json.load(open('data/terreinen.json'))['terreinen'];S=json.load(open('data/stations.json'));P=json.load(open('data/pr.json'))['locaties']
D=[{'type':'station','naam':s['naam'],'code':s['code'],'lat':s['lat'],'lng':s['lng']} for s in S]+[{'type':'pr','naam':p['naam'],'lat':p['lat'],'lng':p['lng'],'plekken':p.get('plekken')} for p in P]
def km(a,b,c,d):
    x=math.radians(d-b)*math.cos(math.radians((a+c)/2));y=math.radians(c-a);return 6371*math.hypot(x,y)
BASE='https://routing.openstreetmap.de/routed-bike'
def get(u):
    for i in range(5):
        try:
            r=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'mobiliteitskaart-gmr'}),timeout=60))
            if r.get('code')=='Ok': return r
        except Exception: pass
        time.sleep(3+i*3)
    return None
out={}
for t in T:
    res={}
    for loc in t['locs']:
        cs=[d for d in D if km(loc[0],loc[1],d['lat'],d['lng'])<=7.0]
        if not cs: continue
        co=';'.join(f"{p[1]},{p[0]}" for p in [loc]+[(c['lat'],c['lng']) for c in cs])
        r=get(f"{BASE}/table/v1/driving/{co}?sources=0&annotations=distance");time.sleep(.3)
        if not r: continue
        for c,dist in zip(cs,r['distances'][0][1:]):
            if dist is None or dist>7500: continue
            key=(c['type'],c['naam'])
            if key in res and res[key]['m']<=dist: continue
            rr=get(f"{BASE}/route/v1/driving/{loc[1]},{loc[0]};{c['lng']},{c['lat']}?overview=simplified&geometries=polyline");time.sleep(.3)
            if not rr: continue
            ro=rr['routes'][0]
            res[key]={'type':c['type'],'naam':c['naam'],'m':round(ro['distance']),'geom':ro['geometry'],**({'plekken':c['plekken']} if c.get('plekken') else {})}
    out[t['naam']]=sorted([v for v in res.values() if v['m']<=7500],key=lambda v:v['m'])
    print(t['naam'][:30],len(out[t['naam']]),flush=True)
json.dump({'bron':'Fietsroutes via routing.openstreetmap.de (OpenStreetMap), berekend 8 december 2026, vanaf het midden van het terrein','routes':out},open('data/routes.json','w'),ensure_ascii=False,separators=(',',':'))
print('klaar',sum(len(v) for v in out.values()))
