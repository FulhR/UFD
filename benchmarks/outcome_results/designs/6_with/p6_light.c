/* Ray tracer for problem 6. gcc -O3 -fopenmp p6_light.c -lm -o p6_light ; ./p6_light key=value ...  Units m, rad, lm. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <complex.h>
#define PI M_PI
typedef struct{unsigned long s;}R; static inline double U(R*r){r->s^=r->s<<13;r->s^=r->s>>7;r->s^=r->s<<17;return (r->s>>11)*(1.0/9007199254740992.0);}
static double G(R*r){return sqrt(-2*log(1-U(r)))*cos(2*PI*U(r));}
struct P{char*k;double v;}P[]={
{"rays",1e6},{"dev",1},{"tglass",0},{"nar",1.22},{"dar",175},{"dirt",0.95},{"absg",0.01},
{"ns",15},{"c1",1.57},{"c2",2.3},{"z2",0.474},{"e2",40},{"cs",0.12},{"ts",0.0005},{"rs",0.97},{"nb",59},{"cb",0.145},{"tb",0.0005},{"rb",0.97},{"wedge",0},{"gap",0.003},{"nfi",1},{"fr",0.33},{"sl",0.0},{"hood",1},{"zin",2.6},{"sill",0},{"dbg",0},
{"rf",0.95},{"nf",6},{"spread",0.2},{"sq",0.56},{"zt",2.8},{"D",8},{"ftop",2.992},{"fbot",2.604},{"y0",8.21},{"y1",11.95},
{"slope",0.002},{"ceilm",0.95},{"retro",0},{"rr",0.95},{"yr",5.85},{"wallup",0.95},{"wall",0.6},{"walltab",0.9},{"mwall",0},{"lid",0},{"floor",0.3},{"upm",0},{"track",0.0},{"support",0.98},{"sky",1},{"sun",1},{"lidT",0},{"only",-1},{"facetflip",0},{"boxin",0.95},{"horiz",0},{0,0}};
static double pv(const char*k){for(int i=0;P[i].k;i++)if(!strcmp(P[i].k,k))return P[i].v;fprintf(stderr,"no %s\n",k);exit(1);}
/* glass with porous silica layers on both faces, eye-weighted */
static double tab[92];
static double Tar(double th,double n1,double d){double num=0,den=0;double ng=1.52,s0=sin(th),c0=cos(th);
 double c1=sqrt(1-s0*s0/n1/n1),cg=sqrt(1-s0*s0/ng/ng);
 for(double l=440;l<=680;l+=10){double w=exp(-0.5*pow((l-557)/43,2));double ph=2*PI*n1*d*c1/l;double T=0;
  for(int p=0;p<2;p++){double e0=p?1/c0:c0,e1=p?n1/c1:n1*c1,eg=p?ng/cg:ng*cg;
   double complex B=cos(ph)+I*sin(ph)*eg/e1,C=I*e1*sin(ph)+eg*cos(ph);double Rr=pow(cabs((e0*B-C)/(e0*B+C)),2);
   T+=0.5*(1-Rr)*(1-Rr)/(1-Rr*Rr);} num+=w*T;den+=w;} return num/den;}
static double Tg(double cosi){double a=acos(cosi)*180/PI;int i=a;if(i>88)return 0;double f=a-i;return tab[i]*(1-f)+tab[i+1]*f;}
typedef struct{double y0,z0,y1,z1,ny,nz,x0,x1;double r;int type;double curv;double len,ty,tz;}Seg; /* sheets along x; type 0 mirror,1 facet,2 black */
typedef struct{double x0,y0,x1,y1,nx,ny;double len,tx,ty,za,zb;}Bl;
static Seg S[400];static int nS;static Bl B[600];static int nB;static double bz0,bz1;
static void seg(double y0,double z0,double y1,double z1,double r,int type,double curv){Seg*s=&S[nS++];s->y0=y0;s->z0=z0;s->y1=y1;s->z1=z1;s->len=hypot(y1-y0,z1-z0);s->ty=(y1-y0)/s->len;s->tz=(z1-z0)/s->len;s->ny=-s->tz;s->nz=s->ty;s->r=r;s->type=type;s->curv=curv;}
static void refl(double*d,double nx,double ny,double nz,double sg,R*r){ nx+=sg*G(r);ny+=sg*G(r);nz+=sg*G(r);double n=1/sqrt(nx*nx+ny*ny+nz*nz);nx*=n;ny*=n;nz*=n;double k=2*(d[0]*nx+d[1]*ny+d[2]*nz);d[0]-=k*nx;d[1]-=k*ny;d[2]-=k*nz;}
static void lamb(double*d,int ax,int sgn,R*r){double u=U(r),a=2*PI*U(r),s=sqrt(u),c=sqrt(1-u);d[ax]=sgn*c;d[(ax+1)%3]=s*cos(a);d[(ax+2)%3]=s*sin(a);}
/* cube corner sheet: real trace in a stepped cubic lattice, returns weight */
static double cubes(double*d,double rr,R*r){double a[3]={1/sqrt(3),1/sqrt(3),1/sqrt(3)};double u[3]={1/sqrt(2),-1/sqrt(2),0},v[3]={1/sqrt(6),1/sqrt(6),-2/sqrt(6)};
 double dc[3],p[3];double q1=U(r)*6*sqrt(2),q2=U(r)*6*sqrt(6);for(int i=0;i<3;i++){dc[i]=-d[2]*a[i]+d[0]*u[i]+d[1]*v[i];p[i]=3*a[i]/sqrt(3)+q1*u[i]+q2*v[i];}
 double w=1;int c[3];for(int i=0;i<3;i++)c[i]=floor(p[i]);
 for(int n=0;n<400;n++){double tb=1e9;int ax=0;for(int i=0;i<3;i++){double t=dc[i]>0?(c[i]+1-p[i])/dc[i]:dc[i]<0?(c[i]-p[i])/dc[i]:1e9;if(t<0)t=0;if(t<tb){tb=t;ax=i;}}
  for(int i=0;i<3;i++)p[i]+=tb*dc[i];int s=dc[ax]>0?1:-1;
  if(c[0]+c[1]+c[2]+s<0){dc[ax]=-dc[ax];w*=rr;p[ax]=s>0?c[ax]+1:c[ax];}else c[ax]+=s;
  if(p[0]+p[1]+p[2]>3.0001&&dc[0]+dc[1]+dc[2]>0)break;}
 double z=0,x=0,y=0;for(int i=0;i<3;i++){z+=dc[i]*a[i];x+=dc[i]*u[i];y+=dc[i]*v[i];}
 if(z<=1e-6)return 0; d[0]=x;d[1]=y;d[2]=-z;return w;}
static double SUN[5][2]={{25,0},{45,0},{65,0},{40,45},{20,-50}};
int main(int ac,char**av){for(int i=1;i<ac;i++){char*e=strchr(av[i],'=');*e=0;int ok=0;for(int j=0;P[j].k;j++)if(!strcmp(P[j].k,av[i])){P[j].v=atof(e+1);ok=1;}if(!ok){fprintf(stderr,"bad %s\n",av[i]);return 1;}}
 double n1=pv("nar"),d1=pv("dar");if(d1==0){double s=sin(65*PI/180);d1=557/(4*n1*sqrt(1-s*s/n1/n1));if(pv("horiz"))d1=557/(4*n1);}
 for(int i=0;i<92;i++){double th=(i>89?89.5:i)*PI/180;tab[i]=pv("tglass")>0?pv("tglass"):Tar(th,n1,d1)*exp(-pv("absg")/sqrt(1-pow(sin(th)/1.52,2)))*pv("dirt");}
 fprintf(stderr,"glass T (with dirt) 0:%.3f 45:%.3f 65:%.3f 75:%.3f layer %.0f nm\n",tab[0],tab[45],tab[65],tab[75],d1);
 int dev=pv("dev");long N=pv("rays");double worst=1e9;
 int ns=pv("ns"),nb=pv("nb"),nf=pv("nf");double cs=pv("cs"),cb=pv("cb"),slope=pv("slope"),rs=pv("rs"),rb=pv("rb"),rf=pv("rf");
 double yr=pv("yr"),ceilm=pv("ceilm"),rr=pv("rr"),wallup=pv("wallup"),wall=pv("wall"),walltab=pv("walltab"),fl=pv("floor"),boxin=pv("boxin"),support=pv("support"),lidT=pv("lidT");int retro=pv("retro"),mwall=pv("mwall");
 for(int is=0;is<5;is++){ if(pv("only")>=0&&is!=(int)pv("only"))continue; double e=SUN[is][0]*PI/180,a=SUN[is][1]*PI/180;double sd[3]={cos(e)*sin(a),cos(e)*cos(a),-sin(e)};
  double ee=atan2(-sd[2],sd[1]);double dyh=hypot(sd[1],sd[2]);double phi=atan2(sd[0],dyh);
  nS=nB=0;double H=0.5,yf=-0.29;
  if(dev==1){double sl=pv("sl"),kk0=0.4226*(1+2.1445*sl),X1=kk0/(1+kk0);double t=pv("ts");yf=-0.3+pv("gap");double yF=yf;
   #define YF(z) (yF+sl*((z)-2.5))
   #define AIM(z) ((pv("zt")+((z)-2.75)*pv("sq")-(z))/pv("D"))
   int nfi=pv("nfi");double fr=pv("fr");double p=H/(ns+nfi*fr+(nfi?fr:1)*X1),c1=pv("c1")*p,c2=pv("c2")*p,y2;
   if(is==2)fprintf(stderr,"pitch %.4f chord1 %.4f chord2 %.4f\n",p,c1,c2);
   double zf0=2.5+X1*p*(nfi?fr:1);
   for(int i=0;i<ns+nfi;i++){double pi_=i<nfi?p*fr:p;double zf=zf0;zf0+=pi_;yf=YF(zf);double sc=pi_/p;
     double del=AIM(zf-0.21*pi_);double th=(ee-del)/2+pv("track")/1000;double L=c1*sc,t65=(65*PI/180-del)/2;double room=(zf-2.5)/sin(t65)*0.995;if(L>room)L=room;
     seg(yf,zf,yf+L*cos(th),zf-L*sin(th),rs,0,0);seg(yf-t*sin(th),zf-t*cos(th),yf,zf,0.0,2,0);
     if(c2>0){double z2=zf+pv("z2")*pi_;if(z2>2.999)continue;y2=YF(z2)+c1+0.002;double de=AIM(z2-0.21*pi_);double t2=ee*180/PI<pv("e2")?(ee-de)/2:0;double L2=c2*sc,rm=(z2-2.501)/sin((40*PI/180)/2);if(L2>rm)L2=rm;
       if(L2>0.001){seg(y2,z2,y2+L2*cos(t2),z2-L2*sin(t2),rs,0,0);seg(y2-t*sin(t2),z2-t*cos(t2),y2,z2,0.0,2,0);}}}
   yf=yF;
   bz0=2.5;bz1=3.0;for(int bk=0;bk<2;bk++){double yb=bk?0.004+cb/2:-0.004-cb/2;if(!bk&&YF(2.6)+c1+c2+0.002>-0.004-cb)printf("blades do not fit\n");if(bk&&YF(3.0)+c1+c2+.002>0.0)printf("slats do not fit\n");
   for(int j=0;j<nb;j++){double x=(j+0.5)*4.0/nb,an=phi/2;Bl*b=&B[nB++];b->x0=x-cb/2*sin(an);b->x1=x+cb/2*sin(an);b->y0=yb-cb/2*cos(an);b->y1=yb+cb/2*cos(an);b->len=cb;b->tx=sin(an);b->ty=cos(an);b->nx=b->ty;b->ny=-b->tx;b->za=bk?2.6:2.5;b->zb=bk?3.0:2.6;}}
   double zb=pv("fbot"),zt=pv("ftop"),h=(zt-zb)/nf,ya=pv("y0"),yl=pv("y1");
   for(int i=0;i<nf;i++){double yc=ya+(i+0.5)*(yl-ya)/nf;double zl=zb+i*h;seg(yc-h/2,zl+h,yc+h/2,zl,rf,1,pv("spread"));}
  }
  if(dev==2){for(int i=1;i<20;i++){seg(-0.15,2.5+0.025*i,-0.02,2.5+0.025*i,rs,0,0);}} /* reference: flat horizontal mirrors */
  double sunE=80000*sd[1]*pv("sun"),skyE=7500*pv("sky");double A=2.0;double Fs=sunE*A,Fk=skyE*A;
  double sl=pv("sl");double gn=1/sqrt(1+sl*sl),gy=gn,gz=-sl*gn;double Al=4*0.5*sl*(pv("hood")>0?0:1);double lidS=80000*sin(e)*Al*pv("sun"),lidK=7500*Al*pv("sky");double lidF=lidS+lidK;
  double bins[16]={0},abs_[12]={0},direct=0,tot=0;double dirbins[40]={0};
  #pragma omp parallel reduction(+:bins[:16],abs_[:12],direct,tot,dirbins[:40])
  {int tid=0;
  #pragma omp for schedule(static)
  for(int blk=0;blk<64;blk++){R r;r.s=88172645463325252UL^((unsigned long)(blk+1)*0x9E3779B97F4A7C15UL)^(is*7919UL);for(int i=0;i<10;i++)U(&r);
  for(long n=0;n<N/64;n++){double x[3],d[3],w;double W=Fs+Fk+lidF;double pick=U(&r)*W;w=W/(N/64*64);
   if(pick<Fs||(pick>=Fs+Fk&&pick<Fs+Fk+lidS)){d[0]=sd[0];d[1]=sd[1];d[2]=sd[2];double rad=0.265*PI/180*sqrt(U(&r)),aa=2*PI*U(&r);/* disc */
     double u1[3]={cos(a),-sin(a),0},v1[3]={sin(e)*sin(a),sin(e)*cos(a),cos(e)};for(int i=0;i<3;i++)d[i]+=rad*(cos(aa)*u1[i]+sin(aa)*v1[i]);double q=1/sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);for(int i=0;i<3;i++)d[i]*=q;}
   else if(pick<Fs+Fk){do lamb(d,1,1,&r);while(d[2]>0);} else {lamb(d,2,-1,&r);d[1]=fabs(d[1]);}
   if(pick>=Fs+Fk){x[0]=4*U(&r);x[1]=-0.3+0.5*sl*U(&r);x[2]=2.99999;}
   else {x[0]=4*U(&r);x[1]=dev==1?-0.3:-0.3;x[2]=2.5+0.5*U(&r);
     if(dev!=1){x[1]=0;if(dev==2)x[1]=-0.151;}
     if(dev!=1){abs_[0]+=w*(1-Tg(d[1]));w*=Tg(d[1]);}}
   if(dev==1){double den=d[1]*gy+d[2]*gz;double t=((-0.3-x[1])*gy+(2.5-x[2])*gz)/den;x[0]+=t*d[0];x[1]+=t*d[1];x[2]+=t*d[2];if(den<=0||x[2]<2.5||x[0]<0||x[0]>4||x[2]>3){abs_[1]+=w;continue;}double T=Tg(den);abs_[0]+=w*(1-T);w*=T;x[1]+=1e-7;}
   int first=1;
   int hk[64]={0},hn=0;double hy[64],hz[64];double z00=x[2];
   for(int b=0;b<400;b++){ /* nearest hit */
     double tm=1e9;int kind=-1,id=0;
     int inbox=x[1]<0||(x[1]==0&&d[1]<0&&x[2]>2.5);
     double ylo=dev==1?-0.3:(dev==2?-0.151:0);
     if(d[1]<0){ if(x[2]+d[2]*(-x[1]/d[1])>2.5&&x[1]>0&&x[2]+d[2]*(-x[1]/d[1])<3.0){double t=(ylo-x[1])/d[1];tm=t;kind=20;} else if(x[1]<=0){tm=(ylo-x[1])/d[1];kind=20;} else {tm=-x[1]/d[1];kind=1;}}
     else {double t=(12-x[1])/d[1];tm=t;kind=2;}
     if(dev==1&&sl>0){double den=d[1]*gy+d[2]*gz;if(den<0){double t=((-0.3-x[1])*gy+(2.5-x[2])*gz)/den;double zz=x[2]+t*d[2];if(t>=0&&t<tm&&zz>2.5&&zz<3){tm=t;kind=20;}}}
     if(d[0]!=0){double t=d[0]>0?(4-x[0])/d[0]:-x[0]/d[0];if(t<tm){tm=t;kind=3;}}
     if(d[2]>0){double t=(3.0-x[2])/d[2];if(t<tm){tm=t;kind=4;}}
     else if(d[2]<0){double t=(0.8-x[2])/d[2];if(t>1e-9&&t<tm){double y=x[1]+t*d[1];if(y>8){tm=t;kind=5;}}
        t=(0-x[2])/d[2];if(t<tm){tm=t;kind=6;}
        }
     if(d[2]>0&&x[2]<0.8){double t=(0.8-x[2])/d[2];double y=x[1]+t*d[1];if(y>8&&t<tm){tm=t;kind=7;}}
     /* box floor z=2.5 for y<0 */
     if(d[2]<0&&dev>0){double t=(2.5-x[2])/d[2];double y=x[1]+t*d[1];if(t>1e-9&&t<tm&&y<0){tm=t;kind=8;}}
     for(int i=0;i<nS;i++){Seg*s=&S[i];double den=d[1]*s->ny+d[2]*s->nz;if(fabs(den)<1e-12)continue;double t=((s->y0-x[1])*s->ny+(s->z0-x[2])*s->nz)/den;if(t<1e-8||t>=tm)continue;double u=(x[1]+t*d[1]-s->y0)*s->ty+(x[2]+t*d[2]-s->z0)*s->tz;if(u<0||u>s->len)continue;tm=t;kind=30;id=i;}
     if(nB&&(x[1]<0.3||d[1]<0))for(int i=0;i<nB;i++){Bl*s=&B[i];double den=d[0]*s->nx+d[1]*s->ny;if(fabs(den)<1e-12)continue;double t=((s->x0-x[0])*s->nx+(s->y0-x[1])*s->ny)/den;if(t<1e-8||t>=tm)continue;double u=(x[0]+t*d[0]-s->x0)*s->tx+(x[1]+t*d[1]-s->y0)*s->ty;if(u<0||u>s->len)continue;double zz=x[2]+t*d[2];if(zz<s->za||zz>s->zb)continue;tm=t;kind=40;id=i;}
     /* blade edge loss: when a ray enters the blade zone from the slats */
     double y00=x[1],z0b=x[2];
     for(int i=0;i<3;i++)x[i]+=tm*d[i];
     if(nB){double ye=B[0].y0,yu=0.004;double ty0=(ye-y00)/(x[1]-y00),tu=(yu-y00)/(x[1]-y00);int c=0;if(ty0>0&&ty0<1&&z0b+ty0*(x[2]-z0b)<2.6)c=1;if(tu>0&&tu<1&&z0b+tu*(x[2]-z0b)>=2.6)c=1;if(c){double l=pv("tb")*nb/4.0;abs_[1]+=w*l;w*=1-l;}}
     int kk=0;double rho;if(hn<64){hk[hn]=kind*100+id;hy[hn]=x[1];hz[hn++]=x[2];} if(kind==20&&first&&pv("dbg")==2&&U(&r)<0.004){char bf[2000];int o=sprintf(bf,"z0=%.4f ",z00);for(int i=0;i<hn&&i<12;i++)o+=sprintf(bf+o,"[%d %.3f %.3f]",hk[i],hy[i],hz[i]);fprintf(stderr,"%s\n",bf);}
     if(kind==20){abs_[first?8:2]+=w;w=0;break;}
     if(kind==1){if(first&&pv("dbg")&&U(&r)<0.02)fprintf(stderr,"FW z=%.3f w=%.4f\n",x[2],w);rho=x[2]>2.6?wallup:wall;abs_[3]+=w*(1-rho);w*=rho;x[1]=1e-9;lamb(d,1,1,&r);}
     else if(kind==2){x[1]=12-1e-9; if(x[2]>2.6&&!retro&&0){} rho=x[2]>2.6?wallup:(walltab);abs_[4]+=w*(1-rho);w*=rho;if(x[2]>2.6||mwall)refl(d,0,1,0,slope,&r),d[1]=-fabs(d[1]);else lamb(d,1,-1,&r);}
     else if(kind==3){int sg=x[0]>2?-1:1;x[0]=sg>0?1e-9:4-1e-9;if(x[1]<0){rho=boxin;w*=rho;refl(d,1,0,0,slope,&r);d[0]=sg*fabs(d[0]);}
        else if(x[2]>2.6&&dev==1){rho=wallup;abs_[4]+=w*(1-rho);w*=rho;refl(d,1,0,0,slope,&r);d[0]=sg*fabs(d[0]);}
        else {rho=x[1]>yr?walltab:wall;abs_[4]+=w*(1-rho);w*=rho;if(mwall&&x[1]>yr){d[0]=sg*fabs(d[0]);}else lamb(d,0,sg,&r);}}
     else if(kind==4){x[2]=3-1e-9; if(x[1]<0){w*=boxin;d[2]=-fabs(d[2]);}
        else if(dev==0){w*=0.85;abs_[5]+=w/0.85*0.15;lamb(d,2,-1,&r);}
        else if(dev==2){w*=0.95;d[2]=-fabs(d[2]);}
        else if(x[1]<yr||retro==0){double w0=w;w*=ceilm;abs_[5]+=w0-w;if(x[1]>yr)lamb(d,2,-1,&r);else {refl(d,0,0,1,slope,&r);d[2]=-fabs(d[2]);}}
        else {double w0=w;w*=cubes(d,rr,&r);abs_[5]+=w0-w;}}
     else if(kind==5){x[2]=0.8+1e-9;tot+=w;if(first){direct+=w;int q=(x[1]-8)*10;if(q>=0&&q<40)dirbins[q]+=w;}int bx=x[0],by=x[1]-8;if(bx>3)bx=3;if(by>3)by=3;bins[by*4+bx]+=w;abs_[6]+=w*0.7;w*=0.3;lamb(d,2,1,&r);first=0;}
     else if(kind==6){x[2]=1e-9;abs_[7]+=w*(1-fl);w*=fl;lamb(d,2,1,&r);first=0;}
     else if(kind==7){x[2]=0.8-1e-9;abs_[7]+=w*0.7;w*=0.3;lamb(d,2,-1,&r);}
     else if(kind==8){x[2]=2.5+1e-9;rho=boxin;w*=rho; if(pv("wedge")&&x[1]<-0.15&&dev==1){double th=32.5*PI/180;refl(d,0,sin(th),cos(th),slope,&r);if(d[2]<0){abs_[8]+=w;w=0;break;}}else d[2]=fabs(d[2]);}
     else if(kind==30){Seg*s=&S[id];if(s->type==2){abs_[9]+=w;w=0;break;}double w0=w;w*=s->r;if(s->type==1&&first)w*=support;abs_[s->type==1?10:11]+=w0-w;
        double u=((x[1]-s->y0)*s->ty+(x[2]-s->z0)*s->tz)/s->len-0.5;double an=s->curv*u;double ny=s->ny*cos(an)-s->nz*sin(an),nz=s->nz*cos(an)+s->ny*sin(an);
        double before=d[1]*s->ny+d[2]*s->nz;refl(d,0,ny,nz,slope,&r);double after=d[1]*s->ny+d[2]*s->nz;if(before*after>0){d[1]-=2*after*s->ny;d[2]-=2*after*s->nz;}}
     else if(kind==40){Bl*s=&B[id];abs_[11]+=w*(1-rb);w*=rb;double bf=d[0]*s->nx+d[1]*s->ny;refl(d,s->nx,s->ny,0,slope,&r);double af=d[0]*s->nx+d[1]*s->ny;if(bf*af>0){d[0]-=2*af*s->nx;d[1]-=2*af*s->ny;}}
     double th=1e-3*(Fs+Fk)/N; if(w<0.05*(Fs+Fk+lidF)/N){if(U(&r)<0.25)w*=4;else{w=0;break;}} (void)th;(void)kk;(void)inbox;(void)tid;
   }}}}
  double E=tot/16,mn=1e9,mx=0;for(int i=0;i<16;i++){if(bins[i]<mn)mn=bins[i];if(bins[i]>mx)mx=bins[i];}
  if(E<worst)worst=E;
  printf("(%2.0f,%3.0f) E=%7.1f lx first-hit %7.1f  min/mean %.2f max/mean %.2f in %.1f klm | klm lost: glass %.1f bladeedge %.1f outfront %.1f frontwall %.1f walls %.1f ceil %.1f table %.1f floor %.1f wedge %.1f slatedge %.1f facet %.1f slat/blade %.1f\n",SUN[is][0],SUN[is][1],E,direct/16,mn/E,mx/E,(Fs+Fk+lidF)/1e3,abs_[0]/1e3,abs_[1]/1e3,abs_[2]/1e3,abs_[3]/1e3,abs_[4]/1e3,abs_[5]/1e3,abs_[6]/1e3,abs_[7]/1e3,abs_[8]/1e3,abs_[9]/1e3,abs_[10]/1e3,abs_[11]/1e3);
 }
 printf("WORST %.1f\n",worst);return 0;}
