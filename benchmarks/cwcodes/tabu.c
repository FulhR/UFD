// Min-conflict tabu search for constant-weight codes: M w-subsets of [n], pairwise |A∩B| <= t-1.
// cost = sum over t-subsets T of C(cnt[T],2). Moves swap one element of one codeword.
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
typedef uint64_t u64;
static int n,w,t,M; static long long binom[70][8];
static int *cnt; static u64*cw; static long long cost;
static u64 rs=88172645463325252ULL; static inline u64 rnd(){rs^=rs<<13;rs^=rs>>7;rs^=rs<<17;return rs;}
static inline int rankT(const int*s){int r=0;for(int i=0;i<t;i++) r+=binom[s[i]][i+1];return r;} // s sorted asc
static int el[16],ne;
static void elems(u64 m){ne=0;while(m){el[ne++]=__builtin_ctzll(m);m&=m-1;}}
// iterate t-subsets of a sorted array a[len]
static void addcw(u64 m,int sgn){int a[16],L=0;u64 q=m;while(q){a[L++]=__builtin_ctzll(q);q&=q-1;}
  int idx[8];for(int i=0;i<t;i++)idx[i]=i;
  while(1){int s[8];for(int i=0;i<t;i++)s[i]=a[idx[i]];int r=rankT(s);
    if(sgn>0){cost+=cnt[r];cnt[r]++;}else{cnt[r]--;cost-=cnt[r];}
    int i=t-1;while(i>=0&&idx[i]==L-t+i)i--; if(i<0)break; idx[i]++; for(int j=i+1;j<t;j++)idx[j]=idx[j-1]+1;}
}
static long long conflicts_of(u64 m){ // sum cnt[T]-1 over T in m (m in solution)
  int a[16],L=0;u64 q=m;while(q){a[L++]=__builtin_ctzll(q);q&=q-1;}
  int idx[8];for(int i=0;i<t;i++)idx[i]=i; long long s0=0;
  while(1){int s[8];for(int i=0;i<t;i++)s[i]=a[idx[i]];s0+=cnt[rankT(s)]-1;
    int i=t-1;while(i>=0&&idx[i]==L-t+i)i--; if(i<0)break; idx[i]++; for(int j=i+1;j<t;j++)idx[j]=idx[j-1]+1;}
  return s0;}
// sum of cnt over t-subsets of (base ∪ {y}) containing y, base sorted array of len L (y not in base)
static long long addsum(const int*base,int L,int y){
  int idx[8];int tt=t-1; long long s0=0;
  if(tt==0){int s[1]={y};return cnt[rankT(s)];}
  for(int i=0;i<tt;i++)idx[i]=i;
  while(1){int s[8],p=0,ins=0;for(int i=0;i<tt;i++){int v=base[idx[i]]; if(!ins&&y<v){s[p++]=y;ins=1;} s[p++]=v;} if(!ins)s[p++]=y; s0+=cnt[rankT(s)];
    int i=tt-1;while(i>=0&&idx[i]==L-tt+i)i--; if(i<0)break; idx[i]++; for(int j=i+1;j<tt;j++)idx[j]=idx[j-1]+1;}
  return s0;}
int main(int argc,char**argv){
  if(argc<8){fprintf(stderr,"usage: n w t M seconds seed out [init]\n");return 1;}
  n=atoi(argv[1]);w=atoi(argv[2]);t=atoi(argv[3]);M=atoi(argv[4]);double secs=atof(argv[5]);rs^=(u64)atoll(argv[6])*0x9E3779B97F4A7C15ULL;const char*out=argv[7];
  for(int i=0;i<70;i++){binom[i][0]=1;for(int j=1;j<8;j++)binom[i][j]=i?binom[i-1][j-1]+binom[i-1][j]:0;}
  cnt=calloc(binom[n][t],sizeof(int)); int cap=M+100000; cw=malloc(sizeof(u64)*cap); int*tabu_in=calloc((size_t)cap*64,sizeof(int)); // tabu_in[c*64+y]=iter until y can't enter c
  long long *tabuX=calloc((size_t)cap*64,sizeof(long long));
  int m0=0;
  if(argc>8){FILE*fi=fopen(argv[8],"r");char line[1024];while(m0<M&&fgets(line,sizeof line,fi)){u64 mm=0;char*p=line;int x,off,c2=0;while(sscanf(p,"%d%n",&x,&off)==1){mm|=1ULL<<x;p+=off;c2++;} if(c2==w)cw[m0++]=mm;}fclose(fi);}
  for(int i=0;i<m0;i++) addcw(cw[i],1);
  for(int i=m0;i<M;i++){ // random insertion with least cost of a few samples
    u64 bm=0;long long bc=1LL<<60; for(int s=0;s<200;s++){u64 mm=0;int c2=0;while(c2<w){int x=rnd()%n;if(!(mm>>x&1)){mm|=1ULL<<x;c2++;}} addcw(mm,1); long long cc=conflicts_of(mm); addcw(mm,-1); if(cc<bc){bc=cc;bm=mm;}} cw[i]=bm; addcw(bm,1);}
  fprintf(stderr,"start M=%d cost=%lld\n",M,cost);
  clock_t st=clock(); long long it=0; int bestM=0; long long bestcost=cost;
  long long *ccost=malloc(sizeof(long long)*cap);
  while((double)(clock()-st)/CLOCKS_PER_SEC<secs){
    if(cost==0){ // save and grow
      bestM=M; FILE*fo=fopen(out,"w"); for(int i=0;i<M;i++){elems(cw[i]);for(int j=0;j<ne;j++)fprintf(fo,"%d ",el[j]);fprintf(fo,"\n");} fclose(fo);
      fprintf(stderr,"FOUND M=%d at %.1fs it=%lld\n",M,(double)(clock()-st)/CLOCKS_PER_SEC,it);
      u64 bm=0;long long bc=1LL<<60; for(int s=0;s<2000;s++){u64 mm=0;int c2=0;while(c2<w){int x=rnd()%n;if(!(mm>>x&1)){mm|=1ULL<<x;c2++;}} addcw(mm,1); long long cc=conflicts_of(mm); addcw(mm,-1); if(cc<bc){bc=cc;bm=mm;}}
      cw[M++]=bm; addcw(bm,1); bestcost=cost; continue;
    }
    it++;
    // collect conflicting codewords
    static int confl[200000]; int ncf=0;
    for(int i=0;i<M;i++) if(conflicts_of(cw[i])>0) confl[ncf++]=i;
    int K = ncf<64?ncf:64;
    long long best=1LL<<60;int bc=-1,bx=-1,by=-1,nb=0;
    for(int kk=0;kk<K;kk++){
      int c = (ncf<=64)? confl[kk] : confl[rnd()%ncf];
      u64 m=cw[c]; addcw(m,-1);
      elems(m); int a[16];memcpy(a,el,sizeof(int)*ne);
      for(int xi=0;xi<w;xi++){ int base[16],L=0; for(int j=0;j<w;j++) if(j!=xi) base[L++]=a[j];
        long long rem = addsum(base,L,a[xi]);
        for(int y=0;y<n;y++){ if(m>>y&1) continue;
          long long ad = addsum(base,L,y);
          long long delta = ad - rem;
          int tabu = tabuX[(size_t)c*64+y] > it;
          if(tabu) continue;
          if(delta<best){best=delta;bc=c;bx=xi;by=y;nb=1;} else if(delta==best && rnd()%(++nb)==0){bc=c;bx=xi;by=y;}
        }}
      addcw(m,1);
    }
    if(bc<0) continue;
    { int c=bc; u64 m=cw[c]; elems(m); int x=el[bx]; addcw(m,-1); u64 nm=(m&~(1ULL<<x))|(1ULL<<by); cw[c]=nm; addcw(nm,1);
      tabuX[(size_t)c*64+x] = it + 5 + rnd()%(10+ncf); }
    if(cost<bestcost) bestcost=cost;
    if(it%200000==0) fprintf(stderr,"  it=%lld M=%d cost=%lld best=%lld\n",it,M,cost,bestcost);
  }
  printf("%d\n",bestM); return 0;
}
