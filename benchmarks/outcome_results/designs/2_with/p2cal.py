from p2lib import *
def calib(V,target,nv,it=6):
    c=np.broadcast_to(np.atleast_2d(V['c']),(nv,NS)); 
    V=dict(V); lo=np.zeros(nv); 
    ea=np.broadcast_to(np.atleast_2d(V['ea']) if np.ndim(V['ea'])==2 else np.broadcast_to(np.atleast_1d(V['ea']),(nv,))[:,None],(nv,NS))
    M=np.broadcast_to(np.asarray(target)/np.asarray(V.get('N',3))*(ea*c*c*r*r*dr).sum(1)/(c*r*r*dr).sum(1),(nv,)).copy()
    f=None
    for k in range(it):
        V['M0']=M; V2=dict(V); V2['hyst']=0*M
        o=run(V2,dt=.02,T=20,warm=60,uf=lambda t:2.5,duf=lambda t:0.)
        F=o['F']*1e3
        if f is None: Mn=M*(1+1.2*(target/F-1))
        else: 
            sl=np.where(abs(M-Mp)>1e-6,(F-f)/(M-Mp+1e-12),F/M); sl=np.where(sl<=0,F/M,sl); Mn=M+(target-F)/sl
        Mp,f,M=M,F,Mn
    V['M0']=M; return V
