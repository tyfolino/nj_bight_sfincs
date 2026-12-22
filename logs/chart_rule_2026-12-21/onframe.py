"""The composed old / new beds (north-up 25 m) sampled NEAREST at the pixel centres of the beds25.npz frame (rotated), next to run 2's and 2.x's beds."""
import numpy as np, rasterio
def load():
    c=np.load("/scratch/tpj8/chart_rule_2026-12-21/compose25.npz"); C=rasterio.Affine(*c["T"]); q=np.load("/scratch/tpj8/nybays_3v2_2026-12-21/beds25.npz"); T=rasterio.Affine(*q["T3"]); a3,b2=q["a3"],q["b2"]
    H,W=b2.shape; i,j=np.mgrid[0:H,0:W]; M=~C*T; x=j+.5; y=i+.5; cc=np.floor(M.a*x+M.b*y+M.c).astype(int); rr=np.floor(M.d*x+M.e*y+M.f).astype(int); ok=(rr>=0)&(cc>=0)&(rr<c["old"].shape[0])&(cc<c["old"].shape[1]); out={}
    for k in ("old","new","so","sn"): v=np.full((H,W),np.nan if k in("old","new") else 0,c[k].dtype); s=c[k]; v[ok]=s[rr[ok],cc[ok]]; out[k]=v
    return T,out["old"],out["new"],out["so"],out["sn"],a3,b2
