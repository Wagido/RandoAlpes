import math, json, urllib.request, numpy as np
from PIL import Image
LON0,LAT0,LON1,LAT1=5.25,43.85,7.75,46.45
R=6378137.0
def merc(lon,lat): return R*math.radians(lon), R*math.log(math.tan(math.pi/4+math.radians(lat)/2))
def tile(lon,lat,z):
    n=2**z; return int((lon+180)/360*n), int((1-math.log(math.tan(math.radians(lat))+1/math.cos(math.radians(lat)))/math.pi)/2*n)
def tb(x,y,z):  # tile bounds in 3857
    s=2*math.pi*R/2**z; o=math.pi*R
    return x*s-o, o-(y+1)*s, (x+1)*s-o, o-y*s
z=12
x0,y0=tile(LON0,LAT1,z); x1,y1=tile(LON1,LAT0,z)
print('z12 range',x0,x1,y0,y1,(x1-x0+1)*(y1-y0+1))
# coarse DEM covering exactly the z12 tile range, 16 px per tile
a=tb(x0,y1,z); b=tb(x1,y0,z); B=(a[0],a[1],b[2],b[3])
W=(x1-x0+1)*16; H=(y1-y0+1)*16
url=("https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES&STYLES="
     f"&CRS=EPSG:3857&BBOX={','.join('%.2f'%v for v in B)}&WIDTH={W}&HEIGHT={H}&FORMAT=image/x-bil;bits=32")
d=np.frombuffer(urllib.request.urlopen(url,timeout=120).read(),'<f4').reshape(H,W)
np.save('coarse.npy',d)
t=d.reshape(y1-y0+1,16,x1-x0+1,16)
mx=t.max(axis=(1,3)); valid=(t>-1000).mean(axis=(1,3))
mount=(mx>=1100)&(valid>0.3)
# dilate by 1 tile
m=mount.copy()
for dy in(-1,0,1):
    for dx in(-1,0,1): m|=np.roll(np.roll(mount,dy,0),dx,1)
m&=valid>0.05
sel=[[int(x0+i),int(y0+j)] for j,i in zip(*np.nonzero(m))]
json.dump({'z':12,'tiles':sel,'range':[x0,x1,y0,y1]},open('sel.json','w'))
print('selected z12 tiles',len(sel),'of',m.size,'-> z13 fetches',4*len(sel))
Image.fromarray((m*255).astype('uint8')).resize((m.shape[1]*4,m.shape[0]*4),Image.NEAREST).save('sel.png')
