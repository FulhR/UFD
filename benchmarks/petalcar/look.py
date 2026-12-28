import pyvista as pv,sys,numpy as np,glob,os,re
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
n=sys.argv[1]; d=sorted(glob.glob(f'{n}/postProcessing/surf/*'),key=lambda s:float(s.split('/')[-1]))[-1]; print(d,os.listdir(d))
fig,ax=plt.subplots(3,1,figsize=(13,13),gridspec_kw=dict(height_ratios=[1,1,1.3]))
for a,(f,i,j) in zip(ax,(('mid',0,2),('low',0,1),('wake',1,2))):
    m=pv.read(f'{d}/{f}.vtk').triangulate(); p=m.points;t=m.faces.reshape(-1,4)[:,1:]; u=m.cell_data.get('U',m.point_data.get('U')); u=np.asarray(u)[:,0]/30
    k=a.tripcolor(p[:,i],p[:,j],t,facecolors=u if len(u)==len(t) else u[t].mean(1),cmap='RdYlBu_r',vmin=-.2,vmax=1.3,rasterized=True); a.set_aspect('equal'); a.set_title(f)
    a.set_xlim(*((-.5,7) if i==0 else (0,1.6)));a.set_ylim(0,1.6 if j==2 else 1.4)
plt.tight_layout();plt.savefig(n+'.png',dpi=60)
s=pv.read(f'{d}/skin.vtk').compute_cell_sizes(); s=s.compute_normals(cell_normals=True,point_normals=False,auto_orient_normals=False)
P=np.asarray(s.cell_data['p']);A=np.asarray(s.cell_data['Area']);N=np.asarray(s.cell_data['Normals']);c=s.cell_centers().points
fx=2*P*A*N[:,0]*1.2/540
if fx.sum()<0: fx=-fx
print('pressure CdA',fx.sum())
h,e=np.histogram(c[:,0],np.arange(0,5.01,.25),weights=fx); cen=c[:,1]<.45
h1,_=np.histogram(c[cen,0],e,weights=fx[cen]);print('x',e[:-1].round(2));print('centre',h1.round(3),h1.sum().round(3));print('sides ',(h-h1).round(3),(h-h1).sum().round(3))
