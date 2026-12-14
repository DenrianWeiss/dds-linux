#!/bin/bash
set -eu
cd /dds
sed -e 's@"/dds/menu%d.zst"@"work/menu%d.zst"@' -e 's@"/dds/usb-font.raw"@"work/usb-font.raw"@' loader/menu.c >work/preview.c
cat >> work/preview.c <<'TEST'
#include <assert.h>
static uint32_t screen[1200][768];
int main(void){
    panels[0]=(struct panel){1200,768,&screen[0][0]};
    for(int i=0;i<3;i++){
        assert(menu_progress(i==2?7:8,413000000,i?963000000:0));
        if(i==1){
            assert(screen[340][719-425]==0x08c9ac);
            assert(screen[740][719-425]==0xdce9ef);
        }
        char path[80];
        sprintf(path,"work/progress%d.raw",i);
        FILE *f=fopen(path,"wb");
        assert(fwrite(canvas,1,sizeof canvas,f)==sizeof canvas);
        fclose(f);
    }
}
TEST
gcc -Os -I/usr/include/libdrm work/preview.c -ldrm -lzstd -o work/preview
work/preview
python3 - <<'PY'
from PIL import Image
from pathlib import Path
for i in range(3):
    im=Image.frombytes('RGB',(1200,720),Path(f'work/progress{i}.raw').read_bytes(),'raw','BGRX')
    im.save(f'out/usb-progress-{i}.png')
PY
