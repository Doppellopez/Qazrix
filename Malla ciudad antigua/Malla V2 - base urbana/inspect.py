from pathlib import Path
import pickle,numpy as np,matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from shapely.geometry import Polygon
L=pickle.load(open(Path(__file__).parent / 'layers.pkl','rb'))
fig,ax=plt.subplots(figsize=(12,12));
for layer,c,w in [('Edificio privado','black',.8),('Edificio singular','red',1),('Muralla','blue',2),('Patio','green',.6),('Medianería','orange',.25)]:
 a=L['urban',layer]; ax.add_collection(LineCollection([x[:,:2] for x in a],colors=c,linewidths=w,label=layer)); print(layer,'closed',sum(np.linalg.norm(x[0,:2]-x[-1,:2])<.05 for x in a),'total',len(a))
ax.set(xlim=(-350,350),ylim=(-350,350),aspect='equal');ax.grid();ax.legend();fig.savefig(Path(__file__).parent / 'plan_source.png',dpi=150)
