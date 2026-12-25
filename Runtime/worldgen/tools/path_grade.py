import sys,json;sys.path[:0]=['Runtime/worldgen','World']
import wg_state,geo,numpy as np
from shapely.geometry import Point,LineString
from shapely.strtree import STRtree
G,K=wg_state.load('miami')
L=np.array(json.load(open('Runtime/director/paths/miami.json'))['line']); xy=np.c_[L[:,0],-L[:,2]]
br=STRtree([l.poly for l in G.bridges]); z=[]
on=[]
for p in xy:
    q=br.query(Point(p),predicate='within')
    if len(q): l=G.bridges[q[0]]; z.append(float(np.interp(LineString(l.p).project(Point(p)),l.s,l.z))); on.append(l)
    else: z.append(float(G.H(p))); on.append(None)
z=np.array(z); s=np.arange(len(z))*5; g=np.array([(z[min(i+4,len(z)-1)]-z[max(i-4,0)])/40 for i in range(len(z))])
raw=geo._sample(G.P.terrain[0],xy)
i=0
while i<len(g):
    if abs(g[i])>.045:
        j=i
        while j<len(g) and abs(g[j])>.03: j+=1
        k=i+int(np.argmax(abs(g[i:j]))); print(s[i],s[j-1],xy[k].round(),'grade %.0f%%'%(100*g[k]),'z',z[i:j].min().round(1),z[i:j].max().round(1),'raw',raw[i:j].min().round(1),raw[i:j].max().round(1),{(o.name,o.id) for o in on[max(0,i-4):j+4] if o})
        i=j
    i+=1
