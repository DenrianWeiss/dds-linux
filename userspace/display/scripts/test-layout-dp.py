import runpy,subprocess
layout=runpy.run_path('desktop/dds-layout')
base="""Screen 0: minimum 320 x 200, current 1200 x 1440, maximum 20480 x 8640
DSI-1 connected primary 1200x720+0+0 right (normal left inverted right x axis y axis)
   720x1200x60vid 60.00*+
DSI-2 connected 960x720+120+720 right (normal left inverted right x axis y axis)
   720x960x60vid 60.00*+
"""
dp="""DP-1 connected (normal left inverted right x axis y axis)
   3840x2160  60.00+ 30.00
   1920x1080i 60.00
   1920x1080 120.00 60.00 59.94 30.00
   1280x720  59.94
"""
p=layout['plan'](layout['outputs'](base+dp),{})
assert layout['actual'](base,p)==p
assert layout['external_modes'](base+dp,'DP-1')==[('1920x1080',60),('1280x720',59.94)]
for width in (1200,2480,3120):
    for key,(n,r,w,h,x,y) in p.items():
        a,b,c,d,e,f,*_=layout['matrix'](p[key],width,1440)
        for u,v in [(0,0),(0,1),(1,1),(1,0),(.5,.5)]:
            assert abs((a*u+b*v+c)*width-(x+w*v))<.01
            assert abs((d*u+e*v+f)*1440-(y+h*(1-u)))<.01
def apply(info,enabled,fail):
    log=[]
    def run(*args):
        if '--current' in args:
            return base+'DP-1 connected 1280x720+1200+0 (normal left inverted right x axis y axis)'
        log.append(args)
        if '--mode' in args and len(log)<=fail:
            raise subprocess.CalledProcessError(1,args)
    f=layout['apply_layout']
    f.__globals__['run']=run
    f(['xrandr'],base+info,p,'DP-1',enabled)
    return log
assert len(apply(dp,True,0))==1
assert '1280x720' in apply(dp,True,1)[1]
assert apply(dp,True,2)[-1][-1]=='--off'
assert apply(dp,False,0)[0][-1]=='--off'
assert apply('DP-1 disconnected\n',True,0)[0][-1]=='--off'
print('External mode ranking, 720p retry, internal recovery, unplug and 30 touch points OK')
