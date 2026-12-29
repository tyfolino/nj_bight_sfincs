"""Save one run's per-mark residuals (median, 50 m; the published estimator). NJ_DOMAIN=nj30_bed2012 python resid.py RUN_DIR OUT.csv"""
import sys; sys.path.insert(0, "scripts")
import nj_sfincs  # noqa: F401
import geopandas as gpd, pandas as pd
from pathlib import Path
import paired_hwm_bootstrap as P
from nj_sfincs import domain
from nj_sfincs.validate.metrics import _clip_to_region
s, r = P.residuals(Path(sys.argv[1]), "median", 50.0); h = _clip_to_region(gpd.read_file(str(domain.active().hwm_geojson)))
pd.DataFrame({"hwm_id": h["hwm_id"].values, "scored": s, "resid": r}).to_csv(sys.argv[2], index=False)
