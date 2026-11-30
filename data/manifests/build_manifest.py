#!/usr/bin/env python
"""Checksum manifests of the files a bed, a template, a run or the engine READ (2026-11-30).

WHY (paper audit A1 A3, A3 F4): a catalog key in ``provenance.txt`` can be re-pointed, most inputs sit on
purgeable scratch, and the fingerprint covers ``z`` + ``mask`` only. A manifest pins every file by path, size,
mtime, md5 and sha256, VRT members included, so a deposit or a desktop copy can be checked against it.

WHAT IT RESOLVES
  * catalog keys through ``data/data_catalog.yml`` (relative ``uri`` = relative to data/, as hydromt does);
  * every ``.vrt`` recursively: ``<SourceFilename relativeToVRT="1">`` is joined to the VRT's directory AS
    GIVEN and then resolved component by component (``os.path.realpath``), which is how the kernel resolves
    ``..`` through a symlinked dir (CLAUDE.md §5: ``elevation_v3/cudem_nj_v3.vrt`` -> ``../elevation/…``);
  * GDAL sidecars that change what is read (``.aux.xml``, ``.ovr``, ``.msk``) when present;
  * directories recursively (symlinks followed, loops refused).
Nothing is skipped silently: a missing / unreadable / broken entry is a row with ``status`` != ``ok``.

OUTPUT  ``data/manifests/<name>.tsv`` (tab-separated, header row; ``md5`` column is ``md5sum -c``-able after
``cut -f1,<path col>``) + ``<name>.summary.txt``. Hashes are cached in ``data/manifests/.hashcache.tsv`` keyed on
(device:inode, size, mtime_ns), so a re-run for a new recipe (final3) only hashes new or changed files.

USAGE (heavy: run on a compute node, e.g. ``srun --jobid=<holder> --overlap -n 1 -c 8 --mem=8G nice -n 19 …``)
  python data/manifests/build_manifest.py recipe <provenance.txt> --name bed_nj2_2012_final2 \\
      [--key cn_v4 ...] [--path <file|dir> ...] [--tree <built table dir>] [-j 8]
  python data/manifests/build_manifest.py paths --name frozen_mesh_nj2 data/frozen_mesh_nj2 [-j 8]
  python data/manifests/build_manifest.py recipe … --list-only        # resolve, do not hash (fast)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = Path(__file__).resolve().parent
CACHE = OUT / ".hashcache.tsv"
SIDECARS = (".aux.xml", ".ovr", ".msk")
COLS = ["md5", "sha256", "size", "mtime", "role", "ref", "path", "realpath", "status"]


def load_catalog():
    import yaml

    return yaml.safe_load((DATA / "data_catalog.yml").read_text())


def catalog_path(cat, key):
    e = cat.get(key)
    if not isinstance(e, dict):
        return None
    p = e.get("uri") or e.get("path")
    if p is None:
        return None
    return Path(p) if os.path.isabs(p) else DATA / p


def vrt_members(vrt: Path):
    """Member files of a VRT, as the path GDAL opens (dir-as-given + relative), not normalised."""
    out = []
    try:
        tree = ET.parse(vrt)
    except Exception as exc:  # noqa: BLE001
        return None, f"vrt-parse-error:{exc}"
    for el in tree.iter("SourceFilename"):
        s = (el.text or "").strip()
        if not s:
            continue
        rel = el.get("relativeToVRT", "0") == "1"
        if s.startswith("/vsi"):
            m = re.match(r"/vsi\w+/(.*)", s)
            s = m.group(1) if m else s
        out.append(
            Path(os.path.dirname(str(vrt)), s)
            if rel and not os.path.isabs(s)
            else Path(s)
        )
    # de-duplicate in order
    seen, uniq = set(), []
    for p in out:
        if str(p) not in seen:
            seen.add(str(p))
            uniq.append(p)
    return uniq, None


def expand(path: Path, role: str, ref: str, rows: list, seen_real: set, stack=()):
    """Append (role, ref, path) rows for a file / dir / vrt, recursively."""
    p = Path(path)
    if not os.path.lexists(p):
        rows.append(
            dict(role=role, ref=ref, path=str(p), realpath="", status="MISSING")
        )
        return
    real = os.path.realpath(p)
    if not os.path.exists(real):
        rows.append(
            dict(role=role, ref=ref, path=str(p), realpath=real, status="BROKEN_LINK")
        )
        return
    if os.path.isdir(real):
        if real in stack:
            rows.append(
                dict(
                    role=role,
                    ref=ref,
                    path=str(p),
                    realpath=real,
                    status="SYMLINK_LOOP",
                )
            )
            return
        try:
            names = sorted(os.listdir(real))
        except OSError as exc:
            rows.append(
                dict(
                    role=role,
                    ref=ref,
                    path=str(p),
                    realpath=real,
                    status=f"UNREADABLE_DIR:{exc.errno}",
                )
            )
            return
        for n in names:
            expand(p / n, role, ref, rows, seen_real, stack + (real,))
        return
    key = (real, role)
    if key in seen_real:
        return
    seen_real.add(key)
    rows.append(dict(role=role, ref=ref, path=str(p), realpath=real, status="ok"))
    for sc in SIDECARS:
        q = Path(str(p) + sc)
        if os.path.exists(q):
            expand(q, role, ref + "+sidecar", rows, seen_real, stack)
    if real.lower().endswith(".vrt"):
        members, err = vrt_members(p)
        if err:
            rows[-1]["status"] = err
            return
        for m in members:
            expand(m, role, ref + "|vrt", rows, seen_real, stack)


def _hash(real: str):
    h5, h256 = hashlib.md5(), hashlib.sha256()
    try:
        with open(real, "rb", buffering=0) as f:
            while True:
                b = f.read(16 << 20)
                if not b:
                    break
                h5.update(b)
                h256.update(b)
    except OSError as exc:
        return real, None, None, f"UNREADABLE:{exc.errno}"
    return real, h5.hexdigest(), h256.hexdigest(), "ok"


def load_cache():
    c = {}
    if CACHE.exists():
        for line in CACHE.read_text().splitlines():
            parts = line.split("\t")
            if len(parts) >= 5:
                c[(parts[0], parts[1], parts[2])] = (parts[3], parts[4])
    return c


def append_cache(entries):
    with open(CACHE, "a") as f:
        for devino, size, mns, m5, s256, real in entries:
            f.write(f"{devino}\t{size}\t{mns}\t{m5}\t{s256}\t{real}\n")


def hash_rows(rows, jobs):
    cache = load_cache()
    todo = {}
    for r in rows:
        if r["status"] != "ok":
            r.update(md5="-", sha256="-", size="-", mtime="-")
            continue
        try:
            st = os.stat(r["realpath"])
        except OSError as exc:
            r.update(
                md5="-",
                sha256="-",
                size="-",
                mtime="-",
                status=f"UNREADABLE:{exc.errno}",
            )
            continue
        if not stat.S_ISREG(st.st_mode):
            r.update(
                md5="-",
                sha256="-",
                size=str(st.st_size),
                mtime="-",
                status="NOT_A_FILE",
            )
            continue
        r["size"] = str(st.st_size)
        r["mtime"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(st.st_mtime))
        # keyed on the INODE: a hard link (templates <-> runs <-> bed tables) is hashed once
        r["_k"] = (f"{st.st_dev}:{st.st_ino}", str(st.st_size), str(st.st_mtime_ns))
        r["_ino"] = (st.st_dev, st.st_ino)
        if r["_k"] not in cache:
            todo.setdefault(r["_ino"], r["realpath"])
    print(f"hashing {len(todo)} files not in cache ({len(rows)} rows)", flush=True)
    done, new = {}, []
    if todo:
        t0, nbytes = time.time(), 0
        with ProcessPoolExecutor(max_workers=jobs) as ex:
            for i, (real, m5, s256, status) in enumerate(
                ex.map(_hash, todo.values(), chunksize=1)
            ):
                done[real] = (m5, s256, status)
                if status == "ok":
                    st = os.stat(real)
                    nbytes += st.st_size
                    new.append(
                        (
                            f"{st.st_dev}:{st.st_ino}",
                            str(st.st_size),
                            str(st.st_mtime_ns),
                            m5,
                            s256,
                            real,
                        )
                    )
                    if len(new) >= 50:
                        append_cache(new)
                        new = []
                if (i + 1) % 200 == 0:
                    dt = time.time() - t0
                    print(
                        f"  {i + 1}/{len(todo)}  {nbytes / 1e9:.1f} GB  {nbytes / 1e6 / max(dt, 1):.0f} MB/s",
                        flush=True,
                    )
        append_cache(new)
    cache = load_cache()
    ino_hash = {}
    for r in rows:
        if "_k" not in r:
            continue
        if r["_k"] in cache:
            r["md5"], r["sha256"] = cache[r["_k"]]
            ino_hash[r["_ino"]] = cache[r["_k"]]
        elif r["realpath"] in done and done[r["realpath"]][2] != "ok":
            r.update(md5="-", sha256="-", status=done[r["realpath"]][2])
        elif r["_ino"] in ino_hash:  # hard link of a file hashed under another name
            r["md5"], r["sha256"] = ino_hash[r["_ino"]]
        else:
            r.update(md5="-", sha256="-", status="CHANGED_DURING_HASH")
    return rows


def write(name, rows, header_lines):
    tsv = OUT / f"{name}.tsv"
    tmp = tsv.with_suffix(".tsv.partial")
    with open(tmp, "w") as f:
        for h in header_lines:
            f.write(f"# {h}\n")
        f.write("\t".join(COLS) + "\n")
        for r in rows:
            f.write("\t".join(str(r.get(c, "-")) for c in COLS) + "\n")
    tmp.replace(tsv)
    ok = [r for r in rows if r["status"] == "ok"]
    bad = [r for r in rows if r["status"] != "ok"]
    uniq = {}
    for r in ok:
        uniq.setdefault(r["realpath"], int(r["size"]))
    by_role = {}
    for r in ok:
        by_role.setdefault(r["role"], [0, 0])
        by_role[r["role"]][0] += 1
        by_role[r["role"]][1] += int(r["size"])
    on_scratch = sum(s for p, s in uniq.items() if p.startswith("/scratch/"))
    lines = [
        f"manifest {name}  written {time.strftime('%Y-%m-%dT%H:%M:%S')}",
        *header_lines,
        f"rows {len(rows)}  ok {len(ok)}  not-ok {len(bad)}",
        f"unique files (by realpath) {len(uniq)}  bytes {sum(uniq.values()):,} ({sum(uniq.values()) / 1e9:.2f} GB)",
        f"  of which on /scratch {on_scratch:,} ({on_scratch / 1e9:.2f} GB)",
        "by role (rows, bytes incl. duplicates across roles):",
        *[
            f"  {k:16s} {v[0]:6d}  {v[1] / 1e9:9.2f} GB"
            for k, v in sorted(by_role.items())
        ],
    ]
    if bad:
        lines.append("NOT OK:")
        lines += [f"  {r['status']}\t{r['role']}\t{r['ref']}\t{r['path']}" for r in bad]
    (OUT / f"{name}.summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("mode", choices=["recipe", "paths"])
    ap.add_argument(
        "source", nargs="*", help="recipe: one provenance.txt; paths: files / dirs"
    )
    ap.add_argument("--name", required=True)
    ap.add_argument(
        "--key",
        action="append",
        default=[],
        help="extra catalog key (role 'extra_key')",
    )
    ap.add_argument(
        "--path", action="append", default=[], help="extra file/dir, ROLE=PATH or PATH"
    )
    ap.add_argument(
        "--tree", action="append", default=[], help="built output dir (role 'built')"
    )
    ap.add_argument("--role", default="file", help="role for `paths` mode sources")
    ap.add_argument("-j", "--jobs", type=int, default=8)
    ap.add_argument("--list-only", action="store_true")
    a = ap.parse_args(argv)

    rows, seen, hdr = [], set(), []
    cat = load_catalog() if (a.mode == "recipe" or a.key) else None
    if a.mode == "recipe":
        (prov,) = a.source
        pr = json.loads(Path(prov).read_text())
        hdr += [
            f"recipe {os.path.abspath(prov)}",
            f"recipe domain {pr.get('domain')}  built {pr.get('built')}",
            f"recipe fingerprint {pr.get('fingerprint')}",
        ]
        expand(Path(prov), "recipe", "provenance.txt", rows, seen)
        expand(DATA / "data_catalog.yml", "catalog", "data_catalog.yml", rows, seen)
        for i, e in enumerate(pr.get("elevation_list", [])):
            k = e["elevation"]
            mm = e.get("merge_method", "base")
            p = catalog_path(cat, k)
            role = "elevation"
            ref = f"{i:02d}:{k}:{mm}"
            if p is None:
                rows.append(
                    dict(
                        role=role, ref=ref, path=k, realpath="", status="NOT_IN_CATALOG"
                    )
                )
            else:
                expand(p, role, ref, rows, seen)
        for i, e in enumerate(pr.get("roughness_list", [])):
            k = e.get("lulc") or e.get("manning")
            p = catalog_path(cat, k)
            if p is None:
                rows.append(
                    dict(
                        role="roughness",
                        ref=k,
                        path=k,
                        realpath="",
                        status="NOT_IN_CATALOG",
                    )
                )
            else:
                expand(p, "roughness", f"{i:02d}:{k}", rows, seen)
            if e.get("reclass_table"):
                expand(
                    Path(e["reclass_table"]),
                    "roughness",
                    f"{i:02d}:{k}:reclass_table",
                    rows,
                    seen,
                )
    else:
        hdr.append("paths " + " ".join(os.path.abspath(s) for s in a.source))
        for s in a.source:
            expand(Path(s), a.role, s, rows, seen)
    for k in a.key:
        p = catalog_path(cat, k)
        if p is None:
            rows.append(
                dict(
                    role="extra_key",
                    ref=k,
                    path=k,
                    realpath="",
                    status="NOT_IN_CATALOG",
                )
            )
        else:
            expand(p, "extra_key", k, rows, seen)
    for s in a.path:
        role, _, p = s.rpartition("=") if "=" in s else ("extra_path", "", s)
        expand(Path(p), role or "extra_path", p, rows, seen)
    for t in a.tree:
        expand(Path(t), "built", t, rows, seen)
    hdr.append(f"host {os.uname().nodename}  builder data/manifests/build_manifest.py")
    if a.list_only:
        for r in rows:
            print(r["status"], r["role"], r["ref"], r["path"], r["realpath"], sep="\t")
        print(len(rows), "rows", sum(r["status"] != "ok" for r in rows), "not ok")
        return 0
    hash_rows(rows, a.jobs)
    write(a.name, rows, hdr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
