import collections,json,os,numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
D=os.path.dirname(__file__); vertices=[];objects={};name=None
for l in open(D+'/Caceres.obj'):
 s=l.split()
 if not s:continue
 if s[0]=='o':name=s[1];assert name not in objects;objects[name]=[]
 elif s[0]=='v':vertices.append(tuple(map(float,s[1:4])))
 elif s[0]=='f':objects[name].append([int(x)-1 for x in s[1:]])
v=np.asarray(vertices);bad=[];degenerate=[];n=0;tops=[]
for name,faces in objects.items():
 if name=='Terreno':continue
 n+=1;edges=collections.Counter();orient=collections.Counter()
 for f in faces:
  q=v[f];a=np.cross(q[1]-q[0],q[2]-q[0]);
  if np.linalg.norm(a)<1e-10:degenerate.append(name)
  if name.startswith('Edificio') and len(f)==3 and a[2]>1e-9:tops.append(Polygon(q[:,:2]))
  for x,y in zip(f,f[1:]+f[:1]):
   k=tuple(sorted((x,y)));edges[k]+=1;orient[k]+=1 if x<y else -1
 if any(c!=2 for c in edges.values()) or any(orient.values()):bad.append(name)
area=unary_union(tops).area
r={'solid_objects':n,'building_objects':sum(k.startswith('Edificio') for k in objects),'wall_objects':sum(k.startswith('Muralla') for k in objects),'nonmanifold_edge_objects':bad,'objects_with_degenerate_faces':len(set(degenerate)),'actual_projected_roof_area_m2':area};print(r);json.dump(r,open(D+'/validation.json','w'),indent=2)
