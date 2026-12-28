// Problem 2: tidal rotor on a very soft rubber tether. Time simulation.
// Rotor: blade elements with annular dynamic inflow; tether: distributed mass, Mooney-Rivlin rubber + hysteresis + skin friction.
#include <cstdio>
#include <cmath>
#include <vector>
#include <map>
#include <string>
#include <cstdlib>
using namespace std;
const double PI=M_PI, rho=1025, R=10, A=PI*R*R;
double amp[6]={.20,.17,.14,.12,.10,.08},frq[6]={.01,.023,.05,.11,.23,.47},pha[6]={0,1.1,2.3,3.9,5.0,.7};
map<string,double> p={{"L0",100},{"S0",0.60},{"C1",0.17e6},{"C2",0.12e6},{"ncord",3},{"rhor",930},{"Cf",0.003},
 {"tand",0.05},{"M",250e3},{"J",9e5},{"CdA",2.0},{"lamD",4.8},{"ClD",0.8},{"aD",0.30},{"Cd0",0.010},{"pitch",0.0},{"Kf",1.0},
 {"g",0.0},{"gi",0.0},{"Fset",800e3},{"fixed",0},{"etaG",0.94},{"frozen",0},{"runup",3000},{"seed",0},{"rhub",1.5},{"out",0},{"tau",1},{"um",2.5},{"scale",1},{"bt",0},{"dt",0.005},{"N",60},{"x0off",0},{"ph",0}};
double uu(double t){double s=p["um"]; for(int i=0;i<6;i++) s+=p["scale"]*amp[i]*sin(2*PI*frq[i]*t+pha[i]+p["ph"]*(i+1)*(i+1)); return s;}
const int NB=16; double r_[NB],dr,ch[NB],tw[NB],w[NB],tipl[NB];
void blade(){double rh=p["rhub"];dr=(R-rh)/NB;double l=p["lamD"],a=p["aD"],Cl=p["ClD"];
 for(int i=0;i<NB;i++){r_[i]=rh+dr*(i+.5);double x=l*r_[i]/R;
  double ap=.5*(sqrt(1+4*a*(1-a)/(x*x))-1);double phi=atan((1-a)/(x*(1+ap)));
  double f=1.5*(R-r_[i])/(r_[i]*sin(phi));double F=2/PI*acos(exp(-f));
  // chord from momentum: sigma Cl cos/(4 F sin^2)=a/(1-a)
  double sig=a/(1-a)*4*F*sin(phi)*sin(phi)/(Cl*cos(phi)); ch[i]=sig*2*PI*r_[i]/3; ch[i]=fmin(ch[i],2.6);
  double al=Cl/(2*PI*.95)-4*PI/180; tw[i]=phi-al; w[i]=a*2.5; }}
void polar(double al,double&Cl,double&Cd){ // cambered 18-21 % section, zero lift at -4 deg, smooth stall
 double a0=al+4*PI/180; double lin=2*PI*.95*a0; double lim=1.35; Cl=lin/pow(1+pow(fabs(lin)/lim,6),1./6); double d=(Cl-.6); double ex=fmax(0.,fabs(lin)-1.15);
 Cd=p["Cd0"]+.004*d*d+.12*ex*ex;}
// quasi steady blade loads for annular axial induction w (m/s); returns thrust, torque, and w_qs
void rotor(double V,double Om,double&T,double&Q,double dt){T=Q=0; 
 for(int i=0;i<NB;i++){double Va=V-w[i],x=Om*r_[i];double Vt=x;double phi,Cl,Cd,F,ap=0;
  for(int k=0;k<4;k++){Vt=x*(1+ap);phi=atan2(Va,Vt);polar(phi-(tw[i]+p["pitch"]*PI/180),Cl,Cd);
   double f=1.5*(R-r_[i])/(r_[i]*fmax(.02,fabs(sin(phi))));F=fmax(.05,2/PI*acos(exp(-f)));
   double Ft=.5*rho*(Va*Va+Vt*Vt)*3*ch[i]*(Cl*sin(phi)-Cd*cos(phi)); // per m
   double n=Ft/(4*PI*r_[i]*rho*F*fmax(.3,Va)*x); ap=.5*ap+.5*fmin(.5,n);}
  double W2=Va*Va+Vt*Vt;double Fn=.5*rho*W2*3*ch[i]*(Cl*cos(phi)+Cd*sin(phi)),Ft=.5*rho*W2*3*ch[i]*(Cl*sin(phi)-Cd*cos(phi));
  T+=Fn*dr;Q+=Ft*r_[i]*dr;
  double ct=Fn/(.5*rho*V*V*2*PI*r_[i]*F); double a; // local coefficient incl. tip loss, Buhl-type high-load branch
  if(ct<.96)a=.5*(1-sqrt(1-ct)); else a=(18-20-3*sqrt(ct*(50-36)+12*(3-4)*1.0+0))/(36-50.);
  if(a>.95||a!=a)a=.95;
  double tau=p["tau"]*1.1/(1-1.3*fmin(a,.5))*R/V*(.39-.26*pow(r_[i]/R,2))*2; // Oye-like time constant
  if(dt<=0)w[i]+=.2*(a*V-w[i]);else w[i]+=(a*V-w[i])*(1-exp(-dt/tau));}}
int main(int c,char**v){for(int i=1;i<c;i++){string s=v[i];size_t e=s.find('=');p[s.substr(0,e)]=atof(s.substr(e+1).c_str());}
 blade();
 if(p["out"]==2){for(int i=0;i<NB;i++)printf("r %.3f chord %.3f twist %.2f deg\n",r_[i],ch[i],tw[i]*180/PI);}
 double T,Q,best=0,Kopt=0,lamb=0;
 for(double l=2.5;l<9;l+=.1){for(int k=0;k<300;k++)rotor(2.5,l*.25,T,Q,0);double cp=Q*l*.25/(.5*rho*A*15.625),ct=T/(.5*rho*A*6.25);
  if(p["out"]>=2&&fmod(l+.001,.5)<.05)printf("lam %.1f Cp %.4f Ct %.4f\n",l,cp,ct); if(cp>best){best=cp;lamb=l;Kopt=Q/pow(l*.25,2);} }
 double K=Kopt*p["Kf"];
 // operating point
 double Om=lamb*.25;for(int k=0;k<20000;k++){rotor(2.5,Om,T,Q,0);Om+=.02*(Q-K*Om*Om)/1e6*1.;}
 double Cp0=Q*Om/(.5*rho*A*15.625),Ct0=T/(.5*rho*A*6.25);
 // tether
 const int N=(int)p["N"]; double L0=p["L0"],S0=p["S0"],C1=p["C1"],C2=p["C2"],l0=L0/N; vector<double>X(N+1),Vx(N+1,0.),e1(N,0.),e2(N,0.),Te(N);
 auto sig=[&](double la){return 2*(C1+C2/la)*(la-1/(la*la));};
 double hull=.5*rho*p["CdA"]*6.25;double F0=T+hull,la=2;for(int k=0;k<100;k++){la-=(sig(la)*S0-F0)/((sig(la+1e-4)-sig(la))/1e-4*S0);}
 double Er=(sig(la+1e-3)-sig(la-1e-3))/2e-3; double kt=Er*S0/L0;
 for(int i=0;i<=N;i++)X[i]=i*l0*la; vector<double> q1(N,la),q2(N,la);
 double mr=p["rhor"]*S0*l0; double Af=S0/la, per=p["ncord"]*sqrt(4*PI*Af/p["ncord"]);
 double t0=-p["runup"],dt=p["dt"]; bool fix=p["fixed"]; double x0=X[N];
 double n=0,sF=0,sF2=0,sP=0,sPe=0,sT=0,sT2=0,xm=1e9,xM=-1e9,Fm=1e12,FM=0,sx=0,sx2=0,lmin=99,lmax=0,Pmin=1e12,Pmax=0,integ=0,sU3=0,smd=0,Fmeas=F0,qmax=0;
 // harmonic projection for tension
 long steps=(long)((600-t0)/dt);double nextp=0;
 for(long s=0;s<steps;s++){double t=t0+s*dt;double um=uu(p["frozen"]?t-(X[N]-x0)/2.5:t);
  double Vr=um-(fix?0:Vx[N]);if(p["bt"]!=0){static double pb=0;static double T0=T;pb+=dt/.15*(p["bt"]*(T/T0-1)-pb);p["pitch"]=pb;}rotor(Vr,Om,T,Q,dt);
  double hd=.5*rho*p["CdA"]*fabs(Vr)*Vr;
  // tether
  double Fa;
  if(!fix){for(int i=0;i<N;i++){double l=(X[i+1]-X[i])/l0;double Ed=Er*p["tand"]; // two Maxwell arms -> loss factor about tand from 0.02 to 0.5 Hz
     q1[i]+=dt/.6*(l-q1[i]);q2[i]+=dt/6.*(l-q2[i]);
     Te[i]=S0*(sig(l)+1.3*Ed*((l-q1[i])+(l-q2[i])));}
   Fa=Te[0];
   for(int i=1;i<=N;i++){double m=(i<N)?mr*1.0:mr/2+p["M"];double seg=(X[min(i+1,N)]-X[i-1])/2;double rel=um-Vx[i];
     double f=(i<N?Te[i]:0)-Te[i-1]+.5*rho*p["Cf"]*per*seg*fabs(rel)*rel; if(i==N)f+=T+hd; Vx[i]+=dt*f/m;}
   for(int i=1;i<=N;i++)X[i]+=dt*Vx[i];
  } else Fa=T+hd;
  // controller on land: sees anchor force and shaft speed only
  Fmeas+=dt/.2*(Fa-Fmeas); double err=(Fmeas-p["Fset"])/p["Fset"]; integ+=dt*err; integ=fmax(-5.,fmin(5.,integ));
  double kk=1+p["g"]*err+p["gi"]*integ;kk=fmax(.4,fmin(2.2,kk));
  double Tg=K*kk*Om*Om; Om+=dt*(Q-Tg)/p["J"];
  if(t>=0){n++;sF+=Fa;sF2+=Fa*Fa;double P=Tg*Om;sP+=P;sPe+=P*p["etaG"];sT+=T;sT2+=T*T;double x=X[N]-x0;xm=fmin(xm,x);xM=fmax(xM,x);sx+=x;sx2+=x*x;Fm=fmin(Fm,Fa);FM=fmax(FM,Fa);double l=Om*R/Vr;lmin=fmin(lmin,l);lmax=fmax(lmax,l);Pmin=fmin(Pmin,P);Pmax=fmax(Pmax,P);qmax=fmax(qmax,Tg);
   if(p["out"]==1&&t>=nextp){printf("%.1f %.3f %.3f %.3f %.1f %.1f %.3f\n",t,um,Vr,X[N]-x0,Fa/1e3,P/1e3,l);nextp+=1;}}
 }
 double mF=sF/n,sd=sqrt(sF2/n-mF*mF);
 printf("num=%.3f%% meanF=%.1f kN Pshaft=%.1f Pel=%.1f kW Cp*=%.4f(l=%.1f) op Cp %.4f Ct %.4f | la=%.2f k=%.2f kN/m Lstr=%.0f x[%.1f,%.1f] sd %.2f lam[%.2f,%.2f] F[%.0f,%.0f] P[%.0f,%.0f] rotorT sd %.2f%% sigma %.2f MPa Tg max %.0f kNm\n",100*sd/mF,mF/1e3,sP/n/1e3,sPe/n/1e3,best,lamb,Cp0,Ct0,la,kt/1e3,L0*la,xm,xM,sqrt(sx2/n-sx*sx/n/n),lmin,lmax,Fm/1e3,FM/1e3,Pmin/1e3,Pmax/1e3,100*sqrt(sT2/n-sT*sT/n/n)/(sT/n),F0/S0/1e6,qmax/1e3);
}
