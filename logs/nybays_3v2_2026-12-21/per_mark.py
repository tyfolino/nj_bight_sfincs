"""Per-mark 3.0 run 2 vs its 2.x twin, windowed reads only (~seconds). Mirrors
scripts/paired_hwm_bootstrap.residuals (median, 50 m box, wet >= DEPTH_MIN, ground <= obs + 0.5),
on each map's own lattice instead of the north-up copy: self-check against the published RMSEs."""
import sys, importlib.util, numpy as np, pandas as pd, rasterio
from concurrent.futures import ThreadPoolExecutor
from rasterio.windows import Window
import nj_sfincs  # noqa
from nj_sfincs.validate import DEPTH_MIN
sp=importlib.util.spec_from_file_location("p","scripts/paired_hwm_bootstrap.py"); P=importlib.util.module_from_spec(sp); sp.loader.exec_module(P)
R={"r3":"experiments/nj3r_bed2012b/p4-nowaves+river-iv+struct-registry2012",
   "r2":"experiments/nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"}
h=P.scored_marks().reset_index(drop=True)
def one(tag):
    d=R[tag]; F=rasterio.open(d+"/floodmap_hmax_lev3.tif"); G=rasterio.open(d+"/subgrid/dep_subgrid_merged.tif")
    assert F.shape==G.shape and F.transform.almost_equals(G.transform,1e-6),(F.shape,G.shape)
    out=[]
    for X,Y,o in zip(h.geometry.x,h.geometry.y,h.elev_m):
        c,r=~F.transform*(X,Y); c,r=int(c),int(r); n=18
        r0,c0=max(0,r-n),max(0,c-n); w=Window(c0,r0,min(F.width,c+n+1)-c0,min(F.height,r+n+1)-r0)
        if w.width<=0 or w.height<=0: out.append((np.nan,)*6); continue
        H=F.read(1,window=w); Z=G.read(1,window=w).astype(float)
        if G.nodata is not None: Z[Z==G.nodata]=np.nan
        jj,ii=np.meshgrid(np.arange(w.width)+c0+.5,np.arange(w.height)+r0+.5); x,y=F.transform*(jj,ii)
        box=(abs(x-X)<=50)&(abs(y-Y)<=50); H=np.where(box,H,np.nan); Z=np.where(box,Z,np.nan)
        ok=(H>=DEPTH_MIN)&(Z<=o+.5)
        g=np.nanmin(Z) if np.isfinite(Z).any() else np.nan
        out.append((np.median((H+Z)[ok]) if ok.any() else g, ok.any(), ok.sum(), g, np.nanmedian(Z) if np.isfinite(Z).any() else np.nan, np.nanmax(np.where(ok,H,np.nan)) if ok.any() else 0))
    return pd.DataFrame(out,columns=[f"{c}_{tag}" for c in ("wse","wet","npx","gmin","gmed","dmax")])
with ThreadPoolExecutor(2) as ex: a,b=ex.map(one,("r3","r2"))
t=pd.concat([h.drop(columns="geometry"),a,b],axis=1); t["x"]=h.geometry.x; t["y"]=h.geometry.y
t=t[(t.quality.astype(float)<=2)&t.wse_r3.notna()&t.wse_r2.notna()].copy()
t["d"]=t.wse_r3-t.wse_r2; t["e3"]=t.wse_r3-t.elev_m; t["e2"]=t.wse_r2-t.elev_m
t.to_csv("logs/nybays_3v2_2026-12-21/per_mark.csv",index_label="mark_idx")
print("n",len(t),"RMSE 3.0",round((t.e3**2).mean()**.5,4),"(0.4751)  2.x",round((t.e2**2).mean()**.5,4),"(0.4725)")
pd.set_option("display.width",220); pd.set_option("display.max_rows",80); pd.set_option("display.max_columns",40)
idc=[c for c in t.columns if "id" in c.lower() and c!="mark_idx"][:2]
cols=idc+["lon","lat","basin","elev_m","wse_r3","wse_r2","d","e3","e2","wet_r3","wet_r2","npx_r3","npx_r2","gmin_r3","gmin_r2","gmed_r3","gmed_r2"]
ny=t[t.basin.isin(["raritan_bay","sandy_hook_bay","lower_bay_si_shore","shrewsbury_navesink","brooklyn_breezy","newark_bay","arthur_kill_nj","raritan_river"])]
print(ny.reindex(ny.d.abs().sort_values(ascending=False).index)[cols].head(26).round(3).to_string())
ny49=t[t.basin.isin(["raritan_bay","sandy_hook_bay","lower_bay_si_shore","shrewsbury_navesink","brooklyn_breezy"])]
print("NY bays",len(ny49)); s=ny49.d.abs().sort_values(ascending=False)
f=lambda q:(np.sqrt((q.e3**2).mean()),np.sqrt((q.e2**2).mean()))
for k in range(0,6): q=ny49.drop(s.index[:k]); print("drop",k,"largest |d|: RMSE 3.0 %.3f 2.x %.3f"%f(q))
