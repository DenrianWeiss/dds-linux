// RG DDS downstream SDE_DSPP_PCC_V4, as packed by libsdmdal GetDrmPCC.
#pragma once
#include <xf86drmMode.h>
#include <string.h>
struct dds_pcc {
    uint64_t flags;
    uint32_t channel[3][8];
    uint32_t square[3][3];
    uint32_t reserved;
};
_Static_assert(sizeof(struct dds_pcc)==144,"PCC v4 payload");

static struct dds_pcc dds_matrix(unsigned level) {
    struct dds_pcc m={0};
    m.channel[0][1]=32768;
    m.channel[1][2]=32768-60*level;
    m.channel[2][3]=32768-160*level;
    return m;
}

// Match only a connected internal panel, never a CRTC driving an external clone.
static int dds_panel(int fd,uint32_t crtc) {
    drmModeResPtr res=drmModeGetResources(fd);
    if(!res) return 0;
    int panel=0;
    for(int i=0;i<res->count_connectors;i++) {
        drmModeConnectorPtr c=drmModeGetConnectorCurrent(fd,res->connectors[i]);
        if(!c) {panel=0;break;}
        drmModeEncoderPtr e=c->encoder_id?drmModeGetEncoder(fd,c->encoder_id):NULL;
        if(e && e->crtc_id==crtc) {
            if(c->connector_type==DRM_MODE_CONNECTOR_DSI && c->connection==DRM_MODE_CONNECTED && !panel)
                panel=c->connector_type_id;
            else panel=-1;
        }
        if(e) drmModeFreeEncoder(e);
        drmModeFreeConnector(c);
    }
    drmModeFreeResources(res);
    return panel>0?panel:0;
}

static uint32_t dds_property(int fd,uint32_t crtc,uint64_t *value) {
    drmModeObjectPropertiesPtr props=drmModeObjectGetProperties(fd,crtc,DRM_MODE_OBJECT_CRTC);
    if(!props) return 0;
    uint32_t id=0;
    for(uint32_t i=0;i<props->count_props;i++){
        drmModePropertyPtr p=drmModeGetProperty(fd,props->props[i]);
        if(!p) continue;
        if((p->flags&DRM_MODE_PROP_BLOB) && !strcmp(p->name,"SDE_DSPP_PCC_V4")){
            id=p->prop_id;
            *value=props->prop_values[i];
        }
        drmModeFreeProperty(p);
        if(id) break;
    }
    drmModeFreeObjectProperties(props);
    return id;
}

static int dds_level(int fd,uint64_t value) {
    if(!value) return 0;
    drmModePropertyBlobPtr blob=drmModeGetPropertyBlob(fd,value);
    if(!blob) return -1;
    int level=-1;
    if(blob->length==sizeof(struct dds_pcc)) {
        for(unsigned i=1;i<=100;i++){
            struct dds_pcc m=dds_matrix(i);
            if(!memcmp(&m,blob->data,sizeof(m))){level=i;break;}
        }
    }
    drmModeFreePropertyBlob(blob);
    return level;
}

static uint16_t dds_ramp(unsigned i,unsigned n,unsigned gain) {
    uint64_t den=(uint64_t)(n-1)*32768;
    return ((uint64_t)i*65535*gain+den/2)/den;
}
