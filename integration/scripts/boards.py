"""Audit the DDS-specific DTBOs against compatible stock base trees."""
from pathlib import Path
import struct,subprocess,tempfile,collections,runpy
from pack import modules

def nodes(blob):
    magic,size,off,strings=struct.unpack_from('>4I',blob)
    assert magic==0xd00dfeed and size<=len(blob)
    stack=[]
    tree={}
    while off<size:
        token,=struct.unpack_from('>I',blob,off)
        off+=4
        if token==1:
            end=blob.index(0,off)
            stack.append(blob[off:end].decode())
            off=(end+4)&~3
            tree['/'.join(stack)]={}
        elif token==2:stack.pop()
        elif token==3:
            length,index=struct.unpack_from('>II',blob,off)
            off+=8
            key=blob[strings+index:blob.index(0,strings+index)].decode()
            tree['/'.join(stack)][key]=blob[off:off+length]
            off=(off+length+3)&~3
        elif token==9:return tree
        elif token!=4:raise ValueError(token)
    raise ValueError('missing FDT_END')

def ids(tree):
    return set(struct.iter_unpack('>II',tree['']['qcom,msm-id']))
def enabled(tree,k):
    while k:
        if tree[k].get('status',b'ok').rstrip(b'\0') not in (b'ok',b'okay'): return False
        k=k.rpartition('/')[0]
    return True

image=Path('work/dtb').read_bytes()
bases={}
while image:
    size=struct.unpack_from('>I',image,4)[0]
    tree=nodes(image[:size])
    for pair in ids(tree):bases[pair]=image[:size]
    image=image[size:]
overlay=Path('work/dtbo_a').read_bytes()
magic,total,hdr,stride,count,offset=struct.unpack_from('>6I',overlay)
assert magic==0xd7b7ab1e
wifi=runpy.run_path('desktop/dds-wlan')['MODULES']
stats=collections.Counter()
matched=set()
with tempfile.TemporaryDirectory() as tmp:
    b,o,r=[Path(tmp)/n for n in ['base.dtb','board.dtbo','merged.dtb']]
    for i in range(count):
        size,start=struct.unpack_from('>II',overlay,offset+stride*i)
        candidate=overlay[start:start+size]
        if not all(s in candidate for s in [b'nv3051f 720x1200',b'nv3051f sec 720x960',b'mcu,spi_joystick']):continue
        model=nodes(candidate)
        assert b'Cliffs' in model['']['model']
        matched.add(i)
        o.write_bytes(candidate)
        for pair in sorted(ids(model)):
            if pair not in bases:stats['unmatched IDs']+=1;continue
            b.write_bytes(bases[pair])
            subprocess.run(['fdtoverlay','-i',b,'-o',r,o],check=True)
            t=nodes(r.read_bytes())
            live={s.decode() for k,v in t.items() if enabled(t,k) for s in v.get('compatible',b'').split(b'\0') if s}
            stats['merged']+=1
            for key in ('qcom,cliffs-pinctrl','qcom,cliffs-gcc','qcom,sdhci-msm-v5','qcom,dwc-usb3-msm','mcu,spi_joystick','focaltech,fts','focaltech,fts-sec','goodix,gt9xx','goodix,gt9xx-sec','awinic,haptic_hv',*wifi):
                if key in live:stats[key]+=1
print('Dual NV3051F + joystick overlays:',len(matched),'of',count)
for key,val in stats.items():print(key,val)
assert len(matched)==44 and stats['merged']==70 and not stats['unmatched IDs']
early=modules().decode().splitlines()
for name in ('gcc-cliffs','pinctrl-cliffs','qnoc-cliffs','gpucc-cliffs','dispcc-pineapple','sdhci-msm','dwc3-msm'):
    assert '/lib/modules/'+name+'.ko' in early
print('Early module inventory OK:',len(early))
for key in ('qcom,cliffs-pinctrl','qcom,cliffs-gcc','qcom,sdhci-msm-v5','qcom,dwc-usb3-msm','mcu,spi_joystick'):
    assert stats[key]==stats['merged'],key
