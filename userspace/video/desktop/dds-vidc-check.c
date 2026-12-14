/* Local V4L2 DMA-BUF loopback. No camera access or external media.
 * One codec configuration header and seven gray frames are checked. */
#include <stdio.h>
#include <stdlib.h>
#include <fcntl.h>
#include <unistd.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <linux/videodev2.h>
#include <linux/dma-heap.h>
#include <linux/dma-buf.h>
#include <string.h>
#include <errno.h>
#define CHECK(x) do { if ((x)<0) {perror(#x); exit(1);} }while(0)
int dev,heap;
struct queue {
 int type,count;
 struct v4l2_pix_format_mplane fmt;
 int fd[32];
 unsigned char *map[32];
};
void fmt(struct queue *q,unsigned fourcc){
 struct v4l2_format f={.type=q->type};
 f.fmt.pix_mp=(struct v4l2_pix_format_mplane){.width=640,.height=480,.field=V4L2_FIELD_NONE,.pixelformat=fourcc,.num_planes=1};
 CHECK(ioctl(dev,VIDIOC_S_FMT,&f));
 q->fmt=f.fmt.pix_mp;
 printf("type %d %.4s %ux%u planes %d size %u stride %u\n",q->type,(char*)&q->fmt.pixelformat,q->fmt.width,q->fmt.height,q->fmt.num_planes,q->fmt.plane_fmt[0].sizeimage,q->fmt.plane_fmt[0].bytesperline);
 if(q->fmt.pixelformat!=fourcc||q->fmt.num_planes!=1||!q->fmt.plane_fmt[0].sizeimage) exit(2);
}
void allocq(struct queue *q){
 struct v4l2_requestbuffers r={.type=q->type,.memory=V4L2_MEMORY_DMABUF,.count=8};
 CHECK(ioctl(dev,VIDIOC_REQBUFS,&r));
 printf("type %d buffers %u caps %x\n",q->type,r.count,r.capabilities);
 if(r.count>32||!r.count)exit(3);
 q->count=r.count;
 unsigned size=q->fmt.plane_fmt[0].sizeimage;
 for(int i=0;i<q->count;i++){
  struct dma_heap_allocation_data a={.len=size,.fd_flags=O_RDWR|O_CLOEXEC};
  CHECK(ioctl(heap,DMA_HEAP_IOCTL_ALLOC,&a));
  q->fd[i]=a.fd;
  q->map[i]=mmap(NULL,size,PROT_READ|PROT_WRITE,MAP_SHARED,a.fd,0);
  if(q->map[i]==MAP_FAILED){perror("mmap");exit(4);}
 }
}
void queue(struct queue *q,int i,unsigned bytes){
 struct v4l2_plane p={.bytesused=bytes,.length=q->fmt.plane_fmt[0].sizeimage,.m.fd=q->fd[i]};
 struct v4l2_buffer b={.type=q->type,.memory=V4L2_MEMORY_DMABUF,.index=i,.length=1,.m.planes=&p,.timestamp.tv_usec=33333*i};
 CHECK(ioctl(dev,VIDIOC_QBUF,&b));
}
void syncmem(int fd,int op){
 struct dma_buf_sync m={.flags=DMA_BUF_SYNC_RW|op};
 CHECK(ioctl(fd,DMA_BUF_IOCTL_SYNC,&m));
}
static unsigned lengths[32];
static FILE *stream;
static unsigned codec=V4L2_PIX_FMT_H264;
int decode(void){
 CHECK(dev=open("/dev/video32",O_RDWR|O_NONBLOCK));
 struct queue input={.type=10},output={.type=9};
 struct v4l2_event_subscription sub={.type=V4L2_EVENT_SOURCE_CHANGE};
 CHECK(ioctl(dev,VIDIOC_SUBSCRIBE_EVENT,&sub));
 fmt(&input,codec);
 fmt(&output,V4L2_PIX_FMT_NV12);
 allocq(&input);
 CHECK(ioctl(dev,VIDIOC_STREAMON,&input.type));
 FILE *src=stream;
 rewind(src);
 if(!src)return 10;
 for(int i=0;i<input.count && lengths[i];i++){
  if(lengths[i]>input.fmt.plane_fmt[0].sizeimage) return 11;
  syncmem(input.fd[i],DMA_BUF_SYNC_START);
  if(fread(input.map[i],1,lengths[i],src)!=lengths[i])return 12;
  syncmem(input.fd[i],DMA_BUF_SYNC_END);
  queue(&input,i,lengths[i]);
 }
 fclose(src);
 struct pollfd events={dev,POLLPRI,0};
 int r=poll(&events,1,1500);
 printf("source change poll %d mask %x\n",r,events.revents);
 if(events.revents&POLLPRI){
  struct v4l2_event e;
  CHECK(ioctl(dev,VIDIOC_DQEVENT,&e));
  printf("event type %d\n",e.type);
 }
 struct v4l2_format f={.type=output.type};
 CHECK(ioctl(dev,VIDIOC_G_FMT,&f));
 output.fmt=f.fmt.pix_mp;
 printf("capture %.4s %ux%u stride %u\n",(char*)&output.fmt.pixelformat,output.fmt.width,output.fmt.height,output.fmt.plane_fmt[0].bytesperline);
 if(output.fmt.pixelformat!=V4L2_PIX_FMT_NV12||output.fmt.plane_fmt[0].sizeimage<640*480)return 13;
 allocq(&output);
 for(int i=0;i<output.count;i++)queue(&output,i,0);
 CHECK(ioctl(dev,VIDIOC_STREAMON,&output.type));
 int got=0;
 for(int i=0;i<output.count;i++){
  struct pollfd ready={dev,POLLIN,0};
  if(poll(&ready,1,800)<=0)break;
  struct v4l2_plane p={0};
  struct v4l2_buffer b={.type=output.type,.memory=V4L2_MEMORY_DMABUF,.length=1,.m.planes=&p};
  CHECK(ioctl(dev,VIDIOC_DQBUF,&b));
  if(b.index>=output.count||p.bytesused<640*480||p.bytesused>output.fmt.plane_fmt[0].sizeimage) return 14;
  syncmem(output.fd[b.index],DMA_BUF_SYNC_START);
  unsigned sum=0;
  for(int k=0;k<640*480;k++)sum+=output.map[b.index][k];
  syncmem(output.fd[b.index],DMA_BUF_SYNC_END);
  int y=sum/(640*480);
  printf("decoded %u bytes Y %d expected %d flags %x\n",p.bytesused,y,48+16*got,b.flags);
  if(abs(y-(48+16*got))>4)return 15;
  got++;
 }
 CHECK(ioctl(dev,VIDIOC_STREAMOFF,&input.type));
 CHECK(ioctl(dev,VIDIOC_STREAMOFF,&output.type));
 close(dev);
 return got==7?0:16;
}

int main(int argc,char **argv){
 if(argc>2 || (argc==2 && strcmp(argv[1],"h264") && strcmp(argv[1],"hevc"))){fprintf(stderr,"usage: dds-vidc-check [h264|hevc]\n");return 2;}
 if(argc>1 && !strcmp(argv[1],"hevc"))codec=V4L2_PIX_FMT_HEVC;
 setbuf(stdout,NULL);
 CHECK(dev=open("/dev/video33",O_RDWR|O_NONBLOCK));
 CHECK(heap=open("/dev/dma_heap/system",O_RDWR));
 struct queue raw={.type=10},cap={.type=9};
 fmt(&raw,V4L2_PIX_FMT_NV12);
 fmt(&cap,codec);
 allocq(&raw);allocq(&cap);
 for(int i=0;i<cap.count;i++)queue(&cap,i,0);
 CHECK(ioctl(dev,VIDIOC_STREAMON,&cap.type));
 CHECK(ioctl(dev,VIDIOC_STREAMON,&raw.type));
 for(int i=0;i<raw.count;i++){
  unsigned size=raw.fmt.plane_fmt[0].sizeimage;
  if(size<640*480*3/2)exit(5);
  syncmem(raw.fd[i],DMA_BUF_SYNC_START);
  memset(raw.map[i],128,size);
  memset(raw.map[i],48+16*i,640*480);
  syncmem(raw.fd[i],DMA_BUF_SYNC_END);
  queue(&raw,i,size);
 }
 FILE *out=stream=tmpfile();
 if(!out)return 6;
 unsigned frames=0;
 for(int n=0;n<cap.count;n++){
  struct pollfd pfd={dev,POLLIN,0};
  if(poll(&pfd,1,1500)<=0)break;
  struct v4l2_plane p={0};
  struct v4l2_buffer b={.type=cap.type,.index=0,.memory=V4L2_MEMORY_DMABUF,.length=1,.m.planes=&p};
  CHECK(ioctl(dev,VIDIOC_DQBUF,&b));
  printf("encoded %u bytes flags %x\n",p.bytesused,b.flags);
  if(b.index>=cap.count||p.bytesused>cap.fmt.plane_fmt[0].sizeimage||p.data_offset>p.bytesused)exit(7);
  syncmem(cap.fd[b.index],DMA_BUF_SYNC_START);
  lengths[n]=p.bytesused-p.data_offset;
  fwrite(cap.map[b.index]+p.data_offset,1,p.bytesused-p.data_offset,out);
  syncmem(cap.fd[b.index],DMA_BUF_SYNC_END);
  if(p.bytesused>p.data_offset)frames++;
 }
 fflush(out);
 CHECK(ioctl(dev,VIDIOC_STREAMOFF,&raw.type));
 CHECK(ioctl(dev,VIDIOC_STREAMOFF,&cap.type));
 close(dev);
 return frames?decode():8;
}
