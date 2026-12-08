# Run: blender -b --python crear_blend.py
# Build meshes directly from indexed OBJ; preserve axes, topology and object separation.
import bpy
from pathlib import Path
from mathutils import Quaternion
root=Path(__file__).resolve().parent
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1
cols={}
for name in ['Terreno','Edificios','Muralla','Hidrografia']:
 c=bpy.data.collections.new(name);scene.collection.children.link(c);cols[name]=c
mats={}
for name,col in [('Terreno',(.43,.48,.34)),('Edificio',(.75,.66,.49)),('Singular',(.83,.76,.60)),('Muralla',(.60,.54,.43)),('Agua',(.19,.39,.39))]:
 m=bpy.data.materials.new(name);m.diffuse_color=(*col,1);mats[name]=m
vertices=[];faces=[];name=None;mat=None

def flush():
 if not faces:return
 indices=sorted(set(i for f in faces for i in f));lookup={i:j for j,i in enumerate(indices)}
 v=[vertices[i] for i in indices];f=[[lookup[i] for i in face] for face in faces]
 # Local object origins simplify architectural refinement, but keep world-space coordinates.
 center=tuple(sum(p[i] for p in v)/len(v) for i in range(3))
 if name=='Terreno':center=(0,0,0)
 v=[tuple(p[i]-center[i] for i in range(3)) for p in v]
 mesh=bpy.data.meshes.new(name);mesh.from_pydata(v,[],f);mesh.update()
 obj=bpy.data.objects.new(name,mesh);obj.location=center;obj.data.materials.append(mats[mat]);cols['Hidrografia' if mat=='Agua' else 'Edificios' if name.startswith('Edificio') else 'Muralla' if name.startswith('Muralla') else 'Terreno'].objects.link(obj)
 if name=='Terreno':
  for p in mesh.polygons:p.use_smooth=True
with open(root/'Caceres.obj') as stream:
 for line in stream:
  parts=line.split()
  if not parts:continue
  if parts[0]=='o':
   flush();faces=[];name=parts[1]
  elif parts[0]=='usemtl':mat=parts[1]
  elif parts[0]=='v':vertices.append(tuple(map(float,parts[1:4])))
  elif parts[0]=='f':faces.append([int(x.split('/')[0])-1 for x in parts[1:]])
flush()
scene['CRS']='ETRS89 / UTM 29N (EPSG:25829)';scene['UTM_origin']=[726100.,4372630.,400.]
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':
   sp=area.spaces.active;sp.region_3d.view_distance=650;sp.region_3d.view_location=(60,35,25);sp.region_3d.view_rotation=Quaternion((.82,.42,.17,.35)).normalized();sp.clip_end=5000;sp.shading.color_type='MATERIAL'
bpy.ops.wm.save_as_mainfile(filepath=str(root/'QAZRIX_Caceres_v6.blend'))
