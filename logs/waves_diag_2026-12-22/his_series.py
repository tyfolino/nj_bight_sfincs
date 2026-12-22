"""10-min his series, premier vs rain-off twin vs waves-off (3.0) and 2.1.0 premier, at the Delaware-mouth stations."""
import numpy as np, xarray as xr, pandas as pd
A="experiments/nj3r_bed2012b/"; B="experiments/nj2w_bed2012_final/"; T="+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
R={"on3":A+"p4-premier+river-iv+struct-registry2012","ro3":A+"p4-premier+rain-off+river-iv+struct-registry2012","off3":A+"p4-nowaves+river-iv+struct-registry2012","on2":B+"p4-premier"+T}
D={k:xr.open_dataset(v+"/sfincs_his.nc") for k,v in R.items()}
d=D["on3"]; names=[s.decode().strip() if isinstance(s,bytes) else str(s).strip() for s in d.station_name.values]
print([v for v in d.data_vars if "time" in d[v].dims and "stations" in d[v].dims])
import pyproj; tr=pyproj.Transformer.from_crs(32618,4326,always_xy=True)
lon,lat=tr.transform(d.station_x.values,d.station_y.values)
for i,n in enumerate(names): print(i,n,round(lon[i],4),round(lat[i],4), "zb",float(d.point_zb[i]) if "point_zb" in d else "")
hrs=(d.time.values-np.datetime64("2012-10-28T00:00")).astype("timedelta64[s]").astype(float)/3600
pd.set_option("display.width",220); pd.set_option("display.max_rows",400)
def show(name,t0=44,t1=52):
    i=[j for j,n in enumerate(names) if name in n][0]; sel=(hrs>=t0)&(hrs<=t1)
    o={"h":hrs[sel]}
    for k,ds in D.items():
        nn=[s.decode().strip() if isinstance(s,bytes) else str(s).strip() for s in ds.station_name.values]; j=nn.index(names[i])
        o["zs_"+k]=ds.point_zs.values[sel,j]
        if "point_hm0" in ds and k!="on2": o["hm0_"+k]=ds.point_hm0.values[sel,j]
    print("\n##",names[i]); print(pd.DataFrame(o).round(2).to_string(index=False))
    for k,ds in D.items():
        nn=[s.decode().strip() if isinstance(s,bytes) else str(s).strip() for s in ds.station_name.values]; j=nn.index(names[i]); z=ds.point_zs.values[:,j]
        print("  peak",k,round(float(np.nanmax(z)),3),"at h",round(float(hrs[np.nanargmax(z)]),2))
import sys
for n in sys.argv[1:]: show(n)
