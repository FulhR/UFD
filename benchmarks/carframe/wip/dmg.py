import sys,time; sys.path.insert(0,'/home/user/UFD/universal-form-discovery/tools')
import ufd_topology as T
i=T.EXAMPLES['layout']['input']
x,bars,loads,names,held,pull,push,rho=T._layout_ground(i)
g=T.Ground(x,bars,loads,held,pull,push,rho); t=time.time()
G,r,a=T.with_damage(g,float(sys.argv[1]),None,lambda *k:print(k,'%.1f'%(time.time()-t),flush=True)); print(r['mass'],r['bound'],len(a))
