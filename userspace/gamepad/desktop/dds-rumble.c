// Optional RG DDS gamepad mirror with Linux FF_RUMBLE support.
#include <errno.h>
#include <fcntl.h>
#include <linux/uinput.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <stdint.h>

#include "dds-tuning.h"
#define SOURCE "/dev/input/by-path/platform-soc:singleadc_joypad-event-joystick"
#define MOTOR "/sys/class/leds/aw_vibrator/"
#define SLOTS 16
#define CHECK(op) do { if ((op)<0) {perror(#op); exit(EXIT_FAILURE);} } while(0)
static int src, ui, running=-1;
static volatile sig_atomic_t done;
static struct ff_effect effects[SLOTS];
static bool valid[SLOTS];
static int64_t last_start=-1000;
static int gain=65535;

static void quit(int s) { (void)s; done=1; }
static int64_t now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC,&ts);
    return (int64_t)ts.tv_sec*1000+ts.tv_nsec/1000000;
}
static int setting(const char *file,int value) {
    char buf[24];
    int n=snprintf(buf,sizeof(buf),"%d\n",value);
    int f=open(file,O_WRONLY|O_CLOEXEC);
    if(f<0)return -1;
    ssize_t r=write(f,buf,n);
    close(f);
    return r==n?0:-1;
}
static void stop(void) {
    if(running>=0)setting(MOTOR "activate",0);
    running=-1;
}
static void play(unsigned id,int repeats) {
    if(id>=SLOTS||!valid[id])return;
    const struct ff_effect *e=&effects[id];
    if(!tune.rumble||repeats<=0||!gain||!e->replay.length||
       !(e->u.rumble.strong_magnitude|e->u.rumble.weak_magnitude)){
        if(running==(int)id)stop();
        return;
    }
    // One motor. Keep the calibrated gain and bound both pulse and duty cycle.
    int64_t t=now_ms();
    if(t-last_start<100)return;
    unsigned ms=e->replay.length;
    if(ms<20)ms=20;
    if(ms>500)ms=500;
    stop();
    CHECK(setting(MOTOR "duration",ms));
    CHECK(setting(MOTOR "activate",1));
    running=id;
    last_start=t+ms;
}
static void feedback(struct input_event e) {
    if(e.type==EV_UINPUT && e.code==UI_FF_UPLOAD) {
        struct uinput_ff_upload req={.request_id=e.value};
        if(ioctl(ui,UI_BEGIN_FF_UPLOAD,&req)<0)return;
        int id=req.effect.id;
        req.retval=-EINVAL;
        if(id>=0&&id<SLOTS&&req.effect.type==FF_RUMBLE){
            effects[id]=req.effect;
            valid[id]=true;
            req.retval=0;
        }
        CHECK(ioctl(ui,UI_END_FF_UPLOAD,&req));
    } else if(e.type==EV_UINPUT && e.code==UI_FF_ERASE) {
        struct uinput_ff_erase req={.request_id=e.value};
        if(ioctl(ui,UI_BEGIN_FF_ERASE,&req)<0)return;
        if(req.effect_id<SLOTS) {
            if(running==(int)req.effect_id)stop();
            valid[req.effect_id]=false;
        }
        req.retval=0;
        CHECK(ioctl(ui,UI_END_FF_ERASE,&req));
    } else if(e.type==EV_FF) {
        if(e.code==FF_GAIN) {
            gain=e.value;
            if(!gain)stop();
        } else play(e.code,e.value);
    }
}
static const int keys[]={BTN_SOUTH,BTN_EAST,BTN_NORTH,BTN_WEST,BTN_TL,BTN_TR,
                         BTN_SELECT,BTN_START,BTN_THUMBL,BTN_THUMBR,KEY_F12,BTN_TL2,BTN_TR2};
static const int axes[]={ABS_X,ABS_Y,ABS_RX,ABS_RY,ABS_HAT0X,ABS_HAT0Y};
#define EACH(x,a) for(size_t x=0;x<sizeof(a)/sizeof((a)[0]);x++)
static void send_event(int type,int code,int value) {
    struct input_event e={.type=type,.code=code,.value=value};
    if(write(ui,&e,sizeof(e))!=sizeof(e)){perror("uinput");exit(1);}
}
static const int faces[]={BTN_SOUTH,BTN_EAST,BTN_NORTH,BTN_WEST};
static int64_t flip[4];
static bool pressed[4];
static int face_code(int i){return faces[i^tune.swap];}
static int half_period(void){return (500+tune.hz/2)/tune.hz;}
static int advance(int64_t now){
    int delay=500;
    bool changed=false;
    EACH(i,faces)if(flip[i]){
        if(now>=flip[i]){
            pressed[i]=!pressed[i];
            send_event(EV_KEY,face_code(i),pressed[i]);
            changed=true;
            flip[i]=now+half_period();
        }
        if(flip[i]-now<delay)delay=flip[i]-now;
    }
    if(changed)send_event(EV_SYN,SYN_REPORT,0);
    return delay;
}
static void sticks(void){
    for(int side=0;side<2;side++){
        int v[2];
        transform(side,v);
        for(int i=0;i<2;i++)send_event(EV_ABS,(side?ABS_RX:ABS_X)+i,v[i]);
    }
}
static void axis(int code,int value){
    if(code==ABS_HAT0X||code==ABS_HAT0Y)send_event(EV_ABS,code,value);
    else raw[code>=ABS_RX][code>=ABS_RX?code-ABS_RX:code-ABS_X]=value;
}
static void button(int k,int val) {
    EACH(i,faces)if(k==faces[i]){
        pressed[i]=val;
        flip[i]=(val && (tune.turbo&(1<<i)))?now_ms()+half_period():0;
        send_event(EV_KEY,face_code(i),val);
        return;
    }
    if(k==BTN_TL2||k==BTN_TR2) send_event(EV_ABS,k==BTN_TL2?ABS_Z:ABS_RZ,val?32767:0);
    else send_event(EV_KEY,k==KEY_F12?BTN_MODE:k,val);
}
static void snapshot(void) {
    unsigned char bits[KEY_MAX/8+1]={0};
    CHECK(ioctl(src,EVIOCGKEY(sizeof(bits)),bits));
    EACH(i,keys)button(keys[i],(bits[keys[i]/8]>>(keys[i]%8))&1);
    EACH(i,axes){
        struct input_absinfo a;
        CHECK(ioctl(src,EVIOCGABS(axes[i]),&a));
        axis(axes[i],a.value);
    }
    sticks();
    send_event(EV_SYN,SYN_REPORT,0);
}
static void mirror(struct input_event e) {
    static bool dropped;
    if(e.type==EV_SYN&&e.code==SYN_DROPPED)dropped=true;
    if(e.type==EV_SYN&&e.code==SYN_REPORT) {
        if(dropped)snapshot();
        else {sticks();send_event(EV_SYN,SYN_REPORT,0);}
        dropped=false;
    } else if(!dropped&&e.type==EV_KEY&&e.value!=2){
        EACH(i,keys)if(keys[i]==e.code)button(e.code,e.value);
    } else if(!dropped&&e.type==EV_ABS) {
        EACH(i,axes)if(axes[i]==e.code)axis(e.code,e.value);
    }
}
int main(void) {
    char name[128]={0};
    struct input_id orig;
    CHECK(src=open(SOURCE,O_RDONLY|O_CLOEXEC));
    CHECK(ioctl(src,EVIOCGNAME(sizeof(name)),name));
    CHECK(ioctl(src,EVIOCGID,&orig));
    if(strcmp(name,"retrogame_joypad")||orig.vendor!=0x484b||orig.product!=0x1101)return 2;
    CHECK(access(MOTOR "duration",W_OK));
    CHECK(access(MOTOR "activate",W_OK));
    CHECK(ui=open("/dev/uinput",O_RDWR|O_NONBLOCK|O_CLOEXEC));
    CHECK(ioctl(ui,UI_SET_EVBIT,EV_KEY));
    EACH(i,keys)if(keys[i]!=BTN_TL2&&keys[i]!=BTN_TR2)
        CHECK(ioctl(ui,UI_SET_KEYBIT,keys[i]==KEY_F12?BTN_MODE:keys[i]));
    CHECK(ioctl(ui,UI_SET_EVBIT,EV_ABS));
    for(int k=0;k<=ABS_HAT0Y;k++){
        if(k>ABS_RZ&&k<ABS_HAT0X)continue;
        struct uinput_abs_setup a={.code=k};
        if(k==ABS_Z||k==ABS_RZ)a.absinfo.maximum=32767;
        else CHECK(ioctl(src,EVIOCGABS(k),&a.absinfo));
        CHECK(ioctl(ui,UI_SET_ABSBIT,k));
        CHECK(ioctl(ui,UI_ABS_SETUP,&a));
    }
    CHECK(ioctl(ui,UI_SET_EVBIT,EV_FF));
    CHECK(ioctl(ui,UI_SET_FFBIT,FF_RUMBLE));
    CHECK(ioctl(ui,UI_SET_FFBIT,FF_GAIN));
    struct uinput_setup cfg={.name="RG DDS Rumble",.id={BUS_VIRTUAL,0x484b,0x0dd5,1},.ff_effects_max=SLOTS};
    CHECK(ioctl(ui,UI_DEV_SETUP,&cfg));
    CHECK(ioctl(ui,UI_DEV_CREATE));
    signal(SIGTERM,quit);signal(SIGINT,quit);atexit(stop);
    tune=defaults;
    tune=read_tuning();
    snapshot();
    int64_t next_check=now_ms()+500;
    struct pollfd p[2]={{src,POLLIN,0},{ui,POLLIN,0}};
    while(!done){
        int64_t now=now_ms();
        if(now>=next_check){
            struct tuning next=read_tuning();
            if(memcmp(&next,&tune,sizeof(next))){
                if(!next.rumble)stop();
                // Every face is refreshed from EVIOCGKEY under the new mapping.
                tune=next;
                snapshot();
            }
            next_check=now+500;
        }
        int wait=advance(now);
        if(next_check-now<wait)wait=next_check-now;
        int n=poll(p,2,wait);
        if(n<0&&errno==EINTR)continue;
        CHECK(n);
        for(int i=0;i<2;i++){
            if(p[i].revents&(POLLHUP|POLLERR|POLLNVAL))return 3;
            if(!(p[i].revents&POLLIN))continue;
            struct input_event ev[32];
            ssize_t count=read(p[i].fd,ev,sizeof(ev));
            if(count<0&&(errno==EAGAIN||errno==EINTR))continue;
            if(count<=0||count%sizeof(*ev))return 4;
            for(size_t k=0;k<(size_t)count/sizeof(*ev);k++){
                if(i)feedback(ev[k]);else mirror(ev[k]);
            }
        }
    }
    ioctl(ui,UI_DEV_DESTROY);
    return 0;
}
