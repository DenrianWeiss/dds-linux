#!/bin/sh
set -eu
# The copied arm64 relocator lives in an identity mapping with no C type
# prefix. As with swsusp_arch_resume, keep instrumentation off this transfer.
file=arch/arm64/kernel/machine_kexec.c
sed -i 's/^void machine_kexec(struct kimage /void __nocfi machine_kexec(struct kimage /' "$file"
grep -q '^void __nocfi machine_kexec(' "$file"
# Keep KMI forward declarations opaque when kexec pulls additional private
# types into these two compilation units. No change to compiled definitions.
python3 - <<'PY'
from pathlib import Path
for name,h in [('kernel/ksysfs.c','kexec'),('drivers/iommu/dma-iommu.c','crash_dump')]:
 p=Path(name)
 s=p.read_text()
 inc='#include <linux/'+h+'.h>'
 s=s.replace('#ifndef __GENKSYMS__\n'+inc+'\n#endif',inc)
 new='#ifdef __GENKSYMS__\n#undef CONFIG_KEXEC_CORE\n#endif\n'+inc
 if new not in s:
  assert inc in s
  p.write_text(s.replace(inc,new))
PY
