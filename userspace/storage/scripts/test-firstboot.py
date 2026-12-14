"""Pure validation only, never open a disk for writing."""
import runpy
from pathlib import Path
from unittest.mock import Mock
m=runpy.run_path(str(Path(__file__).resolve().parents[1]/'desktop/setup.py'))
def reject(f,*args):
    try:f(*args)
    except ValueError:return
    raise AssertionError('unsafe case accepted')
p=dict(node='/dev/mmcblk1p1',start=2048,name='DDS_ROOT',uuid='unique',
       type='0fc63daf-8483-4772-8e79-3d69d8477de4',size=8384512)
t=dict(label='gpt',sectorsize=512,partitions=[p])
assert m['partition'](t,p['node'],'unique')==p
for dirty in [dict(label='dos'),dict(sectorsize=4096),dict(partitions=[]),dict(partitions=[p,p])]:
    reject(m['partition'],dict(t,**dirty),p['node'],'unique')
for field in ('node','start','name','uuid','type'):
    reject(m['partition'],dict(t,partitions=[dict(p,**{field:'other'})]),p['node'],'unique')
g=m['grow'].__globals__
g['run']=Mock(side_effect=AssertionError('unexpected write attempt'))
info=dict(kind='disk',dev=p['node'],target='/dev/mmcblk1',current=4<<30,maximum=8<<30)
g['detect']=lambda:info
for goal in (-1,0,3<<30,9<<30):reject(m['grow'],info,goal)
reject(m['grow'],dict(info,target='/dev/sda'),6<<30)
g['run'].assert_not_called()
print('DDS_FIRSTBOOT_GUARDS_OK')

# Simulate a slow exFAT card without accessing real devices.
from types import SimpleNamespace
from unittest.mock import patch
import tempfile,os
chunk=m['CHUNK']
start=16<<30
events=[]
calls=[]
def record(**frame):
    events.append(frame)
    calls.append('report')
with tempfile.TemporaryFile() as f, \
     patch('os.fstat',return_value=SimpleNamespace(st_size=start)) as stat, \
     patch('os.ftruncate') as truncate,patch('os.fsync') as sync, \
     patch('shutil.disk_usage',return_value=SimpleNamespace(free=100<<30)) as free:
    def extend(fd,end):
        assert fd==f.fileno() and 0<end-stat.return_value.st_size<=chunk
        stat.return_value.st_size=end
        calls.append('extend')
    truncate.side_effect=extend
    sync.side_effect=lambda fd:calls.append('sync')
    m['extend_image'](f,start,start+chunk*2+4096,record,iter([0,1,2,3]).__next__)
    assert calls==['report']+['extend','sync','report']*3
    assert [e['done'] for e in events]==[0,chunk,chunk*2,chunk*2+4096]
    assert events[1]['rate']==chunk and events[1]['eta']==2
    assert events[-1]['eta']==0 and events[-1]['done']==events[-1]['total']
    stat.return_value.st_size=start
    events.clear()
    m['extend_image'](f,start,64<<30,record,iter(i*.625 for i in range(1600)).__next__)
    assert len(events)==1537 and events[1]['eta']==960 and events[-1]['eta']==0
    assert all(e['rate']==chunk/.625 for e in events[1:])
    stat.return_value.st_size=start
    free.return_value.free=(1<<30)+chunk-1
    reject(m['extend_image'],f,start,start+chunk,record)
    assert stat.return_value.st_size==start
    free.return_value.free=2<<30
    events.clear()
    sync.side_effect=OSError('sync failed')
    try:m['extend_image'](f,start,start+chunk,record)
    except OSError:pass
    else:raise AssertionError('sync failure ignored')
    assert len(events)==1 and events[0]['done']==0
print('DDS_CHUNK_PROGRESS_OK')
