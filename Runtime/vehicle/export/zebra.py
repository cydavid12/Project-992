"""How the panels of an exported car mirror, without a graphics card (numpy, half a minute; use when the machine is full).
python3 zebra.py car_L1.glb out.png [haunch|chase|lid]            stripes by the direction in which the paint mirrors: torn stripes are torn reflections
python3 zebra.py old.glb new.glb out.png [haunch|chase|lid]       what the lacquer of both mirrors in a street of blocks, one above the other"""
import json,struct,numpy as np,sys
from PIL import Image
def glb(p):
    b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); o=28+n
    def acc(i):
        a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; t={5126:'<f4',5125:'<u4',5121:'u1',5123:'<u2'}[a['componentType']]; k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
        return np.frombuffer(b,t,a['count']*k,o+v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k)
    return j,acc
def world(j):
    M={}
    def go(i,P):
        n=j['nodes'][i]; m=np.eye(4)
        if 'matrix' in n: m=np.array(n['matrix']).reshape(4,4).T
        M[i]=P@m
        for c in n.get('children',[]): go(c,M[i])
    for r in j['scenes'][0]['nodes']: go(r,np.eye(4))
    return M
def paint(p):
    j,acc=glb(p); M=world(j); out=[]
    for i,n in enumerate(j['nodes']):
        if 'mesh' not in n: continue
        for q in j['meshes'][n['mesh']]['primitives']:
            name=j['materials'][q['material']]['name']
            if not name.startswith(('paint',)) : continue
            m=M[i]; V=acc(q['attributes']['POSITION']); N=acc(q['attributes']['NORMAL']); F=acc(q['indices']).reshape(-1,3)
            out.append((V@m[:3,:3].T+m[:3,3],N@m[:3,:3].T,F.astype(int)))
    b=0;Vs=[];Ns=[];Fs=[]
    for v,n,f in out: Vs.append(v);Ns.append(n);Fs.append(f+b);b+=len(v)
    return np.concatenate(Vs),np.concatenate(Ns),np.concatenate(Fs)
def gbuf(V,N,F,eye,at,fov,W=960,H=540):
    f=at-eye; f/=np.linalg.norm(f); r=np.cross(f,[0,1,0]); r/=np.linalg.norm(r); u=np.cross(r,f)
    d=V-eye; z=d@f; k=(W/2)/np.tan(np.radians(fov)/2); x=W/2+k*(d@r)/z; y=H/2-k*(d@u)/z
    Z=np.full((H,W),1e9); G=np.zeros((H,W,3)); P=np.zeros((H,W,3)); T=np.full((H,W),-1)
    X=x[F];Y=y[F]; keep=(z[F].min(1)>.1)&(X.max(1)>0)&(X.min(1)<W)&(Y.max(1)>0)&(Y.min(1)<H)
    ar=(X[:,1]-X[:,0])*(Y[:,2]-Y[:,0])-(X[:,2]-X[:,0])*(Y[:,1]-Y[:,0]); s=np.sign(np.median(ar[keep & (((N[F[:,0]])*(eye-V[F[:,0]])).sum(1)>0)])); keep&=ar*s>1e-6
    for t in np.nonzero(keep)[0]:
        X3,Y3=X[t],Y[t]; x0,x1=max(int(X3.min()),0),min(int(X3.max())+1,W-1); y0,y1=max(int(Y3.min()),0),min(int(Y3.max())+1,H-1)
        if x1<x0 or y1<y0: continue
        gx,gy=np.meshgrid(np.arange(x0,x1+1)+.5,np.arange(y0,y1+1)+.5)
        w0=((X3[1]-gx)*(Y3[2]-gy)-(X3[2]-gx)*(Y3[1]-gy))/ar[t]; w1=((X3[2]-gx)*(Y3[0]-gy)-(X3[0]-gx)*(Y3[2]-gy))/ar[t]; w2=1-w0-w1
        m=(w0>=0)&(w1>=0)&(w2>=0)
        if not m.any(): continue
        i=F[t]; iz=w0/z[i[0]]+w1/z[i[1]]+w2/z[i[2]]; zz=1/iz; m&=zz<Z[y0:y1+1,x0:x1+1]
        if not m.any(): continue
        b=np.stack([w0/z[i[0]],w1/z[i[1]],w2/z[i[2]]],-1)*zz[...,None]
        yy,xx=np.nonzero(m); Z[y0+yy,x0+xx]=zz[m]; G[y0+yy,x0+xx]=b[m]@N[i]; P[y0+yy,x0+xx]=b[m]@V[i]; T[y0+yy,x0+xx]=t
    n=np.linalg.norm(G,axis=2,keepdims=True); return Z<1e8,P,G/np.maximum(n,1e-9),T
CAM={"haunch":((1.7,1.5,4.2),(0.8,0.75,1.3),30.),"chase":((0,1.75,6.6),(0,.95,-3.),54.),"lid":((.35,1.5,3.9),(.1,.8,1.8),34.)}
def shot(p,cam,**k):
    V,N,F=paint(p); e,a,f=CAM[cam]; return (*gbuf(V,N,F,np.array(e,float),np.array(a,float),f,**k),np.array(e,float))
rng=np.random.default_rng(4); ZB=np.cumsum(rng.uniform(9,20,60))-300; H=rng.uniform(6,20,(2,61)); COL=rng.uniform(.25,.85,(2,61,3))
def env(P,R):
    x,y,z=P.T; a,b,c=np.where(np.abs(R)<1e-6,1e-6,R).T; n=len(P)
    s=np.clip(b,0,1)[:,None]; out=np.array([.95,1.02,1.1])*(1-s)+np.array([.25,.42,.75])*s
    tg=np.where(b<0,-y/b,1e9); tw=np.where(a>0,(12-x)/a,(-12-x)/a); gx,gz=x+a*tg,z+c*tg
    g=np.where(np.abs(gx)<6.5,.22,.5); g=np.where((np.abs(gx+1.75)<.08)&((gz%9)<3),.9,g)
    wy,wz=y+b*tw,z+c*tw; k=np.searchsorted(ZB,wz).clip(0,60); sd=(a>0).astype(int); hit=(wy>0)&(wy<H[sd,k])&(tw<tg)
    win=((wz/3.2)%1>.2)&((wz/3.2)%1<.8)&((wy/3.4)%1>.28)&((wy/3.4)%1<.84); w=COL[sd,k]*(1-.85*win[:,None])*np.where(sd,1.,.45)[:,None]
    out=np.where((tg<tw)[:,None]&(b<0)[:,None],g[:,None],out); return np.where(hit[:,None],w,out)
def look(glb,cam,W,H_,box):
    m,P,N,T,e=shot(glb,cam,W=W,H=H_); x0,y0,x1,y1=box; m,P,N=[q[y0:y1,x0:x1] for q in (m,P,N)]; out=np.full(m.shape+(3,),.05); p,n=P[m],N[m]; v=p-e; v/=np.linalg.norm(v,axis=1)[:,None]
    f=np.clip(-(v*n).sum(1),0,1); r=v+2*f[:,None]*n; F=(.04+.96*(1-f)**5)*.9
    soft=lambda k,n_:sum(env(p,(lambda q:q/np.linalg.norm(q,axis=1)[:,None])(r+k*rng.normal(size=(1,3)))) for _ in range(n_))/n_
    c=soft(.012,12); b=soft(.3,48)*np.array([.52,.57,.62]); col=b*(1-F[:,None])+c*F[:,None]; out[m]=col; q=out.copy(); q[m]=c; return out,q
if __name__=="__main__":
    f=[x for x in sys.argv[1:] if x.endswith('.glb')]; out=sys.argv[1+len(f)]; cam=(sys.argv[2+len(f):] or ['haunch'])[0]
    if len(f)==1:
        m,P,N,T,e=shot(f[0],cam); v=P-e; v/=np.maximum(np.linalg.norm(v,axis=2,keepdims=True),1e-9); r=v-2*(v*N).sum(2,keepdims=True)*N
        z=np.abs((r[...,1]*14)%1*2-1); Image.fromarray(np.where(m,40+200*np.clip((z-.45)/.1,0,1),0).astype('u1')).save(out)
    else:
        g=lambda x:(np.clip(x,0,1)**(1/2.2)*255).astype('u1'); Image.fromarray(np.concatenate([g(look(q,cam,1440,810,(0,0,1440,810))[1]) for q in f])).save(out)
