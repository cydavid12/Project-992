"""For every picture in Runtime/mac/shots.json: real Mapillary photographs of the same spot and heading -> cache/reference/same_spot/<shot>_<n>.jpg and rows.json (CC BY-SA 4.0, Mapillary contributors; for looking only, never published).
Panoramas: the compass angle belongs to the edge of the picture, so our view is 180 degrees further (checked on Ocean Drive: the beach must be on the left when driving south)."""
import sys,json,math,io,datetime,pathlib,csv
R=pathlib.Path(__file__).resolve().parents[2];sys.path[:0]=[str(R/'Runtime/reference'),str(R/'Effects')]
import collect as K, numpy as np, photo_judge as J
from PIL import Image
S=R/'cache/reference/same_spot';S.mkdir(parents=True,exist_ok=True)
P=json.loads((R/'Runtime/director/paths/miami.json').read_text());L=np.array(P['line']);o=json.loads((R/'Runtime/worldgen/districts/miami.json').read_text())['origin']
rows=[]
for s in json.loads((R/'Runtime/mac/shots.json').read_text()):
    x,z=map(float,s['at'].split(','));i=int(np.argmin(np.hypot(L[:,0]-x,L[:,2]-z)));j=min(i+5,len(L)-1);h=math.degrees(math.atan2(L[j,0]-L[i,0],-(L[j,2]-L[i,2])))%360
    lat=o[0]-z/111132;lon=o[1]+x/(111320*math.cos(math.radians(o[0])))
    for d in(.0004,.0009,.0018):
        r=K.ask(f'https://graph.mapillary.com/images?fields=id,captured_at,camera_type,sequence,compass_angle,width,computed_geometry,geometry&limit=1000&bbox={lon-d:.5f},{lat-d:.5f},{lon+d:.5f},{lat+d:.5f}')
        v=(r or {}).get('data',[]);c=[]
        for a in v:
            g=(a.get('computed_geometry') or a['geometry'])['coordinates'];m=math.hypot((g[0]-lon)*100200,(g[1]-lat)*111132);ball=a.get('camera_type') in('spherical','equirectangular');turn=abs((a.get('compass_angle',0)-h+180)%360-180);t=datetime.datetime.fromtimestamp(a['captured_at']/1000,datetime.timezone.utc)
            sun=K.sun(lat,lon,t.replace(tzinfo=None)) if hasattr(K,'sun') else 0
            if (ball or turn<35): c.append((m+(0 if ball else turn)-min(8,(t.year-2014))*2+(0 if a.get('width',0)>1900 else 40),m,turn,ball,t,sun,a))
        if len(c)>3: break
    low=s['time']>'16' ; night=s['time']>='18'
    c.sort(key=lambda q:q[0]+(0 if (q[5]>15)!=low or night else 25));print(s['id'],'heading %.0f'%h,'path i',i,len(v),len(c),[(round(q[1]),round(q[2]),q[3],q[4].year,round(q[5])) for q in c[:3]],flush=True)
    for n,q in enumerate(c[:1]+[q for q in c[1:] if q[6]['sequence']!=c[0][6]['sequence']][:2]):
        a=q[6];u=(K.ask(f"https://graph.mapillary.com/{a['id']}?fields=thumb_2048_url",tries=3) or {}).get('thumb_2048_url');b=u and K.ask(u,tries=3,raw=True)
        if not b: continue
        im=Image.open(io.BytesIO(b)).convert('RGB')
        if q[3]: im=Image.fromarray(np.clip(J.view(np.asarray(im,np.float32),(h-a.get('compass_angle',0)+180)%360,pitch=-2.,fov=58.,size=(1280,720)),0,255).astype(np.uint8))
        im.save(S/f"{s['id']}_{n}.jpg",quality=90);rows.append(dict(shot=s['id'],n=n,id=a['id'],m=round(q[1]),date=str(q[4])[:16],sun=round(q[5]),turn=round(q[2]),pano=q[3]))
json.dump(rows,open(S/'rows.json','w'),indent=1)
