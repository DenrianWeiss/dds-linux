extern int agm_init(void);
extern int agm_deinit(void);
extern int dprintf(int,const char*,...);
static int ready;
__attribute__((constructor)) static void init(void) {
    int ret = agm_init();
    dprintf(2,"DDS agm_init %d\n",ret);
    ready = ret==0;
}
__attribute__((destructor)) static void stop(void) {
    if(ready) agm_deinit();
}
