"""Per-mark modelled peak level for the 2x2 {3.0, 2.x} x {waves on, off} + the 3.0 rain-off twin.
Same estimator as logs/nybays_3v2_2026-12-21/per_mark.py (median, 50 m box, on each map's own lattice).
Self-check: published RMSEs. Writes per_mark4.csv."""
import importlib.util, numpy as np, pandas as pd, rasterio
from concurrent.futures import ThreadPoolExecutor
from rasterio.windows import Window
import nj_sfincs  # noqa
from nj_sfincs.validate import DEPTH_MIN
sp=importlib.util.spec_from_file_location("p","scripts/paired_hwm_bootstrap.py"); P=importlib.util.module_from_spec(sp); sp.loader.exec_module(P)
A="experiments/nj3r_bed2012b/"; B="experiments/nj2w_bed2012_final/"; T="+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
R={"on3":A+"p4-premier+river-iv+struct-registry2012","off3":A+"p4-nowaves+river-iv+struct-registry2012",
   "ro3":A+"p4-premier+rain-off+river-iv+struct-registry2012","on2":B+"p4-premier"+T,"off2":B+"p4-nowaves"+T}
h=P.scored_marks().reset_index(drop=True)
def one(tag):
    d=R[tag]; F=rasterio.open(d+"/floodmap_hmax_lev3.tif"); G=rasterio.open(d+"/subgrid/dep_subgrid_merged.tif")
    assert F.shape==G.shape and F.transform.almost_equals(G.transform,1e-6),(F.shape,G.shape)
    out=[]
    for X,Y,o in zip(h.geometry.x,h.geometry.y,h.elev_m):
        c,r=~F.transform*(X,Y); c,r=int(c),int(r); n=18
        r0,c0=max(0,r-n),max(0,c-n); w=Window(c0,r0,min(F.width,c+n+1)-c0,min(F.height,r+n+1)-r0)
        if w.width<=0 or w.height<=0: out.append((np.nan,)*4); continue
        H=F.read(1,window=w); Z=G.read(1,window=w).astype(float)
        if G.nodata is not None: Z[Z==G.nodata]=np.nan
        jj,ii=np.meshgrid(np.arange(w.width)+c0+.5,np.arange(w.height)+r0+.5); x,y=F.transform*(jj,ii)
        box=(abs(x-X)<=50)&(abs(y-Y)<=50); H=np.where(box,H,np.nan); Z=np.where(box,Z,np.nan)
        ok=(H>=DEPTH_MIN)&(Z<=o+.5)
        g=np.nanmin(Z) if np.isfinite(Z).any() else np.nan
        out.append((np.median((H+Z)[ok]) if ok.any() else g, ok.any(), ok.sum(), g))
    return pd.DataFrame(out,columns=[f"{c}_{tag}" for c in ("wse","wet","npx","gmin")])
with ThreadPoolExecutor(5) as ex: fr=list(ex.map(one,R))
t=pd.concat([h.drop(columns="geometry")]+fr,axis=1); t["x"]=h.geometry.x; t["y"]=h.geometry.y
ok=(t.quality.astype(float)<=2)
for k in R: ok&=t[f"wse_{k}"].notna()
t=t[ok].copy()
for k in R: t["e_"+k]=t["wse_"+k]-t.elev_m
t.to_csv("logs/waves_diag_2026-12-22/per_mark4.csv",index_label="mark_idx")
print("n",len(t)); print({k:round((t["e_"+k]**2).mean()**.5,4) for k in R},"published on3 0.3772 on2 0.3167 off3 0.4751 off2 0.4725")
print(list(t.columns))
