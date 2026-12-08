import os,pickle,numpy as np,ezdxf,shapely,json
from shapely.geometry import LineString,box
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import Delaunay
from pathlib import Path
D=Path(__file__).parent; V5=D.parent/'Malla V5 - Plaza Mayor'
M=pickle.load(open(V5/'meshes.pkl','rb')); doc=ezdxf.readfile(str(D.parent/'hidrografia_2012_3D(1).dxf'))
pairs=[('202FA','202FC'),('202FD','202FE'),('20300','20304'),('202BD','202BE'),('20336','20337'),('2032D','2032E'),('2032A','2032B'),('203EF','203F0'),('203EB','203ED'),('203E3','203EA'),('203DB','203DC')]
segments=[]
for pair in pairs:
 lines=[]
 for h in pair:
  a=np.array([list(v.dxf.location) for v in doc.entitydb[h].vertices])-[726100,4372630,400]
  if a[0,1]>a[-1,1]:a=a[::-1]
  lines.append(LineString(a[:,:2]))
 n=max(3,int(max(l.length for l in lines)/1.0)); segments.append(np.array([np.mean([list(l.interpolate(t,normalized=True).coords)[0] for l in lines],axis=0) for t in np.linspace(0,1,n)]))
line=LineString(np.vstack(segments)); line=line.intersection(box(-550,-550,550,550)); assert line.geom_type=='LineString',line.geom_type
s=np.linspace(0,line.length,int(line.length/.65)+1); xy=np.array([line.interpolate(t).coords[0] for t in s]); xy=gaussian_filter1d(xy,2,axis=0,mode='nearest');
name,v,f,mat=M[0]; v=v.copy(); interp=LinearNDInterpolator(v[:,:2],v[:,2]); tree=cKDTree(xy); z=interp(xy); bad=~np.isfinite(z); z[bad]=v[cKDTree(v[:,:2]).query(xy[bad])[1],2]; z=gaussian_filter1d(z,8); z=np.minimum.accumulate(z); water=z-.45
# refine terrain with a narrow cross-section at each sample, remove existing vertices near the stream
vec=np.gradient(xy,axis=0); normal=np.column_stack([-vec[:,1],vec[:,0]])/np.linalg.norm(vec,axis=1)[:,None]
width=1.1+.22*np.sin(s/19)+.13*np.sin(s/7); d,i=tree.query(v[:,:2]); keep=d>5.5
rows=[]
for k in [-5,-3,-1.7,-1,0,1,1.7,3,5]:
 off=k*width; q=xy+normal*off[:,None]; orig=interp(q); orig[~np.isfinite(orig)]=z[~np.isfinite(orig)]; target=water+(.35 if abs(k)==1.7 else -.35 if abs(k)<=1 else .8); zz=np.minimum(orig,target) if abs(k)<=1.7 else orig if abs(k)>=5 else np.minimum(orig,water+1.1); rows.append(np.column_stack([q,zz]))
new=np.vstack([v[keep],*rows]); new=new[(abs(new[:,:2])<=550.01).all(axis=1)]; _,ind=np.unique(np.round(new[:,:2],4),axis=0,return_index=True); new=new[ind]; faces=Delaunay(new[:,:2]).simplices; M[0]=(name,new,faces,mat)
q1=xy-normal*width[:,None]; q2=xy+normal*width[:,None]; wv=np.column_stack([np.stack([q1,q2],axis=1).reshape(-1,2),np.repeat(water,2)]); wf=[[2*j,2*j+1,2*j+3,2*j+2] for j in range(len(xy)-1)]; M.append(('Ribera_del_Marco',wv,wf,'Agua'))
pickle.dump(M,open(D/'meshes.pkl','wb')); offset=0
with open(D/'Caceres.obj','w') as o:
 o.write('mtllib Caceres.mtl\n')
 for name,v,f,mat in M:
  o.write(f'o {name}\nusemtl {mat}\n');o.writelines('v %.8f %.8f %.8f\n'%tuple(p) for p in v);o.writelines('f '+' '.join(str(offset+int(i)+1) for i in face)+'\n' for face in f);offset+=len(v)
(D/'Caceres.mtl').write_text((V5/'Caceres.mtl').read_text()+'\nnewmtl Agua\nKd 0.19 0.39 0.39\nKs 0.4 0.4 0.4\n')
print('length',line.length,'terrain triangles',len(faces),'water range',water.min(),water.max())
json.dump({'river_length_m':line.length,'water_width_m_approx':2.2,'source_handles':pairs,'terrain_triangles':len(faces),'assumptions':'paired canal centerlines, interpolated gaps, stylized natural cross section, inferred water elevation'},open(D/'river_stats.json','w'),indent=2)
