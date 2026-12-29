import sys,time; sys.path.insert(0,'/home/user/UFD/universal-form-discovery/tools')
import ufd_topology as T
f,nx,ny,r,v=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),float(sys.argv[4]),sys.argv[5]
i=dict(cells=[nx,ny],fraction=.5,radius=r,filter=f,supports=[{"from":[0,0],"to":[0,ny],"hold":["x"]},{"from":[nx,0],"to":[nx,0],"hold":["y"]}],loads={"p":[{"from":[0,ny],"to":[0,ny],"force":[0,-1]}]})
t=time.time(); a=T.run({"method":"density","input":i}); print(f,nx,ny,r,'published',v,T.story(a),T.verify(a),'%.0fs'%(time.time()-t),flush=True)
