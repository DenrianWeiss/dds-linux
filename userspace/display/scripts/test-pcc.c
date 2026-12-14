#include "../desktop/dds-drm.c"
#include <assert.h>
#include <stdio.h>
int main(void){
    uint16_t r[4096],g[4096],b[4096];
    for(unsigned n=64;n<=4096;n*=2)
        for(unsigned level=0;level<=100;level++){
            struct dds_pcc m=dds_matrix(level);
            uint32_t raw[36];
            memcpy(raw,&m,sizeof(m));
            assert(raw[3]==32768 && raw[12]==32768-60*level && raw[21]==32768-160*level);
            for(int k=0;k<36;k++) if(k!=3 && k!=12 && k!=21) assert(!raw[k]);
            for(unsigned i=0;i<n;i++){
                r[i]=dds_ramp(i,n,32768);
                g[i]=dds_ramp(i,n,raw[12]);
                b[i]=dds_ramp(i,n,raw[21]);
            }
            assert(decode(n,r,g,b)==level);
            b[3]++;
            assert(decode(n,r,g,b)==-1);
        }
    puts("DDS_PCC_MATRIX_OK");
}
