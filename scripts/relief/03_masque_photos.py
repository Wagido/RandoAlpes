import json, os, numpy as np
from PIL import Image, ImageFilter
Image.MAX_IMAGE_PIXELS=None
OUT='/home/user/randoalpes/tiles/mask'
X0,X1,Y0,Y1=json.load(open('frm_range.json')); MS=256
F=np.asarray(Image.fromarray(np.load('frm.npy')).filter(ImageFilter.GaussianBlur(1.2)))
res={'fr':{},'border':{}}
for z in range(6,13):
    k=2**(12-z); s=MS*k
    fr=[];bd=[]
    for x in range(X0//k,X1//k+1):
        for y in range(Y0//k,Y1//k+1):
            x0=x*s-X0*MS; y0=y*s-Y0*MS
            big=np.zeros((s,s),np.uint8)
            cx0,cy0=max(x0,0),max(y0,0); cx1,cy1=min(x0+s,F.shape[1]),min(y0+s,F.shape[0])
            if cx1>cx0 and cy1>cy0: big[cy0-y0:cy1-y0,cx0-x0:cx1-x0]=F[cy0:cy1,cx0:cx1]
            if big.max()==0: continue
            if big.min()==255: fr.append(f'{x}_{y}'); continue
            a=np.asarray(Image.fromarray(big).resize((256,256),Image.BOX))
            os.makedirs(f'{OUT}/{z}/{x}',exist_ok=True)
            Image.fromarray(np.stack([np.full_like(a,255),a],2),'LA').save(f'{OUT}/{z}/{x}/{y}.png',optimize=True)
            bd.append(f'{x}_{y}')
    res['fr'][z]=fr; res['border'][z]=bd
    print(z,len(fr),len(bd))
json.dump(res,open('/home/user/randoalpes/tiles/mask/index.json','w'),separators=(',',':'))
