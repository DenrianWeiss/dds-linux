import sys
from pathlib import Path
sys.path.insert(0,'/usr/local/bin')
from dds_local import Pen,Voice
pen=Pen()
words=pen.read([[(210,230),(750,220)],[(470,230),(468,785)],[(130,790),(900,770)]],1000,1000)
print('Pen:',words[:6])
assert len(words)>=7 and '工' in words
pen.close()
v=Voice()
with open(sys.argv[1],'rb') as f:
    while b:=f.read(4096):v.add(b)
text=v.finish()
print('Mandarin sample:',text)
assert text
