import sys,json;sys.path[:0]=['Runtime/worldgen','World']
import wg_state,geo,numpy as np
from shapely.geometry import Point,LineString
from shapely.strtree import STRtree
G,K=wg_state.load('miami')
L=np.array(json.load(open('Runtime/director/paths/miami.json'))['line']); xy=np.c_[L[:,0],-L[:,2]]
br=STRtree([l.poly for l in G.bridges]); z=[]
on=[]
prev=None
for p in xy:                                              # of the ground and all decks here, the one that continues the drive: not the flyover above it
    c=[(float(G.H(p)),None)]+[(float(np.interp(LineString(G.bridges[i].p).project(Point(p)),G.bridges[i].s,G.bridges[i].z)),G.bridges[i]) for i in br.query(Point(p),predicate='within')]
    if prev is None: prev=c[0][0]
    d=[q for q in c if q[1] is not None and abs(q[0]-prev)<1.2] or [min(c,key=lambda q:abs(q[0]-prev))]
    q=min(d,key=lambda q:abs(q[0]-prev)); z.append(q[0]); on.append(q[1]); prev=q[0]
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
