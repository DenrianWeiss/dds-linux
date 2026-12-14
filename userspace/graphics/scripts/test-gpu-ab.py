"""Compare two Vulkan ICDs on the handheld, including startup and teardown."""
import time,subprocess,os,sys
if len(sys.argv)!=3:
    raise SystemExit('usage: dds-gpu python3 test-gpu-ab.py original.json cached.json')

for w,h,n in [(640,480,72),(960,640,50)]:
    for tag in ['original','cached','cached','original']:
        env=dict(os.environ)
        env['VK_DRIVER_FILES']=sys.argv[1 if tag=='original' else 2]
        t=time.monotonic()
        p=subprocess.run([os.environ.get('VKCUBE','vkcube'),'--wsi','xcb','--width',str(w),'--height',str(h),'--c',str(n),'--suppress_popups'],env=env,timeout=15,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        dt=time.monotonic()-t
        if p.returncode or b'Turnip' not in p.stdout:
            print(p.returncode,p.stdout[:400]);raise SystemExit(1)
        print(tag,w,h,n,round(dt,3),round(n/dt,1),flush=True)
