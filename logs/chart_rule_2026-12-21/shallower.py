"""Where did the new bed get SHALLOWER, and what was there before? Plus the largest clusters of > 5 m deepening."""
import numpy as np, rasterio, sys; sys.path.insert(0,".")
from scipy import ndimage as nd; from pyproj import Transformer; from nj_sfincs.bedrules import BY_ID
sys.path.insert(0,"logs/chart_rule_2026-12-21"); import onframe
T,o,n,so,sn,_,b2=onframe.load(); d=n-o; ll=Transformer.from_crs(32618,4326,always_xy=True); nm=lambda i:BY_ID[int(i)].name if int(i) in BY_ID else str(i)
m=d>.05; p,ct=np.unique(np.c_[so[m],sn[m]],axis=0,return_counts=True)
for (a,b),k in sorted(zip(map(tuple,p),ct),key=lambda t:-t[1])[:7]: s=m&(so==a)&(sn==b); print(f"shallower: {nm(a)} -> {nm(b)} {k*.000625:.2f} km2, median {np.median(d[s]):+.2f}, |old-2.x| {np.nanmedian(np.abs(o-b2)[s]):.2f} |new-2.x| {np.nanmedian(np.abs(n-b2)[s]):.2f}")
for t,mm in (("shallower >0.5",d>.5),("deeper >5",d<-5)):
    lab,k=nd.label(nd.binary_dilation(mm,iterations=2)); sz=nd.sum(mm,lab,range(1,k+1)); print(f"\n{t} m: {mm.sum()*.000625:.1f} km2 in {k} clusters")
    for i in np.argsort(-sz)[:9]+1:
        q=(lab==i)&mm; r,cc=np.nonzero(q); lon,lat=ll.transform(*(T*(np.median(cc)+.5,np.median(r)+.5))); u,w=np.unique(sn[q],return_counts=True); print(f"  {lat:.3f},{lon:.3f} {q.sum()*.000625:.2f} km2 old {np.median(o[q]):.1f} new {np.median(n[q]):.1f} 2.x {np.nanmedian(b2[q]):.1f} {nm(u[w.argmax()])}")
f=np.isfinite(b2)&np.isfinite(n)&(np.abs(d)>.05)
for lab,mm in (("all changed",f),("changed, 2.x 0 to -6 m",f&(b2<0)&(b2>-6)),("changed, 2.x < -6 m",f&(b2<-6))): e=(o-b2)[mm]; g=(n-b2)[mm]; print(f"{lab}: {mm.sum()*.000625:.0f} km2, minus 2.x median/RMSE old {np.median(e):+.2f}/{(e**2).mean()**.5:.2f} new {np.median(g):+.2f}/{(g**2).mean()**.5:.2f}")
