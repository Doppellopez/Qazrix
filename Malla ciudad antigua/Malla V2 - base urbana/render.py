import vtk,pickle,numpy as np,os
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
D=os.path.dirname(__file__); M=pickle.load(open(D+'/meshes.pkl','rb'))
colors={'Terreno':(.48,.52,.39),'Edificio':(.78,.68,.52),'Singular':(.87,.78,.62),'Muralla':(.64,.57,.45)}
ren=vtk.vtkRenderer();ren.SetBackground(.91,.93,.95); ren.SetBackground2(.75,.82,.89);ren.GradientBackgroundOn()
for mat,col in colors.items():
 pts=[]; faces=[]; n=0
 for name,v,f,m in M:
  if m!=mat:continue
  pts.extend(v);faces.extend([len(x),*[i+n for i in x]] for x in f);n+=len(v)
 p=vtk.vtkPoints();p.SetData(numpy_to_vtk(np.asarray(pts),deep=True)); ca=vtk.vtkCellArray();flat=np.array([i for f in faces for i in f],dtype=np.int64);ca.SetCells(len(faces),numpy_to_vtkIdTypeArray(flat,deep=True));poly=vtk.vtkPolyData();poly.SetPoints(p);poly.SetPolys(ca)
 normals=vtk.vtkPolyDataNormals();normals.SetInputData(poly);normals.ComputeCellNormalsOn();normals.SetComputePointNormals(mat=='Terreno');normals.ConsistencyOn();normals.Update();mapper=vtk.vtkPolyDataMapper();mapper.SetInputConnection(normals.GetOutputPort());actor=vtk.vtkActor();actor.SetMapper(mapper);actor.GetProperty().SetColor(*col);actor.GetProperty().SetAmbient(.30);actor.GetProperty().SetDiffuse(.75);actor.GetProperty().SetSpecular(.06);ren.AddActor(actor)
ren.AutomaticLightCreationOff()
for pos,intensity in [((-350,-500,750),.85),((500,300,450),.30)]:
 light=vtk.vtkLight();light.SetLightTypeToSceneLight();light.SetPosition(*pos);light.SetFocalPoint(40,20,20);light.SetIntensity(intensity);ren.AddLight(light)
win=vtk.vtkRenderWindow();win.SetOffScreenRendering(1);win.AddRenderer(ren);win.SetSize(1800,1500);win.SetMultiSamples(8)
cam=ren.GetActiveCamera();cam.ParallelProjectionOn()
for name,pos,focus,scale in [('overview',(-550,-620,900),(60,35,25),260),('detail',(-260,-380,440),(45,35,25),180),('north',(500,650,850),(55,40,25),275)]:
 cam.SetPosition(*pos);cam.SetFocalPoint(*focus);cam.SetViewUp(0,0,1);cam.SetParallelScale(scale);ren.ResetCameraClippingRange();win.Render();w=vtk.vtkWindowToImageFilter();w.SetInput(win);w.Update();writer=vtk.vtkPNGWriter();writer.SetFileName(D+'/'+name+'.png');writer.SetInputConnection(w.GetOutputPort());writer.Write()
