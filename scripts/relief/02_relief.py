"""Relief : tuiles terrarium z13 (~7 m) et z12 sur les tuiles montagne, z11..z6 partout.
IGN RGE ALTI (WMS) en France, Copernicus GLO-30 hors France, fondu le long de la frontière."""
import os, sys, glob, json, math, time, io, urllib.request, numpy as np
from multiprocessing import Pool
from PIL import Image, ImageFilter
import rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_bounds
Image.MAX_IMAGE_PIXELS=None
HERE=os.path.dirname(os.path.abspath(__file__))
ALPS='/tmp/claude-0/-home-user/da32cd4b-6417-5cd9-a688-f0afc47b6cb2/scratchpad/alps'
COP=glob.glob('/tmp/claude-0/-home-user/da32cd4b-6417-5cd9-a688-f0afc47b6cb2/scratchpad/it/*.tif')
OUT=sys.argv[1]
R=6378137.0; T=512
MX0,MX1,MY0,MY1=json.load(open(f'{HERE}/frm_range.json')); MS=256
FRM=None
def init():
    global FRM
    FRM=np.load(f'{HERE}/frm_blur.npy', mmap_mode='r')
def tb(x,y,z):
    s=2*math.pi*R/2**z; o=math.pi*R
    return x*s-o, o-(y+1)*s, (x+1)*s-o, o-y*s
def lonlat(mx,my): return math.degrees(mx/R), math.degrees(2*math.atan(math.exp(my/R))-math.pi/2)
def weight(z,x,y):
    k=2**(12-z) if z<=12 else 1
    if z<=12:
        s=MS*k; x0=x*s-MX0*MS; y0=y*s-MY0*MS
    else:
        f=2**(z-12); s=MS//f; x0=x*s-MX0*MS; y0=y*s-MY0*MS
    big=np.zeros((s,s),np.uint8)
    cx0,cy0=max(x0,0),max(y0,0); cx1,cy1=min(x0+s,FRM.shape[1]),min(y0+s,FRM.shape[0])
    if cx1>cx0 and cy1>cy0: big[cy0-y0:cy1-y0,cx0-x0:cx1-x0]=FRM[cy0:cy1,cx0:cx1]
    return np.asarray(Image.fromarray(big).resize((T,T),Image.BILINEAR)).astype(np.float32)/255
from pyproj import Transformer
TO93=Transformer.from_crs(3857,2154,always_xy=True)
def wms(layer,L,n):
    # Le WMS IGN duplique des lignes quand on lui demande EPSG:3857 : on le lit en Lambert-93 (natif)
    u=("https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS="+layer+"&STYLES="
       f"&CRS=EPSG:2154&BBOX={','.join('%.2f'%v for v in L)}&WIDTH={n}&HEIGHT={n}&FORMAT=image/x-bil;bits=32")
    for k in range(6):
        try: return np.frombuffer(urllib.request.urlopen(u,timeout=180).read(),'<f4').reshape(n,n).copy()
        except Exception: time.sleep(3+5*k)
    raise RuntimeError(u)
def ign(B,n=1024):
    xs,ys=TO93.transform([B[0],B[2],B[0],B[2],(B[0]+B[2])/2],[B[1],B[1],B[3],B[3],B[1]])
    m=0.03*(B[2]-B[0]); L=[min(xs)-m,min(ys)-m,max(xs)+m,max(ys)+m]; side=max(L[2]-L[0],L[3]-L[1]); L[2]=L[0]+side; L[3]=L[1]+side
    d=wms('ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES',L,n); bad=d<-1000
    if bad.any():
        s=wms('ELEVATION.ELEVATIONGRIDCOVERAGE.SRTM3',L,n); d[bad]=s[bad]; d[d<-1000]=0
    out=np.full((T,T),np.nan,np.float32)
    reproject(d,out,src_transform=from_bounds(*L,n,n),src_crs='EPSG:2154',dst_transform=from_bounds(*B,T,T),dst_crs='EPSG:3857',
              resampling=Resampling.bilinear if n<=T*1.5 else Resampling.average,dst_nodata=np.nan)
    return np.nan_to_num(out,nan=0)
SRC={}
for f in COP:
    n=os.path.basename(f); SRC[(int(n.split('_N')[1][:2]),int(n.split('_E')[1][:3]))]=f
def cop(B):
    lo0,la0=lonlat(B[0],B[1]); lo1,la1=lonlat(B[2],B[3])
    dst=np.full((T,T),np.nan,np.float32); tr=from_bounds(*B,T,T)
    for la in range(math.floor(la0),math.floor(la1)+1):
        for lo in range(math.floor(lo0),math.floor(lo1)+1):
            f=SRC.get((la,lo))
            if not f: continue
            with rasterio.open(f) as s:
                tmp=np.full((T,T),np.nan,np.float32)
                reproject(rasterio.band(s,1),tmp,dst_transform=tr,dst_crs='EPSG:3857',resampling=Resampling.cubic,dst_nodata=np.nan)
                dst=np.where(np.isnan(dst),tmp,dst)
    return dst
def height(z,x,y):
    B=tb(x,y,z); w=weight(z,x,y)
    if w.max()<=0.001:
        c=cop(B)
        if not np.isnan(c).any(): return c
        i=ign(B); return np.where(np.isnan(c),i,c)
    i=ign(B)
    if w.min()>=0.999: return i
    c=cop(B)
    return np.where(np.isnan(c),i,w*i+(1-w)*np.nan_to_num(c))
def terrarium(h):
    v=np.round((np.clip(h,-1000,9000)+32768)*4)/4
    i=np.floor(v); f=np.round((v-i)*256)
    return Image.fromarray(np.stack([(i//256).astype(np.uint8),(i%256).astype(np.uint8),f.astype(np.uint8)],2))
def save(z,x,y,h):
    p=f'{OUT}/{z}/{x}'; os.makedirs(p,exist_ok=True)
    terrarium(h).save(f'{p}/{y}.webp','WEBP',lossless=True,quality=100,method=5)
def job(t):
    x,y=t
    if os.path.exists(f'{OUT}/12/{x}/{y}.webp'): return 0
    big=np.zeros((2*T,2*T),np.float32)
    for dx in (0,1):
        for dy in (0,1):
            h=height(13,2*x+dx,2*y+dy); save(13,2*x+dx,2*y+dy,h)
            big[dy*T:(dy+1)*T,dx*T:(dx+1)*T]=h
    save(12,x,y,big.reshape(T,2,T,2).mean(axis=(1,3)))
    return 1
if __name__=='__main__':
    if not os.path.exists(f'{HERE}/frm_blur.npy'):
        m=Image.fromarray(np.load(f'{HERE}/frm.npy')).filter(ImageFilter.GaussianBlur(3))
        np.save(f'{HERE}/frm_blur.npy',np.asarray(m))
    sel=[tuple(t) for t in json.load(open(f'{ALPS}/sel2.json'))['tiles']]
    t0=time.time(); n=0
    with Pool(8,initializer=init) as p:
        for r in p.imap_unordered(job,sel):
            n+=1
            if n%50==0: print(n,len(sel),f'{time.time()-t0:.0f}s',flush=True)
    print('z13/z12 done',flush=True)
    # z11 : toute l'emprise rectangulaire, relue proprement
    init()
    rect=[tuple(map(int,os.path.basename(f)[:-4].split('_'))) for f in glob.glob(f'{ALPS}/dem11/*.npy')]
    def h11(t): return t,height(11,*t)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as ex: lvl=dict(ex.map(h11,rect))
    print('z11 fetched',len(lvl),flush=True)
    for z in range(11,5,-1):
        for (x,y),h in lvl.items(): save(z,x,y,h)
        nxt={}
        for (x,y) in lvl: nxt.setdefault((x//2,y//2),{})[(x%2,y%2)]=lvl[(x,y)]
        lvl={}
        for k,ch in nxt.items():
            big=np.full((2*T,2*T),np.nan,np.float32)
            for (dx,dy),a in ch.items(): big[dy*T:(dy+1)*T,dx*T:(dx+1)*T]=a
            m=np.nanmean(big.reshape(T,2,T,2),axis=(1,3)); lvl[k]=np.nan_to_num(m,nan=200)
        print('level',z,'done',flush=True)
    idx={}
    for z in sorted(os.listdir(OUT),key=int):
        idx[z]=sorted(f'{x}_{os.path.splitext(y)[0]}' for x in os.listdir(f'{OUT}/{z}') for y in os.listdir(f'{OUT}/{z}/{x}'))
    json.dump(idx,open(f'{OUT}/index.json','w'),separators=(',',':'))
    print('ALL DONE',{z:len(v) for z,v in idx.items()},flush=True)
