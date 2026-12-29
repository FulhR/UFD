"""Room for the people, the tyres and the battery, height of the lamps and turning circles, measured on the solids of the drawing."""
from .skin import *
def gap(a,b,lo=0.,hi=.4):
    return a.min_gap(b,hi)
def main():
    O=hull(B,BS)+hull(C,CS); I=hull(B,BS,t=-T)+hull(C,CS,t=-T); p=person(); h=hoops(); w=wells(); ce=cell(w); co=core(w); st=seat(); o={}
    o['people through the skin, cm3']=(both(p)-I).volume()*1e6
    o['person to person, m']=gap(p,person(-1)); o['person to roof tubes, m']=gap(p,h); o['person to battery box, m']=gap(p,BAT); o['person to side core, m']=gap(p,co); o['person to outer skin, m']=gap(p,O-I)
    o['battery box to side skin, m']=1.*(.5*(O^box(2.461,2.923,-2,2,.13,.42)).bounding_box()[4]*2-.465); o['battery box to nose and tail, m']=(2.461,O.bounding_box()[3]-2.923)
    s=O-both(w)-both(add([mouths()[k] for k in 'nosvt']))
    worst=0; g=1
    for a in(-39.,-29.03,-20.,-10.,0.,10.,20.,29.03,39.):
        for dz in(-.03,0.,.045):
            t=tyre(True,0,dz,a); worst=max(worst,(t^s).volume()*1e6); g=min(g,gap(t,s))
    r=[tyre(False,0,dz) for dz in(-.03,0.,.045)]; o['front tyre into the body between both locks, cm3']=worst; o['front tyre to body, least, m']=g; o['rear tyre to body, least, m']=min(gap(t,s) for t in r)
    o['front tyre to feet, least, m']=min(gap(tyre(True,0,dz,a),p) for a in(-39.,0.,39.) for dz in(0.,.045))
    Rc=(XR-XF)/np.tan(np.radians(LOCK[0]))+KP; far=lambda m:2*np.hypot(tm(m).vertices[:,0]-XR,tm(m).vertices[:,1]+Rc).max()
    ot=np.degrees(np.arctan((XR-XF)/(Rc+KP))); o['outer lock, deg']=ot; o['circle of the outer tyre at the road, m']=2*((XR-XF)/np.sin(np.radians(ot))+YF-KP+HF); o['circle of the body, m']=far(O); o['circle with mirrors and wing, m']=far(both(trims(w)[0]['mirror'])+both(wing(0,20)[0]))
    LP,LB,T0=lamps(); L=((LB^LP^hull(B,BS))-hull(B,BS,t=-.008)); z=[]
    for q in L.decompose():
        b=q.bounding_box(); z.append(((b[2]+b[5])/2,abs(b[1]+b[4])/2))
    o['main lamps, centre height and distance from the middle, m']=sorted(set((round(a,3),round(b,3)) for a,b in z)); t=(T0^hull(B,BS)).bounding_box(); o['rear lamps, from and to, m']=(round(t[2],3),round(t[5],3)); o['lowest point, m']=O.bounding_box()[2]
    o['size, m']=(round(max(O.bounding_box()[3],4.88),2),round(2*O.bounding_box()[4],2),round(O.bounding_box()[5],3)); return o
if __name__=='__main__':
    for a,b in main().items(): print(a,b if isinstance(b,(tuple,list)) else round(float(b),3))
