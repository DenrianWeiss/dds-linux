"""DDS PipeWire playback choices. Only the active user owns the defaults."""
import json
import subprocess
from typing import NamedTuple

class Sink(NamedTuple):
    name: str
    number: int
    serial: int
    title: str

def run(*args):
    return subprocess.check_output(args, text=True, timeout=2,
                                   stderr=subprocess.DEVNULL).strip()

def sinks(graph):
    nodes = {}
    default = configured = None
    for obj in graph:
        if obj.get('props', {}).get('metadata.name') == 'default':
            for item in obj.get('metadata', []):
                if item.get('subject') != 0:
                    continue
                value = item.get('value')
                if not isinstance(value, dict):
                    continue
                if item['key'] == 'default.audio.sink':
                    default = value.get('name')
                elif item['key'] == 'default.configured.audio.sink':
                    configured = value.get('name')
        props = obj.get('info', {}).get('props', {})
        if props.get('media.class') != 'Audio/Sink':
            continue
        name = props.get('node.name', '')
        # Raw Qualcomm ALSA doesn't configure the vendor DSP or amplifiers.
        if not name or name.startswith('alsa_output.platform-soc_spf_core_platform_sound.'):
            continue
        title = props.get('node.description') or props.get('node.nick') or name
        if name == 'dds_speaker':
            title = '内置扬声器 / 有线耳机'
        elif name.startswith('bluez_output.') or props.get('device.api') == 'bluez5':
            title = '蓝牙 · ' + title
        elif name.startswith('alsa_output.usb-'):
            title = 'USB · ' + title
        title = ' '.join(title.split())
        nodes[name] = Sink(name, int(obj['id']), int(props['object.serial']),
                           title if len(title)<=24 else title[:23]+'…')
    return nodes, nodes.get(default), configured

def state():
    return sinks(json.loads(run('pw-dump')))

def select(target):
    if target is None:
        # Avoid clearing microphone and camera preferences.
        run('pw-metadata', '-d', '0', 'default.configured.audio.sink')
    elif state()[0].get(target.name) == target:
        run('wpctl', 'set-default', str(target.number))
    else:
        raise RuntimeError('Output disappeared')

def volume(target, value):
    if target is None or state()[1] != target:
        raise RuntimeError('Output changed')
    run('wpctl', 'set-volume', str(target.number), f'{int(value)}%')

def snapshot():
    nodes, active, configured = state()
    value = None
    if active:
        value = round(100*float(run('wpctl', 'get-volume', str(active.number)).split()[1]))
    return nodes, active, configured, value

def prime():
    """Initialize only the DSP tunnel, including when Bluetooth is default."""
    import time
    for _ in range(20):
        nodes, _, _ = state()
        speaker = nodes.get('dds_speaker')
        if speaker:
            break
        time.sleep(.2)
    else:
        raise RuntimeError('DDS speaker tunnel unavailable')
    def silence():
        subprocess.run(['pw-cat','--playback','--raw','--rate=48000','--channels=2',
                        '--format=s16','--target',str(speaker.serial),'-'],
                       input=bytes(48000),timeout=3,check=True)
    # Pipe tunnels report pending volume only after processing a buffer.
    silence()
    if state()[0].get(speaker.name)!=speaker:
        raise RuntimeError('Playback graph changed')
    if float(run('wpctl','get-volume',str(speaker.number)).split()[1])>.40:
        run('wpctl','set-volume',str(speaker.number),'40%')
        silence()

if __name__=='__main__':
    import sys
    if sys.argv[1:]==['--prime']:
        prime()
    else:
        raise SystemExit('Expected --prime')
