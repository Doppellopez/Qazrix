import re,glob,collections,pickle,numpy as np,sys,os
D=os.path.dirname(__file__)
source=sys.argv[1] if len(sys.argv)>1 else D
from ezdxf.math import OCS
def entities(f):
 data=open(f,'rb').read(); data=data[data.index(b'ENTITIES')-10:]; chunks=re.split(rb'(?m)^  0\r?\n',data)
 prev=None
 for e in chunks:
  l=e.splitlines(); t=l[0] if l else b''
  if t not in (b'POLYLINE',b'VERTEX',b'SEQEND',b'LWPOLYLINE',b'LINE',b'POINT',b'INSERT'): continue
  pairs=list(zip(l[1::2],l[2::2])); d=dict(pairs); layer=d.get(b'  8',b'').decode('latin1');
  if t==b'POLYLINE': prev=[layer,[],int(d.get(b' 70',b'0'))&1]; continue
  if t==b'SEQEND':
   if prev and prev[1]: yield prev
   prev=None; continue
  if t==b'VERTEX':
   if prev is not None: prev[1].append(tuple(float(d.get(k,b'0')) for k in (b' 10',b' 20',b' 30')))
   continue
  if not (layer.startswith(('Curva','Punto cota','Edificio','Medianer','Patio','Limatesa','Bordillo','Muralla','Talud','Desmonte','Terrapl'))): continue
  if t==b'LWPOLYLINE':
   z=float(d.get(b' 38',b'0')); xs=[float(v) for k,v in pairs if k==b' 10']; ys=[float(v) for k,v in pairs if k==b' 20']; p=list(zip(xs,ys,[z]*len(xs))); normal=tuple(float(d.get(k,default)) for k,default in [(b'210',b'0'),(b'220',b'0'),(b'230',b'1')]);
   if normal!=(0,0,1):
    ocs=OCS(normal); p=[tuple(ocs.to_wcs(v)) for v in p]
  else:
   p=[tuple(float(d.get(k,b'0')) for k in (b' 10',b' 20',b' 30'))];
   if t==b'LINE': p.append(tuple(float(d.get(k,b'0')) for k in (b' 11',b' 21',b' 31')))
  if p: yield layer,p,int(d.get(b' 70',b'0'))&1 if t==b'LWPOLYLINE' else 0


O=np.array([726100,4372630,400.]); R=650
layers=collections.defaultdict(list)
for f in glob.glob(os.path.join(source,'*.dxf')):
 for layer,p,closed in entities(f):
  a=np.asarray(p)-O
  if not np.any((abs(a[:,0])<R)&(abs(a[:,1])<R)):continue
  if np.any(abs(a[:,2])>150):continue
  if closed and len(a)>1 and np.linalg.norm(a[0]-a[-1])>.001:a=np.vstack([a,a[0]])
  layers[('relief' if 'relieve' in f else 'urban',layer)].append(a)
 print(f, 'done',flush=True)
pickle.dump(dict(layers),open(os.path.join(D,'layers.pkl'),'wb'))
for k,v in layers.items(): print(k,len(v),sum(map(len,v)),flush=True)
