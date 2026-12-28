// referee's tracer: both designs, common losses
#include <cstdio>
#include <cmath>
#include <vector>
#include <complex>
#include <random>
#include <thread>
#include <map>
#include <string>
#include <algorithm>
using namespace std; typedef double D; const D PI=M_PI,DG=PI/180;
map<string,D> K={{"n",4e5},{"des",1},{"slat",.96},{"film",.96},{"strip",.93},{"wmir",.94},{"wpaint",.89},{"cwhite",.94},{"err",.003},{"dirtV",.95},{"dirtS",.95},{"dirtT",.95},{"box",.94},{"own",0},{"gap",.006},{"aim",0},{"only",-1},{"wp",1},{"track",0}};
D k(const char*s){return K.at(s);}
enum{MIR,DIF,BLK,STR,TAB,GLASSOUT};
struct Sg{D y,z,ty,tz,L;int m;D r,curv,xr;D ny,nz;};
struct Bl{D x,y,tx,ty,L,za,zb;};
struct V{D x,y,z;};
D arT(D c,D n1,D d,D ab){D s=sqrt(1-c*c),ng=1.52,c1=sqrt(1-s*s/n1/n1),cg=sqrt(1-s*s/ng/ng),a=0,b=0;typedef complex<D> C;
 for(D l=430;l<=690;l+=10){D w=exp(-.5*pow((l-556)/43.,2)),T=0;for(int p=0;p<2;p++){D q0=p?1/c:c,q1=p?n1/c1:n1*c1,qg=p?ng/cg:ng*cg;D r1=(q0-q1)/(q0+q1),r2=(q1-qg)/(q1+qg);C e=exp(C(0,-4*PI*n1*d*c1/l));D Rr=norm((r1+r2*e)/(1.+r1*r2*e));D A=exp(-ab/cg);T+=.5*(1-Rr)*(1-Rr)*A/(1-Rr*Rr*A*A);}a+=w*T;b+=w;}return a/b;}
struct Out{D m[16]={0};D lost[8]={0};};
int main(int c,char**v){for(int i=1;i<c;i++){string s=v[i];auto q=s.find('=');if(!K.count(s.substr(0,q))){puts("bad");return 1;}K[s.substr(0,q)]=atof(s.c_str()+q+1);}
 int des=k("des");// 0 reference, 1 P, 2 Q
 D pos[5][2]={{25,0},{45,0},{65,0},{40,45},{20,-50}};
 vector<D> TT(202);for(int i=0;i<=201;i++){D cc=max(.004,min(1.,i/200.));TT[i]=des==0?.9:arT(cc,des==1?1.22:1.27,des==1?175:580/4./1.27,.01);}
 auto Tg=[&](D cc){D q=cc*200;int i=min(200,(int)q);return TT[i]+(TT[i+1]-TT[i])*(q-i);};
 D worst=1e9;
 for(int is=0;is<5;is++){if(k("only")>=0&&is!=(int)k("only"))continue;D el=pos[is][0]*DG,az=pos[is][1]*DG,pr=atan2(tan(el),cos(az));
  vector<Sg>S;vector<Bl>B;
  auto add=[&](D y1,D z1,D y2,D z2,int m,D r,D cu=0,D xr=0){Sg s;s.y=y1;s.z=z1;s.L=hypot(y2-y1,z2-z1);s.ty=(y2-y1)/s.L;s.tz=(z2-z1)/s.L;s.ny=-s.tz;s.nz=s.ty;s.m=m;s.r=r;s.curv=cu;s.xr=xr;S.push_back(s);};
  D rs=k("slat"),rf=k("film"),rt=k("strip");bool own=k("own")>0;
  if(own){if(des==1){rs=.97;rf=.95;rt=.931;}else{rs=.9405;rf=.97;rt=.92;}}
  D rsl_w=own&&des==2?.95:k("wmir"),wp=own?.9:k("wpaint"),cw=own?.95:k("cwhite");
  D tr=k("track")/1000;
  if(des==0){add(0,3,12,3,DIF,.85);add(12,0,12,3,DIF,.6);add(0,0,0,2.5,DIF,.6);}
  if(des==1){ D yf=-.3+k("gap"); // front edge line
   D f=.33; D kk=tan(25*DG)*0+.4226,X=kk/(1+kk); D p=.5/(15+f+f*X); D zf=2.5+X*p*f;
   for(int i=0;i<16;i++){D pp=i?p:p*f;D zc=zf-.21*pp;D d=(2.8+.56*(zc-2.75)-zc)/8+k("aim")/1000;D th=(pr-d)/2+tr;D L=1.57*pp;D lim=(zf-2.5)/sin((65*DG-d)/2)*.995;L=min(L,lim);
    add(yf,zf,yf+L*cos(th),zf-L*sin(th),MIR,rs);add(yf-.0005*sin(th),zf-.0005*cos(th),yf,zf,BLK,0);
    D z2=zf+.474*pp;if(z2<2.999){D y2=yf+1.57*p+.002;D zc2=z2-.21*pp,d2=(2.8+.56*(zc2-2.75)-zc2)/8;D t2=pr<40*DG?(pr-d2)/2:0;D L2=min(2.3*pp,(z2-2.501)/sin(20*DG));
     if(L2>.001){add(y2,z2,y2+L2*cos(t2),z2-L2*sin(t2),MIR,rs);add(y2-.0005*sin(t2),z2-.0005*cos(t2),y2,z2,BLK,0);}}
    zf+=pp;if(i==0)zf=zf-pp+ (p*f)*0+pp;}
   D ph=atan2(cos(el)*sin(az),hypot(cos(el)*cos(az),sin(el)))/2;
   for(int i=0;i<59;i++){D x=(i+.5)*4/59;for(int b=0;b<2;b++){Bl q;q.L=.145;q.tx=sin(ph);q.ty=cos(ph);D yc=b?.0765:-.0765;q.x=x-q.L/2*q.tx;q.y=yc-q.L/2*q.ty;q.za=b?2.6:2.5;q.zb=b?3:2.6;B.push_back(q);}}
   D h=(2.992-2.604)/6;for(int i=0;i<6;i++){D y=8.21+(i+.5)*(11.95-8.21)/6,z=2.604+i*h;add(y-h/2,z+h,y+h/2,z,STR,rt,.2);}
   add(0,3,5.85,3,MIR,rf);add(5.85,3,12,3,DIF,cw);add(12,2.6,12,3,MIR,rf);add(12,0,12,2.6,DIF,wp);add(0,0,0,2.5,DIF,.6);
   add(-.3,3,0,3,MIR,k("box"));add(-.3,2.5,0,2.5,MIR,k("box"));add(-.3,2.5,-.3,3,GLASSOUT,0);
  }
  if(des==2){D zl=2.604,zh=2.997,p=(zh-zl)/9;D e0[5]={-.5,0,-.15,0,.1};D a=(e0[is]*DG+k("aim")/1000-pr)/2+tr;
   auto slat=[&](D y,D z,D w,D a){D co=cos(a),si=sin(a);D sh=max(0.,z-si*w/2-zh+.001);D y1=y-co*w/2,z1=z-si*w/2-sh,y2=y+co*w/2,z2=z+si*w/2-sh;add(y1,z1,y2,z2,MIR,rs);D t=.0004;add(y1+si*t,z1-co*t,y1-si*t,z1+co*t,BLK,0);};
   for(int i=0;i<9;i++){D f=(i+.5)/9;slat(-.088+.08*f,zl+.393*f,.069,a);}
   bool lo=(is==0||is==4);for(int i=1;i<9;i++){D f=i/9.;slat(-.088+.08*f+.079,zl+.393*f,.07,lo?a:0);}
   add(0,zh,12,zh,MIR,rf);add(-.118,zl,7.96,zl,MIR,rf);add(0,2.6,7.96,2.6,DIF,.85);add(7.96,2.6,7.96,zl,BLK,0);add(12,zl,12,zh,MIR,rf);
   add(-.1,3,0,3,GLASSOUT,0);add(-.28,2.5,-.1,3,GLASSOUT,0);add(-.28,2.5,0,2.5,BLK,0);
   D h=.393/26;for(int j=0;j<26;j++){D f=(j+.5)/26,y=8.74+2.8*f,z=zl+.393*f,ta=8.33+3.16*f;D al=atan2(-(z-.8),ta-y)/2;D L=1.2*h/fabs(sin(al));add(y-cos(al)*L/2,min(zh-.0005,z-sin(al)*L/2),y+cos(al)*L/2,z+sin(al)*L/2,STR,rt,2*4.8*DG,tan(.8*DG));}
   if(k("wp")>0)add(12,.8,12,2.6,MIR,rsl_w,0,tan(14*DG));else add(12,.8,12,2.6,DIF,.6);add(12,0,12,.8,DIF,.6);add(0,0,0,2.6,DIF,.6);
  }
  add(0,0,12,0,DIF,.3);add(8,.8,12,.8,TAB,.3);
  long N=k("n");D Fs=160000*cos(el)*cos(az),Fk=15000,F=Fs+Fk;D er=own?(des==1?.002:.003):k("err");
  Out O[4];vector<thread>th;
  for(int t=0;t<4;t++)th.emplace_back([&,t]{Out&o=O[t];mt19937_64 g(977*t+is+1);uniform_real_distribution<D>U(0,1);normal_distribution<D>G(0,1);
   for(long n=0;n<N/4;n++){D W=F/(N/4*4);V d;
    if(U(g)*F<Fs){D r=.265*DG*sqrt(U(g)),a=2*PI*U(g),E=el+r*sin(a),A=az+r*cos(a)/cos(el);d={cos(E)*sin(A),cos(E)*cos(A),-sin(E)};}
    else{do{D r=sqrt(U(g)),a=2*PI*U(g);d={r*cos(a),sqrt(max(1e-12,1-r*r)),r*sin(a)};}while(d.z>0);}
    V x={4*U(g),0,2.5+.5*U(g)};
    if(des==0)W*=.9;
    if(des==1){x.y=-.3;W*=Tg(d.y)*(own?.95:k("dirtV"));}
    if(des==2){D s;D ci,dt;D zt=x.z-d.z/d.y*.1;// height at y=-.1
     if(zt>=3){s=(3-x.z)/-d.z;ci=-d.z;dt=k("dirtT");}
     else{D ny=.5/hypot(.5,.18),nz=-.18/hypot(.5,.18);ci=d.y*ny+d.z*nz;s=-(((-.1-x.y)*ny+(3-x.z)*nz))/ci;dt=k("dirtS");}
     D xb=x.x-s*d.x;if(xb<0||xb>4){s=(xb<0?x.x:x.x-4)/d.x*(1-1e-9);ci=fabs(d.x);dt=k("dirtS");}
     W*=Tg(ci)*dt;x.x-=s*d.x;x.y-=s*d.y;x.z-=s*d.z;}
    D W0=F/N;D eps=1e-8;
    x.x+=eps*d.x;x.y+=eps*d.y;x.z+=eps*d.z;
    for(int b=0;b<500;b++){D best=1e9;int id=-1,kind=0;
     for(int i=0;i<(int)S.size();i++){Sg&s=S[i];D den=d.y*s.ny+d.z*s.nz;if(fabs(den)<1e-13)continue;D q=((s.y-x.y)*s.ny+(s.z-x.z)*s.nz)/den;if(q<1e-8||q>=best)continue;D u=(x.y+q*d.y-s.y)*s.ty+(x.z+q*d.z-s.z)*s.tz;if(u<0||u>s.L)continue;best=q;id=i;kind=0;}
     if(!B.empty()&&(x.y<.16||d.y<0))for(int i=0;i<(int)B.size();i++){Bl&s=B[i];D nx=s.ty,ny=-s.tx,den=d.x*nx+d.y*ny;if(fabs(den)<1e-13)continue;D q=((s.x-x.x)*nx+(s.y-x.y)*ny)/den;if(q<1e-8||q>=best)continue;D u=(x.x+q*d.x-s.x)*s.tx+(x.y+q*d.y-s.y)*s.ty;if(u<0||u>s.L)continue;D z=x.z+q*d.z;if(z<s.za||z>s.zb)continue;best=q;id=i;kind=1;}
     D sx=d.x>0?(4-x.x)/d.x:d.x<0?-x.x/d.x:1e9;if(sx<best){best=sx;kind=2;}
     if(best>1e8){o.lost[0]+=W;break;}
     // blade edges
     if(des==1){D y0=x.y,y1=x.y+best*d.y;for(D yy:{-.149,.004}){if((y0-yy)*(y1-yy)<0){D z=x.z+(yy-y0)/d.y*d.z;if((yy<0)==(z<2.6)){D l=.0005*59/4;o.lost[1]+=W*l;W*=1-l;}}}}
     x.x+=best*d.x;x.y+=best*d.y;x.z+=best*d.z;V m;int mat;D r,cu=0,xr=0,u=0;bool ridge=false;
     if(kind==0){Sg&s=S[id];m={0,s.ny,s.nz};mat=s.m;r=s.r;cu=s.curv;xr=s.xr;if(cu)u=((x.y-s.y)*s.ty+(x.z-s.z)*s.tz)/s.L-.5;}
     else if(kind==1){Bl&s=B[id];m={s.ty,-s.tx,0};mat=MIR;r=rs;}
     else{m={d.x>0?-1.:1.,0,0};x.x=d.x>0?4-1e-12:1e-12;mat=DIF;r=.6;
      if(x.y<0){if(des==1){mat=MIR;r=k("box");}else mat=GLASSOUT;}
      else if(des==1){if(x.z>2.6){mat=MIR;r=rf;}else r=x.y>5.85?wp:.6;}
      else if(des==2){if(x.z>2.6){mat=MIR;r=rf;xr=tan(8*DG);ridge=true;}else if(k("wp")>0&&x.y>8&&x.z>.8){mat=MIR;r=rsl_w;xr=tan(14*DG);ridge=true;}}}
     if(m.x*d.x+m.y*d.y+m.z*d.z>0){m.x=-m.x;m.y=-m.y;m.z=-m.z;}
     if(mat==GLASSOUT){o.lost[2]+=W;break;}if(mat==BLK){o.lost[1]+=W;break;}
     if(mat==TAB&&d.z<0){int a=min(3,(int)x.x),bb=min(3,max(0,(int)(x.y-8)));o.m[bb*4+a]+=W;}
     o.lost[mat==MIR?3:mat==STR?4:5]+=W*(1-r);W*=r;
     if(mat==DIF||mat==TAB){D q=sqrt(U(g)),a=2*PI*U(g),cz=sqrt(1-q*q);V t1,t2;if(fabs(m.x)>.5){t1={0,1,0};t2={0,0,1};}else{t1={1,0,0};t2={0,-m.z,m.y};}
      D p1=q*cos(a),p2=q*sin(a);d={cz*m.x+p1*t1.x+p2*t2.x,cz*m.y+p1*t1.y+p2*t2.y,cz*m.z+p1*t1.z+p2*t2.z};}
     else{V nn=m;D tx1=er*G(g),tx2=er*G(g);if(kind==0){D a=cu*u+tx1;D cy=m.y*cos(a)-m.z*sin(a),cz=m.z*cos(a)+m.y*sin(a);nn={tx2+(xr?(2*U(g)-1)*xr:0),cy,cz};}
       else if(kind==1){nn.x+=0;nn={m.x-m.y*tx1,m.y+m.x*tx1,tx2};}
       else nn={m.x,tx1+(xr?(2*U(g)-1)*xr:0),tx2};
       D l=sqrt(nn.x*nn.x+nn.y*nn.y+nn.z*nn.z);nn.x/=l;nn.y/=l;nn.z/=l;D dd=2*(d.x*nn.x+d.y*nn.y+d.z*nn.z);d.x-=dd*nn.x;d.y-=dd*nn.y;d.z-=dd*nn.z;
       D q=d.x*m.x+d.y*m.y+d.z*m.z;if(q<=0){d.x-=2*q*m.x;d.y-=2*q*m.y;d.z-=2*q*m.z;}}
     x.x+=1e-9*d.x;x.y+=1e-9*d.y;x.z+=1e-9*d.z;
     if(W<.03*W0){if(U(g)<.2)W*=5;else break;}
    }}});
  for(auto&t:th)t.join();D m[16]={0},l[8]={0},s=0,lo=1e9,hi=0;for(auto&o:O){for(int i=0;i<16;i++)m[i]+=o.m[i];for(int i=0;i<8;i++)l[i]+=o.lost[i]/F*100;}for(D q:m){s+=q/16;lo=min(lo,q);hi=max(hi,q);}
  worst=min(worst,s);printf("(%g,%g) %.0f lx [%.2f %.2f] edge%.1f out%.1f mir%.1f strip%.1f dif%.1f\n",pos[is][0],pos[is][1],s,lo/s,hi/s,l[1],l[2],l[3],l[4],l[5]);}
 printf("WORST %.0f\n",worst);}
