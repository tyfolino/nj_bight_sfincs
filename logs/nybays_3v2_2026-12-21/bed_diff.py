"""3.0 (nj3r 2012b) minus 2.x (nj2w 2012 final) scoring bed at 25 m (native pixels, nearest): where did a channel >2 m deep get >1 m shallower / deeper?
Blobs ranked by lost cross-section volume, with the 3.0 source tier."""
import numpy as np, rasterio, pandas as pd, time
from rasterio.enums import Resampling
from concurrent.futures import ThreadPoolExecutor
from scipy import ndimage as ni
from pyproj import Transformer
t0=time.time()
d3="experiments/nj3r_bed2012b/p4-nowaves+river-iv+struct-registry2012/subgrid/dep_subgrid_merged.tif"
d2="experiments/nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright/subgrid/dep_subgrid_merged.tif"
def load(p):
    with rasterio.open(p) as G:
        f=8; H,W=G.height//f,G.width//f; ovr=G.overviews(1)
        a=G.read(1,out_shape=(H,W),resampling=Resampling.nearest); T=G.transform*rasterio.Affine.scale(G.width/W,G.height/H)
        if G.nodata is not None: a=np.where(a==G.nodata,np.nan,a)
    return a.astype("f4"),T,ovr
with ThreadPoolExecutor(2) as ex: (a3,T3,o3),(a2,T2,o2)=ex.map(load,(d3,d2))
print("loaded",a3.shape,a2.shape,o3,o2,round(time.time()-t0))
H,W=a3.shape; b2=np.full_like(a3,np.nan)
for r0 in range(0,H,500):
    jj,ii=np.meshgrid(np.arange(W)+.5,np.arange(r0,min(H,r0+500))+.5); x,y=T3*(jj,ii); c,r=~T2*(x,y); c=np.floor(c).astype(int); r=np.floor(r).astype(int)
    ok=(c>=0)&(r>=0)&(c<a2.shape[1])&(r<a2.shape[0]); q=np.full(c.shape,np.nan,"f4"); q[ok]=a2[r[ok],c[ok]]; b2[r0:r0+500]=q
df=a3-b2; np.savez("/scratch/tpj8/nybays_3v2_2026-12-21/beds25.npz",a3=a3,b2=b2,T3=np.array(T3)[:6])
px=abs(T3.determinant)/1e6; tr=Transformer.from_crs(32618,4326,always_xy=True); rows=[]
for nm,m in (("SHALLOWER",(df>1)&(b2<-2)&(b2>-20)),("DEEPER",(df<-1)&(a3<-2)&(a3>-20))):
    print(nm,"km2",round(m.sum()*px,2)); L,n=ni.label(ni.binary_dilation(np.nan_to_num(m).astype(bool),iterations=3)); L=L*m
    ids=np.arange(1,n+1); area=ni.sum(m,L,ids)*px; vol=ni.sum(np.where(m,abs(df),0),L,ids)*px; com=ni.center_of_mass(m,L,ids); med3=ni.median(a3,L,ids); med2=ni.median(b2,L,ids)
    for i in np.argsort(-vol)[:28]:
        x,y=T3*(com[i][1]+.5,com[i][0]+.5); lo,la=tr.transform(x,y); rows.append((nm,round(lo,3),round(la,3),round(area[i],2),round(vol[i],2),round(float(med3[i]),1),round(float(med2[i]),1)))
t=pd.DataFrame(rows,columns="kind lon lat km2 Mm3 bed3.0 bed2.x".split()); t.to_csv("logs/nybays_3v2_2026-12-21/bed_diff_blobs.csv",index=False); print(t.to_string()); print(round(time.time()-t0),"s")
