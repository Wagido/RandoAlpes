# France mask at z12, 256 px/tile, over the whole map extent
import json, math, numpy as np
from PIL import Image, ImageDraw
X0,X1,Y0,Y1=2098,2146,1437,1498
MS=256
def gpx(lon,lat,z=12,ts=MS):
    n=2**z*ts; return (lon+180)/360*n, (1-math.log(math.tan(math.radians(lat))+1/math.cos(math.radians(lat)))/math.pi)/2*n
W=(X1-X0+1)*MS; H=(Y1-Y0+1)*MS
im=Image.new('L',(W,H),0); dr=ImageDraw.Draw(im)
d=json.load(open('dep_wide.json'))
c=d['features'][0]['geometry']['coordinates']
while isinstance(c[0][0],list): c=c[0]
print('sample coord',c[0])
for f in d['features']:
    g=f['geometry']; polys=g['coordinates'] if g['type']=='MultiPolygon' else [g['coordinates']]
    for poly in polys:
        for k,ring in enumerate(poly):
            pts=[(px-X0*MS,py-Y0*MS) for px,py in (gpx(lo,la) for lo,la in ring)]
            dr.polygon(pts,fill=255 if k==0 else 0)
a=np.asarray(im)
np.save('frm.npy',a); json.dump([X0,X1,Y0,Y1],open('frm_range.json','w'))
print('frac',(a>0).mean())
Image.fromarray(a[::16,::16]).save('frm_preview.png')
