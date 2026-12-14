// Verify alternating render and X11 presentation on each DDS internal screen.
// Only inspect a single pixel in our own test window. Never read the root.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <GL/gl.h>
#include <GL/glx.h>
#include <X11/Xutil.h>
#include <unistd.h>

int main(void) {
    Display *d=XOpenDisplay(NULL);
    if (!d) return 1;
    int attrs[]={GLX_RGBA,GLX_DOUBLEBUFFER,GLX_RED_SIZE,8,GLX_GREEN_SIZE,8,GLX_BLUE_SIZE,8,None};
    XVisualInfo *v=glXChooseVisual(d,DefaultScreen(d),attrs);
    if(!v) return 2;
    Window root=RootWindow(d,v->screen);
    XSetWindowAttributes a={.override_redirect=True,.colormap=XCreateColormap(d,root,v->visual,AllocNone)};
    Window w=XCreateWindow(d,root,280,120,640,480,0,v->depth,InputOutput,v->visual,CWColormap|CWOverrideRedirect,&a);
    GLXContext ctx=glXCreateContext(d,v,NULL,True);
    if(!ctx) return 3;
    XMapRaised(d,w);
    XSync(d,False);
    if(!glXMakeCurrent(d,w,ctx)) return 4;
    const char *renderer=(const char *)glGetString(GL_RENDERER);
    printf("%s\n",renderer);
    if (!strstr(renderer,"Turnip")) return 5;
    for(int i=0;i<2;i++) {
        int width=i?854:640;
        XMoveResizeWindow(d,w,(1200-width)/2,120+720*i,width,480);
        XSync(d,False);
        usleep(90000);
        glViewport(0,0,width,480);
        int correct=0,late=0;
        for(int j=0;j<50;j++) {
            // Smooth gradient within a narrow luminance range.
            int r=37+j*2,g=128+j,b=184-j;
            glClearColor(r/255.f,g/255.f,b/255.f,1);
            glClear(GL_COLOR_BUFFER_BIT);
            glXSwapBuffers(d,w);
            glFinish();
            glXWaitGL();
            XSync(d,False);
            if(glGetError()!=GL_NO_ERROR)return 6;
            // Mesa can submit on a different XCB connection. Wait up to
            // 200 ms for the actual front-buffer update before the next frame.
            for (int attempt=0;attempt<100;attempt++) {
                XImage *img=XGetImage(d,w,width/2,240,1,1,AllPlanes,ZPixmap);
                if(!img)return 7;
                unsigned long px=XGetPixel(img,0,0);
                XDestroyImage(img);
                if((int)((px>>16)&255)==r && (int)((px>>8)&255)==g && (int)(px&255)==b) {
                    correct++;
                    if(attempt)late++;
                    break;
                }
                usleep(2000);
            }
        }
        printf("panel=%d %dx480 pixel matches=%d/50 async=%d\n",i,width,correct,late);
        if(correct!=50)return 8;
    }
    glXMakeCurrent(d,None,NULL);
    glXDestroyContext(d,ctx);
    XDestroyWindow(d,w);
    XFreeColormap(d,a.colormap);
    XFree(v);
    XCloseDisplay(d);
    return 0;
}
