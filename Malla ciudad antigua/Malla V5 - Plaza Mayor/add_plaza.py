import os,pickle,numpy as np,shapely,collections,json,shutil
from shapely.geometry import Polygon,LineString
from shapely.ops import polygonize,split
from shapely.strtree import STRtree
from scipy.spatial import Delaunay,cKDTree
from scipy.interpolate import LinearNDInterpolator
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
D=os.path.dirname(__file__); S=D+'/../Malla V2 - base urbana'; V=D+'/../Malla V4 - muralla'
L=pickle.load(open(S+'/layers.pkl','rb'));M=pickle.load(open(V+'/meshes.pkl','rb'))
terrain=M[0][1]; tree=cKDTree(terrain[:,:2]); interp=LinearNDInterpolator(Delaunay(terrain[:,:2]),terrain[:,2])
def height(q):
 z=interp(q); bad=~np.isfinite(z);z[bad]=terrain[tree.query(q[bad])[1],2];return z
def parts(p):
 if p.geom_type=='Polygon':yield p
 elif hasattr(p,'geoms'):
  for x in p.geoms:yield from parts(x)
def footprint(a):return shapely.make_valid(Polygon(a[:,:2]))
# First row only; cap depth behind the surveyed square-facing boundary.
fronts={505:LineString([(-109,97),(-77,125),(-58,145),(-42,161),(-23,183)]),25:LineString([(-39,205),(-17,191),(-1,207),(17,226)])}
existing=[]
for name,v,f,mat in M:
 if mat not in ('Edificio','Singular'):continue
 for face in f:
  if len(face)==3:
   t=Polygon(v[face,:2]);
   if t.is_valid and t.area>1e-8:existing.append(t)
occupied=shapely.union_all(existing,grid_size=.005)
courts=[]
for k in ['Patio','Patio edicio singular']:
 for a in L['urban',k]:
  if len(a)>3 and np.linalg.norm(a[0,:2]-a[-1,:2])<.25:courts.extend(parts(footprint(a)))
court=shapely.union_all(courts,grid_size=.005)
med=[LineString(a[:,:2]) for a in L['urban','Medianería'] if len(a)>1]; mt=STRtree(med)
roof=np.vstack([a for k in ['Edificio singular','Edificio privado','Medianería'] for a in L['urban',k]]);rt=cKDTree(roof[:,:2]); added=[]
def solid(p,z,name):
 p=shapely.orient_polygons(p,exterior_cw=False);lookup={};pts=[];tris=[]
 def idx(q):
  q=tuple(q[:2]);
  if q not in lookup:lookup[q]=len(pts);pts.append(q)
  return lookup[q]
 for t in shapely.constrained_delaunay_triangles(p).geoms:
  t=shapely.orient_polygons(t,exterior_cw=False);tris.append([idx(q) for q in list(t.exterior.coords)[:-1]])
 if not tris:return False
 q=np.array(pts);n=len(q);base=height(q)-.15;top=np.maximum(z,base+2)
 edges=collections.Counter();dr={};faces=[]
 for f in tris:
  for a,b in zip(f,f[1:]+f[:1]):e=tuple(sorted((a,b)));edges[e]+=1;dr[e]=(a,b)
 for e,c in edges.items():
  if c==1:a,b=dr[e];faces.append([a,b,b+n,a+n])
 for f in tris:faces.extend([f[::-1],[i+n for i in f]])
 check=collections.Counter(tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1]));
 if not all(c==2 for c in check.values()):return False
 v=np.vstack([np.column_stack([q,base]),np.column_stack([q,top])]);M.append((name,v,faces,'Edificio'));return True
for i,front in fronts.items():
 a=L['urban','Edificio privado'][i];p=footprint(a).difference(court).difference(occupied);p=shapely.set_precision(p.intersection(front.buffer(23,cap_style=2)),.005)
 for block in parts(p):
  lines=[]
  for j in mt.query(block):
   q=np.array(med[j].coords); 
   for e,b in [(0,1),(-1,-2)]:
    v=q[e]-q[b];d=np.linalg.norm(v)
    if d:q[e]+=v/d*.35
   lines.append(LineString(q).intersection(block))
  candidates=[x for x in polygonize(shapely.union_all([block.boundary,*lines],grid_size=.005)) if block.covers(x.representative_point()) and x.area>.03]
  if not candidates or abs(sum(x.area for x in candidates)-block.area)>.05:candidates=[block]
  # A long unsplit facade is not a single house. Subdivide only remaining oversized cells with provisional cross sections.
  refined=[]
  for c in candidates:
   if i!=505 or c.area<320:refined.append(c);continue
   a0=np.array(front.coords[0]);d0=np.array(front.coords[-1])-a0;d0=d0/np.linalg.norm(d0);normal=np.array([-d0[1],d0[0]]);pieces=[c]
   for dist in np.arange(8,125,8):
    pt=a0+dist*d0;cut=LineString([pt-80*normal,pt+80*normal]);pieces=[r for q0 in pieces for r in parts(split(q0,cut))]
   refined.extend(pieces)
  for c in refined:
   if c.area<.03:continue
   q=np.array(c.exterior.coords[:-1]);d,j=rt.query(q);b=height(q);z=roof[j,2];good=(d<1.2)&(z-b>2)&(z-b<35);zt=float(np.median(z[good])) if good.any() else float(np.median(a[:,2]));
   if zt<max(b)+2 or zt>max(b)+35:zt=float(max(b)+7)
   for tol in [0,.005,.02,.05,.1]:
    cp=c if tol==0 else c.simplify(tol,preserve_topology=True)
    if solid(cp,zt,'Edificio_PlazaMayor_%03d'%(len(added)+1)):
     added.append(cp);break
   else:print('FAILED',c.area)
print('added',len(added),sum(p.area for p in added));pickle.dump(M,open(D+'/meshes.pkl','wb'))
with open(D+'/Caceres.obj','w') as o:
 o.write('mtllib Caceres.mtl\n');off=0
 for name,v,f,mat in M:
  o.write(f'o {name}\nusemtl {mat}\n');o.writelines('v %.8f %.8f %.8f\n'%tuple(a) for a in v);o.writelines('f '+' '.join(str(off+i+1) for i in a)+'\n' for a in f);off+=len(v)
for fn in ['Caceres.mtl','render.py','wall_stats.json','wall_plan.png']:shutil.copy(V+'/'+fn,D+'/'+fn)
s=open(V+'/crear_blend.py').read().replace('v4.blend','v5.blend');open(D+'/crear_blend.py','w').write(s)
fig,ax=plt.subplots(figsize=(10,10))
for k in ['Edificio singular','Edificio privado']:
 for a in L['urban',k]:ax.plot(*a[:,:2].T,color='#b5b5b5',lw=.45)
for p in parts(occupied):ax.fill(*p.exterior.xy,color='#c4a780');
for p in added:ax.fill(*p.exterior.xy,color='#c77c38',edgecolor='#71451c',lw=.4)
for a in L['urban','Muralla']:ax.plot(*a[:,:2].T,color='#174ba5',lw=1)
ax.set(xlim=(-160,125),ylim=(55,280),aspect='equal',title='Plaza Mayor | added frontage (orange)',xlabel='Local east (m)',ylabel='Local north (m)');fig.savefig(D+'/plaza_plan.png',dpi=180,bbox_inches='tight');plt.close(fig)
json.dump({'added_building_solids':len(added),'added_area_m2':sum(p.area for p in added),'frontage_depth_limit_m':23,'note':'2012 survey outlines, manually selected frontage, rear cut approximate; oversized western cells provisionally divided into 8 m frontage bays; V4 unchanged.'},open(D+'/plaza_stats.json','w'),indent=2)
