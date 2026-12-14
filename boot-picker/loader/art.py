"""Draw original launcher tiles. All strings are rasterized at build time."""
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
from pathlib import Path
import subprocess
@lru_cache(None)
def font(n):
    return ImageFont.truetype(str(Path(__file__).resolve().parents[1]/'font/Silkscreen-Regular.ttf'),n*2)
ink='#374f63'
accent='#009e98'
names=['Normal Boot','SD Boot','USB Download','Power Off','Restart','Recovery']
def frame(sel):
    im=Image.new('RGB',(2400,1440),'white')
    d=ImageDraw.Draw(im)
    def rect(x,y,w,h,r,color,outline=None,lw=1):
        d.rounded_rectangle((2*x,2*y,2*(x+w),2*(y+h)),2*r,color,outline,lw*2)
    def label(x,y,s,n,color):
        d.text((2*x,2*y),s,font=font(n),fill=color,anchor='mm')
    def line(points,c,w):
        d.line([(x*2,y*2) for x,y in points],fill=c,width=w*2,joint='curve')
    def circle(x,y,r,c):
        d.ellipse(((x-r)*2,(y-r)*2,(x+r)*2,(y+r)*2),fill=c)
    for y in range(720):
        t=y/719
        c=tuple(round(a+t*(b-a)) for a,b in zip((248,253,255),(218,234,243)))
        d.line((0,y*2,2400,y*2),fill=c,width=2)
    for y in range(0,720,24):
        for x in range(0,1200,24):circle(x,y,1,'#cbdde6')
    if sel>=6:
        rect(158,188,884,344,50,'#c1d3de')
        rect(158,182,884,344,50,'white','#d4e4eb',2)
        label(600,256,['USB Boot','Install to SD?','USB to SD','Verifying','Writing SD','USB Failed','Waiting for USB'][sel-6],40,accent)
        if sel==7:label(600,450,'Power: Install   Vol: Cancel',26,ink)
        if sel==12:label(600,450,'Power: Cancel',26,ink)
        return im.resize((1200,720),Image.Resampling.LANCZOS)
    for x in range(36,1200,282):
        if x==36 or x>1100:
            rect(x-91,145,182,182,31,'#d6e3eb','#ffffff',3)
            rect(x-86,150,172,172,28,'#deebf2')
    rect(-60,459,1320,290,40,'#d1e1eb')
    rect(-60,462,1320,290,40,'#f5fafc','white',3)
    for j,name in enumerate(names):
        x=318+j%3*282
        main=j<3
        y=236 if main else 547
        r=92 if main else 44
        chosen=sel==j
        if chosen:
            for sx in [-1,1]:
                for sy in [-1,1]:
                    t=r+14
                    for off,col,width in [(3,'#03bdb4',11),(0,'#25efc8',9),(-2,'#83ffe5',3)]:
                        line([(x+sx*(t-32),y+sy*t+off),(x+sx*(t-13),y+sy*t+off),(x+sx*t,y+sy*(t-13)+off),(x+sx*t,y+sy*(t-32)+off)],col,width)
        rad=31 if main else 16
        rect(x-r,y-r+5,2*r,2*r,rad,'#b0c2d0')
        rect(x-r,y-r,2*r,2*r,rad,'#e3edf3','#b8ccd8',1)
        rect(x-r+3,y-r+2,2*r-6,2*r-9,rad-3,'white')
        rect(x-r+8,y-r+7,2*r-16,2*r-19,rad-7,'#f7fbff' if not chosen else '#ebfffa')
        c=['#16ac92','#388be2','#9b79da','#e17269','#5a87ac','#5a87ac'][j]
        if j==0:
            rect(x-55,y-42,110,84,14,c)
            rect(x-43,y-30,86,46,6,'white')
            circle(x+34,y+29,5,'white')
            line([(x-37,y+29),(x-9,y+29)],'white',6)
        elif j==1:
            rect(x-40,y-53,80,106,10,c)
            d.polygon([(2*(x+12),2*(y-54)),(2*(x+41),2*(y-54)),(2*(x+41),2*(y-25))],fill='white')
            for a in range(3):rect(x-28+a*13,y-41,7,23,2,'white')
            rect(x-27,y+1,54,30,4,'white')
        elif j==2:
            line([(x,y-49),(x,y+16)],c,14)
            line([(x-29,y-10),(x,y+20),(x+29,y-10)],c,13)
            line([(x-47,y+17),(x-47,y+45),(x+47,y+45),(x+47,y+17)],c,10)
        elif j==3:
            d.arc(((x-21)*2,(y-20)*2,(x+21)*2,(y+22)*2),-57,237,c,12)
            line([(x,y-26),(x,y+1)],c,6)
        elif j==4:
            d.arc(((x-22)*2,(y-22)*2,(x+22)*2,(y+22)*2),-58,242,c,12)
            d.polygon([((x+a)*2,(y+b)*2) for a,b in [(-5,-29),(-5,-10),(-22,-16)]],fill=c)
        else:
            line([(x,y-23),(x+20,y-15),(x+19,y+5),(x+13,y+15),(x,y+24),(x-13,y+15),(x-19,y+5),(x-20,y-15),(x,y-23)],c,5)
            line([(x-10,y),(x+10,y)],c,5)
            line([(x,y-10),(x,y+10)],c,5)
        label(x,y+r+47,name,28 if main else 24,accent if chosen else ink)
        if chosen and main:
            for j in [-1,0,1]:
                circle(x+16*j,422,6 if j==0 else 4,accent if j==0 else '#b3ced8')
    return im.resize((1200,720),Image.Resampling.LANCZOS)
atlas=Image.new('RGB',(480,48),'white')
d=ImageDraw.Draw(atlas)
for i,ch in enumerate('0123456789./ MiB%'):
    d.text((i*28+14,24),ch,font=font(16),fill=ink,anchor='mm')
Path('work/usb-font.raw').write_bytes(atlas.tobytes('raw','BGRX'))
for i in range(13):
    im=frame(i)
    im.save(f'out/boot-menu-{i}.png')
    Path(f'work/menu{i}.zst').write_bytes(subprocess.check_output(['zstd','-q','-15','-c'],input=im.tobytes('raw','BGRX')))
