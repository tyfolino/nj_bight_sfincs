"""Is the infragravity (IG) wave height at the wavemaker line different in 3.0? hm0 and hm0ig at the face nearest to
each vertex of 3.0's wavemaker line, 3.0 premier vs 2.1.0 premier, storm hours. Vertices > 60 m from a wave face in either run dropped."""
import numpy as np, netCDF4 as nc, pandas as pd, pyproj
from scipy.spatial import cKDTree
A="experiments/nj3r_bed2012b/"; B="experiments/nj2w_bed2012_final/"; T="+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
R={"on3":A+"p4-premier+river-iv+struct-registry2012","on2":B+"p4-premier"+T}; C="logs/waves_diag_2026-12-22/cache"
import sys; HRS=[int(a) for a in sys.argv[1:]] or [42,45,48,51]; W=[]
for l in open(R["on3"]+"/sfincs.wvm"):
    s=l.split()
    if len(s)==2:
        try:
            a,b=float(s[0]),float(s[1])
            if a>1e5: W.append((a,b))
        except ValueError: pass
W=np.array(W); lon,lat=pyproj.Transformer.from_crs(32618,4326,always_xy=True).transform(W[:,0],W[:,1])
out={}
for k in R:
    g=np.load(f"{C}/geom_{k}.npz"); ok=g["sw"]==1; ia=np.where(ok)[0]; dist,j=cKDTree(np.c_[g["x"][ok],g["y"][ok]]).query(W); f=ia[j]
    d=nc.Dataset(R[k]+"/sfincs_map.nc"); d.set_auto_mask(False)
    for h in HRS:
        for v in ("hm0","hm0ig","snapwavedepth"):
            a=d[v][h,:]; a=np.where(a<-9000,np.nan,a); out[(k,h,v)]=a[f]
    out[(k,"dist")]=dist; out[(k,"dx")]=(np.round(g["dx"]/12.5)*12.5)[f]
keep=(out[("on3","dist")]<60)&(out[("on2","dist")]<60)
print("wavemaker vertices",len(W),"kept",int(keep.sum())); print("face size at the line 3.0:",dict(zip(*np.unique(out[("on3","dx")][keep],return_counts=True)))," 2.1.0:",dict(zip(*np.unique(out[("on2","dx")][keep],return_counts=True))))
reg={"Monmouth 40.0-40.5":(lat>40.0)&(lat<40.5),"Ocean 39.5-40.0":(lat>39.5)&(lat<=40.0),"Atlantic-Cape May <39.5":(lat<=39.5),"all":lat>0}
for h in HRS:
    print(f"\nhour {h}: region n | hm0 3.0 / 2.1.0 (median) | hm0ig 3.0 / 2.1.0 (median) | median ratio ig 3.0/2.1.0 | depth 3.0 / 2.1.0")
    for n,m in reg.items():
        m=m&keep; a=out[("on3",h,"hm0")][m]; b=out[("on2",h,"hm0")][m]; c=out[("on3",h,"hm0ig")][m]; e=out[("on2",h,"hm0ig")][m]
        r=c/np.where(e>.05,e,np.nan)
        print("  %-26s %4d | %.2f / %.2f | %.2f / %.2f | %.2f [p10 %.2f p90 %.2f] | %.1f / %.1f"%(n,m.sum(),np.nanmedian(a),np.nanmedian(b),np.nanmedian(c),np.nanmedian(e),np.nanmedian(r),np.nanpercentile(r,10),np.nanpercentile(r,90),np.nanmedian(out[("on3",h,"snapwavedepth")][m]),np.nanmedian(out[("on2",h,"snapwavedepth")][m])))
