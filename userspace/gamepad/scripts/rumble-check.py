"""Request one short pulse from the virtual DDS controller via SDL2."""
import ctypes as C
from time import sleep
from pathlib import Path
s=C.CDLL('libSDL2-2.0.so.0')
s.SDL_GetError.restype=C.c_char_p
s.SDL_GameControllerOpen.restype=C.c_void_p
s.SDL_JoystickNameForIndex.restype=C.c_char_p
assert s.SDL_Init(0x2000)==0
names=[s.SDL_JoystickNameForIndex(i) for i in range(s.SDL_NumJoysticks())]
print('DDS mirror',names.count(b'RG DDS Rumble'),'original',names.count(b'retrogame_joypad'))
idx=names.index(b'RG DDS Rumble')
pad=C.c_void_p(s.SDL_GameControllerOpen(idx))
assert pad.value,s.SDL_GetError()
print('supports rumble',s.SDL_GameControllerHasRumble(pad))
assert s.SDL_GameControllerRumble(pad,30000,24000,110)==0,s.SDL_GetError()
for dt in (.04,.18):
    sleep(dt)
    s.SDL_PumpEvents()
    print(Path('/sys/class/leds/aw_vibrator/state').read_text().strip())
s.SDL_GameControllerClose(pad)
s.SDL_Quit()
