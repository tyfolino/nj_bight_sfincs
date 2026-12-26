# Step 1d, rivers: the two river refinement bands, rebuilt by rule on the new computed area (2026-12-19)

> **Current numbers (re-run 12-19 late; area 15,745 km2, 65 rule gauges):** narrow band 1,582 polygons,
> 197.1 km2 drawn; after the bed < +3 m gate and inside the area 141.0 km2 vs today's 141.9 km2; of today's
> band, 5.42 km2 (bed < +3 m) inside the area is not in the rule's, none outside it. A12: 399 polygons, 67
> channels, 332 km, 16.7 km2. "Problem 1" below (Lewes / Broadkill missing) is FIXED (the gauge-basin walk is
> seeded from gauges only). The numbers in the body below are from the first pass (area 15,608 km2) and are kept as
> its record.

I didn't touch anything in `data/`, `nj_sfincs/`, `scripts/`, `experiments/` or `docs/`. I built no mesh and
submitted no job. The work ran on hal0405.

## In plain words

- **Both bands now come from a rule, with no hand edits.** Two files are ready for hydromt (single Polygons; columns
  `name, refinement_level, zmin, zmax, why, geometry`; EPSG:32618):
  - `narrow_channels_rule.geojson`: 25 m cells on tidal creeks narrower than 50 m. 1,544 polygons, 191 km².
  - `a12_rule.geojson`: 12.5 m cells on the river channels that carry an inflow. 386 polygons, 63 channels,
    287 km of channel, 14.5 km².
- **The 25 m creek band costs about the same as today's.** After hydromt's bed < +3 m gate it covers 134.5 km²,
  against 135.8 km² today. It loses a little in three places:
  - the Lewes / Broadkill marsh, which the new area leaves out (see problem 1);
  - a few New York creeks that NHD maps inside its Estuary polygon;
  - scattered small pieces of NJ / DE marsh creeks, where the NHD vintage differs.

  Against that, it gains the D&R Canal and a few marsh creeks. Beyond today's ring it adds 41 km² as drawn, but
  only 0.9 km² of that is below +3 m. The rest is upland stream, and the gate removes it at build time.
- **The 12.5 m river band grows by about 20 %.** It is 287 km against 239 km today, because every path now starts
  at its USGS gauge. 89 km of it lies upriver of today's ring: Great Egg Harbor above Mays Landing, the Maurice from
  Norma, N Br Rancocas, Crosswicks, Ridley, Christina, Mantua, Middle Brook, Pascack.
  - **57 of the 61 inflows** now get 12.5 m, against 51 today. The four without it are the Delaware at Trenton, the
    Schuylkill, the Raritan at Manville and the Passaic at Dundee Dam. All four are wider than 25 m, or open water,
    the whole way.
- **Everything today's 12.5 m band has that the new one lacks lies upstream of a gauge.** That is 3.4 km² inside
  today's ring:
  - 2.8 km² is ground the new area leaves out above the gauges;
  - 0.6 km² is inside the area but above the gauge, for example S Br Pennsauken 2.2 km above Cherry Hill.

  The 12-19 decision (rivers enter at their gauge) produces this by design. It is not a bug.
- **Cost estimate.**
  - The 12.5 m band holds about 93 k cells of 12.5 m, a net gain of about +80 k over the cells it replaces. Scaled
    by the ratio of the 12-01 face count to the same area estimate, that is **about +166 k faces including
    transition cells** (today's band counted +138 k).
  - The 25 m band holds about 215 k cells of 25 m after the gate, +161 k over a 50 m background. That is unchanged
    from today.
- **The fall line now comes from a public layer.** The USGS digital Fenneman & Johnson (1946) physiographic
  divisions map replaces the 12-vertex hand-drawn line. It changes the division on 22 km of path. All 22 km lie
  where NHD maps the channel outline, so the width curve is never used there, and the **selection is identical**
  (0.00 km different).

## The rules (as built)

**narrow_channels** (level 3, zmin −100, zmax +3 as today; hydromt applies the gate at build). v4's rule,
`build_refinement_v4.narrow_from`, is imported, not retyped:
- sample every **named** NHD ArtificialPath (FType 558) every 25 m;
- keep the samples inside NHDArea StreamRiver (460) / CanalDitch (336) water that is narrower than 50 m
  (width = 2 × the distance to the bank);
- buffer the kept samples 50 m;
- clip to the computed area.

Source: the NHDPlus HR Beta HU4 GDBs 0203 + 0204 (`NHDFlowline`, `NHDArea`), not the tile caches. v4 read 460 only,
so adding CanalDitch is the one change of source; it brings in the D&R Canal.

**A12** (level 4, zmin / zmax ∓99999, ungated as in `build_refinement_nj3.py`). The rule:

> Every channel that carries a modelled river inflow, from its USGS gauge to open water, is meshed at 12.5 m within
> 25 m of its NHDPlus HR centreline wherever the channel is narrower than 25 m and its bed is no deeper than −4.5 m.

- **Path.** Start on the gauge's flowline (`inflows_nj3.csv` nhdplusid), cut at the gauge's position. Go downstream
  through NHDPlusFlow; at a divergence take the main path (VAA Divergence ≠ 2). The path ends with the first flowline
  that enters an NHD Estuary (493), or just before the first Coastline (566) flowline.
  - On all 61 paths this agrees with the VAA's own DnHydroSeq main path: 0 disagreements.
  - Without the end rule, NHDPlus keeps routing along the shore: 17,438 km of path summed over the gauges, against
    2,333 km with it. The selection is the same either way (286.9 km), because none of the shore lines is
    narrower than 25 m.
- **Width.** Inside an NHD StreamRiver / CanalDitch outline, width = 2 × the distance to the bank. Inside a
  Lake/Pond (390), Reservoir (436) or Estuary (493) the sample counts as open water and is never selected.
  Elsewhere the width is the Bieger et al. (2015) bankfull width from TotDASqKm:
  - Atlantic Plain: 2.22·DA^0.363;
  - Appalachian Highlands: 3.12·DA^0.415.

  The division comes from the USGS map. A sample outside every division polygon (water, or coast at 1:7 M) takes
  the nearest division.
- **Bed.** The 25 m min bed `zf` (step1c's assembly; `zf = 99`, unknown, counts as land), minimum over ±25 m (3 × 3
  cells).
- **Other settings, as on 12-01:**
  - samples every 12.5 m;
  - a channel (the most common GNIS name on the levelpath, else the gauge's site number) whose selected total is
    under 100 m is dropped;
  - buffer 25 m, `quad_segs` 4;
  - clipped to the computed area, then exploded. All 63 names survive.

**Computed area** = the 25 m raster mask `c_domain.npz` (15,608 km²). The outline in `active_c.geojson` encloses
19,263 km² because it drops the mask's holes (3,659 km²), so I clipped to the mask itself, holes kept.

**Fall-line source (change c).** Fenneman, N.M., and Johnson, D.W., 1946, *Physiographic divisions of the
conterminous U.S.*: U.S. Geological Survey data release, https://doi.org/10.5066/P9B1S3K8 (ScienceBase item
631405bbd34e36012efa304e). Shapefile: https://water.usgs.gov/GIS/dsdl/physio_shp.zip (1:7,000,000; downloaded
2026-12-19 to `/scratch/tpj8/grid_rules_2026-12-19/dl/physio/`). Field `DIVISION`.

## Numbers

| | today (nj3 design file) | rule (this dir) |
|---|---|---|
| narrow_channels, drawn | 1,501 pieces, 160.7 km² | 1,544 pieces, 191.1 km² |
| narrow_channels, bed < +3 m and computed | 135.8 km² | 134.5 km² (1,355 km of channel < 50 m wide, 1,337 of it inside today's ring) |
| narrow, 25 m cells after the gate (net over 50 m) | ~217 k (+163 k) | ~215 k (+161 k) |
| A12 channels / km / km² | 57 / 239 / 12.07 | 63 / 286.9 / 14.51 |
| A12 inflows with 12.5 m | 51 of 61 | **57 of 61** |
| A12 12.5 m cells, area-based (net) | ~77 k (+66 k) | ~93 k (+80 k) |
| A12 added faces, scaled to the 12-01 count (×2.09 for transitions) | +138 k (counted) | **≈ +166 k** |

### Inside today's nj2 ring (`data/region_nj2.geojson`)

**narrow_channels.** 15.5 km² of today's band is missing:
- **10.1 km² lies outside the new computed area.**
  - 4.3 km² is within 2 km of a gauge, i.e. above the gauge, by design.
  - **5.7 km² is at Lewes / the Broadkill River** (Broadkill Sound 1.35, Old Mill Creek 1.38, Broadkill River 0.82,
    Beaverdam 0.58, Canary Creek 0.50 km²; bed < +1 m). See problem 1.
- 5.35 km² lies inside the area (5.2 km² of it below +3 m), in small pieces: Stow Creek 0.50, Maurice River 0.47,
  Newtown Creek (NY) 0.40, Appoquinimink 0.33, Hansey Creek 0.31, Gowanus (labelled "Hudson River") 0.31, Fishing
  Creek 0.27, Weir Creek 0.21, Black Ditch 0.21, Stone Harbor Canal 0.20 km².
  - The New York pieces are tidal creeks that NHD maps inside its Estuary waterbody, with centrelines that have no
    name. nj2 read those on its new ground (user 11-14); the literal rule here does not.
  - The NJ / DE pieces are most likely edits between NHD vintages (the 09-27 live-NHD tiles against the NHDPlus HR
    Beta). I have not checked them one by one.

  The full list is in `compare_narrow_missing_inside_area.csv` (outside: `…_missing_outside_area.csv`).

The band also has 4.4 km² that is new inside the ring (3.0 km² below +3 m): D&R Canal 1.21, Mill Creek (DE) 0.47,
Point Pleasant Canal 0.27, Willis Creek, Stone Harbor Canal, Dillon Creek.

**A12.** Inside the ring today's band covers 12.07 km² and the new one 10.11 km², with 8.66 km² in common.
- 3.41 km² is missing, all of it upstream of the gauges:
  - 2.77 km² is outside area C;
  - 0.64 km² is inside it but above the gauge: S Br Pennsauken 0.16, Mullica 0.07, Elizabeth 0.06, Deep Creek
    0.06, Cedar 0.03, Saddle 0.03.
- 1.45 km² is new inside the ring.
- Per channel: `compare_a12_today_channels.csv`.

### Outside today's ring (upriver to the gauges)

- **A12:** 4.41 km², 89.4 km of channel. Great Egg Harbor 0.92 km² (28 km at 12.5 m in all, from Folsom), Maurice
  0.48, N Br Rancocas 0.45, Crosswicks 0.39, Middle Brook + West Branch 0.37, Ridley 0.34, Christina 0.31, Mantua
  0.21, Mispillion 0.15, Pascack 0.13, Hackensack 0.12. Details: `compare_a12_rule_channels.csv`.
- **narrow_channels:** 41.5 km² as drawn, but only 0.9 km² is below +3 m (D&R Canal 8.3, Green Brook 3.1,
  Manalapan 2.1, …). The gate removes the rest. Details: `compare_narrow_new_outside_ring.csv` (inside: `…_new_inside_ring.csv`).

### What un-merging the sources does (change b)

- **Hackensack + Pascack.** Today they share one source at New Milford, below the Oradell dam, and form one row.
  Now each starts at its own gauge (Rivervale, Westwood) above Oradell Reservoir. The reservoir is open water and
  is not refined: Hackensack crosses 6.1 km of it, Pascack 7.1 km. The result is two rows: Hackensack River 4.55 km
  (including the shared reach below the dam) and a new Pascack Brook row, 2.64 km.
- **Raritan + Millstone + Middle Brook.** Today the merged source gets nothing (85 m wide). Now:
  - the Raritan at Manville still gets nothing (≥ 25 m);
  - the Millstone gets 0.23 km (26.5 m wide at its gauge);
  - **West Branch Middle Brook is new: 7.55 km** (West Branch 3.85 + Middle Brook 3.70), through Washington Valley
    Reservoir (0.9 km).
- **Assunpink.** Today it is injected into the Delaware. Now it enters at its Trenton gauge and gets **1.76 km at
  12.5 m** down to the Delaware.
- Also newly covered because their gauges sit upriver: Maurice 9.75 km (from Norma, through Union Lake),
  Frankford 1.64, Brandywine 0.33.

Per-gauge table: `a12_inflows.csv`. It gives path km, how the path ends, km at 12.5 m, width / source / division
at the gauge, and lake km.

## Problems and flags

1. 🔴 **Computed area C is missing about 107 km² of Sandy flood-fill ground at Lewes / the Broadkill**
   (centroid −75.21, 38.79). Those cells have `fill = True` and `actA = True` but `m = False` in `c_domain.npz`.
   Option A and today's ring both contain it.
   - It is a step-1b domain issue, not a river-band one; my guess is the Cape Henlopen neighbour-line / catchment
     handling in `build_c_domain.py`.
   - Only 14.5 km² of fill is missing anywhere else (the NYC / Jamaica Bay side, intended).
   - It costs today's narrow band 5.7 km² of bed below +1 m. Re-run both scripts once the area is fixed.
2. **20 gauge paths cross a lake or reservoir.** That open water is never refined, as the rule says. But these
   lakes and their dams are now **inside the computed area**, which is a question for step 2 (bed / structures):
   - Oradell Reservoir (Hackensack 6.1 km, Pascack 7.1 km);
   - Union Lake (Maurice 4.7 km; A+ used to cut the Maurice on its dam crest);
   - Cooper River Lake + Wallworth Lake 4.6 km;
   - the Mispillion ponds (Haven, Silver, Blairs) 4.3 km;
   - Lake Lenape (Great Egg) 3.7 km;
   - Shallcross 1.5 km, Silver Lake (DE) 1.3 km, Sunset Lake (Cohansey) 1.25 km, Bethel 0.9 km, Washington Valley
     Reservoir 0.9 km;
   - and 10 shorter ones. The full list is in `rivers_rule.log`.
3. **Five gauges sit in a pond or open water:** E Br Bass, Cooper River at Haddonfield, Deep Run, Lawrence Brook
   at Westons Mills, Passaic at Dundee Dam. The 12.5 m band starts below the pond.
4. **The D&R Canal inflates TotDASqKm** on the Assunpink and Millstone (16,448 km²). 0.51 km of the Assunpink uses
   the width curve there, so it reads too wide and is not refined. Small; the rest of both rivers has an NHD outline.
5. **No gauge path fails to reach the area.** All 61 enter it within 193 m.
6. Channel rows group by levelpath GNIS name, as on 12-01, so two different creeks with the same name would share a
   row. None does now. Three unnamed DE branches are named by their gauge: `river_4_01483155`, `…165`, `…170`.
7. **Sensitivity (not the deliverable).** Run with nj2's new-ground source everywhere (every ArtificialPath named or
   not, plus BayInlet 312 + Estuary 493 as water) the script did not finish area-wide in 20 min, because the
   Estuary banks are huge. I ran it on **New York ground only** (565 km² of the area):
   - the band there grows from 0.9 to 2.6 km² (+1.7 km²);
   - today's NY creeks that the rule misses drop from 0.64 to 0.04 km² (Newtown Creek, Gowanus, …).

   If the user wants nj2's 11-14 NY decision kept, the one-line rule exception is: "in New York, also Estuary water
   and unnamed paths". Its effect on NJ ground is unmeasured.

## Files

| file | what |
|---|---|
| `rivers_rule.py` | builds both bands → the two geojsons, `a12_channels.csv`, `a12_inflows.csv`, `headline.json`, `rivers_rule.log` (~5 min, 3 GB; caches in `/scratch/tpj8/grid_rules_2026-12-19/rivers_work/`) |
| `compare.py` | compares with today's bands inside the nj2 ring and outside it, estimates faces, checks the fall line → `compare.log`, `compare_*.csv` |
| `narrow_variant_nj2src.py` | the source sensitivity in flag 7 → `narrow_variant_nj2src.log` |

Run order, on a compute node:

```
export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH
export PYTHONPATH=/cache/home/tpj8/nj_bight_sfincs
python rivers_rule.py && python compare.py
```

Inputs are pinned by path in each script's header:
- `step1/out_c/inflows_nj3.csv`;
- `c_domain.npz` and `flood_fill_arrays_dilate.npz` on scratch;
- the two HU4 GDBs;
- the physio shapefile;
- `data/nj3_design/refinement_nj3.geojson`;
- `data/region_nj2.geojson`.

Scratch is purged after 90 days, so copy the physio zip into `data/<mesh>_design/` when the rule is adopted.

Credits: USGS NHDPlus HR (public domain); Fenneman & Johnson 1946 / USGS (public domain); Bieger, Rathjens, Allen &
Arnold 2015, JAWRA 51(3) 842–858.
