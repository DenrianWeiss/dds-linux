import os,socket
p='/run/agm/dev/socket/logdw'
os.makedirs(os.path.dirname(p),exist_ok=True)
if os.path.exists(p):os.unlink(p)
s=socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM)
s.bind(p)
s.settimeout(12)
while True:
 try: data=s.recv(8192)
 except TimeoutError: break
 print(data[12:].replace(b'\0',b' ').decode(errors='replace'),flush=True)
