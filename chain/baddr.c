// Bitcoin address text -> type and payload. 1 = "1...", 2 = "3...", 3 = bc1q (20 bytes), 4 = bc1q (32 bytes), 5 = bc1p, 0 = another form.
#include <stdint.h>
#include <string.h>
static int8_t B58[256], B32[256];
void ba_init(void){ memset(B58,-1,256); memset(B32,-1,256); const char*a="123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz",*b="qpzry9x8gf2tvdw0s3jn54khce6mua7l"; for(int i=0;i<58;i++)B58[(uint8_t)a[i]]=i; for(int i=0;i<32;i++)B32[(uint8_t)b[i]]=i; }
static int one(const uint8_t*s,int n,uint8_t*p){
  if(n>=42&&n<=62&&s[0]=='b'&&s[1]=='c'&&s[2]=='1'){ int v=B32[s[3]]; uint32_t acc=0;int bits=0,k=0; for(int i=4;i<n-6;i++){int x=B32[s[i]]; if(x<0)return 0; acc=(acc<<5)|x; bits+=5; if(bits>=8){bits-=8; if(k>=32)return 0; p[k++]=(acc>>bits)&255;}} if(v==0&&k==20)return 3; if(v==0&&k==32)return 4; if(v==1&&k==32)return 5; return 0; }
  if(n<25||n>36||(s[0]!='1'&&s[0]!='3'))return 0; uint8_t d[25]={0}; for(int i=0;i<n;i++){int c=B58[s[i]]; if(c<0)return 0; for(int j=24;j>=0;j--){c+=58*d[j]; d[j]=c&255; c>>=8;} if(c)return 0;}
  memcpy(p,d+1,20); return d[0]==0?1:d[0]==5?2:0; }
void ba_run(const int64_t*off,const uint8_t*data,uint64_t n,uint8_t*t,uint8_t*p){ for(uint64_t i=0;i<n;i++) t[i]=one(data+off[i],(int)(off[i+1]-off[i]),p+32*i); }
