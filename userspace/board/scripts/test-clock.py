"""Exercise clock decisions with an emulated system clock and real file I/O."""
from pathlib import Path
from unittest.mock import patch
import runpy, tempfile, json, sys
m=runpy.run_path('desktop/dds-clock')
decide=m['decide']
anchor={'board':'a','counter':420000,'utc':1797152300,'source':'usb'}
now=anchor['utc']
def check(record=anchor,board='a',rtc=420300,current=now,host=None,ntp=False,restore=True):
    return decide(record,board,rtc,current,host,ntp,restore)
assert check()==('restore',now+300)
assert check(current=0)==('restore',now+300)
assert check(host=now)==('usb',now)
assert check(ntp=True,host=now)==('ntp',now)
for kw in ({'board':'b'},{'rtc':42},{'rtc':10**9},{'current':now+600},{'host':now-200},
           {'record':{}},{'record':[]},{'record':dict(anchor,utc='0')},{'restore':False}):
    assert check(**kw)[0]=='skip',kw
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    (root/'name').write_text('rtc-pm8xxx mock')
    (root/'since_epoch').write_text('420000')
    main=m['main']
    main.__globals__.update(RTC=root,STATE=root/'anchor.json',SYNC=root/'sync',
                            identity=lambda:'a',host_time=lambda:now)
    with patch.object(sys,'argv',['dds-clock','boot']),patch('time.clock_settime') as adjust,patch('time.time',return_value=now):
        main()
        assert json.loads((root/'anchor.json').read_text())==anchor
        (root/'since_epoch').write_text('425700')
        main.__globals__.update(host_time=lambda:None)
        main()
        adjust.assert_called_once_with(m['time'].CLOCK_REALTIME,now+5700)
        sys.argv[1]='sync'
        (root/'sync').touch()
        main()
        assert json.loads((root/'anchor.json').read_text())['source']=='ntp'
print('USB, offline restore, NTP, stale counter and different board checks passed')
