"""Which probe pictures make the lacquer mirror the passing street? Worked out in numpy with the car's real panels and a street of blocks, no graphics card.
python3 Runtime/light/test/mirror_plan.py cache/runtime/vehicle/car_L1.glb
today: a picture every 30 m, 4 m up, box 64 m wide; chain: the same with a box as wide as the street; car N m: a picture of the car's own every N m, 1 m up, box exactly between the houses.
Error: share of white. Movement: does the reflection change from place to place as the true one does (1 = exactly)?"""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','vehicle','export'))
import numpy as np, zebra as lab
mirror=lab
m,P,N,T,e=lab.shot(sys.argv[1],'chase',W=1470,H=919); P=P[m];N=N[m]; i=np.random.default_rng(1).choice(len(P),9000,replace=False); P=P[i];N=N[i]
v=P-e; v/=np.linalg.norm(v,axis=1)[:,None]; f=np.clip(-(v*N).sum(1),0,1); R=v+2*f[:,None]*N; F=.04+.96*(1-f)**5; J=np.random.default_rng(2).normal(size=(10,1,3))*.02
un=lambda q:q/np.linalg.norm(q,axis=1)[:,None]
soft=lambda p,r:sum(mirror.env(p,un(r+j)) for j in J)/len(J)
def probe(p,r,c,lo,hi):      # c centre of the picture, box lo..hi (world)
    r=un(r); t=np.where(r>0,(hi-p)/np.where(np.abs(r)<1e-6,1e-6,r),(lo-p)/np.where(np.abs(r)<1e-6,1e-6,r)).min(1); return soft(np.tile(c,(len(p),1)),un(p+r*t[:,None]-c))
S=np.arange(0,30,2.); D={k:[] for k in ('today','chain','car 9 m','car 14 m','car 30 m')}; im={k:[] for k in (*D,'truth')}
def chain(p,r,s,half,up):
    acc=0;a=0
    for k in (0,1):      # stations at z=0 and z=-30, car drives to -s; box half length 27, blend 9
        z=-30.*k; c=np.array([0,4.,z]); b=np.clip((27-np.abs(p[:,2]-z))/9,0,1)**2; w=np.minimum(b,1-a)[:,None]; acc=acc+w*probe(p,r,c,np.array([-half,4-up[0],z-27]),np.array([half,4+up[1],z+27])); a=a+w[:,0]
    return acc/np.maximum(a,1e-3)[:,None]
for s in S:
    p=P-np.array([0,0,s]); t=soft(p,R); im['truth'].append(t)
    im['today'].append(chain(p,R,s,32.,(55,55))); im['chain'].append(chain(p,R,s,20.,(24,60)))
    for st in (9,14,30):
        z=-(np.round(s/st)*st); im['car %d m'%st].append(probe(p,R,np.array([0,1.,z]),np.array([-12.,-.4,z-130]),np.array([12.,16,z+75])))
for k in D:
    q=np.array(im[k]); t=np.array(im['truth']); w=F[None,:,None]
    d=np.sqrt((((q-t)*w)**2).mean()); mo=np.corrcoef((np.diff(q,axis=0)).ravel(),np.diff(t,axis=0).ravel())[0,1]; print('%-9s error of the lacquer %.4f (its own light %.4f)  whole reflection %.3f  movement like the truth %.2f'%(k,d,np.sqrt(((t*w)**2).mean()),np.sqrt(((q-t)**2).mean()),mo))
