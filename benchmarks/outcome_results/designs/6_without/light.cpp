// Monte-Carlo ray tracer for problem 6. All parts are extruded along x (0..4 m); a part is a segment in the y-z plane.
// Only rays that would cross the 4 m x 0.5 m opening rectangle (y=0, z 2.5..3.0) are launched ("strict" accounting).
#include <cstdio>
#include <cmath>
#include <vector>
#include <random>
#include <string>
#include <map>
#include <cstdlib>
#include <complex>
#include <thread>
using namespace std; typedef double D; const D PI=M_PI, R=PI/180;
map<string,D> P={ // ---- design values (m, degrees, -)
 {"nsl",9},{"slw",0.069},{"slt",.0008},{"zlo",2.604},{"zhi",2.997},{"ylo",-0.088},{"yhi",-0.008},{"e",0},{"econv",0},
 {"rs",.95},{"rd",.97},{"rx",.92},{"err",.003},{"errd",.003},{"supp",.99},{"dirt",.95},{"abs",.99},{"nar",1.27},
 {"yb",7.96},{"nf",26},{"y1",8.74},{"y2",11.54},{"t1",8.33},{"t2",11.49},{"cur",4.8},{"lowfront",1},{"zx",2.604},{"over",1.2},
 {"strip",1},{"rw",.95},{"n",400000},{"curx",0.8},{"gcur",8},{"two",1},{"dy2",0.079},{"dz2",0.5},{"slw2",0.07},{"F",0},{"F0",0},{"F1",0},{"F2",1},{"F3",0},{"F4",1},{"scur",14},{"E0",-0.15},{"E1",0.0},{"E2",-0.5},{"E3",0.0},{"E4",0.1}};
struct S{D y1,z1,y2,z2;int type;D r;D cur;}; // type 0 mirror,1 diffuse,2 lost,3 table,4 slat
struct RNG{mt19937_64 g;uniform_real_distribution<D>u{0,1};normal_distribution<D>n{0,1};};
D Rar(D c){ // reflectance of quarter-wave porous-silica layer (index nar) on glass 1.52, mean over the visible and polarisations
  D nf=P["nar"],ng=1.52,s=sqrt(max(0.,1-c*c)),sum=0,w=0; D cf=sqrt(1-s*s/nf/nf),cg=sqrt(1-s*s/ng/ng);
  for(D l=460;l<=660;l+=20){D ww=exp(-pow((l-555)/60,2)/2);complex<D> ph=exp(complex<D>(0,2*2*PI*nf*cf*(P["lam"]>0?P["lam"]:580)/(4*nf)/l));
   auto f=[&](D a,D b,D c2,D d){D r1=(a-b)/(a+b),r2=(c2-d)/(c2+d);return norm((r1+r2*ph)/(1.+r1*r2*ph));};
   sum+=ww*.5*(f(c,nf*cf,nf*cf,ng*cg)+f(nf*c,cf,ng*cf,nf*cg));w+=ww;} return sum/w;}
vector<D> Tt; D Tg(D c){c=fabs(c);D q=c*200;int i=min(199,(int)q);return Tt[i]+(Tt[i+1]-Tt[i])*(q-i);}
struct Res{D map_[16]={0};D tot=0,launched=0,cap=0,sum2=0;D lost[8]={0};};
void run(D el,D az,bool sky,long n,int seed,Res&o,D flux){
 RNG g;g.g.seed(seed);vector<S>v; bool ref=P["ref"]>0;
 D prof=atan2(tan(el),cos(az)); if(sky)prof=P["skyprof"]*R;
 int ns=P["nsl"];D zl=P["zlo"],zh=P["zhi"],w=P["slw"],t=P["slt"],pz=(zh-zl)/ns;
int nsv=0;D ysk=.2; if(!ref){
 for(int i=0;i<ns;i++){D f=(i+.5)/ns,z=zl+pz*(i+.5),y=P["ylo"]+(P["yhi"]-P["ylo"])*f;
  D e=P["e"]*R-P["econv"]*R*(2*f-1); D a=(e-prof)/2; 
  // the slat turns about its axis (y,z); its outer upper end is limited to the allowed z<3.0
  D c=cos(a),s=sin(a); D z1=z-s*w/2,y1=y-c*w/2; D sh=max(0.,z1-zh+.001); z1-=sh;D z2=z+s*w/2-sh;
  v.push_back({y1,z1,y+c*w/2,z2,4,P["rs"]*P["supp"],0});
  v.push_back({y1,z1,y1-s*t*-1,z1-c*t,2,0,0}); }
if(P["two"]>0)for(int i=0;i<=ns;i++){D w2=P["slw2"],f=(i+P["dz2"]-.5)/ns,z=zl+pz*(i+P["dz2"]-.5+.5-.5),y=P["ylo"]+(P["yhi"]-P["ylo"])*f+P["dy2"];
  if(z<zl+.003||z>zh-.003)continue; D a=P["F"]>0?(P["e"]*R-prof)/2:0; D c=cos(a),sn=sin(a);
  D up=min(1.,(zh-.001-z)/max(1e-9,-sn*w2/2)),dn=min(1.,(z-zl-.001)/max(1e-9,-sn*w2/2));
  v.push_back({y-c*w2/2*up,z-sn*w2/2*up,y+c*w2/2*dn,z+sn*w2/2*dn,4,P["rs"]*P["supp"],0});
  v.push_back({y-c*w2/2*up,z-sn*w2/2*up,y-c*w2/2*up+sn*t,z-sn*w2/2*up-c*t,2,0,0});}
 nsv=v.size(); ysk=P["yhi"]+P["dy2"]+.06;
 D yb=P["yb"],zf=zl;
 v.push_back({0,zh,12,zh,0,P["rd"],0}); v.push_back({P["ylo"]-.03,zf,yb,zf,0,P["rd"],0}); // guide top and bottom
 v.push_back({0,zf-.004,yb,zf-.004,1,.85,0}); v.push_back({yb,zf-.004,yb,zf,2,0,0});
 v.push_back({12,zf,12,zh,0,P["rd"],0});
 int nf=P["nf"];D h=(zh-P["zx"])/nf;
 for(int j=0;j<nf;j++){D f=(j+.5)/nf,y=P["y1"]+(P["y2"]-P["y1"])*f,ta=P["t1"]+(P["t2"]-P["t1"])*f;
  D z=P["lowfront"]>0?P["zx"]+h*(j+.5):zh-h*(j+.5); D out=atan2(-(z-.8),ta-y); // direction angle wanted
  D a=(0+out)/2; D L=h*P["over"]/fabs(sin(a)); 
  v.push_back({y-cos(a)*L/2,min(zh-.0005,z-sin(a)*L/2),y+cos(a)*L/2,z+sin(a)*L/2,5,P["rx"],P["cur"]*R}); }
 } else { v.push_back({0,3,12,3,1,.85,0}); v.push_back({12,2.6,12,3,1,.6,0}); }
 v.push_back({0,0,12,0,1,.3,0}); v.push_back({8,.8,12,.8,3,.3,0}); v.push_back({8,.79,12,.79,1,.3,0});
 bool st=P["strip"]>0&&!ref; v.push_back({12,.8,12,2.6,st?0:1,st?P["rw"]:.6,st?-1.:0.}); v.push_back({12,0,12,.8,1,.6,0});
 v.push_back({0,0,0,ref?2.5:2.6,1,.6,0});
 const D cG=P["gcur"]*R,cS=P["scur"]*R; const D cERR=P["err"],cERRD=P["errd"],cRD=P["rd"],cRW=P["rw"],cDIRT=P["dirt"],cCURX=tan(P["curx"]*R);
 D sun=.53/2*R; int nv=v.size(); D w0=flux/n;
 for(long k=0;k<n;k++){
  D x=4*g.u(g.g),z=2.5+.5*g.u(g.g),y=0,dx,dy,dz;
  if(sky){do{D u=sqrt(g.u(g.g)),ph=2*PI*g.u(g.g);dx=u*cos(ph);dz=u*sin(ph);dy=sqrt(1-u*u);}while(dz>0);}
  else{D r=sun*sqrt(g.u(g.g)),ph=2*PI*g.u(g.g),ee=el+r*sin(ph),aa=az+r*cos(ph)/cos(el);dx=cos(ee)*sin(aa);dy=cos(ee)*cos(aa);dz=-sin(ee);}
  D W=w0; o.launched+=W;
  if(ref){W*=.9;} else {
  // back the ray up to the outside of the case: glass slope (-0.28,2.5)-(-0.10,3.0) and glass top (-0.10..0,3.0)
  D s=1e9; int pane=0; D q; if(dz<0){q=(3.0-z)/(-dz);if(y-q*dy>=-.10){s=q;pane=1;}}
  if(!pane){D ny=-.5,nz=.18,m=hypot(ny,nz);ny/=m;nz/=m; D den=-(dy*ny+dz*nz);s=((-.28-y)*ny+(2.5-z)*nz)/den;}
  D xb=x-s*dx; if(xb<0||xb>4){D q2=xb<0?x/dx:(x-4)/dx; pane=2; s=max(0.,q2-1e-9);}
  D c=pane==1?-dz:pane==2?fabs(dx):fabs(dy*(-.5)+dz*.18)/hypot(.5,.18);
  W*=Tg(c)*cDIRT; x-=s*dx;y-=s*dy;z-=s*dz;}
  bool capt=false; D hitsum=0;
  for(int b=0;b<400&&W>1e-4*w0;b++){
   D best=1e9;int id=-1;D bu=0;
   bool skS=!ref&&y>ysk&&dy>0,skF=false; if(!ref&&y<8.05){if(dy<=0)skF=true;else{D zz=z+dz*(8.05-y)/dy;skF=zz<2.55||zz>3.05;}}
   for(int i=0;i<nv;i++){S&q=v[i];if(skS&&(i<nsv))continue;if(skF&&q.type==5)continue;D ay=q.y2-q.y1,az_=q.z2-q.z1,den=dy*az_-dz*ay;if(fabs(den)<1e-14)continue;
     D ry=q.y1-y,rz=q.z1-z;D s=(ry*az_-rz*ay)/den;if(s<1e-8||s>=best)continue;D u=(ry*dz-rz*dy)/den;if(u<0||u>1)continue;best=s;id=i;bu=u;}
   D sx=dx>0?(4-x)/dx:dx<0?-x/dx:1e9; bool side=sx<best; if(side)best=sx; if(best>1e8){o.lost[0]+=W;break;}
   x+=best*dx;y+=best*dy;z+=best*dz; D ny,nz,nx=0,rr;int ty;D cur=0;
   if(side){ if(y<-1e-9){o.lost[0]+=W;break;} nx=dx>0?-1:1;ny=nz=0;x=nx<0?4-1e-10:1e-10; 
     if(z>2.6&&!ref){ty=0;rr=cRD;} else if(st&&y>8&&z>.8){ty=0;rr=cRW;} else {ty=1;rr=.6;}}
   else{S&q=v[id];ty=q.type;rr=q.r;D ay=q.y2-q.y1,az_=q.z2-q.z1,m=hypot(ay,az_);ny=-az_/m;nz=ay/m;if(ny*dy+nz*dz>0){ny=-ny;nz=-nz;}cur=q.cur;} bool ridge=cur<0;if(ridge)cur=0;
   if(ty==2){o.lost[1]+=W;break;}
   if(ty==3&&dz<0){int cx=min(3,(int)x),cy=min(3,(int)(y-8));o.map_[cy*4+cx]+=W;hitsum+=W;capt=true;}
   if(ty==4)o.lost[3]+=W*(1-rr);else if(ty==0)o.lost[4]+=W*(1-rr);else if(ty==5)o.lost[5]+=W*(1-rr);else if(ty==1)o.lost[6]+=W*(1-rr);
   W*=rr;
   if(ty==1||ty==3){ // diffuse
     D u=sqrt(g.u(g.g)),ph=2*PI*g.u(g.g),a=u*cos(ph),bb=u*sin(ph),c=sqrt(1-u*u);
     if(side){dx=c*nx;dy=a;dz=bb;}else{dx=a;dy=-nz*bb+c*ny;dz=ny*bb+c*nz;}
   }else{ D er=ty==4?cERR:cERRD; 
     if(side){D d1=er*g.n(g.g),d2=er*g.n(g.g);if(ty==0){D th=(2*g.u(g.g)-1)*(z>2.6?cG:cS);D a=nx*cos(th),b2=sin(th),dd=dx*a+dy*b2; if(dd>0){dx=-dx;}else{D ox=dx,oy=dy;dx-=2*dd*a;dy-=2*dd*b2;if(dx*nx<=0){dx=-ox;dy=oy;}}} else dx=-dx; // vertical ridges: horizontal spread, height angle unchanged
 dy+=2*d1*fabs(dx);dz+=2*d2*fabs(dx);}
     else{D th=er*g.n(g.g)+(cur!=0?(2*bu-1)*cur:0);D c=cos(th),s=sin(th),a=ny*c-nz*s,bb=ny*s+nz*c,ex=er*g.n(g.g)+(cur!=0?(2*g.u(g.g)-1)*cCURX:0)+(ridge?tan((2*g.u(g.g)-1)*cS):0);nx=ex;D m=sqrt(1+ex*ex);nx/=m;a/=m;bb/=m;
       D dd=dx*nx+dy*a+dz*bb;dx-=2*dd*nx;dy-=2*dd*a;dz-=2*dd*bb;}
     D m=sqrt(dx*dx+dy*dy+dz*dz);dx/=m;dy/=m;dz/=m;}
  }
  o.sum2+=hitsum*hitsum;
 }}
Res par(D el,D az,bool sky,D fl){int T=4;vector<Res>r(T);vector<thread>th;long n=P["n"];for(int i=0;i<T;i++)th.emplace_back([&,i]{run(el,az,sky,n/T,100*i+(sky?7:3)+(int)P["seed"],r[i],fl/T);});for(auto&t:th)t.join();
 Res o;for(auto&q:r){for(int i=0;i<16;i++)o.map_[i]+=q.map_[i];for(int i=0;i<8;i++)o.lost[i]+=q.lost[i];o.launched+=q.launched;o.sum2+=q.sum2;}return o;}
int main(int c,char**a){P["ref"]=0;P["seed"]=0;P["lam"]=0;P["skyprof"]=0;bool brief=false;for(int i=1;i<c;i++){string s=a[i];if(s=="-b"){brief=true;continue;}auto k=s.find('=');string key=s.substr(0,k);if(!P.count(key)){printf("bad key %s\n",key.c_str());return 1;}P[key]=atof(s.c_str()+k+1);}
 for(int i=0;i<=200;i++){D r=Rar(max(.005,i/200.));D A=P["abs"];Tt.push_back((1-r)*(1-r)*A/(1-r*r*A*A));}
 D pos[5][2]={{65,0},{45,0},{25,0},{40,45},{20,-50}};D worst=1e9;int np=5;
 for(int i=0;i<np;i++){D el=pos[i][0]*R,az=pos[i][1]*R;P["skyprof"]=atan2(tan(el),cos(az))/R;P["e"]=P["E"+to_string(i)];P["F"]=P["F"+to_string(i)];D fs=80000*cos(el)*cos(az)*2,fk=15000;
  Res s=par(el,az,false,fs),k=par(el,az,true,fk);D m=0,lo=1e9,hi=0,ms=0;D mp[16];for(int j=0;j<16;j++){mp[j]=s.map_[j]+k.map_[j];m+=mp[j]/16;ms+=s.map_[j]/16;lo=min(lo,mp[j]);hi=max(hi,mp[j]);}
  worst=min(worst,m);
  if(brief)printf("%.0f(%.2f-%.2f) ",m,lo/m,hi/m);else{printf("sun(%g,%g) arrives %.1f klm  mean %.0f lx = sun %.0f + sky %.0f  min/mean %.2f max/mean %.2f  yield %.3f (stat.err %.0f lx)\n",pos[i][0],pos[i][1],(fs+fk)/1e3,m,ms,m-ms,lo/m,hi/m,m*16/(fs+fk),sqrt(s.sum2+k.sum2)/16);
   printf("   direct light lost (%%): back out/case ends %.1f, slat edges and panel ends %.1f, absorbed slats %.1f guide+strips %.1f turning mirrors %.1f room+tables %.1f\n",100*s.lost[0]/fs,100*s.lost[1]/fs,100*s.lost[3]/fs,100*s.lost[4]/fs,100*s.lost[5]/fs,100*s.lost[6]/fs);
   for(int y=0;y<4;y++){printf("   y %d-%d m:",8+y,9+y);for(int x=0;x<4;x++)printf(" %6.0f",mp[y*4+x]);printf("\n");}}}
 printf("%sWORST %.0f lx\n",brief?" ":"",worst);}
