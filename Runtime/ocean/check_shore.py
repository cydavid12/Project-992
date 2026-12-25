import sys; sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..', 'World'))
import numpy as np, water_ocean_shore as S
ny,nx=60,80
y,x=np.mgrid[:ny,:nx]; zb=np.where(x>50,(x-50)*.3-1.0,-5.0); zb=np.maximum(zb,12-1.5*np.hypot(x-25,y-30)).astype('f4')
h=np.maximum(-zb,0); f=lambda *k:np.zeros(k+(ny,nx),'f4')
def rhs(h,P,Q):
    a,b,c,u,v=f(),f(),f(),f(),f(); S._rhs(h,P,Q,zb,1.0,True,a,b,c,u,v,np.zeros((4,ny+1,nx),'f4')); return a,b,c
a,b,c=rhs(h,f(),f()); print('lake at rest',abs(a).max(),abs(b).max(),abs(c).max(), 'dry cells changing',abs(a[h==0]).max())
r=np.random.default_rng(0); hh=np.where(h>0,h+r.random(h.shape).astype('f4')*.5,0).astype('f4'); P=(hh*r.normal(size=h.shape)).astype('f4');Q=(hh*r.normal(size=h.shape)).astype('f4')
a,b,c=rhs(hh,P,Q); print('mass sum',a.sum(),'dry neighbours',a[h==0].max(), 'far dry',abs(a[(h==0)&(zb>3)]).max())
# free run: slosh
P[:]=0;Q[:]=0;hh=np.where(h>0,h+.8*np.sin(x/6),0).astype('f4'); m0=hh.sum()
for n in range(800):
    a=rhs(hh,P,Q); h1=np.maximum(hh+.05*a[0],0);w=h1>S.DRY; P1=(P+.05*a[1])*w;Q1=(Q+.05*a[2])*w; d=rhs(h1,P1,Q1); hh=np.maximum(hh+.025*(a[0]+d[0]),0);w=hh>S.DRY;P=((P+.025*(a[1]+d[1]))*w).astype('f4');Q=((Q+.025*(a[2]+d[2]))*w).astype('f4');hh=hh.astype('f4')
    if n%200==199: print(n,'mass ratio',hh.sum()/m0,'highest wet',(zb+hh)[hh>.02].max())
