// Receive one bounded zstd-compressed ext4 image into tmpfs. SD install needs explicit local approval.
#define _GNU_SOURCE
#include <fcntl.h>
#include <unistd.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <string.h>
#include <errno.h>
#include <zstd.h>

#define BASE "/dds/ram/"
#define PAYLOAD BASE "root.zst"
#define ROOT BASE "root.ext4"
#define MIB 1048576ULL
static int readall(int fd,void *dest,size_t n) {
    unsigned char *p=dest;
    while(n) {
        struct pollfd f={.fd=fd,.events=POLLIN};
        if(poll(&f,1,15000)<=0) return -1;
        ssize_t len=read(fd,p,n);
        if(len<0 && (errno==EAGAIN || errno==EINTR)) continue;
        if(len<=0) return -1;
        n-=len; p+=len;
    }
    return 0;
}
static int check(const char *digest) {
    FILE *f=fopen(BASE "check","w");
    if(!f) return -1;
    fprintf(f,"%s  %s\n",digest,PAYLOAD);
    if(fclose(f)) return -1;
    pid_t pid=fork();
    if(!pid) {
        execl("/dds/busybox","busybox","sha256sum","-c",BASE "check",NULL);
        _exit(127);
    }
    int status=0;
    return pid>0 && waitpid(pid,&status,0)==pid && status==0 ? 0:-1;
}
static int unpack(FILE *file) {
    unsigned char in[131072],out[131072];
    ZSTD_DCtx *ctx=ZSTD_createDCtx();
    FILE *root=fopen(ROOT,"wb");
    if(!root || !ctx) return -1;
    if(ZSTD_isError(ZSTD_DCtx_setParameter(ctx,ZSTD_d_windowLogMax,26)))return -1;
    size_t left=1,total=0;
    for(;;){
        size_t n=fread(in,1,sizeof in,file);
        if(!n) break;
        ZSTD_inBuffer ib={in,n,0};
        while(ib.pos<n){
            if(!left) return -1;
            ZSTD_outBuffer ob={out,sizeof out,0};
            left=ZSTD_decompressStream(ctx,&ob,&ib);
            total+=ob.pos;
            if(ZSTD_isError(left)||total>4096*MIB||fwrite(out,1,ob.pos,root)!=ob.pos) return -1;
        }
    }
    ZSTD_freeDCtx(ctx);
    return left || ferror(file) || total<16*MIB || fclose(root) ? -1:0;
}
int menu_progress(int,unsigned long long,unsigned long long);
int confirm_install(void);
static unsigned long long received,total;
static int download(int fd,int install) {
    char hdr[108],sha[65];
    unsigned long long size;
    size_t i;
    for(i=0;i<sizeof hdr-1;i++) {
        if(readall(fd,hdr+i,1)) return -1;
        if(hdr[i]=='\n')break;
    }
    hdr[i]=0;
    char extra;
    int stream=!strcmp(hdr,"DDS2");
    if(i==sizeof hdr-1)return -1;
    if(!stream && (sscanf(hdr,"DDS1 %llu %64[0-9a-f]%c",&size,sha,&extra)!=2 ||
       strlen(sha)!=64 || size<64 || size>1024*MIB)) return -1;
    total=stream?0:size;
    FILE *file=fopen(PAYLOAD,"w+b");
    if(!file)return -1;
    dprintf(fd,"DDS READY\r\n");
    unsigned char buf[65536];
    unsigned long long next=0;
    int stage=install?8:6;
    menu_progress(stage,0,total);
    while(stream||received<total){
        unsigned long long count=total-received;
        if(stream){
            unsigned char n[4];
            if(readall(fd,n,4))return -1;
            count=((unsigned)n[0]<<24)|(n[1]<<16)|(n[2]<<8)|n[3];
            if(!count){
                if(received<64||readall(fd,sha,64))return -1;
                sha[64]=0;
                if(strspn(sha,"0123456789abcdef")!=64)return -1;
                break;
            }
            if(count>MIB||received+count>1024*MIB)return -1;
        }
        while(count){
            size_t n=count>sizeof buf?sizeof buf:count;
            if(readall(fd,buf,n)||fwrite(buf,1,n,file)!=n)return -1;
            received+=n; count-=n;
            if(received>=next){
                menu_progress(stage,received,total);
                next=received+2*MIB;
            }
        }
    }
    menu_progress(stage,received,total);
    menu_progress(9,received,total);
    if(fflush(file)||check(sha)||fseek(file,0,SEEK_SET)||unpack(file))return -1;
    fclose(file);
    unlink(PAYLOAD);
    return 0;
}
static int install_sd(int fd){
    dprintf(fd,"DDS CONFIRM SD\r\n");
    if(!menu_progress(7,received,total)||!confirm_install())return -1;
    menu_progress(10,received,total);
    dprintf(fd,"DDS WRITING SD\r\n");
    pid_t pid=fork();
    if(pid==0){
        execl("/dds/busybox","busybox","sh","/dds/install",NULL);
        _exit(127);
    }
    int status;
    return pid>0&&waitpid(pid,&status,0)==pid&&status==0?0:-1;
}
int receive_root(int fd,int install){
    int rc=download(fd,install);
    if(!rc&&install)rc=install_sd(fd);
    if(rc)menu_progress(11,received,total);
    dprintf(fd,rc?"DDS ERROR rootfs\r\n":install?"DDS SD OK\r\n":"DDS VERIFIED rootfs\r\n");
    usleep(rc?1800000:300000);
    return rc?2:install?1:4;
}
