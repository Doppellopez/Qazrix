import os,pickle,numpy as np,shapely,collections,shutil,json
from shapely.geometry import LineString,Polygon
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import Delaunay,cKDTree
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
D=os.path.dirname(__file__); S=os.path.join(D,'../Malla V2 - base urbana')
L=pickle.load(open(S+'/layers.pkl','rb')); M=pickle.load(open(S+'/meshes.pkl','rb'))
# Main curtain alignment traced from surveyed lines and intervening building edges.
# External tower tips are deliberately excluded.
xy=[(-91,-94),(-84,-70),(-69,-20),(-57,-2),(-39,29),(-27,49),(-17,68),(5,103),(25,136),(45,168),(58,187),(72,207),(93,223),(110,226),(132,216),(155,197),(178,178),(201,155),(223,134),(239,119),(237,104),(229,79),(220,52),(212,25),(204,0),(199,-26),(200,-52),(200,-77),(195,-105),(192,-123),(176,-118),(163,-130),(148,-151),(136,-160),(110,-169),(89,-170),(64,-171),(43,-170),(24,-167),(2,-164),(-23,-159),(-47,-151),(-70,-143),(-98,-133),(-91,-94)]
line=LineString(xy); assert line.is_ring
# Densify polygon boundaries so the wall follows terrain rather than spanning valleys.
p=shapely.segmentize(line.buffer(1.05,join_style=2),2.0)
terrain=M[0][1]; tree=cKDTree(terrain[:,:2]); interp=LinearNDInterpolator(Delaunay(terrain[:,:2]),terrain[:,2]);
def height(q):
 z=interp(q); bad=~np.isfinite(z);z[bad]=terrain[tree.query(q[bad])[1],2];return z
# Add only areas not already covered by surveyed wall solids. Keep originals intact.
wallfaces=[]
for name,v,f,mat in M:
 if mat!='Muralla':continue
 for face in f:
  if len(face)==3:
   t=Polygon(v[face,:2]);
   if t.is_valid and t.area>1e-6:wallfaces.append(t)
survey=shapely.union_all(wallfaces,grid_size=.005)
# Supplementary ring overlaps existing walls slightly to ensure connection. No exterior selection boundary.
# Keep ring as one closed solid; overlaps are editable, not boolean-unioned.
p=shapely.orient_polygons(p,exterior_cw=False)
lookup={}; pts=[]; tris=[]
def idx(q):
 q=tuple(q[:2]);
 if q not in lookup:lookup[q]=len(pts);pts.append(q)
 return lookup[q]
for t in shapely.constrained_delaunay_triangles(p).geoms:
 t=shapely.orient_polygons(t,exterior_cw=False);tris.append([idx(q) for q in list(t.exterior.coords)[:-1]])
q=np.array(pts);n=len(q);base=height(q)-.25;top=base+7.0
edges=collections.Counter(); dr={};faces=[]
for f in tris:
 for a,b in zip(f,f[1:]+f[:1]):e=tuple(sorted((a,b)));edges[e]+=1;dr[e]=(a,b)
for e,c in edges.items():
 if c==1:a,b=dr[e];faces.append([a,b,b+n,a+n])
for f in tris:faces.extend([f[::-1],[i+n for i in f]])
v=np.vstack([np.column_stack([q,base]),np.column_stack([q,top])]);check=collections.Counter(tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1]));assert all(c==2 for c in check.values())
M.append(('Muralla_Cortina_Hipotesis',v,faces,'Muralla'))
pickle.dump(M,open(D+'/meshes.pkl','wb'))
with open(D+'/Caceres.obj','w') as o:
 o.write('mtllib Caceres.mtl\n');off=0
 for name,v,f,mat in M:
  o.write(f'o {name}\nusemtl {mat}\n');o.writelines('v %.8f %.8f %.8f\n'%tuple(a) for a in v);o.writelines('f '+' '.join(str(off+i+1) for i in a)+'\n' for a in f);off+=len(v)
for f in ['Caceres.mtl','crear_blend.py','render.py']:shutil.copy(S+'/'+f,D+'/'+f)
fig,ax=plt.subplots(figsize=(10,11))
for k in ['Edificio singular','Edificio privado']:
 for a in L['urban',k]:ax.plot(*a[:,:2].T,color='#999999',lw=.45)
ax.plot(*line.xy,color='#d78520',lw=2.5,label='Provisional curtain alignment')
for i,a in enumerate(L['urban','Muralla']):ax.plot(*a[:,:2].T,color='#174ba5',lw=1.5,label='Surveyed wall / towers' if i==0 else None)
ax.set(xlim=(-145,265),ylim=(-210,275),aspect='equal',xlabel='Local east (m)',ylabel='Local north (m)',title='QAZRIX | curtain wall alignment (provisional)');ax.legend(loc='upper left');fig.savefig(D+'/wall_plan.png',dpi=180,bbox_inches='tight');plt.close(fig)
json.dump({'alignment_length_m':line.length,'width_m':2.1,'height_m':7,'closed_solid':True,'note':'Entire supplementary curtain is provisional; original surveyed solids retained; overlaps not boolean-unioned.'},open(D+'/wall_stats.json','w'),indent=2)
