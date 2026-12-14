// Original DDS tile picker. The kernel owns all mappings until control exits.
#include <fcntl.h>
#include <errno.h>
#include <stdio.h>
#include <sys/mman.h>
#include <unistd.h>
#include <stdint.h>
#include <string.h>
#include <xf86drm.h>
#include <xf86drmMode.h>
#include <zstd.h>
#include <drm_fourcc.h>
#define W 1200
#define H 720
static uint32_t canvas[H][W];
static unsigned char packed[524288];
static struct panel {unsigned width,pitch; uint32_t *pixels;} panels[2];
static int current=-1;
static int artwork(int index){
    char path[40];
    snprintf(path,sizeof path,"/dds/menu%d.zst",index);
    FILE *f=fopen(path,"rb");
    if(!f)return 0;
    size_t count=fread(packed,1,sizeof packed,f);
    fclose(f);
    return ZSTD_decompress(canvas,sizeof canvas,packed,count)==sizeof canvas;
}
static void render(struct panel *p,int start,int end,int percent){
    for(int x=0;x<(int)p->width;x++){
        uint32_t *row=p->pixels+x*p->pitch;
        int sx=x*W/p->width;
        for(int y=start;y<end;y++){
            uint32_t px=canvas[y][sx];
            if(current<6 && y>=700 && y<708 && sx>=460 && sx<740)
                px=sx<460+280*percent/100?0x009e9d:0xabc5d2;
            row[H-1-y]=px;
        }
    }
}
void menu_draw(int index,int percent){
    int full=index!=current;
    if(full&&!artwork(index))return;
    current=index;
    for(unsigned i=0;i<2;i++)if(panels[i].pixels)
        render(&panels[i],full?0:700,full?H:708,percent);
    current=index;
}
static int setup(int fd,drmModeRes *r,drmModeConnector *conn,int idx,unsigned used){
    unsigned w=idx?960:1200;
    drmModeModeInfo *mode=NULL;
    for(int k=0;k<conn->count_modes;k++){
        drmModeModeInfo *candidate=&conn->modes[k];
        if(candidate->hdisplay!=H || candidate->vdisplay!=w)continue;
        mode=candidate;
        if(candidate->type & DRM_MODE_TYPE_PREFERRED)break;
    }
    if(!mode){errno=ENODEV;return -1;}
    int selected=-1;
    for(int k=0;k<conn->count_encoders;k++){
        drmModeEncoder *e=drmModeGetEncoder(fd,conn->encoders[k]);
        if(!e)continue;
        for(int i=0;i<r->count_crtcs && i<31;i++){
            if(!(e->possible_crtcs & (1u<<i)) || (used & (1u<<i)))continue;
            if(selected<0 || r->crtcs[i]==e->crtc_id)selected=i;
        }
        drmModeFreeEncoder(e);
    }
    if(selected<0){errno=EBUSY;return -1;}
    struct drm_mode_create_dumb req={.width=H,.height=w,.bpp=32};
    if(drmIoctl(fd,DRM_IOCTL_MODE_CREATE_DUMB,&req))return -1;
    uint32_t fb,handles[4]={req.handle},pitches[4]={req.pitch},offsets[4]={0};
    if(drmModeAddFB2(fd,H,w,DRM_FORMAT_XRGB8888,handles,pitches,offsets,&fb,0))return -1;
    struct drm_mode_map_dumb map={.handle=req.handle};
    if(drmIoctl(fd,DRM_IOCTL_MODE_MAP_DUMB,&map))return -1;
    void *dest=mmap(NULL,req.size,PROT_READ|PROT_WRITE,MAP_SHARED,fd,map.offset);
    if(dest==MAP_FAILED)return -1;
    struct panel p={w,req.pitch/4,dest};
    render(&p,0,H,100);
    uint32_t crtc=r->crtcs[selected];
    if(drmModeSetCrtc(fd,crtc,fb,0,0,&conn->connector_id,1,mode)){
        int saved=errno;
        dprintf(2,"DDS DSI-%d crtc=%u modeset: %s\n",idx+1,crtc,strerror(saved));
        // The primary CRTC can still be scanning the boot splash. Only
        // detach it when already bound to this connector, never its peer.
        drmModeEncoder *enc=conn->encoder_id?drmModeGetEncoder(fd,conn->encoder_id):NULL;
        if(enc && enc->crtc_id==crtc && saved==EINVAL)
            drmModeSetCrtc(fd,crtc,0,0,0,NULL,0,NULL);
        if(enc)drmModeFreeEncoder(enc);
        munmap(dest,req.size);
        drmModeRmFB(fd,fb);
        struct drm_mode_destroy_dumb drop={.handle=req.handle};
        drmIoctl(fd,DRM_IOCTL_MODE_DESTROY_DUMB,&drop);
        errno=saved;
        return -1;
    }
    panels[idx]=p;
    char path[100];
    snprintf(path,sizeof path,"/sys/class/backlight/panel%d-backlight/brightness",idx);
    int light=open(path,O_WRONLY);
    if(light>=0){if(write(light,"160\n",4)<0)perror("DDS light");close(light);}
    dprintf(2,"DDS: menu DSI-%d %ux720\n",idx+1,w);
    return selected;
}
int menu_init(void){
    if(!artwork(0))return 0;
    int fd=-1;
    if(access("/sys/module/msm_drm",F_OK))return 0;
    for(int i=0;i<12 && fd<0;i++){
        fd=open("/dev/dri/card0",O_RDWR|O_CLOEXEC);
        if(fd<0)usleep(50000);
    }
    if(fd<0)return 0;
    drmModeRes *r=drmModeGetResources(fd);
    if(!r){close(fd);return 0;}
    unsigned used=0;
    for(int pass=0;pass<2;pass++){
      if(pass){
        if(panels[0].pixels&&panels[1].pixels)break;
        usleep(220000);
      }
      for(int i=0;i<r->count_connectors;i++){
        drmModeConnector *conn=drmModeGetConnector(fd,r->connectors[i]);
        if(!conn)continue;
        if(conn->connector_type==DRM_MODE_CONNECTOR_DSI && conn->connection==DRM_MODE_CONNECTED &&
           conn->count_modes && conn->connector_type_id>=1 && conn->connector_type_id<=2){
            unsigned idx=conn->connector_type_id-1;
            if(panels[idx].pixels){drmModeFreeConnector(conn);continue;}
            int id=setup(fd,r,conn,idx,used);
            if(id>=0)used|=1u<<id;
            else dprintf(2,"DDS menu DSI-%u pass %d: %s\n",idx+1,pass+1,strerror(errno));
        }
        drmModeFreeConnector(conn);
      }
    }
    drmModeFreeResources(r);
    if(!used)close(fd);
    return used!=0;
}
#ifdef TEST_MENU
#include <assert.h>
static uint32_t scratch[W][768];
int main(void){
    for(int i=0;i<13;i++){
        assert(artwork(i));
        for(int n=0;n<2;n++){
            struct panel p={n?960:1200,768,&scratch[0][0]};
            render(&p,0,H,50);
            for(unsigned x=0;x<p.width;x+=11)
                for(int y=0;y<700;y+=9)
                    assert(scratch[x][719-y]==canvas[y][x*1200/p.width]);
            assert(scratch[p.width*45/100][719-704]==0x009e9d);
            assert(scratch[p.width*55/100][719-704]==0xabc5d2);
        }
    }
    puts("DDS_MENU_PIXELS_OK");
}
#endif

int menu_progress(int stage,unsigned long long bytes,unsigned long long total){
    static uint32_t atlas[48][480];
    static int loaded;
    if(!panels[0].pixels&&!panels[1].pixels)return 0;
    if(!loaded){
        FILE *f=fopen("/dds/usb-font.raw","rb");
        if(!f)return 0;
        loaded=fread(atlas,1,sizeof atlas,f)==sizeof atlas;
        fclose(f);
        if(!loaded)return 0;
    }
    int full=current!=stage;
    if(full&&!artwork(stage))return 0;
    current=stage;
    char s[64];
    unsigned long long a=bytes*10/1048576,b=total*10/1048576;
    int percent=total?bytes*100/total:0;
    if(total)snprintf(s,sizeof s,"%llu.%llu / %llu.%llu MiB",a/10,a%10,b/10,b%10);
    else snprintf(s,sizeof s,"%llu.%llu MiB",a/10,a%10);
    int left=600-14*strlen(s);
    const char *chars="0123456789./ MiB%";
    for(int y=0;y<48;y++){
        for(int x=192;x<1008;x++)canvas[y+321][x]=0xffffff;
        for(int i=0;s[i];i++)
            memcpy(&canvas[321+y][left+i*28],&atlas[y][28*(strchr(chars,s[i])-chars)],28*4);
    }
    if(stage==6||stage==8){
        int pos=(bytes/131072)%1060;
        if(pos>530)pos=1060-pos;
        for(int y=420;y<436;y++)for(int x=0;x<660;x++)
            canvas[y][270+x]=(total?x<660*percent/100:(x>=pos&&x<pos+130))?0x08c9ac:0xdce9ef;
    }
    for(int i=0;i<2;i++)if(panels[i].pixels)render(&panels[i],full?0:321,full?H:436,100);
    return 1;
}
