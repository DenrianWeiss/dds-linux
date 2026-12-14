"""Run under dds-motion on a stationary device. Do not actuate outputs."""
import ctypes as c
import math,time
from statistics import mean
s=c.CDLL('libSDL2-2.0.so.0')
s.SDL_GameControllerOpen.restype=c.c_void_p
s.SDL_JoystickNameForIndex.restype=c.c_char_p
s.SDL_GetError.restype=c.c_char_p
assert s.SDL_Init(0x2000)==0,s.SDL_GetError()
try:
    found=[]
    for i in range(s.SDL_NumJoysticks()):
        name=s.SDL_JoystickNameForIndex(i)
        print('pad',i,name,s.SDL_IsGameController(i),flush=True)
        if s.SDL_JoystickGetDeviceVendor(i)!=0x484b or not s.SDL_IsGameController(i):
            continue
        pad=c.c_void_p(s.SDL_GameControllerOpen(i))
        assert pad.value,s.SDL_GetError()
        present=[s.SDL_GameControllerHasSensor(pad,j) for j in (1,2)]
        print('accel,gyro',present,flush=True)
        if all(present):
            found.append(pad)
    assert len(found)==1, s.SDL_GetError()
    pad=found[0]
    for j in (1,2):
        assert s.SDL_GameControllerSetSensorEnabled(pad,j,1)==0,s.SDL_GetError()
    data=(c.c_float*3)()
    values={1:[],2:[]}
    ts=c.c_uint64()
    end=time.monotonic()+2.5
    while time.monotonic()<end:
        s.SDL_PumpEvents()
        for j in (1,2):
            assert s.SDL_GameControllerGetSensorDataWithTimestamp(pad,j,c.byref(ts),data,3)==0
            if ts.value and (not values[j] or ts.value!=values[j][-1][0]):
                values[j].append((ts.value,math.hypot(*data),*data))
        time.sleep(.004)
    for j in (1,2):
        seq=values[j]
        print('sensor',j,'samples',len(seq),flush=True)
        assert len(seq)>45
        print('mean XYZ',*(round(mean(x[k] for x in seq),5) for k in [2,3,4]))
        mag=mean(x[1] for x in seq)
        print('mean magnitude',round(mag,5),'rate',round(1e6*(len(seq)-1)/(seq[-1][0]-seq[0][0]),1))
        assert (6<mag<14 if j==1 else 0<mag<.3)
finally:
    s.SDL_Quit()
