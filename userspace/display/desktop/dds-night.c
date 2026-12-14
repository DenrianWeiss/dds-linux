// Unprivileged XRandR client. Check each change against the live KMS blob.
#include <X11/Xlib.h>
#include <X11/extensions/Xrandr.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include "dds-pcc.h"

static int current(int fd,uint32_t crtc) {
    uint64_t val=0;
    return dds_property(fd,crtc,&val)?dds_level(fd,val):-1;
}

static int change(Display *d,RRCrtc id,int level){
    int n=XRRGetCrtcGammaSize(d,id);
    if(n<2 || n>4096) return -1;
    XRRCrtcGamma *gamma=XRRAllocGamma(n);
    if(!gamma) return -1;
    struct dds_pcc m=dds_matrix(level);
    for(int i=0;i<n;i++){
        gamma->red[i]=dds_ramp(i,n,32768);
        gamma->green[i]=dds_ramp(i,n,m.channel[1][2]);
        gamma->blue[i]=dds_ramp(i,n,m.channel[2][3]);
    }
    XRRSetCrtcGamma(d,id,gamma);
    XSync(d,False);
    XRRFreeGamma(gamma);
    return 0;
}

int main(int argc,char **argv){
    if(argc!=3 || (strcmp(argv[1],"DSI-1") && strcmp(argv[1],"DSI-2"))) return 2;
    char *end;
    long level=strtol(argv[2],&end,10);
    int query=!strcmp(argv[2],"status");
    if(!query && (!*argv[2] || *end || level<0 || level>100)) return 2;
    Display *d=XOpenDisplay(NULL);
    if(!d) return 3;
    XRRScreenResources *res=XRRGetScreenResourcesCurrent(d,DefaultRootWindow(d));
    if(!res) return 4;
    RRCrtc id=None;
    for(int i=0;i<res->noutput;i++){
        XRROutputInfo *info=XRRGetOutputInfo(d,res,res->outputs[i]);
        if(!info) continue;
        if(info->connection==RR_Connected && !strcmp(info->name,argv[1])) id=info->crtc;
        XRRFreeOutputInfo(info);
    }
    if(!id) return 5;
    int fd=open("/dev/dri/card0",O_RDONLY|O_CLOEXEC);
    if(fd<0) return 6;
    drmModeResPtr kms=drmModeGetResources(fd);
    if(!kms) return 7;
    uint32_t crtc=0;
    for(int i=0;i<kms->count_crtcs;i++)
        if(dds_panel(fd,kms->crtcs[i])==argv[1][4]-'0') crtc=kms->crtcs[i];
    drmModeFreeResources(kms);
    if(!crtc) return 8;
    int old=current(fd,crtc);
    if(old<0) return 9;
    if(!query && old!=level){
        if(change(d,id,level)) return 10;
        if(current(fd,crtc)!=level){
            change(d,id,old);
            fprintf(stderr,"DDS: PCC readback failed, requested rollback\n");
            return 11;
        }
    }
    printf("%d\n",current(fd,crtc));
    close(fd);
    XRRFreeScreenResources(res);
    XCloseDisplay(d);
    return 0;
}
