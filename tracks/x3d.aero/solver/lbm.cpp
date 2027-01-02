// D3Q19 lattice Boltzmann with a Smagorinsky eddy viscosity: wind past the Gobbler GT over a moving road.
// Rows are gathered first (pull), links to walls are patched from a list, then a whole row collides at once.
#include <cstdio>
#include <string>
#include <cstdlib>
#include <cmath>
#include <vector>
#include <cstring>
#include <algorithm>
#include <omp.h>
#include <sys/mman.h>
using namespace std;
static const int cx[19]={0,1,-1,0,0,0,0,1,-1,1,-1,1,-1,1,-1,0,0,0,0},cy[19]={0,0,0,1,-1,0,0,1,-1,-1,1,0,0,0,0,1,-1,1,-1},cz[19]={0,0,0,0,0,1,-1,0,0,0,0,1,-1,-1,1,1,-1,-1,1},op[19]={0,2,1,4,3,6,5,8,7,10,9,12,11,14,13,16,15,18,17};
static const float w[19]={1/3.f,1/18.f,1/18.f,1/18.f,1/18.f,1/18.f,1/18.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f};
int main(int c,char**a){ // vox X Y Z steps avgfrom snapEvery nsnap out
  int X=atoi(a[2]),Y=atoi(a[3]),Z=atoi(a[4]),T=atoi(a[5]),A0=atoi(a[6]),ev=atoi(a[7]),ns=atoi(a[8]); size_t N=(size_t)X*Y*Z,R=(size_t)Y*Z; const float U=.08f,nu0=.0010f,Cs=.17f; const int TR=atoi(a[10]);
  vector<unsigned char> s(N); setvbuf(stdout,0,_IOLBF,0); FILE*q=fopen(a[1],"rb"); if(fread(s.data(),1,N,q)!=N)return 1; fclose(q);
  size_t LB=(19*N*4+64*N/N+(2u<<20))&~((size_t)(2u<<20)-1); float*f=(float*)aligned_alloc(2u<<20,LB),*g=(float*)aligned_alloc(2u<<20,LB); madvise(f,LB,MADV_HUGEPAGE); madvise(g,LB,MADV_HUGEPAGE); float feq[19]; vector<float> io(4*R),rf(X*Y,1.f); for(size_t r=0;r<R;r++){io[4*r]=1;io[4*r+1]=U;} for(int i=0;i<19;i++){float cu=3*cx[i]*U; feq[i]=w[i]*(1+cu+.5f*cu*cu-1.5f*U*U);}
  #pragma omp parallel for
  for(int i=0;i<19;i++) for(size_t n=0;n<N;n++) f[i*N+n]=s[n]?w[i]:feq[i];
  const float BETA=c>11?atof(a[11]):0.f; struct L{int x;char i;float nx,ny,nz;}; vector<float> pu(3*N); vector<vector<L>> links(R); size_t nl=0; for(int z=0;z<Z;z++)for(int y=0;y<Y;y++)for(int x=0;x<X;x++){size_t n=((size_t)z*Y+y)*X+x; if(s[n])continue; for(int i=1;i<19;i++){int x1=x-cx[i],y1=(y-cy[i]+Y)%Y,z1=z-cz[i]; if(z1<0||z1>=Z||x1<0||x1>=X)continue; if(s[((size_t)z1*Y+y1)*X+x1]){{ float gx=0,gy=0,gz=0; for(int dz=-2;dz<=2;dz++)for(int dy=-2;dy<=2;dy++)for(int dx=-2;dx<=2;dx++){int X1=x+dx,Y1=(y+dy+Y)%Y,Z1=z+dz; if(X1<0||X1>=X||Z1>=Z)continue; if(Z1<0)Z1=0; if(s[((size_t)Z1*Y+Y1)*X+X1]){float d2=dx*dx+dy*dy+dz*dz+1e-6f; gx-=dx/d2;gy-=dy/d2;gz-=dz/d2;}} float g_=sqrtf(gx*gx+gy*gy+gz*gz)+1e-9f; links[(size_t)z*Y+y].push_back({x,(char)i,gx/g_,gy/g_,gz/g_});nl++;} }}}
  double rz=0; for(size_t r=0;r<R;r++)for(auto&l:links[r])rz-=2*cz[l.i]*w[l.i]; rz/=.5*U*U; /* still air pressing on a body that touches the road */ printf("links %zu cells %zu\n",nl,N); vector<double> mr(N),mu(N),mv(N),mw(N); vector<float> sm(4*N); double SF[3]={0},SF2=0; int na=0; FILE*o=fopen((string(a[9])+".force").c_str(),"w"); FILE*sn=ns?fopen((string(a[9])+".snap").c_str(),"wb"):0; int got=0;
  for(int t=0;t<T;t++){ double Fx=0,Fy=0,Fz=0; float nu=nu0+.12f*powf(max(0.f,1-t/(float)TR),2.f); bool av=t>=A0&&t%5==0, last=(ns&&t>=T-ev*ns&&(t-(T-ev*ns))%ev==0);
    #pragma omp parallel reduction(+:Fx,Fy,Fz)
    { vector<float> H(19*(X+16)),V(12*(X+16)); float*h[19]; for(int i=0;i<19;i++)h[i]=&H[i*(X+16)];
    #pragma omp for schedule(dynamic,8)
    for(size_t r=0;r<R;r++){ int z=r/Y,y=r%Y; 
      for(int i=0;i<19;i++){ int y1=(y-cy[i]+Y)%Y,z1=z-cz[i]; float*d=h[i];
        if(z1<0){ // the road moves with the wind, so what comes off it is air at road speed and at the local pressure
          const float*rr=&rf[y*X]; for(int x=0;x<X;x++)d[x]=feq[i]*rr[x]; continue; }
        if(z1>=Z){ for(int x=0;x<X;x++)d[x]=feq[i]; continue; }
        const float*p=&f[i*N+((size_t)z1*Y+y1)*X]; if(cx[i]==0)memcpy(d,p,4*X); else if(cx[i]>0){memcpy(d+1,p,4*(X-1));d[0]=feq[i]*io[4*r];} else {memcpy(d,p+1,4*(X-1)); const float*q_=&io[4*r]; float cu=3*(cx[i]*q_[1]+cy[i]*q_[2]+cz[i]*q_[3]); d[X-1]=w[i]*(1+cu+.5f*cu*cu-1.5f*(q_[1]*q_[1]+q_[2]*q_[2]+q_[3]*q_[3]));} }
      for(auto&l:links[r]){ int i=l.i; size_t n=r*X+l.x; float b=f[op[i]*N+n]; const float*q=&pu[3*n]; float un=q[0]*l.nx+q[1]*l.ny+q[2]*l.nz; // the wall moves along with a share BETA of the air sliding past it: a stand-in for the thin layer the cells cannot hold
        float e=b+6*w[i]*BETA*(cx[i]*(q[0]-un*l.nx)+cy[i]*(q[1]-un*l.ny)+cz[i]*(q[2]-un*l.nz)); h[i][l.x]=e; Fx-=cx[i]*(b+e);Fy-=cy[i]*(b+e);Fz-=cz[i]*(b+e); }
      const unsigned char*S=&s[r*X]; float*ro=&V[0],*u=ro+X+16,*v=u+X+16,*k=v+X+16,*om=k+X+16; float*G[19]; for(int i=0;i<19;i++)G[i]=&g[i*N+r*X];
      #pragma omp simd
      for(int x=0;x<X;x++){ float p=0; p=h[0][x]+h[1][x]+h[2][x]+h[3][x]+h[4][x]+h[5][x]+h[6][x]+h[7][x]+h[8][x]+h[9][x]+h[10][x]+h[11][x]+h[12][x]+h[13][x]+h[14][x]+h[15][x]+h[16][x]+h[17][x]+h[18][x];
        p=min(1.25f,max(.75f,p)); float m=1/p; ro[x]=p; u[x]=(h[1][x]-h[2][x]+h[7][x]-h[8][x]+h[9][x]-h[10][x]+h[11][x]-h[12][x]+h[13][x]-h[14][x])*m; v[x]=(h[3][x]-h[4][x]+h[7][x]-h[8][x]-h[9][x]+h[10][x]+h[15][x]-h[16][x]+h[17][x]-h[18][x])*m; k[x]=(h[5][x]-h[6][x]+h[11][x]-h[12][x]-h[13][x]+h[14][x]+h[15][x]-h[16][x]-h[17][x]+h[18][x])*m; }
      #pragma omp simd
      for(int x=0;x<X;x++){ float q2=u[x]*u[x]+v[x]*v[x]+k[x]*k[x]; float fc=q2>.04f?.2f/sqrtf(q2):1.f; u[x]*=fc;v[x]*=fc;k[x]*=fc; }
      io[4*r]=.5f*io[4*r]+.5f*ro[1]; io[4*r+1]=max(0.f,u[X-2]);io[4*r+2]=v[X-2];io[4*r+3]=k[X-2];
      if(BETA>0)for(auto&l:links[r]){float*q=&pu[3*(r*X+l.x)];q[0]=.5f*(q[0]+u[l.x]);q[1]=.5f*(q[1]+v[l.x]);q[2]=.5f*(q[2]+k[l.x]);}
      if(z==0)for(int x=0;x<X;x++)rf[y*X+x]=ro[x];
      float*P0=om+X+16,*P1=P0+X+16,*P2=P1+X+16,*P3=P2+X+16,*P4=P3+X+16,*P5=P4+X+16; memset(P0,0,4*6*(X+16));
      for(int i=0;i<19;i++){ float a_=cx[i],b_=cy[i],c_=cz[i],wi=w[i]; float*d=h[i],*e=G[i];
        #pragma omp simd
        for(int x=0;x<X;x++){ float cu=3*(a_*u[x]+b_*v[x]+c_*k[x]),eq=wi*ro[x]*(1+cu+.5f*cu*cu-1.5f*(u[x]*u[x]+v[x]*v[x]+k[x]*k[x])),q_=d[x]-eq; e[x]=eq; P0[x]+=a_*a_*q_;P1[x]+=b_*b_*q_;P2[x]+=c_*c_*q_;P3[x]+=a_*b_*q_;P4[x]+=a_*c_*q_;P5[x]+=b_*c_*q_; } }
      const float t0=.5f+3*nu;
      #pragma omp simd
      for(int x=0;x<X;x++){ float Q=sqrtf(P0[x]*P0[x]+P1[x]*P1[x]+P2[x]*P2[x]+2*(P3[x]*P3[x]+P4[x]*P4[x]+P5[x]*P5[x])); float tau=.5f*(t0+sqrtf(t0*t0+18*1.41421f*Cs*Cs*Q/ro[x])); float sp=.5f+.02f*max(0,x-X+24); om[x]=1/max(tau,sp); }
      // regularised collision: only the stress part of the non-equilibrium is kept, which damps the lattice's own noise
      for(int i=0;i<19;i++){ float a_=cx[i],b_=cy[i],c_=cz[i],k9=4.5f*w[i]; float qx=a_*a_-1/3.f,qy=b_*b_-1/3.f,qz=c_*c_-1/3.f,xy=2*a_*b_,xz=2*a_*c_,yz=2*b_*c_; float*e=G[i];
        #pragma omp simd
        for(int x=0;x<X;x++) e[x]=S[x]?w[i]:e[x]+(1-om[x])*k9*(qx*P0[x]+qy*P1[x]+qz*P2[x]+xy*P3[x]+xz*P4[x]+yz*P5[x]); }
      if(av)for(int x=0;x<X;x++){size_t n=r*X+x;mr[n]+=ro[x];mu[n]+=u[x];mv[n]+=v[x];mw[n]+=k[x];}
      if(last)for(int x=0;x<X;x++){size_t n=r*X+x;sm[4*n]=u[x];sm[4*n+1]=v[x];sm[4*n+2]=k[x];sm[4*n+3]=ro[x];}
    } }
    swap(f,g); if(t%25==24){ // the mean of two steps in a row: takes out the lattice's own odd-even flip and leaves the flow alone
      #pragma omp parallel for
      for(int b=0;b<4096;b++){ size_t n0=19*N*b/4096,n1=19*N*(b+1)/4096;
        #pragma omp simd
        for(size_t n=n0;n<n1;n++)f[n]=.5f*(f[n]+g[n]); } }
    if(av)na++; fprintf(o,"%g %g %g\n",Fx/(.5*U*U),Fy/(.5*U*U),Fz/(.5*U*U)-rz); if(t%500==0){printf("%d CdA(cells) %.2f ClA %.2f\n",t,Fx/(.5*U*U),Fz/(.5*U*U)-rz);fflush(stdout);fflush(o); if(Fx!=Fx)return 2;}
    if(last){ vector<short> b(4*N);
      #pragma omp parallel for
      for(size_t n=0;n<N;n++){for(int j=0;j<3;j++)b[4*n+j]=s[n]?0:max(-32000.f,min(32000.f,sm[4*n+j]/U*8000)); b[4*n+3]=s[n]?0:max(-32000.f,min(32000.f,(sm[4*n+3]-1)/3/(.5f*U*U)*8000));} fwrite(b.data(),2,4*N,sn); got++; }
  }
  fclose(o); if(sn)fclose(sn); vector<float> b(4*N); for(size_t n=0;n<N;n++){b[4*n]=mu[n]/na/U;b[4*n+1]=mv[n]/na/U;b[4*n+2]=mw[n]/na/U;b[4*n+3]=s[n]?0:(mr[n]/na-1)/3/(.5*U*U);} o=fopen((string(a[9])+".mean").c_str(),"wb"); fwrite(b.data(),4,4*N,o); fclose(o); printf("done %d snaps\n",got); }
