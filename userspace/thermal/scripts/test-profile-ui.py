#!/usr/bin/python3
"""Exercise quick controls as the logged-in user. Requires idle desktop."""
import sys,runpy,time
from pathlib import Path
sys.path.insert(0,'/usr/local/bin')
mod=runpy.run_path('/usr/local/bin/dds-control',run_name='ddstest')
Gtk=mod['Gtk']
app=mod['Panel']()
assert app.register(None) and not app.get_is_remote()
mode=Path('/run/dds-profile/mode')
assert mode.read_text().strip()=='dynamic'
def drain():
    for i in range(6):
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.06)
app.activate()
win=app.get_active_window()
drain()
combo=win.get_child().get_child_at(1,5)
print(win.get_size(),win.get_position(),flush=True)
assert win.get_size()[0]<=960 and win.get_size()[1]<=720
try:
    for val in ['balanced','dynamic']:
        assert combo.set_active_id(val)
        drain()
        print(combo.get_active_id(),mode.read_text().strip(),flush=True)
        assert combo.get_active_id()==mode.read_text().strip()==val
finally:
    combo.set_active_id('dynamic')
    win.close()
