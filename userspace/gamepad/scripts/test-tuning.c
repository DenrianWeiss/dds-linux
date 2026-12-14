#define main controller_main
#include "../desktop/dds-rumble.c"
#undef main
#include <assert.h>
int main(void){
    struct tuning t;
    assert(!parse_tuning("0 0 100 100 0 0 1 0 0",&t));
    assert(!parse_tuning("0 41 100 100 0 0 1 0 10",&t));
    assert(!parse_tuning("0 0 100 100 0 0 1 0 8 extra",&t));
    assert(parse_tuning("0 0 100 100 0 0 1 0 8\n",&t));
    assert(!memcmp(&t,&defaults,sizeof(t)));
    tune=t;
    int v[2];
    for(int a=-16384;a<=16384;a++){
        raw[0][0]=a;
        raw[0][1]=a/2;
        transform(0,v);
        assert(v[0]==a && v[1]==a/2);
    }
    assert(parse_tuning("20 0 100 200 6 1 0 5 10",&tune));
    raw[0][0]=raw[0][1]=2000;
    transform(0,v);
    assert(v[0]==0 && v[1]==0);
    raw[0][0]=raw[0][1]=12000;
    transform(0,v);
    assert(v[0]==12000 && v[1]==-12000);
    raw[1][0]=4096;
    transform(1,v);
    assert(v[0]==-8192 && v[1]==0);
    int f[2];
    assert(!pipe(f));
    ui=f[1];
    button(BTN_SOUTH,1);
    int64_t due=flip[0];
    assert(due && advance(due-1)==1 && advance(due)==50);
    assert(!pressed[0] && advance(due+50)==50 && pressed[0]);
    button(BTN_SOUTH,0);
    assert(!pressed[0] && advance(due+150)==500);
    struct input_event e;
    int count=0;
    close(ui);
    while(read(f[0],&e,sizeof(e))==sizeof(e)){
        if(e.type==EV_KEY){
            assert(e.code==BTN_EAST && e.value==1-count%2);
            count++;
        }
    }
    assert(count==4);
    puts("DDS_GAMEPAD_TRANSFORM_OK");
}
