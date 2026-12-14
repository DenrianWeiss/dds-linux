"""Fetch pinned offline voice assets for the Debian ARM64 image."""
from pathlib import Path
import hashlib,subprocess,zipfile,shutil
cache=Path('work/inputs')
cache.mkdir(exist_ok=True,parents=True)
dest=Path('work/dds-speech')
dest.mkdir(exist_ok=True)
def fetch(name,url,sha):
    p=cache/name
    if not p.is_file():
        subprocess.run(['curl','-fLsS','--retry','3',url,'-o',str(p)+'.part'],check=True)
        Path(str(p)+'.part').replace(p)
    if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:raise ValueError(name)
    return zipfile.ZipFile(p)
with fetch('vosk.whl','https://pypi.tuna.tsinghua.edu.cn/packages/a4/23/3130a69fa0bf4f5566a52e415c18cd854bf561547bb6505666a6eb1bb625/vosk-0.3.45-py3-none-manylinux2014_aarch64.whl','54efb47dd890e544e9e20f0316413acec7f8680d04ec095c6140ab4e70262704') as z:
    (dest/'libvosk.so').write_bytes(z.read('vosk/libvosk.so'))
    (dest/'METADATA').write_bytes(z.read('vosk-0.3.45.dist-info/METADATA'))
with fetch('cn.zip','https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip','3af8b0e7e0f835ae9d414ce5df580237a3cfb08d586c9fbbb0f7ff29ad5b14ba') as z:
    z.extractall(dest)
