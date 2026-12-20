#!/usr/bin/env python3
"""Public inputs of the rule-built Model 3.0 beds (Step 2, S0) that are NOT on disk yet.

    python scripts/download_bed_sources_nj3r.py list            # query the services, write the URL lists
    python scripts/download_bed_sources_nj3r.py fetch [--only ned19,lidar1m,...]

``list`` is light (a few hundred service requests) and writes, per source, ``lists/<source>.tsv``
(url, local name, bytes if the service says, the field the selection used) plus a summary.
``fetch`` downloads every listed file not yet present (curl, resumable, three tries), then
writes ``receipts/<source>.md5`` (md5 of every file in the source dir) — the receipt the
bed-rule recipe pins. Neither step deletes anything.

Destination: ``/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/raw/<source>/``.

Sources (``logs/bed_rules_2026-12-20/README.md`` S0; plan 12-20):
  ned19      USGS NED 1/9" project DEMs flown no later than 2012 meeting the nj3r computed area
             (R2, the 2012 bed's land: user DECISION 2026-12-14)
  lidar1m    USGS 3DEP 1 m DEM tiles of projects flown 2013 or later meeting the computed area,
             not already in modern_2026/raw/usgs_3dep_1m (R2, the 2026 bed's inland gap: user 12-20)
  ehydro     USACE eHydro surveys the R3 date rule selects for EITHER bed (per channel area: the
             newest survey on or before D, else the nearest after D) that are not on disk
  enc        NOAA ENC cells for NJ, NY, DE, PA (R3 charted depth areas / dredged areas)
  cudem19    the two NOAA CUDEM 1/9" tiles meeting the nj3r region that the base VRTs lack (R1;
             Chesapeake side, lon -76.0; found by comparing the NCEI urllist8483 index, 12-20)
  geoid      GEOID03 / GEOID09 / GEOID12B grids (PROJ CDN) for the per-project geoid shift (R2)
  nbi        FHWA NBI 2025, Maryland (R7; NJ / NY / PA / DE are on disk)
  nid        USACE NID dams on the nj3r box (S4 gauge-path check)
  nld        USACE NLD layers 6, 10, 11, 12, 15, 16 on the nj3r box (Step 3 structures)
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEST = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r")
RAW = DEST / "raw"
LISTS = DEST / "lists"
RECEIPTS = DEST / "receipts"
REGION = REPO / "data/nj3r_design/region_nj3r.geojson"
MODERN_RAW = Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026/raw")
EHYDRO_INDEX = Path(
    "/scratch/tpj8/nj_bight_sfincs_data/modern_2026/downloads/usace_ehydro_surveys/"
    "ehydro_cenan_cenap_domain_0.geojson"
)
#: every local directory that already holds eHydro survey zips (matched by survey id)
EHYDRO_LOCAL = [
    MODERN_RAW / "ehydro_latest",
    REPO / "data/elevation/ehydro/raw",
    REPO / "data/elevation/ehydro/raw_south",
    Path("/scratch/tpj8/nj_bight_sfincs_data/ehydro_missing_2026-11-05"),
]
BED_DATES = {"2012": dt.date(2012, 10, 29), "2026": dt.date(2026, 12, 31)}

TNM = "https://tnmaccess.nationalmap.gov/api/v1/products"
DS_1M = "Digital Elevation Model (DEM) 1 meter"
DS_NED19 = "National Elevation Dataset (NED) 1/9 arc-second"
ENC_STATES = ("NJ", "NY", "DE", "PA")
CUDEM19_EXTRA = tuple(
    f"https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/dem/NCEI_ninth_Topobathy_2014_8483/chesapeake_bay/{t}"
    for t in ("ncei19_n39x50_w076x00_2019v1.tif", "ncei19_n39x75_w076x00_2019v1.tif")
)
GEOIDS = ("us_noaa_geoid03_conus.tif", "us_noaa_geoid09_conus.tif", "us_noaa_g2012bu0.tif")
NID = "https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/NID_v1/FeatureServer/0"
NLD = "https://geospatial.sec.usace.army.mil/dls/rest/services/NLD/Public/FeatureServer"
NLD_LAYERS = {6: "pipe_gates", 10: "closures", 11: "embankments", 12: "floodwalls",
              15: "system_routes", 16: "leveed_areas"}  # fmt: skip


def region():
    import shapely.geometry as sg  # noqa: PLC0415

    g = json.loads(REGION.read_text())
    return sg.shape(g["features"][0]["geometry"])


def get(url: str, tries: int = 5) -> bytes:
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if k == tries - 1:
                raise
            print(f"   retry {k}: {e}", flush=True)
            time.sleep(5 * (k + 1))
    raise RuntimeError("unreachable")


def tnm_items(dataset: str, bbox) -> list[dict]:
    out, off = [], 0
    while True:
        q = {"datasets": dataset, "bbox": ",".join(f"{v:.4f}" for v in bbox),
             "max": 500, "offset": off, "outputFormat": "JSON"}  # fmt: skip
        d = json.loads(get(f"{TNM}?" + urllib.parse.urlencode(q)))
        items = d.get("items", [])
        out += items
        off += len(items)
        if not items or off >= int(d.get("total", 0)):
            return out


def project_year(title: str) -> int | None:
    """Flight year from a TNM title: the last 4-digit 19xx/20xx token (B18 / B23 work-unit
    suffixes are not years). None when the title carries none."""
    ys = re.findall(r"(?<!\d)(19\d\d|20\d\d)(?!\d)", title)
    return int(ys[-1]) if ys else None


def item_box(it):
    import shapely.geometry as sg  # noqa: PLC0415

    b = it.get("boundingBox") or {}
    return sg.box(b["minX"], b["minY"], b["maxX"], b["maxY"])


def write_tsv(name: str, rows: list[tuple]) -> None:
    LISTS.mkdir(parents=True, exist_ok=True)
    p = LISTS / f"{name}.tsv"
    with p.open("w") as fh:
        fh.write("url\tlocal\tbytes\tnote\n")
        for r in rows:
            fh.write("\t".join(str(v) for v in r) + "\n")
    gb = sum(int(r[2]) for r in rows if str(r[2]).isdigit()) / 1e9
    print(f"  {name}: {len(rows)} files, {gb:.1f} GB listed -> {p}", flush=True)


def list_tnm(name: str, dataset: str, keep, reg) -> None:
    items = tnm_items(dataset, reg.bounds)
    rows = []
    for it in items:
        url = it["downloadURL"]
        yr = project_year(it["title"])
        if not keep(yr, url) or not item_box(it).intersects(reg):
            continue
        rows.append((url, Path(urllib.parse.urlparse(url).path).name, it.get("sizeInBytes", ""),
                     f"year={yr}; {it['title']}"))  # fmt: skip
    rows.sort()
    write_tsv(name, rows)


def ehydro_selection() -> list[dict]:
    """Per channel area and bed date: the newest survey on or before D, else the nearest after."""
    feats = json.loads(EHYDRO_INDEX.read_text())["features"]
    by: dict[str, list[dict]] = {}
    for f in feats:
        p = f["properties"]
        p["_date"] = dt.datetime.fromtimestamp(p["surveydatestart"] / 1000, dt.UTC).date()
        by.setdefault(p["channelareaidfk"], []).append(p)
    sel = {}
    for bed, d in BED_DATES.items():
        for ca, ps in by.items():
            before = [p for p in ps if p["_date"] <= d]
            if before:
                p = max(before, key=lambda p: p["_date"])
            else:
                p = min(ps, key=lambda p: abs((p["_date"] - d).days))
            sel.setdefault(p["surveyjobidpk"], dict(p, beds=[]))["beds"].append(bed)
    return list(sel.values())


def ehydro_local_ids() -> set[str]:
    have = set()
    for d in EHYDRO_LOCAL:
        for z in d.glob("*.[Zz][Ii][Pp]"):
            m = re.search(r"([A-Z]{2}_\d{2}_[A-Z0-9]{3}_\d{8})", z.name)
            if m:
                have.add(m.group(1))
    return have


def cmd_list(args) -> None:
    reg = region()
    print(f"nj3r computed area bounds {[round(v, 3) for v in reg.bounds]}", flush=True)
    LISTS.mkdir(parents=True, exist_ok=True)
    want = set(args.only.split(",")) if args.only else None

    def on(n):
        return want is None or n in want

    if on("ned19"):
        list_tnm("ned19", DS_NED19, lambda yr, url: yr is not None and yr <= 2012, reg)
    if on("lidar1m"):
        have = {p.name for p in (MODERN_RAW / "usgs_3dep_1m").glob("*.tif")}
        list_tnm("lidar1m", DS_1M,
                 lambda yr, url: yr is not None and yr >= 2013 and Path(url).name not in have, reg)  # fmt: skip
    if on("ehydro"):
        have = ehydro_local_ids()
        rows = []
        for p in ehydro_selection():
            core = re.search(r"([A-Z]{2}_\d{2}_[A-Z0-9]{3}_\d{8})", p["surveyjobidpk"])
            if core and core.group(1) in have:
                continue
            url = p["sourcedatalocation"]
            rows.append((url, Path(urllib.parse.urlparse(url).path).name, "",
                         f"date={p['_date']}; beds={'+'.join(p['beds'])}; {p['channelareaidfk']}"))  # fmt: skip
        write_tsv("ehydro", sorted(rows))
    if on("enc"):
        write_tsv("enc", [(f"https://charts.noaa.gov/ENCs/{s}_ENCs.zip", f"{s}_ENCs.zip", "", s)
                          for s in ENC_STATES])  # fmt: skip
    if on("cudem19"):
        write_tsv("cudem19", [(u, u.rsplit("/", 1)[1], "", "CUDEM 1/9 meeting nj3r, not in the base VRTs")
                              for u in CUDEM19_EXTRA])  # fmt: skip
    if on("geoid"):
        write_tsv("geoid", [(f"https://cdn.proj.org/{g}", g, "", "PROJ CDN") for g in GEOIDS])
    if on("nbi"):
        write_tsv("nbi", [("https://www.fhwa.dot.gov/bridge/nbi/2025/delimited/MD25.txt",
                           "MD25.txt", "", "NBI 2025 Maryland")])  # fmt: skip
    print(f"lists in {LISTS}; NID / NLD are service queries, done by fetch", flush=True)


def query_features(base: str, box, page: int = 1000, extra: dict | None = None) -> list:
    feats, off = [], 0
    while True:
        q = {"where": "1=1", "geometry": ",".join(map(str, box)),
             "geometryType": "esriGeometryEnvelope", "inSR": 4326,
             "spatialRel": "esriSpatialRelIntersects", "outFields": "*", "outSR": 4326,
             "f": "geojson", "resultOffset": off, "resultRecordCount": page}  # fmt: skip
        if extra:
            q.update(extra)
        d = json.loads(get(f"{base}/query?" + urllib.parse.urlencode(q)))
        got = d.get("features", [])
        feats += got
        more = d.get("exceededTransferLimit") or d.get("properties", {}).get("exceededTransferLimit")
        if not got or (len(got) < page and not more):
            return feats
        off += len(got)


def md5(p: Path) -> str:
    h = hashlib.md5()
    with p.open("rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def receipt(name: str) -> None:
    RECEIPTS.mkdir(parents=True, exist_ok=True)
    d = RAW / name
    files = sorted(p for p in d.rglob("*") if p.is_file() and not p.name.endswith(".part"))
    stamp = dt.datetime.now().isoformat(timespec="seconds")
    lines = [f"# {name}: {len(files)} files, md5 written {stamp}"]
    lines += [f"{md5(p)}  {p.relative_to(d)}" for p in files]
    (RECEIPTS / f"{name}.md5").write_text("\n".join(lines) + "\n")
    print(f"  receipt {name}: {len(files)} files", flush=True)


def size_ok(f: Path, listed: int) -> bool:
    """The TNM API's sizeInBytes can be off by a few bytes (12 on the NED zips, 2026-12-20): accept 0.1 %."""
    return abs(f.stat().st_size - listed) <= max(4096, listed // 1000)


def zip_bad(f: Path) -> str | None:
    """A zip must open and list its members (the central directory sits at the END, so truncation shows)."""
    if not f.name.lower().removesuffix(".part").endswith(".zip"):
        return None
    import zipfile

    try:
        with zipfile.ZipFile(f) as z:
            return None if z.namelist() else "empty zip"
    except zipfile.BadZipFile as e:
        return f"bad zip: {e}"


def fetch_list(name: str) -> None:
    lst = LISTS / f"{name}.tsv"
    if not lst.exists():
        raise SystemExit(f"{lst} missing: run `list` first")
    d = RAW / name
    d.mkdir(parents=True, exist_ok=True)
    rows = [ln.split("\t") for ln in lst.read_text().splitlines()[1:] if ln.strip()]
    bad = []
    for i, (url, local, size, _note) in enumerate(rows, 1):
        out = d / local
        if out.exists() and (not size.isdigit() or size_ok(out, int(size))):
            continue
        part = out.with_suffix(out.suffix + ".part")
        rc = 0
        if not (part.exists() and size.isdigit() and size_ok(part, int(size))):
            rc = subprocess.run(["curl", "-sSfL", "--retry", "3", "--retry-delay", "10", "-C", "-",
                                 "-o", str(part), url], check=False).returncode  # fmt: skip
        why = ("curl rc %d" % rc if rc else None) or (
            "size %d vs listed %s" % (part.stat().st_size, size) if size.isdigit() and not size_ok(part, int(size))
            else None) or zip_bad(part)  # fmt: skip
        if why:
            bad.append(url)
            print(f"  [{i}/{len(rows)}] FAILED {local}: {why}", flush=True)
            continue
        part.rename(out)
        print(f"  [{i}/{len(rows)}] {local} {out.stat().st_size / 1e6:.0f} MB", flush=True)
    if bad:
        (LISTS / f"{name}.failed.txt").write_text("\n".join(bad) + "\n")
        print(f"  {name}: {len(bad)} FAILED (listed in {name}.failed.txt)", flush=True)
    receipt(name)


def fetch_services(name: str) -> None:
    import shapely  # noqa: PLC0415

    box = tuple(round(v, 4) for v in shapely.buffer(region(), 0.02).bounds)
    d = RAW / name
    d.mkdir(parents=True, exist_ok=True)
    if name == "nid":
        f = query_features(NID, box)
        (d / "nid_dams_nj3r.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": f}))
        print(f"  nid: {len(f)} dams on {box}", flush=True)
    else:
        for lyr, nm in NLD_LAYERS.items():
            f = query_features(f"{NLD}/{lyr}", box, page=500, extra={"returnZ": "true"})
            (d / f"nld_{lyr}_{nm}.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": f}))
            print(f"  nld layer {lyr} {nm}: {len(f)}", flush=True)
    (d / "QUERY.txt").write_text(f"box {box}\nqueried {dt.datetime.now().isoformat(timespec='seconds')}\n")
    receipt(name)


def cmd_fetch(args) -> None:
    names = args.only.split(",") if args.only else [
        "geoid", "cudem19", "nbi", "nid", "nld", "enc", "ehydro", "ned19", "lidar1m"]  # fmt: skip
    for n in names:
        print(f"== {n}", flush=True)
        if n in ("nid", "nld"):
            fetch_services(n)
        else:
            fetch_list(n)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("list", "fetch"))
    ap.add_argument("--only", help="comma list of sources")
    args = ap.parse_args()
    {"list": cmd_list, "fetch": cmd_fetch}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
