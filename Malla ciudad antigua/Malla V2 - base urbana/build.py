import pickle,numpy as np, shapely, json, collections, os
from shapely.geometry import Polygon,LineString,Point,box
from shapely.ops import unary_union,polygonize,snap
from shapely.strtree import STRtree
from scipy.spatial import Delaunay,cKDTree
from scipy.interpolate import LinearNDInterpolator
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection,PatchCollection
from matplotlib.patches import Polygon as Patch
D=os.path.dirname(__file__); L=pickle.load(open(D+'/layers.pkl','rb'))
# Local coordinates traced against the surveyed wall and historical landmarks.
mask=Polygon([(-125,-145),(-105,-80),(-80,-10),(-95,25),(-123,72),(-89,113),(-50,139),(-30,180),(8,217),(40,256),(102,259),(160,220),(190,180),(248,125),(242,76),(218,20),(225,-50),(211,-110),(184,-148),(157,-177),(95,-203),(15,-186),(-53,-172)])
# Main square west and selected historic frontage, not whole modern blocks.
extra=Polygon([(-118,45),(-105,88),(-50,150),(-22,183),(12,171),(-15,124),(-55,67),(-90,38)])
mask=mask.union(extra)
# Terrain derived from relief and street kerbs. Deduplicate XY; preserve actual elevations.
G=np.vstack([a for (src,k),v in L.items() if src=='relief' or k=='Bordillo' for a in v]); G=G[(np.abs(G[:,:2])<630).all(axis=1)]
_,idx=np.unique(np.round(G[:,:2],2),axis=0,return_index=True); G=G[idx]; gt=cKDTree(G[:,:2]); interp=LinearNDInterpolator(Delaunay(G[:,:2]),G[:,2]);
def height(xy):
 xy=np.atleast_2d(xy); z=np.asarray(interp(xy)); bad=~np.isfinite(z); z[bad]=G[gt.query(xy[bad])[1],2]; return z
R=550; g=G[(np.abs(G[:,:2])<R).all(axis=1)]; s=np.linspace(-R,R,221); bd=np.unique(np.vstack([np.column_stack([s,np.full_like(s,k)]) for k in [-R,R]]+[np.column_stack([np.full_like(s,k),s]) for k in [-R,R]]),axis=0); g=np.vstack([g,np.column_stack([bd,height(bd)])]); tri=Delaunay(g[:,:2]).simplices

def parts(p):
 if p.geom_type=='Polygon': yield p
 elif hasattr(p,'geoms'):
  for x in p.geoms:yield from parts(x)
def polys(layer):
 for a in L.get(('urban',layer),[]):
  if len(a)<4 or np.linalg.norm(a[0,:2]-a[-1,:2])>.25:continue
  for p in parts(shapely.make_valid(Polygon(a[:,:2]))):
   if p.area>.3:yield p,a
courts=[p for k in ['Patio','Patio edicio singular'] for p,a in polys(k)]; court=unary_union(courts)
# use whole building outline, but limit selection to historical area; no clipping through buildings
outlines=[]; occupied=Polygon()
for k in ['Edificio singular','Edificio privado']:
 for p,a in polys(k):
  if not mask.covers(p.representative_point()) or p.intersection(mask).area/p.area<.55:continue
  for q in parts(shapely.set_precision(p.difference(court).difference(occupied),.005)):
   if q.area>.5:outlines.append((q,a,k));occupied=occupied.union(q)
print('outlines',len(outlines),'area',occupied.area,flush=True)
# Internal boundaries, snap endpoints to exterior or other lines using precision grid and extension.
med=L['urban','Medianería']; mlines=[LineString(a[:,:2]) for a in med if len(a)>1 and LineString(a[:,:2]).length>.05]; mt=STRtree(mlines)
roofdata=np.vstack([a for k in ['Edificio singular','Edificio privado','Medianería','Patio','Patio edicio singular'] for a in L['urban',k]]); rt=cKDTree(roofdata[:,:2]);
# Use surveyed roof elevations along boundaries, robust median per cell. Do not drop footprints if elevation estimate unreliable.
def roof_height(p,a):
 q=np.array(p.exterior.coords[:-1]); d,i=rt.query(q); z=roofdata[i,2]; b=height(q); good=(d<1.0)&(z-b>1.5)&(z-b<45); fallback=np.median(a[:,2]);
 if good.any(): z0=float(np.median(z[good])); source='survey'
 else:z0=float(fallback); source='outline'
 base=float(np.max(b));
 if z0<base+2 or z0>base+45:z0=float(np.median(b)+6);source='estimated'
 return max(z0,base+2),source
cells=[]; splits=0
for p,a,k in outlines:
 # exact outline remains authoritative, interior lines are used only if they partition it.
 lines=[]
 for j in mt.query(p):
  line=mlines[j]; q=np.asarray(line.coords); 
  # extend ends by up to 25cm to join minor survey gaps
  if len(q)>1:
   q=q.copy()
   for i,n in [(0,1),(-1,-2)]:
    v=q[i]-q[n]; d=np.linalg.norm(v)
    if d>0:q[i]+=v/d*.25
  lines.append(LineString(q).intersection(p))
 try:
  net=shapely.union_all([p.boundary,*lines],grid_size=.005); candidates=[x for x in polygonize(net) if p.covers(x.representative_point()) and x.area>.05]
  # Keep the entire footprint even if subdivision fails. Reject tiny or non-covering fragments.
  if len(candidates)>1 and abs(sum(x.area for x in candidates)-p.area)<max(.04,p.area*2e-4):
   pieces=candidates; splits+=1
  else:pieces=[p]
 except Exception:pieces=[p]
 for q in pieces:
  if q.area<.05:continue
  z,source=roof_height(q,a);cells.append((q,z,k,source))
print('cells',len(cells),'split outlines',splits,'coverage',sum(p.area for p,*_ in cells)/occupied.area,flush=True)
# Indexed, closed triangulated solids, with same vertex indices for side and cap faces.
# Constrained Delaunay triangulation guarantees coverage even for concave polygons and holes.
obj=open(D+'/Caceres.obj','w'); obj.write('mtllib Caceres.mtl\n'); offset=0; meshes=[]; stats=collections.Counter();
def mesh(name,v,faces,mat):
 global offset
 obj.write(f'o {name}\nusemtl {mat}\n');obj.writelines('v %.8f %.8f %.8f\n'%tuple(x) for x in v);obj.writelines('f '+' '.join(str(offset+int(i)+1) for i in f)+'\n' for f in faces);offset+=len(v)
 meshes.append((name,np.array(v),[list(f) for f in faces],mat))
mesh('Terreno',g,tri,'Terreno')
def solid(p,z,name,mat):
 p=shapely.orient_polygons(p,exterior_cw=False); xy=[]; lookup={}; faces=[]
 def idx(q):
  q=tuple(map(float,q[:2]));
  if q not in lookup:lookup[q]=len(xy);xy.append(q)
  return lookup[q]
 triangles=[]
 for t in shapely.constrained_delaunay_triangles(p).geoms:
  if t.area==0:continue
  t=shapely.orient_polygons(t,exterior_cw=False); triangles.append([idx(q) for q in list(t.exterior.coords)[:-1]])
 if not triangles:return False
 n=len(xy); xy=np.array(xy); base=height(xy)-.15; top=np.full(n,z); top=np.maximum(top,base+.5)
 # side edges are exactly the boundary of cap triangulation, including holes
 edges=collections.Counter(); directed={}
 for f in triangles:
  for u,v in zip(f,f[1:]+f[:1]):
   e=tuple(sorted((u,v)));edges[e]+=1;directed[e]=(u,v)
 for e,c in edges.items():
  if c==1:
   u,v=directed[e];faces.append([u,v,v+n,u+n])
 for f in triangles:faces.extend([f[::-1],[i+n for i in f]])
 check=collections.Counter(); balance=collections.Counter()
 for f in faces:
  for u,v in zip(f,f[1:]+f[:1]):
   e=tuple(sorted((u,v)));check[e]+=1;balance[e]+=1 if u<v else -1
 if any(c!=2 for c in check.values()) or any(balance.values()):return False
 mesh(name,np.vstack([np.column_stack([xy,base]),np.column_stack([xy,top])]),faces,mat);return True
accepted=[]
for i,(p,z,k,source) in enumerate(cells):
 try:
  ok=solid(p,z,f'Edificio_{i+1:04d}','Singular' if k=='Edificio singular' else 'Edificio')
  if not ok:
   repaired=shapely.set_precision(p,.001); repaired=list(parts(repaired)); ok=bool(repaired)
   for j,r in enumerate(repaired):
    if not solid(r,z,f'Edificio_{i+1:04d}_{j}','Singular' if k=='Edificio singular' else 'Edificio'):ok=False
 except Exception as e: print('failed',i,e,flush=True);ok=False
 if not ok:
  for tol in [.01,.03,.1,.2,.3]:
   repaired=list(parts(shapely.set_precision(p,tol)))
   if len(repaired)==1 and solid(repaired[0],z,f'Edificio_{i+1:04d}_repair','Singular' if k=='Edificio singular' else 'Edificio'):
    ok=True;break
 if not ok:
  for tol in [.005,.02,.05,.1,.2]:
   r=p.simplify(tol,preserve_topology=True)
   if solid(r,z,f'Edificio_{i+1:04d}_simplified','Singular' if k=='Edificio singular' else 'Edificio'):
    ok=True;break
 if not ok:
  # Split pinched rings into valid closed solids without replacing their footprint.
  from shapely.ops import split
  def partition(q,depth=0):
   if depth>7:return []
   # Detect ring contacts (non-manifold vertical edges), separate via narrow cuts.
   c=q.centroid; bounds=q.bounds
   for frac in [.5,.4,.6,.3,.7]:
    for axis in [0,1]:
     x=bounds[axis]+frac*(bounds[axis+2]-bounds[axis]);line=LineString([(x,bounds[1]-1),(x,bounds[3]+1)]) if axis==0 else LineString([(bounds[0]-1,x),(bounds[2]+1,x)])
     pieces=list(parts(split(q,line)))
     if len(pieces)>1:
      return pieces
   return []
  todo=[p];done=[]
  for depth in range(8):
   nxt=[]
   for q in todo:
    if solid(q,z,f'Edificio_{i+1:04d}_part{len(done)}','Singular' if k=='Edificio singular' else 'Edificio'):done.append(q)
    else:nxt.extend(partition(q,depth))
   todo=nxt
   if not todo:break
  ok=abs(sum(q.area for q in done)-p.area)<.01
 if not ok:print('unresolved area',p.area,p.centroid.coords[:],flush=True)
 if ok:accepted.append(p);stats[source]+=1
 else:stats['failed']+=1
# Represent surveyed wall linework as continuous narrow solids, towers as closed outlines.
for i,a in enumerate(L['urban','Muralla']):
 if not mask.buffer(12).intersects(LineString(a[:,:2])):continue
 if len(a)<2:continue
 line=LineString(a[:,:2]);
 if line.length<.2:continue
 if len(a)>3 and np.linalg.norm(a[0,:2]-a[-1,:2])<.1: ps=list(parts(shapely.make_valid(Polygon(a[:,:2]))))
 else:ps=list(parts(line.buffer(.55,cap_style=2,join_style=2)))
 for j,p in enumerate(ps):
  if p.area<.1:continue
  q=np.asarray(p.exterior.coords[:-1]);z=max(float(np.median(a[:,2])),float(np.max(height(q)))+.7)
  try:
   if solid(p,z,f'Muralla_{i:03d}_{j}','Muralla'):stats['wall']+=1
  except Exception:stats['wall_failed']+=1
obj.close(); open(D+'/Caceres.mtl','w').write('newmtl Terreno\nKd 0.43 0.48 0.34\nnewmtl Edificio\nKd 0.75 0.66 0.49\nnewmtl Singular\nKd 0.83 0.76 0.60\nnewmtl Muralla\nKd 0.60 0.54 0.43\n')
coverage=sum(p.area for p in accepted)/occupied.area
stats=dict(stats);stats.update({'outlines':len(outlines),'cells':len(cells),'buildings':len(accepted),'terrain_triangles':len(tri),'footprint_area_m2':round(occupied.area,2),'footprint_coverage':coverage,'origin':[726100,4372630,400]}); print(stats,flush=True);json.dump(dict(stats),open(D+'/stats.json','w'),indent=2)
pickle.dump(meshes,open(D+'/meshes.pkl','wb'))
# visual quality control plan: source outline gray, constructed solid footprint tan, courtyard blank.
fig,ax=plt.subplots(figsize=(11,11));
for p in accepted:
 ax.fill(*p.exterior.xy,color='#c4a780',edgecolor='#5b4631',linewidth=.25)
 for r in p.interiors:ax.fill(*r.xy,color='white',edgecolor='#5b4631',linewidth=.25)
for a in L['urban','Muralla']:ax.plot(a[:,0],a[:,1],color='#716c65',linewidth=1)
ax.plot(*mask.exterior.xy,'--',color='#477c9d',linewidth=.7);ax.set(xlim=(-160,280),ylim=(-230,280),aspect='equal',title='QAZRIX | surveyed footprints, reconstructed solids');ax.set_xlabel('Local east (m)');ax.set_ylabel('Local north (m)');fig.savefig(D+'/plan.png',dpi=180,bbox_inches='tight');plt.close(fig)
