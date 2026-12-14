#define _GNU_SOURCE
#include <fcntl.h>
#include <glob.h>
#include <linux/input.h>
#include <linux/reboot.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/reboot.h>
#include <sys/syscall.h>
#include <termios.h>
#include <unistd.h>
#include <time.h>

int receive_root(int fd,int install);
int menu_init(void);
void menu_draw(int index,int percent);
static int keys(void) {
    static int inputs[32],count;
    static time_t scan;
    int choice=0;
    if(time(NULL)!=scan){
    scan=time(NULL);
    glob_t g = {0};

    glob("/dev/input/event*", 0, NULL, &g);
    for (size_t i=0; i<g.gl_pathc; ++i) {
        if(i>=(size_t)count && count<32){
            int fd=open(g.gl_pathv[i],O_RDONLY|O_NONBLOCK|O_CLOEXEC);
            if(fd>=0)inputs[count++]=fd;
        }
    }
    globfree(&g);
    }
    for(int i=0;i<count;i++){
        int fd=inputs[i];
        struct input_event ev[16];
        ssize_t bytes;
        while((bytes=read(fd,ev,sizeof ev))>0){
            for(size_t j=0;j<(size_t)bytes/sizeof(*ev);j++){
                if(ev[j].type!=EV_KEY || ev[j].value!=1)continue;
                if(ev[j].code==KEY_VOLUMEDOWN)choice|=1;
                if(ev[j].code==KEY_VOLUMEUP)choice|=2;
                if(ev[j].code==KEY_POWER)choice|=4;
            }
        }
        unsigned char b[KEY_MAX/8+1]={0};
        if(fd<0) continue;
        if(ioctl(fd,EVIOCGKEY(sizeof b),b)>=0) {
            if(b[KEY_VOLUMEDOWN/8] & (1<<(KEY_VOLUMEDOWN%8))) choice|=1;
            if(b[KEY_POWER/8] & (1<<(KEY_POWER%8))) choice|=4;
            if(b[KEY_VOLUMEUP/8] & (1<<(KEY_VOLUMEUP%8))) choice|=2;
        }
    }
    return choice;
}
int confirm_install(void){
    int released=0;
    for(int i=0;i<600;i++){
        int k=keys();
        if(k&3)return 0;
        if(!k)released=1;
        if(released&&(k&4))return 1;
        usleep(100000);
    }
    return 0;
}
static int menu(void) {
    int fd=-1;
    char command[32];
    size_t length=0;
    int overflow=0;
    int limit=80,held=0,armed=0;
    int visual=menu_init(),index=0,prev=keys(),power_ready=0,start=0;
    for(int i=0;i<limit;i++){
        /* Allow time for a new host to approve its USB accessory. */
        if(!armed && i==70 && fd>=0) {
            FILE *state=fopen("/sys/class/udc/a600000.dwc3/state","r");
            char status[32]={0};
            if(state){
                if(fgets(status,sizeof status,state) &&
                   (!strncmp(status,"addressed",9) || !strncmp(status,"default",7)))
                    limit=450;
                fclose(state);
            }
        }
        int state=keys(),k=state&3;
        if(!(state&4))power_ready=1;
        if(k==3 && !armed){
            armed=1;index=2;start=i;limit=i+900;
            dprintf(2,"DDS: both volume keys, waiting 90s for USB rootfs\n");
        }
        if(!armed && k && k!=3){
            if(k!=(prev&3))held=0;
            if(++held>=5 && !start)return k;
        }
        if(!k && held && !armed){
            index=(index+((prev&3)==1?1:5))%6;
            held=0;start=i;limit=i+150;
            dprintf(2,"DDS: tile %d\n",index);
        }
        if(power_ready && (state&4) && !(prev&4) && !k){
            if(armed)return 2;
            if(index!=2)return (int[]){2,1,0,5,6,7}[index];
            dprintf(2,"DDS: USB tile armed\n");
            armed=1;start=i;limit=i+900;
        }
        prev=state;
        if(visual)menu_draw(armed?12:index,(limit-i)*100/(limit-start));
        if(fd<0) fd=open("/dev/ttyGS0",O_RDWR|O_NONBLOCK|O_NOCTTY);
        if(fd>=0) {
            struct termios t;
            if(tcgetattr(fd,&t)==0) {
                cfmakeraw(&t);
                tcsetattr(fd,TCSANOW,&t);
            }
            if(i%10==0) dprintf(fd,"DDS  [a] Android  [l] Linux  [k] kexec Linux  [u] USB rootfs (Enter) [clock]\r\n");
            /* A host can echo the banner before switching to raw mode.
             * Accept only a complete command, never a letter inside a line. */
            char buf[128];
            ssize_t count=read(fd,buf,sizeof buf);
            for(ssize_t j=0;j<count;j++) {
                char c=buf[j];
                if(c!='\r' && c!='\n') {
                    if(length<sizeof command-1 && c) command[length++]=c;
                    else overflow=1;
                    continue;
                }
                command[length]=0;
                int choice=0;
                long epoch=0;
                if(!overflow && length==12 && command[1]==' ' &&
                   strspn(command+2,"0123456789")==10) {
                    if(sscanf(command+2,"%ld",&epoch)!=1 ||
                       epoch<1767225600L || epoch>4102444800L) epoch=0;
                }
                if(!overflow && (length==1 || epoch)) {
                    if(command[0]=='l'||command[0]=='L') choice=1;
                    if(command[0]=='a'||command[0]=='A') choice=2;
                    if(command[0]=='k'||command[0]=='K') choice=3;
                    if(command[0]=='u'||command[0]=='U') choice=4;
                    if(command[0]=='s')choice=8;
                }
                length=0;
                overflow=0;
                if(choice && choice!=2 && epoch) {
                    struct timespec now={.tv_sec=epoch};
                    if(clock_settime(CLOCK_REALTIME,&now)==0)
                        dprintf(2,"DDS: host clock %ld\n",epoch);
                }
                if(choice) {
                    if(choice==4||choice==8) {
                        if(visual)menu_draw(2,100);
                        dprintf(fd,choice==8?"DDS OK usb-sd\r\n":"DDS OK usb\r\n");
                        return receive_root(fd,choice==8);
                    }
                    const char *name=choice==1?"linux":choice==2?"android":"kexec";
                    dprintf(fd,"DDS OK %s\r\n",name);
                    usleep(250000);
                    return choice;
                }
            }
        }
        usleep(100000);
    }
    return 2;
}
int main(int argc,char **argv){
    if(argc==2 && !strcmp(argv[1],"menu")) return menu();
    if(argc==2 && !strcmp(argv[1],"recovery")){
        sync();
        syscall(SYS_reboot,LINUX_REBOOT_MAGIC1,LINUX_REBOOT_MAGIC2,LINUX_REBOOT_CMD_RESTART2,"recovery");
        perror("recovery");
        return 1;
    }
    if(argc==3 && !strcmp(argv[1],"label")){
        int fd=open(argv[2],O_RDONLY);
        unsigned char sb[256];
        return !(fd>=0 && pread(fd,sb,sizeof sb,1024)==sizeof sb &&
            sb[56]==0x53 && sb[57]==0xef && !memcmp(sb+120,"DDS_ROOT\0",9));
    }
    if(argc==3 && !strcmp(argv[1],"kexec")){
        int kernel=open("/mnt/boot/Image",O_RDONLY), rd=open("/mnt/boot/dds.cpio.gz",O_RDONLY);
        if(kernel<0||rd<0){perror("open kernel/initramfs");return 1;}
        if(syscall(SYS_kexec_file_load,kernel,rd,strlen(argv[2])+1,argv[2],0)){
            perror("kexec_file_load");return 1;
        }
        sync();
        reboot(LINUX_REBOOT_CMD_KEXEC);
        perror("kexec reboot");
    }
    return 1;
}
