"""Compose a SFINCS weir file (+ drn file) for a DATE and a GATE STATE from the structures registry. DRAFT, 2026-12-01.

Inputs (this directory):
  registry.csv   one row per structure line: dates, status, which bed(s) it applies to (hand-edited source of truth)
  variants.csv   one row per way a line is written: bed (2012 / 2026 / both), gate state (shut / open / both),
                 the geometry file (geometry/<line>__<variant>.weir|.drn, rows byte-exact from their source file)

Rules
  * a line is IN when  status in --status  AND  built_compose <= date (blank = pre-Sandy)  AND  removed_compose blank
    or > date  AND  the target bed is in its `beds`.
  * gate state: `shut` = storm runs, `open` = inundation / tide / still-water SLR runs (user 12-01). A line with no
    variant for the requested gate state is absent BY DESIGN in that state (the Overpeck dam in storms, the Port
    Monmouth gate lines in normal weather).
  * variant policy
      era     (default) the variant whose bed matches the target bed; `both` otherwise. A real line whose only
              matching-gate variant belongs to the OTHER bed is used with a WARNING (fallback), never silently.
      legacy  today's choice: the variant tagged for the reference premier (P12 / P26 for shut, NW for open),
              whatever the bed; a DEVICE line with no tagged variant is left out (devices belong to a bed's guard set).
  * bed defaults from the date: <= 2012-12-31 -> 2012, else 2026.
  * `todo` lines (no geometry yet, e.g. PVSC) that stand on the date are REPORTED, never silently skipped.
  * order: registry `order` (today's files follow it), each variant's polylines in their stored order.

Usage
  python compose_weirs.py --date 2026-12-31 --gates shut --out x.weir --drn-out x.drn [--compare ref.weir]
  python compose_weirs.py --legacy P12 --out x.weir            # pure reproduction of a current file
  python compose_weirs.py --regression                          # all checks -> regression.txt (+ composed/)
Light: pure Python, < 5 s. Writes only where told (the regression writes into this directory).
"""

import argparse
import csv
import hashlib
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
S = REPO / "data" / "nj2_design" / "structures"
REFS = {
    "P12": S / "sfincs_overpeck_open_elizabeth_rahway_dikes_levees_cohansey_seabright_nj2.weir",
    "P26": S / "sfincs_overpeck_open_elizabeth_rahway_dikes_levees_cohansey_nwbulkhead_seabright_nj2_bed2026.weir",
    "NW": S / "sfincs_modern_normalweather_dikes_levees_cohansey_nwbulkhead_seabright_nj2.weir",
    "PMRUN": Path("/scratch/tpj8/side_runs/portmonmouth_2026final/sfincs.weir"),
}
COH_DRN = S / "cohansey_bacons_neck_gate_checkvalve.drn"
USABLE = ("adopted", "decided", "derived")
PRE_SANDY = date(1800, 1, 1)


def load():
    reg = list(csv.DictReader(open(HERE / "registry.csv")))
    var = list(csv.DictReader(open(HERE / "variants.csv")))
    byline = {}
    for v in var:
        byline.setdefault(v["line_id"], []).append(v)
    reg.sort(key=lambda r: int(r["order"]))
    return reg, byline


def d(s):
    return date.fromisoformat(s) if s else None


def parse_weir(path):
    lines = Path(path).read_text().split("\n")
    out, i = [], 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        n = int(lines[i + 1].split()[0])
        out.append((lines[i].strip(), lines[i + 1], tuple(lines[i + 2:i + 2 + n])))
        i += 2 + n
    return out


def weir_text(polys):
    return "".join(f"{n}\n{h}\n" + "".join(r + "\n" for r in rows) for n, h, rows in polys)


def compose(when, gates, bed, policy, statuses, legacy_tag=None):
    """-> (weir polylines [(name, hdr, rows)], drn lines [str], log [str], picked [(line, variant)])"""
    reg, byline = load()
    polys, drn, log, picked = [], [], [], []
    for r in reg:
        lid = r["line_id"]
        if legacy_tag:  # pure reproduction: exactly the variants tagged for that file
            vs = [v for v in byline.get(lid, []) if legacy_tag in v["legacy_for"].split(",")]
            if not vs:
                continue
            v = vs[0]
        else:
            built = d(r["built_compose"]) or PRE_SANDY
            removed = d(r["removed_compose"])
            standing = built <= when and not (removed and removed <= when) and r["beds"] in ("both", bed)
            if not standing:
                continue
            if r["status"] not in statuses:
                if r["status"] == "todo":
                    log.append(f"TODO (stands on {when}, NO GEOMETRY, not written): {lid}")
                continue
            cand = [v for v in byline.get(lid, []) if v["when_gates"] in (gates, "both") and v["status"] in statuses]
            if not cand:
                continue  # absent by design in this gate state
            v = None
            if policy == "legacy":
                tag = {"shut": {"P12", "P26"}, "open": {"NW"}}[gates]
                tagged = [c for c in cand if set(c["legacy_for"].split(",")) & tag]
                if tagged:
                    v = tagged[0]
                elif r["device"] == "yes":
                    continue
            if v is None:
                exact = [c for c in cand if c["bed"] == bed] or [c for c in cand if c["bed"] == "both"]
                if exact:
                    v = exact[0]
                else:
                    v = cand[0]
                    log.append(f"FALLBACK bed: {lid} has no {bed}-bed variant for gates={gates}; used "
                               f"{v['variant_id']} ({v['bed']} bed)")
        picked.append((lid, v["variant_id"]))
        path = HERE / v["geometry"]
        if path.suffix == ".drn":
            drn += [ln for ln in path.read_text().split("\n") if ln.strip()]
        else:
            polys += parse_weir(path)
    return polys, drn, log, picked


def compare(polys, ref_path):
    ref = parse_weir(ref_path)
    a = {p[0]: p for p in polys}
    b = {p[0]: p for p in ref}
    added = [n for n in a if n not in b]
    dropped = [n for n in b if n not in a]
    changed = [n for n in a if n in b and a[n] != b[n]]
    same_order = [p[0] for p in polys if p[0] in b] == [p[0] for p in ref if p[0] in a]
    byte_equal = weir_text(polys) == Path(ref_path).read_text()
    out = [f"  vs {ref_path.name}: {len(polys)} composed / {len(ref)} reference polylines; "
           f"BYTE-IDENTICAL={byte_equal}; order of shared polylines identical={same_order}"]
    out += [f"    + ADDED   {n} ({len(a[n][2])} rows)" for n in added]
    out += [f"    - DROPPED {n} ({len(b[n][2])} rows)" for n in dropped]
    for n in changed:
        ra, rb = a[n][2], b[n][2]
        if len(ra) == len(rb):
            nz = sum(x.split()[2] != y.split()[2] for x, y in zip(ra, rb))
            nxy = sum(x.split()[:2] != y.split()[:2] for x, y in zip(ra, rb))
            dz = [float(x.split()[2]) - float(y.split()[2]) for x, y in zip(ra, rb) if x.split()[2] != y.split()[2]]
            rng = f", crest change {min(dz):+.2f}..{max(dz):+.2f} m" if dz else ""
            out.append(f"    ~ CHANGED {n}: {nz} crests differ, {nxy} positions differ (of {len(ra)}){rng}")
        else:
            out.append(f"    ~ CHANGED {n}: {len(rb)} -> {len(ra)} rows")
    return out, byte_equal and not added and not dropped and not changed


# lines whose geometry was added AFTER a reference file was built (they stood on its date but had no geometry then):
# the required B checks compare the rest byte for byte and list these as date-driven additions
LATE_GEOMETRY = {"pvsc_": "PVSC floodwall, traced 2026-12-14", "fairmount_dam_": "Fairmount Dam, added 2026-12-27"}


def default_bed(when):
    return "2012" if when <= date(2012, 12, 31) else "2026"


def regression():
    rep, ok_all = [], True
    comp = HERE / "composed"
    comp.mkdir(exist_ok=True)
    rep.append(f"REGRESSION + DATED COMPOSITION, compose_weirs.py (run {date.today().isoformat()})\n")
    rep.append("A. Pure reproduction (--legacy): the geometry store reproduces today's files byte for byte")
    refdrn = [ln for ln in COH_DRN.read_text().split("\n") if ln.strip()]
    for tag in ("P12", "P26", "NW"):
        polys, drn, log, _ = compose(None, None, None, None, USABLE, legacy_tag=tag)
        lines, ok = compare(polys, REFS[tag])
        ok_all &= ok and drn == refdrn
        rep += lines
        rep.append(f"    drn: {len(drn)} line(s), identical to the Cohansey valve file all three use = {drn == refdrn}")
    cases = [
        ("B1", date(2012, 10, 29), "shut", "legacy", "P12", "2012 storm, dates + today's variant choices: must equal the 2012 premier"),
        ("B2", date(2026, 11, 27), "shut", "legacy", "P26", "2026 storm, dates + today's variant choices: differences are DATE-DRIVEN only"),
        ("B3", date(2026, 11, 27), "shut", "legacy", "PMRUN", "same, against the 12-01 Port Monmouth side run (P26 + the 5 PM lines appended)"),
        ("B4", date(2026, 11, 27), "open", "legacy", "NW", "2026 normal weather, dates + today's choices: must equal the normal-weather file"),
        ("C1", date(2012, 10, 29), "shut", "era", "P12", "2012 storm, era variants (PROPOSED 2012 set)"),
        ("C2", date(2026, 12, 31), "shut", "era", "P26", "Dec 2026 storm, era variants (PROPOSED Dec 2026 storm set)"),
        ("C3", date(2026, 12, 31), "open", "era", "NW", "Dec 2026 inundation, era variants (PROPOSED Dec 2026 inundation set)"),
        ("C4", date(2012, 10, 29), "open", "era", "NW", "2012 inundation, era variants (no such file today; compared with NW for orientation)"),
    ]
    for key, when, gates, policy, ref, what in cases:
        bed = default_bed(when)
        # B cases reproduce TODAY's files, so they may use variants superseded by a later decision
        polys, drn, log, picked = compose(when, gates, bed, policy,
                                          USABLE + (("superseded",) if key.startswith("B") else ()))
        fn = comp / f"{key}_{when.isoformat()}_{gates}_{policy}_bed{bed}"
        fn.with_suffix(".weir").write_text(weir_text(polys))
        fn.with_suffix(".drn").write_text("".join(ln + "\n" for ln in drn))
        md5 = hashlib.md5(fn.with_suffix(".weir").read_bytes()).hexdigest()
        drns = ", ".join(p[0] for p in picked if p[0].endswith(("checkvalve", "culverts_v11")))
        rep.append(f"\n{key}. {what}\n  date {when} gates={gates} bed={bed} policy={policy} -> composed/{fn.name}.weir "
                   f"({len(polys)} polylines, md5 {md5}); drn: {drns}")
        if key in ("B1", "B4"):
            late = [p for p in polys if p[0].startswith(tuple(LATE_GEOMETRY))]
            lines, ok = compare([p for p in polys if p not in late], REFS[ref])
            lines += [f"    + LATE GEOMETRY (date-driven, not compared): {p[0]} ({len(p[2])} rows)" for p in late]
        else:
            lines, ok = compare(polys, REFS[ref])
        rep += lines
        rep += ["    " + x for x in log]
        if key in ("B1", "B4"):
            ok_all &= ok
    rep.append(f"\nREQUIRED CHECKS (A, B1, B4) PASS = {ok_all}")
    (HERE / "regression.txt").write_text("\n".join(rep) + "\n")
    print("\n".join(rep))
    return ok_all


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date")
    ap.add_argument("--gates", choices=["shut", "open"])
    ap.add_argument("--bed", choices=["2012", "2026"])
    ap.add_argument("--variants", choices=["era", "legacy"], default="era")
    ap.add_argument("--status", default=",".join(USABLE), help="comma list; add 'candidate' to include candidates")
    ap.add_argument("--legacy", choices=["P12", "P26", "NW"])
    ap.add_argument("--out")
    ap.add_argument("--drn-out")
    ap.add_argument("--compare")
    ap.add_argument("--regression", action="store_true")
    a = ap.parse_args()
    if a.regression:
        sys.exit(0 if regression() else 1)
    if a.legacy:
        polys, drn, log, picked = compose(None, None, None, None, USABLE, legacy_tag=a.legacy)
    else:
        if not (a.date and a.gates):
            ap.error("--date and --gates are required (or --legacy / --regression)")
        when = date.fromisoformat(a.date)
        polys, drn, log, picked = compose(when, a.gates, a.bed or default_bed(when), a.variants,
                                          tuple(a.status.split(",")))
    for x in log:
        print(x, file=sys.stderr)
    if a.out:
        Path(a.out).write_text(weir_text(polys))
    if a.drn_out:
        Path(a.drn_out).write_text("".join(ln + "\n" for ln in drn))
    print(f"{len(polys)} polylines, {sum(len(p[2]) for p in polys)} rows; drn {len(drn)} line(s)")
    if a.compare:
        print("\n".join(compare(polys, Path(a.compare))[0]))


if __name__ == "__main__":
    main()
