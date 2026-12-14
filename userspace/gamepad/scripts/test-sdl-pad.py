"""Exercise the DDS mapping in SDL2 using a process-local joystick."""
import ctypes as C,os
s=C.CDLL('libSDL2-2.0.so.0')
s.SDL_JoystickOpen.restype=C.c_void_p
s.SDL_GameControllerOpen.restype=C.c_void_p
class GUID(C.Structure):
    _fields_=[('data',C.c_uint8*16)]
s.SDL_JoystickGetDeviceGUID.restype=GUID
s.SDL_GetError.restype=C.c_char_p
assert s.SDL_Init(0x2000)==0
i=s.SDL_JoystickAttachVirtual(0,6,23,1)
assert i>=0
guid=bytes(s.SDL_JoystickGetDeviceGUID(i)).hex()
mapping=os.environ['SDL_GAMECONTROLLERCONFIG'].splitlines()[0]
assert mapping.startswith('03009b4d4b4800000111000000010000,')
assert s.SDL_GameControllerAddMapping((guid+mapping[32:]).encode())>=0
j=C.c_void_p(s.SDL_JoystickOpen(i))
c=C.c_void_p(s.SDL_GameControllerOpen(i))
assert j.value and c.value,(guid,j,c,s.SDL_GetError())
for hat,button in [(1,11),(4,12),(8,13),(2,14)]:
    for pressed in (1,0):
        assert s.SDL_JoystickSetVirtualHat(j,0,hat*pressed)==0
        s.SDL_PumpEvents()
        assert [k for k in range(11,15) if s.SDL_GameControllerGetButton(c,k)]==([button] if pressed else [])
for button,axis in [(8,4),(9,5)]:
    for value in (1,0):
        assert s.SDL_JoystickSetVirtualButton(j,button,value)==0
        s.SDL_PumpEvents()
        assert s.SDL_GameControllerGetAxis(c,axis)==32767*value
for button,game_button in [(0,0),(1,1),(3,2),(4,3),(10,4),(11,6),(13,7),(14,8),(6,9),(7,10),(20,15)]:
    for value in (1,0):
        assert s.SDL_JoystickSetVirtualButton(j,button,value)==0
        s.SDL_PumpEvents()
        assert s.SDL_GameControllerGetButton(c,game_button)==value
for axis,game_axis in [(0,0),(1,1),(3,2),(4,3)]:
    for value in (-15500,15700,0):
        assert s.SDL_JoystickSetVirtualAxis(j,axis,value)==0
        s.SDL_PumpEvents()
        assert s.SDL_GameControllerGetAxis(c,game_axis)==value
s.SDL_GameControllerClose(c)
s.SDL_JoystickClose(j)
s.SDL_JoystickDetachVirtual(i)
s.SDL_Quit()
print('SDL2 virtual input: hat, digital triggers, ABXY, shoulders, select/start, stick presses and four axes passed')
