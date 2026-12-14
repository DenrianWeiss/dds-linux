"""Local Zinnia pen recognition and opt-in Vosk dictation. No network or audio files."""
import ctypes as C
import json,os,sys,subprocess,time,select,signal,resource
from pathlib import Path
P,S,I=C.c_void_p,C.c_char_p,C.c_int
def bind(lib,name,result,*args):
    fn=getattr(lib,name)
    fn.restype=result
    fn.argtypes=args
    return fn

class Pen:
    def __init__(self):
        z=C.CDLL('libzinnia.so.0')
        def fn(name,r,*args):return bind(z,'zinnia_'+name,r,*args)
        self.engine=fn('recognizer_new',P)()
        self.destroy=fn('recognizer_destroy',None,P)
        if not self.engine or not fn('recognizer_open',I,P,S)(self.engine,b'/usr/share/tegaki/models/zinnia/handwriting-zh_CN.model'):
            raise RuntimeError('缺少手写模型')
        self.new=fn('character_new',P)
        self.free=fn('character_destroy',None,P)
        self.width=fn('character_set_width',None,P,C.c_size_t)
        self.height=fn('character_set_height',None,P,C.c_size_t)
        self.add=fn('character_add',I,P,C.c_size_t,I,I)
        self.classify=fn('recognizer_classify',P,P,P,C.c_size_t)
        self.size=fn('result_size',C.c_size_t,P)
        self.text=fn('result_value',S,P,C.c_size_t)
        self.drop=fn('result_destroy',None,P)
    def read(self,lines,w,h):
        obj=self.new()
        result=None
        try:
            self.width(obj,w)
            self.height(obj,h)
            for i,line in enumerate(lines):
                for x,y in line:self.add(obj,i,int(x),int(y))
            result=self.classify(self.engine,obj,28)
            if not result:return []
            return [self.text(result,i).decode() for i in range(self.size(result))]
        finally:
            if result:self.drop(result)
            self.free(obj)
    def close(self):
        if self.engine:self.destroy(self.engine)
        self.engine=None

class Voice:
    def __init__(self):
        root=Path('/usr/local/share/dds-speech')
        lib=C.CDLL(str(root/'libvosk.so'))
        def fn(name,r,*args):return bind(lib,'vosk_'+name,r,*args)
        fn('set_log_level',None,I)(-1)
        self.model=fn('model_new',P,S)(os.fsencode(root/'vosk-model-small-cn-0.22'))
        if not self.model:raise RuntimeError('语音模型不可用')
        self.rec=fn('recognizer_new',P,P,C.c_float)(self.model,16000)
        if not self.rec:raise RuntimeError('语音识别初始化失败')
        self.feed=fn('recognizer_accept_waveform',I,P,S,I)
        self.result=fn('recognizer_result',S,P)
        self.end=fn('recognizer_final_result',S,P)
        self.drop=fn('recognizer_free',None,P)
        self.free=fn('model_free',None,P)
        self.text=''
    def add(self,data):
        if self.feed(self.rec,data,len(data))==1:self.text+=json.loads(self.result(self.rec))['text']
    def finish(self):
        self.text+=json.loads(self.end(self.rec))['text']
        self.drop(self.rec)
        self.free(self.model)
        return self.text.replace(' ','').strip()

def record():
    # The user must explicitly enable RG-DDS-Mic. Never open the default device.
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if subprocess.run(['systemctl','is-active','--quiet','dds-mic.service']).returncode:
        print('!请先在「内置麦克风」开启麦克风',flush=True)
        return
    voice=Voice()
    cmd=['pw-cat','--record','--raw','--target','dds_mic','--rate','16000','--channels','1','--format','s16','-']
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,bufsize=0) as proc:
        try:
            print('...',flush=True)
            deadline=time.monotonic()+20
            while time.monotonic()<deadline:
                ready=select.select([proc.stdout,sys.stdin],[],[],.25)[0]
                if sys.stdin in ready:break
                if proc.stdout in ready:
                    data=os.read(proc.stdout.fileno(),4096)
                    if not data:break
                    voice.add(data)
        finally:
            if proc.poll() is None:proc.terminate()
            try:proc.wait(1)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    print(voice.finish() or '!没有识别到语音',flush=True)

if __name__=='__main__' and sys.argv[1:]==['--record']:record()
