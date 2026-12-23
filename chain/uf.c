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
