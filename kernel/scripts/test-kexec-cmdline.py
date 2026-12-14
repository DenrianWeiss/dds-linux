"""Repeat the observed DDS cmdline lengths in QEMU without copying device IDs."""
import os
from pathlib import Path
import subprocess

base = 'earlycon=pl011,0x9000000 console=ttyAMA0 loglevel=7 dds.test=k rw '
extra = 'bootconfig dds.pad='
extra += 'a' * (910 - len(base + extra))
log = Path('work/kx-qemu.log')
with log.open('wb') as f:
    subprocess.run(['expect', 'scripts/test.exp', 'k'], check=True,
                   env=dict(os.environ, EXTRA=extra), stdout=f, stderr=subprocess.STDOUT)
text = log.read_text(errors='replace')
lines = []
continuation = False
for line in text.splitlines():
    prefix, sep, part = line.partition('Kernel command line: ')
    if not sep:
        continue
    if not continuation:
        lines.append('')
    continuation = part.endswith('\\')
    lines[-1] += part.removesuffix('\\')
if (list(map(len, lines)) != [1069, 1240] or not lines[1].endswith(lines[0] + ' dds.stage=2')
        or text.count('kexec_core: Starting new kernel') != 1
        or 'DDS: selection 1' not in text):
    raise SystemExit('Check kexec command lines and handoff in ' + str(log))
print('kexec command lines 1069 -> 1240 bytes, stage 2 and desktop passed')
