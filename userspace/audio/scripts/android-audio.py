"""Stage the device's own Bionic libraries for its DSP listener, without Android data."""
import shutil,subprocess,re,os
from pathlib import Path
import sys
agm='--agm' in sys.argv
sensors='--sensors' in sys.argv
out=Path('/android/agm' if agm else '/android/runtime')
if sensors:out=Path('/android/sensors')
vendor=Path('/extract/vendor_a')
dirs=[Path('/android/apex/lib64/bionic'),vendor/'lib64',Path('/android/system/lib64'),Path('/android/apex/lib64')]
if agm: dirs.insert(2,Path('/android/vndk/lib64'))
def copy(src,path):
 dest=out/path
 dest.parent.mkdir(exist_ok=True,parents=True)
 shutil.copyfile(src,dest)
 dest.chmod(0o755 if '/bin/' in path else 0o644)
 return dest
def deps(p):
 text=subprocess.check_output(['readelf','-d',p],text=True)
 return set(re.findall(r'\(NEEDED\).*?\[(.*?)\]',text))
for loc in ('dev','dev/dma_heap','proc','sys','data/vendor/audio_dsp','data/vendor/fastrpc','vendor/dsp','vendor/firmware_mnt/image','dsp','linkerconfig'):
 (out/loc).mkdir(parents=True,exist_ok=True)
copy('/android/apex/bin/linker64','system/bin/linker64')
needed={'libadsp_default_listener.so','libadsprpc.so','libhidlbase.so','libdl_android.so'}
binaries=['audioadsprpcd','adsprpcd','pd-mapper','qrtr-lookup']
if agm:
 binaries=['agmplay','agmcap']
 needed={'libagm.so','libagm_pcm_plugin.so','libagm_mixer_plugin.so','libar-gpr.so','libar-acdb.so','libsndcardparser.so','libdl_android.so'}
if sensors:
 binaries=['sscrpcd','ssc_drva_test','qrtr-lookup']
 needed|={'libssc_default_listener.so','libsdsprpc.so','libsns_registry_skel.so'}
 dirs.append(Path('/android/vndk/lib64'))
 for f in ['mnt/vendor/persist/sensors/registry/registry','data/vendor/sensors','vendor/etc']:
  (out/f).mkdir(exist_ok=True,parents=True)
 shutil.copytree(vendor/'etc/sensors',out/'vendor/etc/sensors',dirs_exist_ok=True)
for binary in binaries:
 needed |= deps(copy(vendor/'bin'/binary,'vendor/bin/'+binary))
done=set()
while needed:
 name=needed.pop()
 if agm and name=='libagmclient.so':continue
 if name in done:continue
 done.add(name)
 source=next((d/name for d in dirs if (d/name).is_file()),None)
 if not source:raise RuntimeError('Missing '+name)
 path=('vendor/lib64/' if source.parent==vendor/'lib64' else 'system/lib64/')+name
 needed|=deps(copy(source,path))-done
print('Libraries',len(done),sorted(done))

if agm:
 for folder in ['dev/snd','data/vendor/audio/acdbdata/delta','vendor/etc','tmp']:
  (out/folder).mkdir(exist_ok=True,parents=True)
 for f in ['card-defs.xml','usecaseKvManager.xml','mem_logger_config.xml']:
  if (vendor/'etc'/f).exists():copy(vendor/'etc'/f,'vendor/etc/'+f)
 f='etc/acdbdata/cliffs_mtp_wcd9395_cliffs7'
 shutil.copytree(vendor/f,out/'vendor'/f,dirs_exist_ok=True)
 link=out/'vendor/lib64/libagmclient.so'
 if not link.exists(): link.symlink_to('libagm.so')
