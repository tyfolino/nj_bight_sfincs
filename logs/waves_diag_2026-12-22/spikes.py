"""Where the hm0 spikes are and what they sit on (3.0 premier, twin; 2.1.0 premier for context).
Reads single time slices of hm0 / tp / snapwavedepth / fwx / fwy (29 MB each). Caches face geometry in scratch."""
import os, sys, numpy as np, netCDF4 as nc, pyproj
A="experiments/nj3r_bed2012b/"; B="experiments/nj2w_bed2012_final/"; T="+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
R={"on3":A+"p4-premier+river-iv+struct-registry2012","ro3":A+"p4-premier+rain-off+river-iv+struct-registry2012","on2":B+"p4-premier"+T}
C="logs/waves_diag_2026-12-22/cache"; os.makedirs(C,exist_ok=True)
tr=pyproj.Transformer.from_crs(32618,4326,always_xy=True)
def geom(k):
    f=f"{C}/geom_{k}.npz"
    if os.path.exists(f): g=np.load(f); return g["x"],g["y"],g["dx"],g["zb"],g["sw"],g["msk"]
    d=nc.Dataset(R[k]+"/sfincs_map.nc"); d.set_auto_mask(False)
    nx=d["mesh2d_node_x"][:]; ny=d["mesh2d_node_y"][:]; fn=d["mesh2d_face_nodes"][:]-1
    X=nx[fn]; Y=ny[fn]; x=X.mean(1); y=Y.mean(1); dx=np.hypot(X[:,1]-X[:,0],Y[:,1]-Y[:,0]).round(2)
    zb=d["zb"][:]; sw=d["snapwavemsk"][:]; m=d["msk"][:]
    np.savez(f,x=x.astype("f8"),y=y.astype("f8"),dx=dx.astype("f4"),zb=zb,sw=sw,msk=m); return x,y,dx,zb,sw,m
def sl(d,v,i):
    a=d[v][i,:]; a=np.where((a<-9000)|~np.isfinite(a),np.nan,a); return a
THR=11.0  # above the largest boundary Hs (10.6 m): nothing physical can exceed it inside
for k in ("on3","ro3","on2"):
    x,y,dx,zb,sw,m=geom(k); dx=np.round(dx/12.5)*12.5; zb=np.where(zb<-9000,np.nan,zb); lon,lat=tr.transform(x,y)
    d=nc.Dataset(R[k]+"/sfincs_map.nc"); d.set_auto_mask(False)
    # distance to the nearest SnapWave boundary face (sw==2) and to any non-wave face, via KD-tree
    from scipy.spatial import cKDTree
    tb=cKDTree(np.c_[x[sw==2],y[sw==2]]); te=cKDTree(np.c_[x[sw==0],y[sw==0]])
    print(f"\n#### {k}: faces {len(x)}  sw==1 {int((sw==1).sum())}  sw==2 {int((sw==2).sum())}")
    hrs=[int(h) for h in sys.argv[1].split(",")]
    for h in hrs:
        hm=sl(d,"hm0",h); tp=sl(d,"tp",h); dep=sl(d,"snapwavedepth",h); fx=sl(d,"fwx",h); fy=sl(d,"fwy",h); fw=np.hypot(fx,fy)
        big=np.where(hm>THR)[0]; steep=np.where((hm>1)&(hm/np.maximum(dep,.01)>1.1))[0]
        inb=(lon>-75.6)&(lon<-74.85)&(lat>38.7)&(lat<39.5)
        print(f"\n== {k} hour {h}: max hm0 {np.nanmax(hm):.2f}; faces hm0>THR: {len(big)} (Delaware mouth box {int(inb[big].sum())}); hm0>1 & hm0/depth>1.1: {len(steep)}; max |fw| {np.nanmax(fw):.3g}; faces |fw|>1: {int((fw>1).sum())} >10: {int((fw>10).sum())}")
        if len(big)==0: continue
        q=big[np.argsort(-hm[big])]
        db,_=tb.query(np.c_[x[q],y[q]]); de,_=te.query(np.c_[x[q],y[q]])
        print("   of hm0>THR: tp median %.1f s [%.1f, %.1f]; depth median %.1f m [%.1f, %.1f]; cell size counts %s"%(np.nanmedian(tp[q]),np.nanmin(tp[q]),np.nanmax(tp[q]),np.nanmedian(dep[q]),np.nanmin(dep[q]),np.nanmax(dep[q]),dict(zip(*np.unique(dx[q],return_counts=True)))))
        print("   dist to SnapWave boundary: median %.0f m min %.0f; dist to wave-area edge: median %.0f m min %.0f; hm0/depth median %.2f"%(np.median(db),db.min(),np.median(de),de.min(),np.nanmedian(hm[q]/dep[q])))
        # is the cluster on a resolution jump? cell sizes within 300 m of the top face
        tall=cKDTree(np.c_[x[inb|np.isin(np.arange(len(x)),q)],y[inb|np.isin(np.arange(len(x)),q)]]) if False else None
        print("   top 8: lon lat hm0 tp depth zb dx fw dist_bnd dist_edge")
        for j,i in enumerate(q[:8]): print("     %.4f %.4f %6.2f %5.1f %6.1f %6.1f %5.1f %8.3g %7.0f %7.0f"%(lon[i],lat[i],hm[i],tp[i],dep[i],zb[i],dx[i],fw[i],db[j],de[j]))
        i0=q[0]; near=np.where((abs(x-x[i0])<1500)&(abs(y-y[i0])<1500))[0]
        print("   within 1.5 km of the top face: cell sizes %s ; zb min %.1f median %.1f max %.1f ; hm0 median %.2f ; n(hm0>THR) %d of %d"%(dict(zip(*np.unique(dx[near],return_counts=True))),np.nanmin(zb[near]),np.nanmedian(zb[near]),np.nanmax(zb[near]),np.nanmedian(hm[near]),int((hm[near]>THR).sum()),len(near)))
        np.save(f"{C}/big_{k}_{h}.npy",np.c_[lon[q],lat[q],hm[q],tp[q],dep[q],dx[q],fw[q],db,de])
