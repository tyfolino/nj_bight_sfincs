"""Peak error at the 47 frozen-protocol gauges, waves on / off, 3.0 and 2.1, by water body (2026-12-22, seconds).

3.0 waves-on ran on bed 2012b, waves-off here is run 3 (2012c); the waves-off runs on the two beds score alike (0.292 / 0.295, all keys).
"no spike" = the rain-off twin, which lacks the hour-48 wave spike (so rain-fed creeks differ too, e.g. Frederica).
"""
import re

import numpy as np
import pandas as pd

from nj_sfincs.validate import protocol as p26


def rows(d, want):
    t = pd.read_csv(f"experiments/{d}/metrics.csv", index_col=0)
    return t.iloc[[k for k, i in enumerate(t.index) if want(str(i))][-1]]


X = "nj2w_bed2012_final"
C = {
    "3.0 off": rows("nj3r_bed2012c", lambda i: i.startswith("p4-nowaves")),
    "3.0 on": rows("nj3r_bed2012b", lambda i: i.startswith("p4-premier+river")),
    "3.0 no spike": rows("nj3r_bed2012b", lambda i: "rain-off" in i),
    "2.1 off": rows(X, lambda i: i.startswith("p4-nowaves") and "era5" not in i),
    "2.1 on": rows(X, lambda i: i == "p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"),
}
DE = "burlington|noaa_cape_may|delaware_city|lewes|marcus|newbold|philadel|reedy|ship_john|bivalve|greenwich|christina|murderkill|sluice"
NY = "battery|bergen|keansburg|south_amboy|arthur|great_kills|narrows|newark"
g = p26.gauges()
T = pd.DataFrame({k: [float(v.get(e, np.nan)) for e in g["error_key"]] for k, v in C.items()}, index=g["name"])
T["water"] = ["Delaware" if re.search(DE, n) else "NY harbor" if re.search(NY, n) else "NJ coast + bays" for n in T.index]
pd.set_option("display.width", 200)
print(T.sort_values("water").round(2).to_string())
for n, q in [*T.groupby("water"), ("ALL", T)]:
    print(f"{n:16s} n {len(q):2d}  " + "  ".join(f"{k} {np.sqrt((q[k] ** 2).mean()):.3f} ({q[k].mean():+.2f})" for k in C))
