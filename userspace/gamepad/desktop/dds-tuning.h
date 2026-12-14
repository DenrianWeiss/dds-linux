// Controller tuning applies only to the optional uinput mirror.
#pragma once
#include <math.h>
#include <sys/file.h>
#include <ctype.h>
#define TUNE_FILE "/var/lib/dds-pad/tuning"
struct tuning {
    int dead[2], response[2], invert, swap, rumble, turbo, hz;
};
static const struct tuning defaults={.response={100,100},.rumble=1,.hz=8};
static struct tuning tune;

static bool parse_tuning(const char *text,struct tuning *out){
    const int lo[]={0,0,50,50,0,0,0,0,2};
    const int hi[]={40,40,200,200,15,1,1,15,15};
    int v[9];
    for(int i=0;i<9;i++){
        while(isspace((unsigned char)*text))text++;
        if(!isdigit((unsigned char)*text))return false;
        char *end;
        long n=strtol(text,&end,10);
        if(n<lo[i]||n>hi[i]||(*end&&!isspace((unsigned char)*end)))return false;
        v[i]=n;
        text=end;
    }
    while(isspace((unsigned char)*text))text++;
    if(*text)return false;
    *out=(struct tuning){{v[0],v[1]},{v[2],v[3]},v[4],v[5],v[6],v[7],v[8]};
    return true;
}

static struct tuning read_tuning(void){
    char text[96]={0};
    int fd=open(TUNE_FILE,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if(fd<0)return defaults;
    if(flock(fd,LOCK_SH|LOCK_NB)<0){close(fd);return tune;}
    ssize_t n=read(fd,text,sizeof(text));
    close(fd);
    struct tuning t;
    if(n<=0 || n>=(ssize_t)sizeof(text) || memchr(text,0,n) || !parse_tuning(text,&t))
        return defaults;
    return t;
}

static int raw[2][2];
static void transform(int side,int result[2]){
    double x=raw[side][0]/16384.,y=raw[side][1]/16384.;
    double r=hypot(x,y),dead=tune.dead[side]/100.;
    // Preserve direction and full diagonal travel. Above unit radius use the raw values.
    double factor=r<=dead?0:r>=1?1:pow((r-dead)/(1-dead),100./tune.response[side])/r;
    for(int i=0;i<2;i++){
        int v=(int)lround(raw[side][i]*factor);
        if(v>16384)v=16384;
        if(v< -16384)v= -16384;
        result[i]=(tune.invert&(1<<(2*side+i)))?-v:v;
    }
}
