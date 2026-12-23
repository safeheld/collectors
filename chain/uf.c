// Groups of addresses under the same keys. Addresses are 64-bit numbers. Open addressing table, union by size with path halving.
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
typedef uint64_t u64; typedef uint32_t u32;
static u64 *K; static u32 *P; static u64 cap, mask, used;            // slot -> key, slot -> parent slot
static inline u64 mix(u64 x){ x^=x>>33; x*=0xff51afd7ed558ccdULL; x^=x>>33; return x; }
int uf_init(int bits){ cap=1ULL<<bits; mask=cap-1; used=0; K=calloc(cap,8); P=malloc(cap*4); return K&&P?0:1; }
static inline u32 slot(u64 k,int add){ if(!k)k=1; u64 i=mix(k)&mask; while(K[i]){ if(K[i]==k) return (u32)i; i=(i+1)&mask; } if(!add) return UINT32_MAX; if(used>cap*9/10){ fprintf(stderr,"table full\n"); abort(); } K[i]=k; P[i]=(u32)i; used++; return (u32)i; }
static inline u32 root(u32 x){ while(P[x]!=x){ P[x]=P[P[x]]; x=P[x]; } return x; }
void uf_add(const u64*a,const u64*b,u64 n){ for(u64 j=0;j<n;j++){ u32 x=root(slot(a[j],1)), y=root(slot(b[j],1)); if(x!=y){ if(x<y) P[y]=x; else P[x]=y; } } }
void uf_one(const u64*a,u64 n){ for(u64 j=0;j<n;j++) slot(a[j],1); }
void uf_find(const u64*a,u32*out,u64 n){ for(u64 j=0;j<n;j++){ u32 s=slot(a[j],0); out[j]=s==UINT32_MAX?s:root(s); } }   // group number, or none
u64 uf_used(void){ return used; }
u64 uf_cap(void){ return cap; }
void uf_dump(u32*r){ for(u64 i=0;i<cap;i++) r[i]=K[i]?root((u32)i):UINT32_MAX; }                                           // group of every slot
void uf_keys(const u32*s,u64*out,u64 n){ for(u64 j=0;j<n;j++) out[j]=K[s[j]]; }

// ---- group numbers without gaps, totals for each group, and what each group did with each exchange (chain/btcf_groups.py) ----
static u64 *RB; static u32 *RK;
u32 uf_rank(void){ u64 w=cap/64; for(u64 i=0;i<cap;i++) if(K[i]) P[i]=root((u32)i); RB=calloc(w,8); RK=malloc(w*4); for(u64 i=0;i<cap;i++) if(K[i]&&P[i]==i) RB[i>>6]|=1ULL<<(i&63); u32 s=0; for(u64 j=0;j<w;j++){ RK[j]=s; s+=__builtin_popcountll(RB[j]); } return s; }
static inline u32 dense(u32 r){ return RK[r>>6]+__builtin_popcountll(RB[r>>6]&((1ULL<<(r&63))-1)); }
static inline u32 gid(u64 k){ u32 s=slot(k,0); return s==UINT32_MAX?s:dense(P[s]); }
void uf_gid(const u64*a,u32*o,u64 n){ for(u64 j=0;j<n;j++) o[j]=gid(a[j]); }
void uf_sizes(u32*z){ for(u64 i=0;i<cap;i++) if(K[i]) z[dense(P[i])]++; }
void uf_label(const uint8_t*lb,uint8_t*o){ for(u64 i=0;i<cap;i++) if(K[i]&&P[i]==i) o[dense((u32)i)]=lb[i]; }
u64 uf_part(u32 p,int bits,u64*k,u32*g){ u64 n=0; for(u64 i=0;i<cap;i++) if(K[i]&&(K[i]>>(64-bits))==p){ if(k){ k[n]=K[i]; g[n]=dense(P[i]); } n++; } return n; }
typedef struct { u32 g; uint8_t x, used; uint16_t z; float v; u32 n; } deal;               // x = exchange*2 + (1 when the money came from the exchange)
static deal *D; static u64 dmask, dused; static u64 *SK; static uint8_t *SV; static u64 smask;
int dl_init(int bits,const u64*k,const uint8_t*e,u64 n){ D=calloc(1ULL<<bits,sizeof(deal)); dmask=(1ULL<<bits)-1; dused=0; u64 c=1024; while(c<n*4) c*=2; smask=c-1; SK=calloc(c,8); SV=malloc(c); for(u64 j=0;j<n;j++){ u64 i=mix(k[j])&smask; while(SK[i]&&SK[i]!=k[j]) i=(i+1)&smask; SK[i]=k[j]; SV[i]=e[j]; } return D&&SK?0:1; }
static inline uint8_t single(u64 k){ u64 i=mix(k)&smask; while(SK[i]){ if(SK[i]==k) return SV[i]; i=(i+1)&smask; } return 255; }
static inline int put(u32 g,uint8_t x,float v,u32 n){ u64 i=mix(((u64)g<<8)|x)&dmask; while(D[i].used){ if(D[i].g==g&&D[i].x==x){ D[i].v+=v; D[i].n+=n; return 0; } i=(i+1)&dmask; } if(dused>dmask*9/10) return 1; dused++; D[i].g=g; D[i].x=x; D[i].used=1; D[i].v=v; D[i].n=n; return 0; }
// one batch of payments: totals by group, dealings with exchanges, and the row numbers that touch a marked group or address
u64 pay(const u64*f,const u64*t,const float*v,const u32*n,u64 m,int month,double*sent,double*recv,u32*no,u32*ni,uint8_t*first,uint8_t*last,const uint8_t*lb,const uint8_t*mark,u32*of,u32*ot,u32*hit,u64*lost){
  u64 h=0; for(u64 j=0;j<m;j++){ u32 a=gid(f[j]), b=gid(t[j]); of[j]=a; ot[j]=b; if(a!=UINT32_MAX&&a==b) continue;
    uint8_t ea=a!=UINT32_MAX?lb[a]:255, eb=b!=UINT32_MAX?lb[b]:255; if(ea==255) ea=single(f[j]); if(eb==255) eb=single(t[j]);
    if(a!=UINT32_MAX){ sent[a]+=v[j]; no[a]+=n[j]; if(month<first[a]) first[a]=month; if(month+1>last[a]) last[a]=month+1; if(eb!=255&&eb<120&&ea==255) *lost+=put(a,eb*2,v[j],n[j]); }
    if(b!=UINT32_MAX){ recv[b]+=v[j]; ni[b]+=n[j]; if(month<first[b]) first[b]=month; if(month+1>last[b]) last[b]=month+1; if(ea!=255&&ea<120&&eb==255) *lost+=put(b,ea*2+1,v[j],n[j]); }
    if((a!=UINT32_MAX&&mark[a])||(b!=UINT32_MAX&&mark[b])||single(f[j])==200||single(t[j])==200) hit[h++]=(u32)j; } return h; }
u64 dl_used(void){ return dused; }
u64 dl_dump(u32 lo,u32 hi,deal*o){ u64 n=0; for(u64 i=0;i<=dmask;i++) if(D[i].used&&D[i].g>=lo&&D[i].g<hi){ if(o) o[n]=D[i]; n++; } return n; }
void dl_free(void){ free(D); D=0; }

// ---- who paid whom, both ways round (chain/btcf_flow.py): a group is its number with the top bit set, a lone address its number without the top bit ----
typedef struct { u64 k, o; float v; uint16_t n; uint8_t m, d; } edge;   // d: 0 k paid o, 1 k was paid by o
static inline u64 node(u64 a){ u32 g=gid(a); return g==UINT32_MAX ? (a&~(1ULL<<63)) : ((1ULL<<63)|g); }
static inline u32 bucket(u64 k){ return (u32)((k*0x9E3779B97F4A7C15ULL)>>48); }                      // 65,536 files
u64 uf_edges(const u64*f,const u64*t,const float*v,const u32*n,u64 m,int month,edge*o,u64*cnt){     // sorted into 256 parts by the first byte of the bucket
  u64 *A=malloc(m*8),*B=malloc(m*8),c[257]={0},w=0; for(u64 j=0;j<m;j++){ A[j]=node(f[j]); B[j]=node(t[j]); if(A[j]==B[j]||v[j]<=0){ A[j]=0; continue; } c[(bucket(A[j])>>8)+1]++; c[(bucket(B[j])>>8)+1]++; }
  for(int i=0;i<256;i++){ cnt[i]=c[i+1]; c[i+1]+=c[i]; } w=c[256]; for(u64 j=0;j<m;j++){ if(!A[j]) continue; uint16_t q=n[j]>65535?65535:n[j]; edge*x=o+c[bucket(A[j])>>8]++; x->k=A[j]; x->o=B[j]; x->v=v[j]; x->n=q; x->m=month; x->d=0; x=o+c[bucket(B[j])>>8]++; x->k=B[j]; x->o=A[j]; x->v=v[j]; x->n=q; x->m=month; x->d=1; }
  free(A); free(B); return w; }
void uf_free(void){ free(K); free(P); free(RB); free(RK); K=0; P=0; RB=0; RK=0; }
