#include <cstdio>
#include <cmath>
#include <vector>
#include <map>
#include <string>
#include <random>
#include <algorithm>
using namespace std;
#include "tab.h"
const double pi=M_PI,rho=1025,R=10,A=pi*100;map<string,double>o;
double g(const string&k,double d){auto i=o.find(k);return i==o.end()?d:i->second;}
const double aa_[6]={.2,.17,.14,.12,.1,.08},ff[6]={.01,.023,.05,.11,.23,.47},pp[6]={0,1.1,2.3,3.9,5,.7};
double U(double t){double s=2.5;if(g("steady",0))return s;for(int i=0;i<6;i++)s+=aa_[i]*sin(2*pi*ff[i]*t+pp[i]);return s;}
double dU(double t){double s=0;if(g("steady",0))return s;for(int i=0;i<6;i++)s+=aa_[i]*2*pi*ff[i]*cos(2*pi*ff[i]*t+pp[i]);return s;}
double in(const vector<double>&x,const vector<double>&y,double v){int n=x.size();int i=0;while(i<n-2&&v>x[i+1])i++;return y[i]+(y[i+1]-y[i])*(v-x[i])/(x[i+1]-x[i]);}
const int N=30;
struct Rot{double r[N],dr,c[N],tw[N],e[N],w1[N],w[N],wqp[N],ap[N],x1[N],x2[N],Qp[N],Vn[N],rh;bool first=1;double T,Q,Mc,Mnc,Iadd=0,FKv=0,clm=0;double cd0;
 void init(bool P){rh=P?1.8:1.5;dr=(R-rh)/N;cd0=g("cd0",.010);for(int i=0;i<N;i++){r[i]=rh+dr*(i+.5);c[i]=P?in(Pr,Pc,r[i]):in(Qr,Qc,r[i]);if(c[i]<.15)c[i]=.15;tw[i]=(P?in(Pr,Pt,r[i]):in(Qr,Qt,r[i]))*pi/180;e[i]=P?in(Pr,Pe,r[i]):0;w[i]=w1[i]=wqp[i]=.75;ap[i]=0;x1[i]=x2[i]=0;
   double b=c[i]/2,a=-(.5+2*e[i]);Iadd+=pi*rho*b*b*b*b*(.125+a*a)*dr;FKv+=3*.685*.16*c[i]*c[i]*dr;}}
 void step(double V,double Vd,double Om,double th,double om,double thdd,double dt){T=Q=Mc=Mnc=0;clm=0;
  double wm=0;for(int i=0;i<N;i++)wm+=w[i]/N;double am=min(.5,max(0.,wm/V));
  for(int i=0;i<N;i++){double Ux=V-w[i],Ut=Om*r[i]*(1+ap[i]),W=hypot(Ux,Ut),ph=atan2(Ux,Ut),be=tw[i]+th,b=c[i]/2,a=-(.5+2*e[i]),tr=-om;
   double q=W*(ph-be)+b*(.5-a)*tr,vn=Ux*cos(be);if(first){Qp[i]=q;Vn[i]=vn;}double d=q-Qp[i];Qp[i]=q;double ds=W*dt/b;
   x1[i]=x1[i]*exp(-.0455*ds)+.165*d;x2[i]=x2[i]*exp(-.3*ds)+.335*d;double cl=2*pi*.95*(q-x1[i]-x2[i])/W;
   double cs=cl>1.05?1.05+.42*tanh((cl-1.05)/.42):cl;clm=max(clm,cs);
   double cd=cd0+.006*(cs-.55)*(cs-.55)+(cl>1.15?.12*min(1.,(cl-1.15)*(cl-1.15)):0);
   double Lc=.5*rho*W*W*c[i]*cs,D=.5*rho*W*W*c[i]*cd,m=pi*rho*b*b;double wd=first?0:(vn-Vn[i])/dt;Vn[i]=vn;
   double Ln=m*(wd+W*tr+b*a*thdd);   // alpha''=-thdd
   double cp=Ut/W,sp=Ux/W;T+=3*dr*((Lc+Ln)*cp+D*sp);Q+=3*dr*r[i]*((Lc+Ln)*sp-D*cp);
   Mc+=Lc*e[i]*c[i]*dr; Mnc+=-dr*m*(b*a*wd-W*b*(.5-a)*tr); // nose-down positive
   double s=max(.02,fabs(sp));double F=2/pi*acos(exp(-1.5*(R-r[i])/(r[i]*s)));if(g("hubloss",1))F*=2/pi*acos(exp(-1.5*(r[i]-rh+.02)/(rh*s)));F=max(F,.05);
   double CT=3*(Lc*cp+D*sp)/(.5*rho*V*V*2*pi*r[i]);double an;if(CT<.96*F)an=.5*(1-sqrt(max(0.,1-CT/F)));else an=(18*F-20-3*sqrt(max(0.,CT*(50-36*F)+12*F*(3*F-4))))/(36*F-50);an=min(.9,max(-.2,an));
   double t1=1.1/(1-1.3*am)*R/V,t2=(.39-.26*r[i]*r[i]/100)*t1,wq=an*V;if(first)wqp[i]=wq;double H=wq+.6*t1*(wq-wqp[i])/dt;wqp[i]=wq;
   w1[i]+=(H-w1[i])*(1-exp(-dt/t1));w[i]+=(w1[i]-w[i])*(1-exp(-dt/t2));
   double apq=3*r[i]*(Lc*sp-D*cp)/(4*pi*rho*r[i]*r[i]*r[i]*F*max(.3,Ux)*Om);ap[i]+=(min(.6,max(-.1,apq))-ap[i])*min(1.,dt/.5);}
  first=0;}
};
struct Res{double num,F,P,mn,mx,clm,ex;};
void cpct(){Rot q;double best=0;for(double l=4;l<8;l+=.25){Rot x;x.init(0);for(int k=0;k<20000;k++)x.step(2.5,0,l*.25,0,0,0,.005);printf("Q lam %.2f Cp %.4f Ct %.4f\n",l,x.Q*l*.25/(.5*rho*A*15.625),x.T/(.5*rho*A*6.25));}}
Res P(double M0,double Tref){Rot x;x.init(1);double Om=g("Om",1.591),dt=g("dt",.005),th=0,om=0,ac=0,z=0,I=0,em=0,dl=0,u1=2.5,u2=2.5,nT=0,nU=0;mt19937 rg(g("seed",1));normal_distribution<double>nd;
 double ctl=g("trim",1),I0=300+x.Iadd,hy=g("hyst",.01);vector<double>buf(int(.04*g("slow",1)/dt),0.);size_t bi=0;double n=0,s=0,s2=0,p=0,mn=1e9,mx=0,cl=0,tm=9,tM=-9;double sl=g("slow",1);
 long i=0;for(double t=-120;t<600;t+=dt,i++){double u=U(t),ud=dU(t);x.step(u,ud,Om,th,om,ac,dt);double F=x.T+x.FKv*rho*ud+.5*rho*.57*pow(.75*u,2)+rho*17*1.1*ud;
  z=max(-1.,min(1.,z+om*dt/.004));double Ms=M0*(1+dl+1.203*th+2.249*th*th+15.08*th*th*th);
  ac=(x.Mc+x.Mnc-Ms-hy*M0*z)/I0;if(g("lock",0))ac=0;om+=ac*dt;th+=om*dt;
  if(ctl){if(i%int(.1/dt)==0){nT=nd(rg)*.002*g("noise",1);nU=nd(rg)*.01*g("noise",1);}double y=buf[bi];buf[bi]=(F-Tref)/Tref+nT;bi=(bi+1)%buf.size();em+=(y-em)*dt/(.05*sl);double a1=(u+nU-u1)/.25;u1+=a1*dt;double a2=(u1-u2)/.25;u2+=a2*dt;if(t>-100)I=max(-.4,min(.4,I+1.5*em*dt));
   double ff=g("ff",1);double cmd=t>-100?-(g("Kp",1)*em+I)-ff*(.0434*a2+.0978*(a1-a2)):0;dl+=(max(-.3,min(.3,cmd))-dl)*dt/(.1*sl);}
  if(t>=0){n++;s+=F;s2+=F*F;p+=x.Q*Om*g("eta",.912)-5e3;mn=min(mn,F);mx=max(mx,F);cl=max(cl,x.clm);tm=min(tm,th);tM=max(tM,th);}}
 double m=s/n;return{100*sqrt(s2/n-m*m)/m,m/1e3,p/n/1e3,mn/1e3,mx/1e3,cl,(tM-tm)*57.3};}
Res Qd(){double Kb=0,b=0,lb=0;for(double l=4;l<7.5;l+=.1){Rot x;x.init(0);for(int k=0;k<8000;k++)x.step(2.5,0,l*.25,0,0,0,.01);double cp=x.Q*l*.25;if(cp>b){b=cp;lb=l;Kb=x.Q/pow(l*.25,2);}}
 Rot x;x.init(0);double dt=.005,Om=lb*.25,Kq=Kb*g("K",1);for(int k=0;k<20000;k++)x.step(2.5,0,Om,0,0,0,dt);
 const int n=60;double L0=150,S=.58,k0=g("stiff",1);auto sg=[&](double l){return 2*(.17e6+.12e6/l)*(l-1/l/l);};double F0=x.T+.5*rho*2*6.25;double la=3;for(int k=0;k<99;k++)la-=(sg(la)*S-F0)/((sg(la+1e-4)-sg(la))/1e-4*S);
 double Et=(sg(la+1e-3)-sg(la-1e-3))/2e-3,l0=L0/n,s0=F0/S;vector<double>X(n+1),V(n+1,0.),q1(n,la),q2(n,la),Te(n);for(int i=0;i<=n;i++)X[i]=i*l0*la;double mr=930*S*l0,per=3*sqrt(4*pi*S/la/3);
 double N_=0,s=0,s2=0,p=0,mn=1e9,mx=0,cl=0,a=1e9,B=-1e9;double Vh=g("Vh",120);
 for(double t=-1500;t<600;t+=dt){double u=U(t),ud=dU(t),v=u-V[n];x.step(v,0,Om,0,0,0,dt);Om+=dt*(x.Q-Kq*Om*Om)/9e5;
  for(int i=0;i<n;i++){double l=(X[i+1]-X[i])/l0;q1[i]+=dt/.6*(l-q1[i]);q2[i]+=dt/6*(l-q2[i]);Te[i]=S*(s0+k0*(sg(l)-s0)+.065*k0*Et*(2*l-q1[i]-q2[i]));}
  for(int i=1;i<=n;i++){double sgm=(X[min(i+1,n)]-X[i-1])/2,rel=u-V[i];double f=(i<n?Te[i]:0)-Te[i-1]+.5*rho*.003*per*sgm*fabs(rel)*rel;double m=mr;if(i==n){m=mr/2+250e3;f+=x.T+.5*rho*2*v*fabs(v)+rho*Vh*1.1*ud;}else f+=rho*S*l0*ud;V[i]+=dt*f/m;}
  for(int i=1;i<=n;i++)X[i]+=dt*V[i];
  if(t>=0){double F=Te[0];N_++;s+=F;s2+=F*F;p+=Kq*Om*Om*Om*g("eta",.912)-5e3;mn=min(mn,F);mx=max(mx,F);cl=max(cl,x.clm);a=min(a,X[n]);B=max(B,X[n]);}}
 double m=s/N_;return{100*sqrt(s2/N_-m*m)/m,m/1e3,p/N_/1e3,mn/1e3,mx/1e3,cl,B-a};}
void pr(const char*n,Res r){printf("%-26s num %.3f F %.1f Pel %.1f [%.0f %.0f] CL %.2f range %.2f\n",n,r.num,r.F,r.P,r.mn,r.mx,r.clm,r.ex);fflush(stdout);}
int main(){cpct();
 o["trim"]=0;double M=47621;for(int k=0;k<6;k++){Res r=P(M,1);M*=1+1.0*(814/r.F-1);}printf("M0 %.0f\n",M);pr("P no trim",P(M,1));o.clear();
 auto t=[&](const char*n,map<string,double>m){o=m;pr(n,P(M,814e3));o.clear();};
 t("P nominal",{});t("P dt/2",{{"dt",.0025}});t("P no hub loss",{{"hubloss",0}});t("P noise x3",{{"noise",3}});t("P no ff",{{"ff",0}});t("P slow1.5",{{"slow",1.5}});t("P hyst x2",{{"hyst",.02}});t("P locked",{{"lock",1},{"trim",0}});t("P cd .013",{{"cd0",.013}});t("P Om 1.5",{{"Om",1.5}});t("P Om 1.45",{{"Om",1.45}});t("P Om 1.68",{{"Om",1.68}});
 auto q=[&](const char*n,map<string,double>m){o=m;pr(n,Qd());o.clear();};
 q("Q nominal",{});q("Q no hull inertia",{{"Vh",0}});q("Q stiff x1.5",{{"stiff",1.5}});q("Q stiff x3",{{"stiff",3}});q("Q cd .013",{{"cd0",.013}});q("Q K1.1",{{"K",1.1}});q("Q K0.9",{{"K",.9}});}
