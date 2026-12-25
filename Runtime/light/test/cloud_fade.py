"""Largest change between consecutive pictures of clouds.gd mode=fade against the typical one, so a jump at the change of maps shows. python3 cloud_fade.py PREFIX [rows of sky]"""
import sys,glob,numpy as np
from PIL import Image
F=sorted(glob.glob(sys.argv[1]+'_[0-9][0-9][0-9].png')); A=np.stack([np.asarray(Image.open(f).convert('L'),np.float32)[:int(sys.argv[2]) if len(sys.argv)>2 else 520] for f in F])
D=np.abs(np.diff(A,axis=0)); m=D.mean((1,2)); p=np.percentile(D,99.9,(1,2)); s=slice(1,None)
print(len(F),'frames; mean change per frame: median %.3f largest %.3f at %d (x%.2f); 99.9%% pixel: median %.1f largest %.1f at %d; largest single pixel %.0f'%(np.median(m),m.max(),m.argmax(),m.max()/np.median(m),np.median(p),p.max(),p.argmax(),D.max()))
d=np.diff(A,axis=0); b=np.where(d[1:]*d[:-1]<0,np.minimum(abs(d[1:]),abs(d[:-1])),0); print('jump and return >3 levels: %.4f %%'%(100*(b>3).mean()))
print('by phase of 8:',np.array([m[i:i+8].mean() for i in range(0,len(m)-7,8)]).round(3))
