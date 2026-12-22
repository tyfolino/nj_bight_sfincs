"""How far the hour-48 event moved the water: peak level premier - rain-off twin (the twin has no hour-48 spike),
on open-water faces (zb < -1 m, where rain cannot explain a difference), and per 6 h zsmax block."""
import numpy as np, netCDF4 as nc, pyproj, pandas as pd
A="experiments/nj3r_bed2012b/"; C="logs/waves_diag_2026-12-22/cache"
g=np.load(C+"/geom_on3.npz"); x,y,zb=g["x"],g["y"],g["zb"]; lon,lat=pyproj.Transformer.from_crs(32618,4326,always_xy=True).transform(x,y)
def zm(a):
    d=nc.Dataset(A+a+"/sfincs_map.nc"); d.set_auto_mask(False); z=d["zsmax"][:]; t=d["timemax"][:]; z=np.where((z<-9000)|~np.isfinite(z),np.nan,z); return z,t
zo,t=zm("p4-premier+river-iv+struct-registry2012"); zr,_=zm("p4-premier+rain-off+river-iv+struct-registry2012"); zn,_=zm("p4-nowaves+river-iv+struct-registry2012")
print("zsmax block end times (h):",(np.asarray(t)/3600).round(1))
mo=np.nanmax(zo,0); mr=np.nanmax(zr,0); mn=np.nanmax(zn,0); bo=np.nanargmax(np.nan_to_num(zo,nan=-1e9),0); br=np.nanargmax(np.nan_to_num(zr,nan=-1e9),0)
w=(zb<-1)&(zb>-9000)&np.isfinite(mo)&np.isfinite(mr); d=mo-mr
print("open-water faces (zb<-1):",int(w.sum())); 
for thr in (.05,.1,.25,.5,1.0): print("  peak premier - twin > %.2f m: %d faces, %.0f km2 ; < -%.2f: %d"%(thr,int((d[w]>thr).sum()),0,thr,int((d[w]<-thr).sum())))
g2=np.load(C+"/geom_on3.npz"); dx=np.round(g2["dx"]/12.5)*12.5; ar=dx**2/1e6
for thr in (.1,.25,.5,1.0): print("  area with premier - twin > %.2f m: %.0f km2 ; < -%.2f: %.0f km2"%(thr,ar[w&(d>thr)].sum(),thr,ar[w&(d<-thr)].sum()))
print("  in which block does the premier's peak fall on faces with d>0.25:",dict(zip(*np.unique(bo[w&(d>.25)],return_counts=True))), " twin's:",dict(zip(*np.unique(br[w&(d>.25)],return_counts=True))))
print("\nby 0.25 deg tile (open-water faces): lon lat n  median d  p95 d  max d  n(d>0.25)")
T=pd.DataFrame({"lo":np.floor(lon[w]*4)/4,"la":np.floor(lat[w]*4)/4,"d":d[w]})
G=T.groupby(["lo","la"]).d.agg(n="size",med="median",p95=lambda s:s.quantile(.95),mx="max",n25=lambda s:(s>.25).sum(),p05=lambda s:s.quantile(.05))
print(G[(G.p95.abs()>.1)|(G.p05.abs()>.1)].round(3).to_string())
# block 8 (h 48-54) only: premier vs twin vs waves-off, same tiles
k=int(np.argmin(abs(np.asarray(t)/3600-54))); d8=zo[k]-zr[k]; 
print("\nblock ending h %.0f: open-water faces with premier - twin > 0.25 m: %d (%.0f km2), > 1 m: %d; twin - waves-off > 0.25: %d"%(t[k]/3600,int((d8[w]>.25).sum()),ar[w&(d8>.25)].sum(),int((d8[w]>1).sum()),int(((zr[k]-zn[k])[w]>.25).sum())))
# marks: nearest face, blocks
m=pd.read_csv("logs/waves_diag_2026-12-22/decompose.csv"); from scipy.spatial import cKDTree
act=np.isfinite(mo); tr=cKDTree(np.c_[x[act],y[act]]); ia=np.where(act)[0]
dist,j=tr.query(np.c_[m.x,m.y]); f=ia[j]
m["face_dist"]=dist; m["pk_on3"]=mo[f]; m["pk_ro3"]=mr[f]; m["pk_off3"]=mn[f]; m["blk_on3_endh"]=np.asarray(t)[bo[f]]/3600; m["blk_ro3_endh"]=np.asarray(t)[br[f]]/3600
m["face_d"]=m.pk_on3-m.pk_ro3
pd.set_option("display.width",220); pd.set_option("display.max_rows",200)
s=m[(m.rain3.abs()>.05)|(m.face_d.abs()>.05)].sort_values("rain3",ascending=False)
print("\nmarks where premier and twin differ by > 0.05 m (scored level 'rain3' or nearest-face peak 'face_d'):")
print(s[["hwm_id","lon","lat","basin","elev_m","e_on3","e_on2","rain3","face_d","blk_on3_endh","blk_ro3_endh","w3","w2","note_kind"]].round(3).to_string())
print("\nall marks: block (end hour) holding the premier's peak:",m.blk_on3_endh.value_counts().sort_index().to_dict())
m.to_csv("logs/waves_diag_2026-12-22/marks_reach.csv",index=False)
