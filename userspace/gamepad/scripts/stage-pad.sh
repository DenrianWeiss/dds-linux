#!/bin/bash
set -euo pipefail
cd /dds
umask 077
d=$(mktemp -d)
trap 'python3 -c "import shutil,sys;shutil.rmtree(sys.argv[1])" "$d"' EXIT
python3 scripts/persist-copy.py "$d/persist"
debugfs -R "dump /data/calibrate.db $d/pad.db" "$d/persist"
python3 - "$d/pad.db" <<'PY'
import json, sqlite3, sys
from pathlib import Path
db=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro&immutable=1',uri=True)
data={}
for name, raw in db.execute("select joystickname, joystickdata from calibdata where groupid=0 and joystickname in ('LeftJoystick','RightJoystick')"):
    if name in data: raise ValueError('duplicate joystick record')
    data[name]=list(map(int,raw.split(':')))
if not data: raise ValueError('no calibration records')
Path('work/dds-pad.json').write_text(json.dumps(data)+'\n')
print('Factory calibration:', list(data))
PY
