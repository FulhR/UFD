import sys; sys.path.insert(0,'/tmp'); exec(open('/tmp/car/lp.py').read().split("if __name")[0]); from fast import fast
mat,step,reach=sys.argv[1],float(sys.argv[2]) or None,float(sys.argv[3]); c=Car(step); b,t=c.bars(reach); g,keep=ground(c,mat,b,t); print(len(c.x),len(b),'fixed',fixedmass(c,keep),flush=True)
r=fast(g,per=int(sys.argv[4]),note=lambda *a:print(*a,flush=True)); print(g.audit(r['size'],r['force'],r['plane'])); np.savez(f'/tmp/car/lpf_{mat.replace(" ","_")}_{step}.npz',keep=keep,bars=b,tie=t,x=c.x,**r)
