#define DDS_MOCK_CONNECTORS
// Mock the DRM device, not the conversion or property submission functions.
#include <assert.h>
#include <stdio.h>
#include "../desktop/dds-drm.c"
static uint32_t connectors[]={81,82,83}, ids[]={210}, next=300;
static uint64_t values[2];
static int clone, reject, calls, destroys;
static struct dds_pcc stored[1024];
drmModeResPtr drmModeGetResources(int fd){
    static drmModeRes res={.count_connectors=3,.connectors=connectors};
    return &res;
}
void drmModeFreeResources(drmModeResPtr p){}
drmModeConnectorPtr drmModeGetConnectorCurrent(int fd,uint32_t id){
    static drmModeConnector c;
    c.connector_type=id==83?DRM_MODE_CONNECTOR_DisplayPort:DRM_MODE_CONNECTOR_DSI;
    c.encoder_id=id;
    c.connector_type_id=id-80;
    c.connection=DRM_MODE_CONNECTED;
    return &c;
}
void drmModeFreeConnector(drmModeConnectorPtr c){}
drmModeEncoderPtr drmModeGetEncoder(int fd,uint32_t id){
    static drmModeEncoder e;
    e.crtc_id=clone && id==83?181:id+100;
    return &e;
}
void drmModeFreeEncoder(drmModeEncoderPtr e){}
drmModeObjectPropertiesPtr drmModeObjectGetProperties(int fd,uint32_t crtc,uint32_t type){
    assert(type==DRM_MODE_OBJECT_CRTC && (crtc==181 || crtc==182));
    static drmModeObjectProperties p={.count_props=1,.props=ids};
    p.prop_values=values+(crtc-181);
    return &p;
}
void drmModeFreeObjectProperties(drmModeObjectPropertiesPtr p){}
drmModePropertyPtr drmModeGetProperty(int fd,uint32_t id){
    static drmModePropertyRes p={.prop_id=210,.name="SDE_DSPP_PCC_V4",.flags=DRM_MODE_PROP_BLOB};
    return &p;
}
void drmModeFreeProperty(drmModePropertyPtr p){}
drmModePropertyBlobPtr drmModeGetPropertyBlob(int fd,uint32_t id){
    static drmModePropertyBlobRes p;
    p.length=144;
    p.data=&stored[id];
    return &p;
}
void drmModeFreePropertyBlob(drmModePropertyBlobPtr b){}
int drmModeCreatePropertyBlob(int fd,const void *p,size_t len,uint32_t *id){
    assert(len==144 && next<1024);
    memcpy(&stored[next],p,len);
    *id=next++;
    return 0;
}
int drmModeDestroyPropertyBlob(int fd,uint32_t id){destroys++;return 0;}
int drmModeObjectSetProperty(int fd,uint32_t crtc,uint32_t type,uint32_t prop,uint64_t value){
    assert(prop==210 && type==DRM_MODE_OBJECT_CRTC);
    calls++;
    if(reject) return -1;
    values[crtc-181]=value;
    return 0;
}
static int apply(int id,int level){
    uint16_t r[256],g[256],b[256];
    struct dds_pcc m=dds_matrix(level);
    for(int i=0;i<256;i++){
        r[i]=dds_ramp(i,256,32768);
        g[i]=dds_ramp(i,256,m.channel[1][2]);
        b[i]=dds_ramp(i,256,m.channel[2][3]);
    }
    return drmModeCrtcSetGamma(-1,id,256,r,g,b);
}
int main(void){
    assert(!apply(181,30) && !apply(182,80));
    assert(dds_level(-1,values[0])==30 && dds_level(-1,values[1])==80);
    reject=1;
    assert(apply(181,72) && dds_level(-1,values[0])==30 && destroys==3);
    reject=0;
    assert(!apply(182,0) && !values[1]);
    clone=1;
    apply(181,70);
    clone=0;
    apply(183,90);
    values[1]=299; // unknown calibration
    apply(182,20);
    assert(calls==4 && destroys==3 && values[1]==299);
    puts("DDS_PCC_IO_OK");
}
