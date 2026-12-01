"""Hourly wind frames for the v2 site's animated wind layer (leaflet-velocity).

    python scripts/site_wind_frames.py            (light: reads one 214 MB file; the vscode node is fine)

Source: the wind the Sandy 2012-bed run READ, ``sfincs_netamuv.nc`` of the 2.0.1 premier (NACCS save-point winds
blended into ERA5, 500 m EPSG:32618, 30 min). The file is written in the ENGINE's corner convention (CLAUDE.md §5):
coordinates go through ``nj_sfincs.meteo_grid`` (``centres_from_engine_coords`` on a marked file), never the raw
x / y values, or the field lands ~250 m (half a 500 m cell) off.

Output (``/scratch/tpj8/site_v2_work/wind/``): ``wind_000.json`` .. ``wind_072.json``, one per hour 28 Oct 00:00 ->
31 Oct 00:00 UTC (the flood frames' times), each the two-record grib2json layout leaflet-velocity reads (U record =
parameterCategory 2 / parameterNumber 2, V = 2 / 3; rows north -> south, columns west -> east), values in m/s
rounded to 0.1. ``manifest.json`` lists times, files, grid, max speed and bytes; it carries NO paths or run names
(it may be published). Provenance (source path, attributes) goes to ``logs/site_v2_2026-12-01/anim_check/``.

Grid: regular lon/lat, STEP degrees, edges on multiples of STEP (two decimals) inside the meteo grid's footprint;
bilinear from the true centres. Edges with <= 2 decimals and values with 1 decimal keep the site's leak check
(coordinate-like numbers with >= 3 decimals) quiet.

Check: ``--check`` draws quiver maps for 29 Oct 18:00 and 30 Oct 00:00 UTC into the anim_check folder.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from pyproj import Transformer
from scipy.interpolate import RegularGridInterpolator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nj_sfincs import meteo_grid  # noqa: E402

RUN = (
    ROOT
    / "experiments/nj2w_bed2012/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
)
SRC = RUN / "sfincs_netamuv.nc"
OUT = Path("/scratch/tpj8/site_v2_work/wind")
CHECK = ROOT / "logs/site_v2_2026-12-01/anim_check"
CENSUS = ROOT / "logs/power_exposure_v11_2026-11-09/census/cb_2023_us_state_500k.zip"
T0, T1 = pd.Timestamp("2012-10-28 00:00"), pd.Timestamp("2012-10-31 00:00")
STEP = 0.04  # degrees


def load():
    ds = xr.open_dataset(SRC)
    assert meteo_grid.ORIGIN_ATTR in ds.attrs, (
        "unmarked meteo file: check its corner convention"
    )
    xc, yc = meteo_grid.true_centres(ds)
    times = pd.to_datetime(ds["time"].values)
    want = pd.date_range(T0, T1, freq="1h")
    missing = want.difference(times)
    assert missing.empty, f"wind file lacks hours {list(missing)}"
    sel = ds.sel(time=want)
    u = sel["eastward_wind"].values.astype("f8")
    v = sel["northward_wind"].values.astype("f8")
    crs = ds["spatial_ref"].attrs.get("crs_wkt") or "EPSG:32618"
    attrs = dict(ds.attrs)
    ds.close()
    return xc, yc, want, u, v, crs, attrs


def target_grid(xc, yc, crs):
    """Regular lon/lat grid (edges on STEP multiples) inside the UTM grid's footprint."""
    to_ll = Transformer.from_crs(crs, 4326, always_xy=True)
    xs = np.r_[
        np.full(50, xc.min()),
        np.full(50, xc.max()),
        np.linspace(xc.min(), xc.max(), 50),
        np.linspace(xc.min(), xc.max(), 50),
    ]
    ys = np.r_[
        np.linspace(yc.min(), yc.max(), 50),
        np.linspace(yc.min(), yc.max(), 50),
        np.full(50, yc.min()),
        np.full(50, yc.max()),
    ]
    lo, la = to_ll.transform(xs, ys)
    lo, la = np.asarray(lo), np.asarray(la)
    # inner rectangle: west = max of the west edge, etc.
    west = np.ceil(lo[:50].max() / STEP) * STEP
    east = np.floor(lo[50:100].min() / STEP) * STEP
    south = np.ceil(la[100:150].max() / STEP) * STEP
    north = np.floor(la[150:].min() / STEP) * STEP
    lons = np.round(np.arange(west, east + STEP / 2, STEP), 2)
    lats = np.round(np.arange(north, south - STEP / 2, -STEP), 2)  # north -> south
    return lons, lats


def regrid(xc, yc, u, v, lons, lats, crs):
    to_utm = Transformer.from_crs(4326, crs, always_xy=True)
    LO, LA = np.meshgrid(lons, lats)
    X, Y = to_utm.transform(LO, LA)
    # RegularGridInterpolator needs ascending axes
    ox = np.argsort(xc)
    oy = np.argsort(yc)
    pts = np.c_[np.asarray(Y).ravel(), np.asarray(X).ravel()]
    U, V = [], []
    for k in range(u.shape[0]):
        fu = RegularGridInterpolator(
            (yc[oy], xc[ox]), u[k][oy][:, ox], bounds_error=True
        )
        fv = RegularGridInterpolator(
            (yc[oy], xc[ox]), v[k][oy][:, ox], bounds_error=True
        )
        U.append(fu(pts).reshape(LO.shape))
        V.append(fv(pts).reshape(LO.shape))
    return np.array(U), np.array(V)


def records(Uk, Vk, lons, lats, t):
    hdr = {
        "parameterCategory": 2,
        "nx": len(lons),
        "ny": len(lats),
        "lo1": float(lons[0]),
        "la1": float(lats[0]),
        "lo2": float(lons[-1]),
        "la2": float(lats[-1]),
        "dx": STEP,
        "dy": STEP,
        "refTime": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "forecastTime": 0,
    }

    def vals(a):
        return [
            round(float(x), 1) for x in a.ravel()
        ]  # rows north -> south, west -> east

    return [
        {
            "header": {
                **hdr,
                "parameterNumber": 2,
                "parameterNumberName": "eastward_wind",
                "parameterUnit": "m.s-1",
            },
            "data": vals(Uk),
        },
        {
            "header": {
                **hdr,
                "parameterNumber": 3,
                "parameterNumberName": "northward_wind",
                "parameterUnit": "m.s-1",
            },
            "data": vals(Vk),
        },
    ]


def quiver(U, V, lons, lats, times, when):
    import geopandas as gpd
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    st = gpd.read_file(f"zip://{CENSUS}").to_crs(4326)
    st = st[st.STUSPS.isin(["NJ", "NY", "PA", "DE", "MD", "CT"])]
    out = []
    for w in when:
        k = list(times).index(pd.Timestamp(w))
        sp = np.hypot(U[k], V[k])
        fig, ax = plt.subplots(figsize=(8, 9))
        pc = ax.pcolormesh(
            lons, lats, sp, cmap="viridis", vmin=0, vmax=35, shading="nearest"
        )
        st.boundary.plot(ax=ax, color="w", lw=0.6)
        s = 3
        ax.quiver(
            lons[::s],
            lats[::s],
            U[k][::s, ::s],
            V[k][::s, ::s],
            color="k",
            scale=700,
            width=0.0025,
        )
        ax.set_xlim(lons[0], lons[-1])
        ax.set_ylim(lats[-1], lats[0])
        ax.set_aspect(1 / np.cos(np.deg2rad(lats.mean())))
        fig.colorbar(pc, ax=ax, shrink=0.7, label="10 m wind speed (m/s)")
        ax.set_title(
            f"Site wind frame {pd.Timestamp(w):%d %b %H:%M} UTC (max {sp.max():.1f} m/s)"
        )
        p = CHECK / f"wind_quiver_{pd.Timestamp(w):%m%d_%H%M}.png"
        fig.savefig(p, dpi=110, bbox_inches="tight")
        plt.close(fig)
        out.append(p)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--check", action="store_true", help="also draw the quiver sanity maps"
    )
    a = ap.parse_args(argv)
    xc, yc, times, u, v, crs, attrs = load()
    lons, lats = target_grid(xc, yc, crs)
    U, V = regrid(xc, yc, u, v, lons, lats, crs)
    OUT.mkdir(parents=True, exist_ok=True)
    CHECK.mkdir(parents=True, exist_ok=True)
    files, total = [], 0
    for k, t in enumerate(times):
        p = OUT / f"wind_{k:03d}.json"
        p.write_text(
            json.dumps(records(U[k], V[k], lons, lats, t), separators=(",", ":"))
        )
        files.append(p.name)
        total += p.stat().st_size
    sp = np.hypot(U, V)
    kmax = int(np.unravel_index(sp.argmax(), sp.shape)[0])
    man = {
        "what": "hourly 10 m wind the Sandy (2012 bed) run read: NACCS winds blended into ERA5",
        "format": "leaflet-velocity / grib2json two-record JSON per frame (U, V; m/s, 0.1 m/s)",
        "times_utc": [t.strftime("%Y-%m-%dT%H:%MZ") for t in times],
        "files": files,
        "grid": {
            "lo1": float(lons[0]),
            "la1": float(lats[0]),
            "lo2": float(lons[-1]),
            "la2": float(lats[-1]),
            "dx": STEP,
            "dy": STEP,
            "nx": len(lons),
            "ny": len(lats),
        },
        "max_speed_ms": round(float(sp.max()), 1),
        "max_speed_time_utc": times[kmax].strftime("%Y-%m-%dT%H:%MZ"),
        "total_bytes": total,
    }
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1))
    prov = {
        "source": str(SRC.relative_to(ROOT)),
        "source_attrs": attrs,
        "crs": "EPSG:32618",
        "grid_origin": "true centres via nj_sfincs.meteo_grid.true_centres",
    }
    (CHECK / "wind_provenance.json").write_text(json.dumps(prov, indent=1))
    print(
        f"wrote {len(files)} frames, {total / 1e6:.2f} MB, grid {len(lons)} x {len(lats)} at {STEP} deg; max {man['max_speed_ms']} m/s at {man['max_speed_time_utc']}"
    )
    if a.check:
        for p in quiver(
            U, V, lons, lats, times, ["2012-10-29 18:00", "2012-10-30 00:00"]
        ):
            print("check:", p)


if __name__ == "__main__":
    main()
