"""Compare factory WLAN files with both release filesystems. Run in dds-linux."""
import hashlib,json,subprocess,tempfile
from pathlib import Path

def run(*args):
    subprocess.run(args,check=True)

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def dump(fs,path,out):
    run('debugfs','-R',f'dump {path} {out}',fs)
    assert out.stat().st_size>0

def files(folder):
    return {p.name:digest(p) for p in sorted(folder.iterdir()) if p.is_file()}

root=Path('RG-DDS-firmware-20261212')
archive=root/'lun4.img.zst'
assert digest(archive)==next(line.split()[0] for line in (root/'SHA256SUMS').read_text().splitlines() if line.split()[-1]==archive.name)
meta=json.loads((root/'manifest.json').read_text())
ini='wlan/qca_cld/qca6750/WCNSS_qcom_cfg.ini'
drivers=['icnss2.ko','qca_cld3_qca6750.ko']
release=Path('/release/include/config/kernel.release').read_text().strip()
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    run('zstd','-qd','--sparse',archive,'-o',d/'lun4')
    radio={}
    for slot in 'ab':
        name='modem_'+slot
        part=next(p for p in meta['gpt_partitions']['4'] if p['name']==name)
        offset=part['first_sector']*meta['sector_bytes']
        run('mcopy','-s','-i',f'{d}/lun4@@{offset}','::/image/qca6750',d/name)
        radio[slot]=files(d/name)
        print(name,len(radio[slot]),'files',flush=True)
    assert {'regdb.bin','bdwlan.elf','wpss.mdt'} <= radio['a'].keys()
    diff=sorted(n for n in radio['a'].keys()|radio['b'].keys() if radio['a'].get(n)!=radio['b'].get(n))
    print('slot differences',diff,flush=True)
    expected={'qca6750/'+n:h for n,h in radio['a'].items()}
    dump('work/vendor_a','/etc/wifi/qca6750/WCNSS_qcom_cfg.ini',d/'ini')
    expected[ini]=digest(d/'ini')
    for name in drivers:
        dump('work/vendor_dlkm_a','/lib/modules/'+name,d/name)
        expected[name]=digest(d/name)
    for label in ('sd','usb'):
        fs=d/label
        if label=='sd':
            run('dd','if=out/dds-sd.img',f'of={fs}','bs=1M','skip=1','count=4094','conv=sparse','status=none')
        else:
            run('zstd','-qd','--sparse','out/dds-root.ext4.zst','-o',fs)
        dst=d/(label+'-dump')
        dst.mkdir()
        run('debugfs','-R',f'rdump /usr/lib/firmware/qca6750 {dst}',fs)
        found={'qca6750/'+n:h for n,h in files(dst/'qca6750').items()}
        dump(fs,'/usr/lib/firmware/'+ini,dst/'ini')
        found[ini]=digest(dst/'ini')
        for name in drivers:
            dump(fs,f'/usr/lib/modules/{release}/extra/{name}',dst/name)
            found[name]=digest(dst/name)
        assert found==expected, label
        print(label,len(found),'files verified',flush=True)
        fs.unlink()
    Path('out/wlan-factory.sha256').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(expected.items())))
