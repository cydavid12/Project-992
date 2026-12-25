import json,os,numpy as np
from streetmesh import *
M=json.load(open('furniture.json')); items={}; x=0; row=0; order=[n for n in M if not n.startswith(('billboard','gantry'))]
rows=[[]]; w=0
for n in sorted(order,key=lambda n:-M[n]['max'][2]):
    m=M[n]; W=m['max'][0]-m['min'][0]+.9
    if w+W>34: rows.append([]); w=0
    rows[-1].append((n,w-m['min'][0]+.4)); w+=W
for r,L in enumerate(rows):
    for i,(n,x) in enumerate(L): items.setdefault(n,[]).append([ -(x-17),0,r*60.,180,1,[0,.25,.5][i%3],i*.13%1,0,.4,0,0])
json.dump(dict(items=items),open('../../cache/streets/demo/cat.json','w')); print(len(rows),[max(M[n]['max'][2] for n,_ in L) for L in rows]); [print(r,[n for n,_ in L]) for r,L in enumerate(rows)]
