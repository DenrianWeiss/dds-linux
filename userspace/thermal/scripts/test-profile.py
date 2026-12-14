"""Check handheld profile validation, failure rollback and unchanged thermal caps."""
from pathlib import Path
import runpy,tempfile

profile=runpy.run_path('desktop/dds-profile')
apply=profile['apply']
globals_=apply.__globals__
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    globals_.update(CPU=root/'cpu',GPU=root/'gpu',DDR=root/'ddr',MEM=root/'ddr/min_freq',
                    BOOST=root/'boost',STATE=root)
    def node(name,value):
        p=root/name
        p.parent.mkdir(exist_ok=True,parents=True)
        p.write_text(str(value))
        return p
    for i,(policy,cores,maximum) in enumerate([(0,'0 1 2',1900800),(3,'3 4 5 6',2611200),(7,'7',2803200)]):
        prefix=f'cpu/policy{policy}/'
        node(prefix+'scaling_governor','performance')
        node(prefix+'scaling_driver','qcom-cpufreq-hw')
        node(prefix+'related_cpus',cores)
        node(prefix+'scaling_available_governors','performance walt')
        node(prefix+'scaling_available_frequencies',' '.join(str(v[0][i]) for v in profile['PROFILES'].values()))
        node(prefix+'scaling_min_freq',profile['PROFILES']['dynamic'][0][i])
        node(prefix+'scaling_max_freq',maximum)
    node('gpu/num_pwrlevels',9)
    node('gpu/max_pwrlevel',0)
    node('gpu/min_pwrlevel',8)
    node('ddr/available_frequencies','547000 768000 2092000')
    node('ddr/min_freq',547000)
    node('boost',1)
    for mode in ('balanced','performance','turbo','dynamic'):
        apply(mode)
        assert (root/'mode').read_text().strip()==mode
        assert all(p.read_text().strip()==str(v) for p,v in profile['settings'](mode))
    def snapshot():
        return {p:p.read_text().strip() for p in root.rglob('*') if p.is_file()}
    before=snapshot()
    def reject(path,value):
        if path==root/'gpu/min_pwrlevel' and value==1: raise OSError('rejected')
        profile['write'](path,value)
    globals_['write']=reject
    try: apply('turbo')
    except OSError: pass
    else: raise AssertionError('unexpected success')
    assert before==snapshot()
    globals_['write']=profile['write']
    for name,value in [('cpu/policy7/scaling_max_freq',1900800),('cpu/policy7/related_cpus','6 7')]:
        node(name,value)
        before=snapshot()
        try: apply('turbo')
        except RuntimeError: pass
        else: raise AssertionError('unexpected success')
        assert before==snapshot()
print('Profile floors, thermal caps, topology and rollback OK')
