#include <linux/uinput.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <sys/wait.h>
#include <assert.h>
static void key(int fd,int k,int value){
 struct input_event ev[]={{.type=EV_KEY,.code=k,.value=value},{.type=EV_SYN,.code=SYN_REPORT}};
 assert(write(fd,ev,sizeof ev)==sizeof ev);
 usleep(185000);
}
int main(void){
 int fd=open("/dev/uinput",O_WRONLY);
 assert(fd>=0);
 assert(!ioctl(fd,UI_SET_EVBIT,EV_KEY));
 assert(!ioctl(fd,UI_SET_KEYBIT,KEY_VOLUMEUP));
 assert(!ioctl(fd,UI_SET_KEYBIT,KEY_VOLUMEDOWN));
 assert(!ioctl(fd,UI_SET_KEYBIT,KEY_POWER));
 struct uinput_setup device={.name="DDS key test",.id.bustype=BUS_USB};
 assert(!ioctl(fd,UI_DEV_SETUP,&device));
 assert(!ioctl(fd,UI_DEV_CREATE));
 for(int i=0;i<6;i++){
   if(!fork()){execl("/dds/control","control","menu",NULL);_exit(10);}
   usleep(380000);
   for(int j=0;j<i;j++){key(fd,KEY_VOLUMEDOWN,1);key(fd,KEY_VOLUMEDOWN,0);}
   key(fd,KEY_POWER,1);key(fd,KEY_POWER,0);
   if(i==2){key(fd,KEY_POWER,1);key(fd,KEY_POWER,0);}
   int status;
   int expected[]={2,1,2,5,6,7};
   assert(wait(&status)>0&&WIFEXITED(status)&&WEXITSTATUS(status)==expected[i]);
   printf("DDS tile %d confirmed\n",i);fflush(stdout);
 }
 for(int i=1;i<=3;i++){
   struct input_event ev[]={{.type=EV_KEY,.code=KEY_VOLUMEDOWN,.value=i&1},{.type=EV_KEY,.code=KEY_VOLUMEUP,.value=i>>1},{.type=EV_SYN,.code=SYN_REPORT}};
   assert(write(fd,ev,sizeof ev)==sizeof ev);
   if(!fork()){execl("/dds/control","control","menu",NULL);_exit(10);}
   if(i==3){sleep(1);break;}
   int status;
   assert(wait(&status)>0&&WIFEXITED(status)&&WEXITSTATUS(status)==i);
   printf("DDS key test %d passed\n",i);
   fflush(stdout);
 }
}
