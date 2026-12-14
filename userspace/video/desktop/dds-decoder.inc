// SPDX-License-Identifier: LGPL-2.1-or-later
// Included by libavcodec/v4l2_m2m_dec.c in the private DDS player build.
#include <linux/dma-heap.h>
#include <linux/dma-buf.h>
#include <sys/mman.h>
#include <sys/ioctl.h>
#include <poll.h>
#include <fcntl.h>
#include <unistd.h>
#include "libavutil/imgutils.h"
typedef struct {
    int type, count, running;
    unsigned size, stride;
    struct { int fd, busy; uint8_t *data; } buf[32];
} DDSQueue;
typedef struct {
    int fd, heap, draining, eof;
    // The firmware wraps negative timestamps. Pass positive tags, keep exact PTS.
    uint64_t sent;
    struct { uint64_t tag; int64_t pts, duration; } timing[256];
    DDSQueue in, out;
} DDS;
#define DDS_BAD() do { av_log(c,AV_LOG_ERROR,"DDS invalid buffer at %d\n",__LINE__); return AVERROR_INVALIDDATA; } while (0)
#define TRY(call) do { if ((call)<0) { av_log(c, AV_LOG_ERROR, "DDS %s: %s\n", #call, strerror(errno)); return AVERROR(errno); } } while (0)
static int dds_close(AVCodecContext *c)
{
    DDS *s=c->priv_data;
    DDSQueue *queues[]={&s->in,&s->out};
    for (int j=0;j<2;j++) {
        DDSQueue *q=queues[j];
        if (q->running) ioctl(s->fd,VIDIOC_STREAMOFF,&q->type);
        for (int i=0;i<q->count;i++) {
            if (q->buf[i].data!=MAP_FAILED) munmap(q->buf[i].data,q->size);
            close(q->buf[i].fd);
        }
    }
    if (s->fd>=0) close(s->fd);
    if (s->heap>=0) close(s->heap);
    *s=(DDS){.fd=-1,.heap=-1};
    return 0;
}
static int dds_alloc(AVCodecContext *c,DDSQueue *q,int n)
{
    DDS *s=c->priv_data;
    struct v4l2_requestbuffers r={.type=q->type,.memory=V4L2_MEMORY_DMABUF,.count=n};
    TRY(ioctl(s->fd,VIDIOC_REQBUFS,&r));
    if (!r.count || r.count>32 || !q->size || q->size>32*1024*1024) DDS_BAD();
    for (int i=0;i<r.count;i++) {
        struct dma_heap_allocation_data a={.len=q->size,.fd_flags=O_RDWR|O_CLOEXEC};
        TRY(ioctl(s->heap,DMA_HEAP_IOCTL_ALLOC,&a));
        q->buf[i].fd=a.fd;
        q->count++;
        q->buf[i].data=mmap(NULL,q->size,PROT_READ|PROT_WRITE,MAP_SHARED,a.fd,0);
        if (q->buf[i].data==MAP_FAILED) return AVERROR(errno);
    }
    return 0;
}
static int dds_init(AVCodecContext *c)
{
    DDS *s=c->priv_data;
    struct v4l2_event_subscription sub={.type=V4L2_EVENT_SOURCE_CHANGE};
    unsigned id=c->codec_id==AV_CODEC_ID_H264?V4L2_PIX_FMT_H264:V4L2_PIX_FMT_HEVC;
    *s=(DDS){.fd=-1,.heap=-1,.in.type=V4L2_BUF_TYPE_VIDEO_OUTPUT_MPLANE,.out.type=V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE};
    if (c->width<128 || c->height<128 || c->width>3840 || c->height>2160 ||
        ((c->width|c->height)&1) || c->bits_per_raw_sample>8) return AVERROR(ENOSYS);
    TRY(s->fd=open("/dev/video32",O_RDWR|O_NONBLOCK|O_CLOEXEC));
    TRY(s->heap=open("/dev/dma_heap/system",O_RDWR|O_CLOEXEC));
    TRY(ioctl(s->fd,VIDIOC_SUBSCRIBE_EVENT,&sub));
    for (int i=0;i<2;i++) {
        struct v4l2_format f={.type=i?s->out.type:s->in.type};
        unsigned fmt=i?V4L2_PIX_FMT_NV12:id;
        f.fmt.pix_mp=(struct v4l2_pix_format_mplane){.width=c->width,.height=c->height,.field=V4L2_FIELD_NONE,.pixelformat=fmt,.num_planes=1};
        TRY(ioctl(s->fd,VIDIOC_S_FMT,&f));
        if (f.fmt.pix_mp.pixelformat!=fmt || f.fmt.pix_mp.num_planes!=1) return AVERROR(ENOSYS);
        if (!i) s->in.size=f.fmt.pix_mp.plane_fmt[0].sizeimage;
    }
    TRY(dds_alloc(c,&s->in,8));
    TRY(ioctl(s->fd,VIDIOC_STREAMON,&s->in.type));
    s->in.running=1;
    c->pix_fmt=AV_PIX_FMT_NV12;
    return 0;
}
static void dds_flush(AVCodecContext *c)
{
    dds_close(c);
}
static int dds_enqueue(AVCodecContext *c,DDSQueue *q,int i,unsigned size,int64_t pts)
{
    DDS *s=c->priv_data;
    struct v4l2_plane p={.bytesused=size,.length=q->size,.m.fd=q->buf[i].fd};
    struct v4l2_buffer b={.type=q->type,.memory=V4L2_MEMORY_DMABUF,.index=i,.length=1,.m.planes=&p};
    b.timestamp.tv_sec=pts/1000000;
    b.timestamp.tv_usec=pts%1000000;
    TRY(ioctl(s->fd,VIDIOC_QBUF,&b));
    q->buf[i].busy=1;
    return 0;
}
static int dds_capture(AVCodecContext *c)
{
    DDS *s=c->priv_data;
    DDSQueue *q=&s->out;
    struct v4l2_format f={.type=q->type};
    struct v4l2_pix_format_mplane *m=&f.fmt.pix_mp;
    struct v4l2_event e;
    TRY(ioctl(s->fd,VIDIOC_DQEVENT,&e));
    if (q->running) return AVERROR(ENOSYS);
    TRY(ioctl(s->fd,VIDIOC_G_FMT,&f));
    q->stride=m->plane_fmt[0].bytesperline;
    q->size=m->plane_fmt[0].sizeimage;
    av_log(c,AV_LOG_INFO,"DDS DMA-BUF %.4s %ux%u stride %u size %u\n",(char*)&m->pixelformat,m->width,m->height,q->stride,q->size);
    if (m->pixelformat!=V4L2_PIX_FMT_NV12 || m->num_planes!=1 || q->stride<c->width ||
        q->stride>8192 || (FFALIGN(c->height,32)+c->height/2)*q->stride>q->size) DDS_BAD();
    TRY(dds_alloc(c,q,12));
    for (int i=0;i<q->count;i++) TRY(dds_enqueue(c,q,i,0,0));
    TRY(ioctl(s->fd,VIDIOC_STREAMON,&q->type));
    q->running=1;
    return 0;
}
static int dds_sync(AVCodecContext *c,int fd,int flag)
{
    struct dma_buf_sync sync={.flags=DMA_BUF_SYNC_RW|flag};
    TRY(ioctl(fd,DMA_BUF_IOCTL_SYNC,&sync));
    return 0;
}
static int dds_receive(AVCodecContext *c,AVFrame *frame)
{
    DDS *s=c->priv_data;
    if (!s->in.running) {
        int ret=dds_init(c);
        if (ret<0) { dds_close(c); return ret; }
    }
    for (int step=0;step<256;step++) {
        int freeidx=-1;
        struct pollfd pollfd={s->fd,POLLPRI,0};
        int ready;
        if (s->eof) return AVERROR_EOF;
        if (s->out.running) pollfd.events|=POLLIN;
        if (!s->draining) {
            for (int i=0;i<s->in.count;i++)
                if (!s->in.buf[i].busy) { freeidx=i; break; }
            if (freeidx<0) pollfd.events|=POLLOUT;
        }
        ready=poll(&pollfd,1,freeidx<0?2000:0);
        if (ready<0 && errno==EINTR) continue;
        if (ready<0 || (!ready && freeidx<0)) return AVERROR(ETIMEDOUT);
        if (pollfd.revents&POLLPRI) {
            TRY(dds_capture(c));
            continue;
        }
        if (pollfd.revents&(POLLIN|POLLOUT)) {
            DDSQueue *q=(pollfd.revents&POLLIN)?&s->out:&s->in;
            struct v4l2_plane p={0};
            struct v4l2_buffer b={.type=q->type,.memory=V4L2_MEMORY_DMABUF,.length=1,.m.planes=&p};
            int i;
            int64_t us;
            TRY(ioctl(s->fd,VIDIOC_DQBUF,&b));
            if (b.index>=q->count) DDS_BAD();
            i=b.index;
            q->buf[i].busy=0;
            if (q==&s->in) continue;
            if (b.flags&V4L2_BUF_FLAG_LAST) s->eof=1;
            if (!p.bytesused && s->eof) return AVERROR_EOF;
            // Leading pictures following a random access point can lack references.
            if (b.flags&V4L2_BUF_FLAG_ERROR) {
                av_log(c,AV_LOG_WARNING,"DDS skipping damaged picture\n");
                if (!s->eof) TRY(dds_enqueue(c,q,i,0,0));
                continue;
            }
            if (!p.bytesused || p.bytesused>q->size || p.data_offset) DDS_BAD();
            TRY(ff_decode_frame_props(c,frame));
            frame->width=c->width;
            frame->height=c->height;
            frame->format=AV_PIX_FMT_NV12;
            TRY(av_frame_get_buffer(frame,32));
            us=b.timestamp.tv_sec*1000000LL+b.timestamp.tv_usec;
            if (us<=0 || s->timing[us%256].tag!=us) DDS_BAD();
            frame->pts=s->timing[us%256].pts;
            frame->duration=s->timing[us%256].duration;
            frame->pkt_dts=AV_NOPTS_VALUE;
            TRY(dds_sync(c,q->buf[i].fd,DMA_BUF_SYNC_START));
            for (int k=0;k<2;k++)
                av_image_copy_plane(frame->data[k],frame->linesize[k],
                    q->buf[i].data+k*FFALIGN(c->height,32)*q->stride,q->stride,c->width,c->height>>k);
            TRY(dds_sync(c,q->buf[i].fd,DMA_BUF_SYNC_END));
            if (!s->eof) TRY(dds_enqueue(c,q,i,0,0));
            return 0;
        }
        if (freeidx>=0) {
            AVPacket pkt={0};
            DDSQueue *q=&s->in;
            int i=freeidx;
            int ret=ff_decode_get_packet(c,&pkt);
            if (ret==AVERROR_EOF && s->sent) {
                struct v4l2_decoder_cmd cmd={.cmd=V4L2_DEC_CMD_STOP};
                TRY(ioctl(s->fd,VIDIOC_DECODER_CMD,&cmd));
                s->draining=1;
                continue;
            }
            if (ret<0) return ret;
            if (pkt.size>0 && pkt.size<=q->size) {
                uint64_t pts=++s->sent;
                s->timing[pts%256].tag=pts;
                s->timing[pts%256].pts=pkt.pts;
                s->timing[pts%256].duration=pkt.duration;
                ret=dds_sync(c,q->buf[i].fd,DMA_BUF_SYNC_START);
                if (!ret) {
                    memcpy(q->buf[i].data,pkt.data,pkt.size);
                    ret=dds_sync(c,q->buf[i].fd,DMA_BUF_SYNC_END);
                }
                if (!ret) ret=dds_enqueue(c,q,i,pkt.size,pts);
            } else ret=AVERROR_INVALIDDATA;
            av_packet_unref(&pkt);
            if (ret<0) return ret;
        } else return AVERROR(EIO);
    }
    DDS_BAD();
}
#undef TRY
#undef DDS_BAD
#define DDSDEC(NAME,CODEC,BSF) \
const FFCodec ff_ ## NAME ## _v4l2m2m_decoder={ \
    .p.name=#NAME "_v4l2m2m", CODEC_LONG_NAME("DDS DMA-BUF " #NAME), \
    .p.type=AVMEDIA_TYPE_VIDEO,.p.id=CODEC,.priv_data_size=sizeof(DDS), \
    .init=dds_init,.close=dds_close,.flush=dds_flush,.bsfs=BSF, \
    FF_CODEC_RECEIVE_FRAME_CB(dds_receive), \
    .p.capabilities=AV_CODEC_CAP_HARDWARE|AV_CODEC_CAP_DELAY|AV_CODEC_CAP_AVOID_PROBING, \
    .caps_internal=FF_CODEC_CAP_INIT_CLEANUP,.p.wrapper_name="v4l2m2m" }
DDSDEC(h264,AV_CODEC_ID_H264,"h264_mp4toannexb");
DDSDEC(hevc,AV_CODEC_ID_HEVC,"hevc_mp4toannexb");
