# FINDINGS — what is believed true NOW

> Scripts and result files cited below that are no longer in the tree were retired 2026-12-28: `git show 5c86c59:<path>`; list in `reports/cleanup/retired_scripts_2026-12-28.txt`.

**Current state only. No history, no retractions.** If something here turns out to be
wrong, *change it* — the previous project kept 26 reverse-chronological campaign logs with
retractions stacked above the claims they retracted, and the reader's job became replaying
history to reconstruct the present. Those logs still exist, in the archive, indexed in
[ARCHIVE.md](../ARCHIVE.md). Read them as history, not as fact.

Live campaign state is in [STATUS.md](STATUS.md). This file is for what is settled.

📌 **Citations of the form "STATUS 09-22" or "STATUS L1946"** point at the campaign log as it
stood before the 2026-09-30 cleanup: `git show d70dd1e:docs/STATUS.md`. STATUS has held only
the live state since then; its durable facts were moved here (§53–§60 and part 4, the v4 design record) or into
CLAUDE.md §5.

---

## 1. General findings — these transfer to any domain on this coast

### Method

1. **On a coarse map with few marks the HWM estimator decides the SIGN of the bias, and
   therefore every ranking; on Model 2.0's native map it no longer does.** A mark
   is scored against the cells within a radius, because the mark's *coordinate* is
   uncertain — 94 of 95 Sandy marks (and all 64 at quality ≤ 2) were located by "Map
   (digital or paper)", the lowest-accuracy horizontal method USGS STN records. `quality`
   is the VERTICAL accuracy and says nothing about where the mark is. But reducing that
   window with `max` is not defensible: a maximum is one-sided, so it is **unbounded in the
   radius** and has no converged value, and its argmax sat on the window's OUTER RING for
   essentially every mark — finding a ditch 50 m away, not the wall the mud line is on.
   Measured on 19 marks: `max` swings +1.10 m from 0→150 m radius, `median` swings 0.07 m.
   Under `max` a reference arm reads +0.32 m (too wet) and every water-removing arm wins;
   under `median` it reads −0.21 m and the same arms lose. **The ranking inverts exactly.**
   (v1, 19 marks, 6.25 m floodmap, July 2026.) On Model 2.0.0 (n 163, native 3.125 m map) the
   estimators agree: median / nearest wet pixel / max give RMSE 0.322 / 0.322 / 0.331 m, bias
   −0.032 / −0.030 / +0.004 m; median at 100 / 150 m 0.321 / 0.318; the window's 5–95 % spread
   is 1.3 cm at the median mark (`logs/paper_audit_fable_2026-11-30/a4_validation/a1_out.txt`).
   The bias sign is within noise of zero under every estimator. `median` stays the default (a
   maximum has no converged value); every row carries `hwm_estimator` and `hwm_radius_m`. The
   "50 m radius" is a SQUARE of ±16 pixels (≈ 100 m × 100 m), and a pixel counts only if its
   ground ≤ observed + 0.5 m (`GROUND_CAP`, `validate/metrics.py`; it touches 2 of 163 marks).

2. **The wet-only HWM metric structurally rewards failing to flood.** The worse the model
   under-floods, the more marks fall out of the average, and the better the remaining
   average looks. It hid a dammed inlet for months — the marks behind it were dry, silently
   dropped, and the basin reported a near-perfect −0.055 m bias while the river never wetted
   at all. Use the `_scored` keys, which score a dry mark against the model's ground
   elevation there (the most generous reading available, and still a large negative
   residual).

3. **FEMA MOTF POD rewards OVER-flooding** — the mirror image. Flood everything and POD is
   perfect. And MOTF is a HWM/sensor-interpolated *bathtub*: a flat 3.4 m fill reproduces it
   at IoU 0.906, so it shares provenance with our own marks and is an extent CONSISTENCY
   check, not an independent observation. Read CSI, beside the residuals — and only
   over ground the solver actually ran (finding 37). `motf_metrics` counts every pixel with
   ground > 0 m NAVD88 as land, so the marsh platform below MHHW is in the score: on 1.1.0,
   455 of 1,201 km² of hits (38 %) lie below MHHW, and on normally-dry land (ground ≥ MHHW)
   CSI is 0.718 (rain off 0.743) against 0.802 (0.821) on all land
   (`logs/paper_audit_fable_2026-11-30/a4_validation/a5_out.txt`).

4. ⚠️ **A waves-off CSI / POD / FAR is not on the same footing as a waves-on one — but it
   is a real number and the runner keeps it.** Waves-off is a legitimate configuration, not
   a broken one: Grimley et al. 2025 run exactly it (finding 22). The row carries
   `extent_admissible=False`; judging what that permits is the reader's call. Measured on
   v1.5, `naccs-premier` − `naccs-nowaves`, still-water level where both are wet
   (2026-08-20, off the verified-WHOLE runs):

   | region | mean | median | p90 | p99 | max |
   |---|---|---|---|---|---|
   | open coast | +0.088 | +0.084 | +0.198 | +0.830 | +3.743 |
   | estuary | +0.061 | +0.065 | +0.171 | +1.247 | +1.877 |

   **SnapWave's setup at the open-beach marks is a few centimetres, not ~0.34 m** (the
   figure once quoted here was never measured). At the open-beach HWM marks SnapWave delivers
   **+0.024 m** (scorer's own sampler and estimator, marks wet in both arms, n=7) or **+0.017 m**
   (50 m depth median, q≤3, n=12). Over the whole open-coast MOTF footprint it is +0.084 m,
   and only 5.12% of those cells reach 0.34 m. So of the three routes once said to agree at
   ~0.35 m on the open beach (marks need 0.37; SnapWave; Stockdon at β_f=0.02 gives 0.33),
   SnapWave is not one, and β_f there is calibrated to the target, not validated against it.

   **In Raritan Bay the waves-off − waves-on difference read from `zsmax` is an artefact, not
   dissipation.** `zsmax` is a running max at the SOLVER timestep; the hourly `zs` field is
   not, and their gap differs by ARM:

   | region | premier excess | nowaves excess | **arm gap** | Δ via zsmax | Δ via hourly zs |
   |---|---|---|---|---|---|
   | open coast | 0.010 | 0.004 | +0.007 | +0.090 | **+0.089** |
   | Sandy Hook Bay | 0.194 | 0.166 | +0.028 | +0.117 | +0.162 |
   | Lower Bay / SI | 0.103 | 0.114 | −0.011 | +0.108 | +0.091 |
   | **Raritan Bay** | 0.255 | **0.431** | **−0.176** | **−0.129** | **+0.059** |

   The −0.176 m arm gap in Raritan Bay *is* the apparent −0.129 m "damping". On hourly `zs`
   over the same faces the sign is +0.059, the crest-time water volume in the basin is
   **+0.8% HIGHER** in premier, and the 10-min series at `sss_great_kills` and
   `sss_arthur_kill_mouth` differ by only −0.011 and −0.050 m, with premier showing MORE
   sub-hourly variance. There is no surge-damping signal. The waves-off run carries **0.431 m**
   of sub-hourly excursion above its own hourly field (premier 0.255 m), so every spatial
   score from `zsmax` in that basin inherits a ~0.18 m arm-dependent difference. It is a real,
   coherent basin seiche (§40): a single arm's bay `zsmax` stands; its PHASE between arms is
   fragile, which is why bay arms are compared paired. On the open coast `zsmax` (+0.090)
   agrees with hourly (+0.089) to 1 mm.

   What survives, and is the whole of the caution: wetting is threshold-nonlinear, so the
   effect is not only in level — **2.24 km² of open coast is premier-wet and nowaves-dry**
   (v1.5; no scored mark changed wet/dry state). In extent terms SnapWave is worth **ΔCSI 0.009** on the fixed engine (v3, repaired
   mask, `metrics.csv`, unpaired: premier CSI 0.706 / POD 0.880 / FAR 0.219 vs `naccs-nowaves`
   0.697 / 0.853 / 0.207) and **0.015** on Model 2.0.0 (`nj2w_bed2012`, native 3.125 m, all NJ
   land > 0 m: 0.795 vs 0.780), the same size as differences between waves-on arms, so a table
   that ranks waves-off and waves-on arms together carries a confound as large as the signal
   under test. The ΔCSI 0.018 once quoted is v1.5 on the container engine with waves imposed
   in the WIND direction (§43): the confound on that engine, not correctly directed setup.

5. **Compare arms PAIRED.** Bootstrap the per-mark differences, not the two pooled
   statistics. Two arms can differ by more than either differs from the truth while the
   paired difference is indistinguishable from zero — which is exactly the situation the
   current boundary comparison is in (ΔRMSE −0.042 m, CI [−0.238, +0.137], P = 0.706).

6. **A change in the scored-mark count invalidates a comparison.** Restrict to a shared
   `hwm_id` set (the "bridge rescore"). A *partial* bridge is refused outright: it is a
   third mark set, comparable to neither side.

7. **Pre-register the diagnostic before you know which side it lands on.** A helpful
   practice, **not a gate** — never block a run on writing one.

8. **An HWM records that water ARRIVED, not which way it came in.**

### Domain construction

9. ⭐ **A depth threshold is a statement about ELEVATION; the mask it produces is a
   statement about TOPOLOGY.** They disagree wherever the isobath reaches inside the model.
   Four instances so far. `mask_zmin = -10` once left 153 inactive islands inside the
   domain, 145 of them in an inlet throat scoured to −14.78 m. As islands they blocked
   conveyance through the one cross-section that mattered; as mask edges they made
   `create_boundary` impose the open-ocean level AROUND them, 2.6 km inside the mouth,
   75 m from a gauge. The topological hole-fill (`_fill_inactive_holes`) needs no
   hand-drawn box and keeps working when the domain moves — but it cannot fix an intrusion
   that stays CONNECTED to the sea. That is what `always_active_boxes_ll` is for; use both.

10. ⭐ **A free-outflow (Neumann) BC on deep water is a DRAIN, not a boundary.** A region
    polygon once chopped a tidal river mid-channel and hydromt put mask=3 on the 5 m-deep
    cut face. The model ran that face outward in 100% of timesteps, never once reversing,
    and **92.5% of everything entering the estuary vanished**. The estuary was a pipe, not a
    bathtub, and every "null result" in that campaign was a bucket with a hole in it. Wet
    outflow cells are now sealed to ordinary interior and the invariant refuses to ship one.
    ⚠️ That seal only sees cells wet AT BUILD; high-ground outflow faces the surge tops later
    drain just as well (§50).

11. **No geometric predicate catches "the boundary is inside an inlet".** Every candidate
    was tried and recorded in `model._report_waterlevel_boundary`: a latitude cut misses a
    southern gorge; the barrier axis is ambiguous exactly at an inlet, because an inlet IS
    the gap in the barrier; region-edge proximity is wrong because the legitimate BC line is
    an isobath well inside the region; a detached-component test fails because a scoured
    gorge stays connected to the sea; and a count-vs-baseline detects CHANGE, not WRONGNESS
    — the gorge was present in every run for a month with a stable fingerprint.
    **Stable-and-wrong is invisible to a baseline.** What all the defects shared is that
    nobody looked at the BC set as a whole, so the build now PRINTS it every time. The
    assert that geometry could not provide is the **arm whitelist**: declare the boundary
    before it can exist.

12. **An unbounded box is silently correct on the domain it was written for.** Two of three
    mask overrides in the previous repo had `None` sides; one of them flipped `3 → 2` north
    of a latitude with THREE unbounded sides and put 70 BC cells on dry land. Every box type
    here now requires four finite bounds.

13. **Green (bathymetric) lidar returns the WATER SURFACE in deep or turbid water**, which
    is indistinguishable from land. Ranked above the real bed it sealed an inlet shut (real
    bed −4.6 to −10.8 m; lidar +0.4 to +2.2 m) and left the entire estuary behind it at
    exactly +0.00 m — never flooding — while the ocean 1.8 km away reached +2.9 m. eHydro
    surveys go on TOP of the elevation stack, and the build asserts no surveyed channel is
    paved over.

14. **eHydro's sign convention flips by USACE district.** New York district ships negative
    elevations; Philadelphia ships positive depths. A hardcoded formula produces a silently
    *empty* raster on the wrong side.

15. **For any bed edit, diff `z_volmax`, not `z_zmin`.** A carve restores sub-cell relief;
    it is not a uniform lowering, so `z_zmin` shows ~nothing while the run changes.
    ⚠️ For a RAISE (a building burn) read `z_level` instead: the burn raises `z_volmax`
    (storage up to `z_zmax`, p50 +2,461 m³ on v3) while the storage it removes sits at a
    given water level; `z_zmin` moves wherever a cell's lowest pixel is under a footprint
    (11,995 faces on v3, against 849 fully covered). §55.

16. **A frozen mesh short-circuits `build_static`.** A roughness or elevation change
    therefore produces a silent NO-OP template — it needs a subgrid rebuild. A *mask* change
    is the opposite: no rebuild, but the fingerprint moves.

17. **A third support point is not a free change.** Which gauges force the boundary is
    decided by BUFFERING the region, so it is a property of the DOMAIN, not the forcing
    file. Pushing a domain 0.45° south once dropped a third gauge from 150.7 km to 99.1 km —
    inside a 100 km buffer by 0.9 km — silently converting a 2-node boundary into a 3-node
    one, with no other symptom. An inserted node cost one arm +0.18 m of HWM bias. Choose
    the buffer with MARGIN and assert the count AFTER hydromt has selected.

18. **`nj_10ft_dem` is New-Jersey-only.** Any domain crossing the state line falls through
    to CUDEM/3DEP, and where that has no coverage the cell is *undefined*, not shallow.

19. ⚠️ **The Cape May trap: never tune a threshold to its knife edge.** Every box in the
    registry that was tuned by sweeping records the sweep and the margin chosen, not just
    the final number.

### Physics and forcing

20. **The wavefront sweep (2026-11-01, `logs/snapwave_fullrun_2026-11-01/`, job 63385524): the full 72 h 1.0.0 premier (v4 mesh) on
    `…swomp-2-gf11@dd78d82a`, 64 threads, BIT-IDENTICAL to production (map + his, STRICT, 2,020 iteration lines) in 9,052 s vs
    46,766 s at 16 threads; SnapWave 2,595 s vs 29,728 s. Thread count differs, so that 5.2× is not code alone. At 16 threads, also
    BIT-IDENTICAL: 19,575 s, SnapWave 5,172 s, a 2.4× whole-run gain at the same thread count (pinned to one socket, production spread
    over 64 cores, which can only flatter production). Production engine for new runs since 2026-11-02 (user). Not yet repeated on
    the nj2 mesh, nor across CPU types with this build (the 2.0.1 premier ran on icelake, its twins on emeraldrapids). Split on this engine (2.1.0 premier, nj2 mesh, 64 threads, 8,448 s; its `sfincs.log` timers, 2026-12-17): momentum 41.0 % + continuity 11.7 % = flow 53 %, SnapWave 33.4 %; the mask + flux run at 32 threads: flow 49 %, SnapWave 41 %. So a GPU FLOW build is no longer pointless, but on a 32-core GPU node CPU SnapWave alone is ~1.5–2.5 h (`logs/gpu_feasibility_2026-11-01/README.md`, 12-17). Below: the serial build.**
    **SnapWave is nearly all of the runtime, and our configuration, not the method, makes
    it so.** v3 premier: 96.9 % of simulation time, 23.4 h of a 25.5 h solve, against 46 min
    for the same mesh waves-off; its 84 min "Time in input" is also SnapWave (the
    nearest-point search for 1.12 M SnapWave-only band nodes; `wave-coupled` pays 45 s).
    `scripts/snapwave_cost.py <run>` reads it from the log (a call over 999.99 s logs
    `took ******`; the script imputes those — summing `took` drops the slowest 16 of 145).
    **Where the time goes** (premier log, 145 calls, fit R² 0.999): call ≈ 42 s +
    1.33 s·iterations + 103 s·W, W = full-domain-equivalent sweeps; median W 3.8; 56 % of
    node-work is in iterations 1–5 and 10 % in iterations 26+, so an iteration cap or a
    looser stop buys little (v2.4.x's "99 % converged" rule would save ~0.8 h). The
    per-call cost is nodes × direction bins × work per node × passes: 2.89 M nodes × 72
    bins (5° over 360°; engine default 10° over 180° = 18), wind growth on (a second
    tridiagonal solve per node; wind off was 4–5× cheaper per call), and v2.3.3 COLD-starts
    the energy field every call (`snapwave_solver.f90` L486–496; v2.4.x warm-starts).
    Leijnse et al. 2025 report 13.3 % of compute and 5–10 s per call on 1.4 M nodes on
    v2.1.1; the paper does not state its direction settings, but the v2.1.1 source fixes the
    sector at 180° (`ntheta = int(180.1/dtheta)`) and has no wind source term. 🔴 **The node sweep is SERIAL** in v2.3.3, v2.4.x
    and `main` (nodes walked in upwind order; no OpenMP around it, and no `!$acc` in
    `snapwave/*.f90`, so a GPU build speeds only the 3 % that is flow): every finished
    64-thread v3 solve used 5.9–6.8 effective cores. A SnapWave-only shelf band's cost is
    set by the REFINEMENT gate, not the SnapWave mask: v3's `low_water` gate (level 2,
    zmin −20) made 75 % of the 1.1 M band cells 50 m. Engine facts that bear on reading it:
    one period per cell, no frequency spectrum, no whitecapping (friction is the only
    distributed shelf sink), no diffraction; wind-off `tp` is constant (12.68 s everywhere
    on v3); no dissipation field is written (`hm0 tp wavdir hm0ig tpig snapwavedepth beta
    fwx fwy`; forces need `storefw = 1`); the log line about band nodes "using the nearest
    SFINCS point" means water level and wind, not the bed. STATUS 09-14, 09-29;
    `logs/wave_boundary_v4_2026-09-29/`.

21. **ERA5 is inadmissible as a nearshore wave boundary.** Measured at 7 support points, it
    imposes 8.624 m in ~9.9 m of water — γ 0.86–0.89, ABOVE the 0.78 depth-limited breaking
    cap — at 7 of 7 points, with EXACTLY zero alongshore variation (a 31 km cell cannot
    resolve a 25 km boundary). CORA's shelf-resolving SWAN imposes 4.98–6.11 m there
    (γ 0.50–0.63) with 1.14 m of alongshore spread. **CORA is the adopted wave boundary.**
    ⚠️ CORA is not a gold standard — against NDBC 44025 at the buoy's own depth it runs
    +0.49 m high. That cuts in its favour: biased high offshore and still asking only
    ~5–6 m at the 10 m contour means the reduction is shelf transformation, not a low
    source. Quote the direction, not the value.

22. **Setup at the boundary XOR SnapWave — never both.** Stated outright by the SFINCS
    authors, in **Leijnse et al. 2025**, Coastal Engineering 199, 104726 (`refs/`), §4.4 —
    comparing SnapWave against two methods that ADD parametric setup at the offshore
    boundary: *"In these two additional simulations, the stationary wave solver and dynamic
    IG wave processes are **excluded to avoid double counting of the wave contributions**."*
    Their measured cost of getting it wrong: the boundary route **overestimated max water
    depth by ~1 m in some regions**. Grimley et al. 2025 take the other branch and obey the
    same rule — ADCIRC storm tide at the boundary and **no wave model in SFINCS at all**
    (verified by full-text grep: zero occurrences of "wave setup", "SWAN", "STWAVE",
    "SnapWave").
    🔑 **Proper NESTING is still legitimate and is not what the rule forbids**: a boundary
    carrying only what accumulated *seaward* of its contour, with SnapWave adding the surf
    zone shoreward, is the correct partition. The violation to avoid is narrow and specific
    — support points shallow enough to inject *surf-zone* setup AT the boundary (finding 23).

23. **NACCS water level INCLUDES wave setup.** Its README says so (CSTORM-MS: ADCIRC coupled
    to STWAVE via radiation stress). That is *not* double counting under one-way nesting —
    the product hands SFINCS the total level AT the boundary depth and SnapWave adds what
    develops shoreward. The defect is WHERE the support points sit: a distance-only screen
    admits points up to 2 km SHOREWARD of the boundary they are weighted onto. Measured, the
    WL-vs-depth slope on the open coast is −0.0047 m/m in the quiet window (corr −0.389) and
    −0.0327 m/m at the crest (corr −0.835) — so shallow points run **~+0.23 m above** deep
    ones, and only during the storm. ⚠️ Screen on depth **seaward of `open_coast_max_y`
    only**: inside a semi-enclosed bay the water is shallow everywhere, the waves are small,
    and those are exactly the points that fix an under-forced interior (corr −0.371 there).

24. **A linear interpolation between two exterior anchors cannot produce an interior
    maximum.** This is the whole reason for `v1_5_raritan`. NOAA harmonics put the Raritan
    interior tidal maximum at 0.732–0.761 m, above BOTH outside anchors, so a lobe forced
    that way is under-forced by construction. Forcing it harder closes the deficit and then
    overshoots, which is what over-forcing looks like when the real problem is being forced
    at all.

25. **Linear interpolation is NOT a meaningful error source on the OPEN COAST** — tested
    with a product against an interpolant built from that same product at the same two
    points, so its own bias cancels. ⚠️ That result does not extend to a semi-enclosed
    amplifying basin. Do not use it to defend an interior boundary.

26. **`zb` is NaN on SFINCS-inactive faces**, so any hm0 comparison must restrict to faces
    active in *both* runs.

27. **The tide/drain discriminator is the FRACTION OF TIME THE SERIES RISES.** `max - min`
    over a window reports a monotonic spin-up drawdown as a tide, and a de-trend leaves a
    bowed residual that still looks like a range while counting turning points is defeated
    by numerical wiggle. A tide floods and ebbs; a drain only ebbs. Discard the first 12 h of
    a run before measuring anything tidal — a window opening during spin-up inflated EVERY
    phase lag by ~13 min.

28. **Two of the interior obs points snap to DRY BANK cells** (`point_zb` +0.99, +1.14,
    +1.79 m). That does not invalidate the PEAK — at the crest the water surface is locally
    continuous, so a bank cell and the channel beside it share a `zs` — but it is fatal for
    the pre-storm tide, which never reaches such a cell at all. `ObsGauge.series_source`
    records which source is right per gauge.

29. **Never rank a timing-shifted arm on a pre-failure peak.** An arm that crests earlier
    lands more of its crest before a dead gauge's last reading, so it scores best on that
    column while having the LOWEST true peak of the set. That happened once and made the
    worst arm in a campaign look like the best.

30. **A basin's error splits into VOLUME and TILT with different causes.** volume =
    mean(err_north, err_south) → exchange / connection / boundary; tilt = err_north −
    err_south → wind stress / friction / conveyance. ⚠️ Evaluate the along-basin gradient at
    MATCHED INSTANTS. Peak-minus-peak on a basin whose ends peak ~6 h apart reported an
    INVERTED gradient and sent a whole day after a conveyance defect that did not exist; at
    matched instants the model reproduced the gradient's sign, its flip time and ~61% of its
    magnitude, and the real defect was a cumulative volume deficit.

### Operations

31. **Disk quota exhaustion never says "quota".** It SIGSEGVs jobs or silently truncates
    output maps while `sacct` reports COMPLETED.

32. **A truncated floodmap cache reads back clean and scores bone-dry** — CSI 0.00, every
    HWM "dry": a spectacular physics result that is really a broken file. Writes are atomic
    (temp + `os.replace`). ⚠️ Do not try to catch stubs by file size: a healthy floodmap is
    only 0.11–0.16× its dep raster because it is sparse, and no size band separates "sparse
    because the coast barely flooded" from "sparse because the write died".

33. **`$PROJ` is not read by the PROJ library** (that is `PROJ_LIB` / `PROJ_DATA`). This
    account's login profile exports `PROJ=$HOME/nj_sandy_sfincs` — the toolchain dir — and
    a batch script doing `NJ_ROOT="${PROJ:-$PWD}"` therefore pointed the model at another
    tree, silently, with everything still resolving. Both halves are now asserted.

34. **Import `pyproj` before `hydromt_sfincs`**, or `downscale_floodmap` can double-free.

35. **A memo one entry too small is worse than no memo, because it looks like it is
    working.** A 4-entry FIFO over 5 compared runs evicted the first while the fifth loaded,
    so every panel re-derived all five (~70 s each).

36. **Hardlinks defeat a path-keyed cache.** `Path.resolve()` collapses symlinks only, so
    a deduped subgrid tif gives every arm a distinct cache entry for one physical file.
    Key on `(st_dev, st_ino)`.

37. 🔴 **Score only where the solver actually RAN — `da_dep` will not tell you where that
   is.** The subgrid DEM carries valid bed across the whole grid RECTANGLE, so `dep > 0` is
   true on ground the mask left inactive. Every metric that reads a raster has to be told
   which is which; this is now the third place it bit (after the HWM region clip and
   `_fill_inactive_holes`). MOTF was scoring unsimulated ground in **both** directions:
   unreachable MOTF-wet booked misses the model could not have hit, and — the one nobody
   was looking for — **`downscale_floodmap` bleeds**, painting zsmax onto low ground under
   INACTIVE faces, which booked FALSE ALARMS the solver never computed. Measured 2026-08-20:

   | | removed | of which MOTF-wet | of which model-wet (bleed) | CSI | POD | FAR |
   |---|---|---|---|---|---|---|
   | `v1_5_raritan` premier | 76.6 km² | 2.56 km² | 0.0018 km² | 0.662 → **0.685** | 0.789 → **0.821** | 0.195 → 0.195 |
   | `v1_monmouth` fixture | 30.9 km² | 2.78 km² | 3.68 km² | 0.638 → **0.684** | 0.766 → **0.793** | 0.208 → **0.167** |

   🔴 **The screen is the run's own `msk`, NOT a region polygon.** The active mask is region
   + `mask_zmin` + always-active boxes, and `include_polygon` only ever ADDS cells, so the
   mask legitimately extends past the polygon — on `v1_monmouth` the registry region is
   2,494 km² against the run's own 2,909 km², 415 km² apart, and the bleed sits up to
   1.45 km outside both. Either polygon is wrong on one domain or the other;
   `validate.simulated_mask` is wrong on neither and cannot go stale against the run.
   `motf_km2_unsimulated` reports what was removed — quote it beside the CSI.
   ⚠️ **Correction (2026-12-21): the "bleed" column was mostly a sampling defect.** MOTF cells off the
   model's north-up map read the map's EDGE pixel (an index clip), and rioxarray's north-up grid
   dropped part of every rotated map. On the v1_monmouth native map 3.571 of the 3.57 km² "model-wet,
   unsimulated" lies off the map; on the fixed grid (`validate.core.north_up_grid`, off-map cells
   unscored, one sampler `metrics.motf_gather_index`) the bleed is **0.0027 km²**. `simulated_mask` is
   still the right screen; the effect it removes is ~1000× smaller than the table says. Since the fix
   `motf_km2_unsimulated` counts unsimulated MOTF ground inside the map (active faces + 5 km), so it is
   NOT comparable across 12-21 or across domains. The 08-20 table rows are kept as measured.
   (`logs/fable_review_2026-12-21/scorer/REPORT.md` A2–A3.)

   🔴 **The scoring BED must cover every active face.** hydromt writes
   `dep_subgrid_lev3.tif` only under the finest faces; a scorer on it treats every coarser
   face as off the grid. On v3 (08-29) lev3 covered 10 % of the rectangle; 51 of 140
   in-region HWMs (all on active faces, 49 wet) had no lev3 coverage — n 63 → 94 once the
   merged all-level `dep_subgrid_merged.tif` was used — and the truncated frame FLATTERED
   extent AND hid skill: CSI 0.83 → 0.70 on the full frame, hits 359 → 702 km². Never quote a
   lev3-only extent score beside a merged-frame one. v4 scores on the lev2 lattice (3.125 m,
   each pixel the mean of its 2×2 lev3 pixels): the 1.56 m bed is 77 GB as float32 and the
   validate peaks at ~10× its raster (v3 99 G; v4 191 G on 3.125 m). 🔴 **Every floodmap before
   2026-11-12 was on that bed's FIRST OVERVIEW (6.25 m on v4), not 3.125 m:** hydromt's path-mode
   `downscale_floodmap` opens `dep` with `overview_level=0`, which in rasterio is the first 2×-shrunk
   overview; its averaging puts building height into 1-pixel streets, which come out dry
   (`logs/floodmap_fix_2026-11-12/README.md`; fix `validate.core.downscale_floodmap_native`). Rows
   since carry a `floodmap` label (`native 3.125 m`); unlabelled rows are the overview — never pool
   the two. On four v4 arms the native map moves CSI +0.006…+0.009, POD +0.008…+0.009, HWM RMSE
   −0.007…+0.003 (median, 50 m; `table.md` there); gauge / tide keys do not move. The NJ-only MOTF sheet
   reads NY land as confidently dry (pixels are only {0,1}); v4 screens with a validity
   raster where the NJ-only DEM has data (`Domain.motf_valid_tif`), because a box staircase
   cannot follow the DE/PA river border — the inherited `staten_island` box held 41 km² of NJ
   land on v4.
   🔴 **The validity raster does not see HOLES in the sheet itself.** Over the Salem County
   marshes (Mad Horse Creek, Hancocks Bridge, Artificial Island; UTM 18N x 445–466 km,
   y 4356–4399 km) the MOTF render has rectangular, straight-edged gaps (a 1.4 km vertical seam
   at x 463.2 km) where marsh that certainly flooded reads 0 — on the v4_refreeze premier 108 of
   the 236 km² false alarm (104 of 156 km² sea-connected) and CSI 0.728 vs 0.780 with that box
   out (2026-10-11, `logs/notebook_qc_2026-10-11/`). A seam scan (MOTF 1|0 edge ≥ 900 m straight,
   model wet both sides) finds no other on v4. **The holes are FEMA's, not our render's:** the
   original MOTF NJ 3 m depth grid (`nj3m0214c`, ArcGIS item 3cc3b170…) is NoData there and
   matches our render at CSI 0.992 in the box; every other copy online (FEMA tile cache and final
   vector tiles, both Rutgers services) has the same holes, and `data.femadata.com/MOTF` is gone
   (410). Their edges fall on the NJ State Plane 5,000 ft grid (the NJ lidar tile index): whole
   DEM tiles were missing when FEMA differenced its surface, so the sheet there is UNKNOWN, not
   dry. Screened since 2026-10-11 by `Domain.motf_gap_boxes_xy` → the validity raster
   (`logs/motf_gap_2026-10-11/README.md`).

38. **The Keansburg overshoot is MISSING FLOOD PROTECTION, not bad elevation data — and
    MOTF makes the same error, so it cannot arbitrate it.** Diagnosed 2026-08-20,
    `scripts/diagnose_keansburg.py` → `reports/keansburg/` (both retired 2026-09-21, in git history). Three marks read obs
    ≈1.55 m against a modeled ~3.3 m (residuals +1.67…+1.77, the worst on the domain);
    every neighbour within 2 km (obs 3.6–4.4 m) validates to ±0.5 m.

    - **The bed is right.** On five shore-normal transects the model's subgrid crest
      matches USACE 2010 1 m lidar to ±0.05 m and CUDEM to ±0.3 m everywhere — the
      Keansburg beachfront dune stands 6.0 m in the model, exactly as surveyed. The
      earlier "the 100 m cells average the berm away" hypothesis is REFUTED at the
      dep level (the cell-EDGE flux tables remain unexamined).
    - **All three marks sit in the pocket BEHIND the USACE Keansburg protection**
      (levee + Waackaack Creek tide gates; 6155 is literally "upstream, right of
      wooden walkway bridge" — a creek mark). The corridor at lon −74.136 has no
      continuous barrier above ~2.9 m in ANY product, so with no structures in the
      build the pocket connects to the bay and equilibrates to bay level (~3.3 m).
      In reality the gates + levee throttled the inflow and the interior stopped at
      ~1.55 m. The marks are consistent with each other and almost certainly REAL.
    - **MOTF floods the pocket too** — wet at all three marks — because a bathtub has
      no structures either. So extent agreement is high exactly where the levels are
      most wrong: local CSI 0.768 (better than the 0.685 domain figure), model wet
      9.11 km² vs MOTF 7.86 km² in the Keansburg box, FA 1.74 km², miss 0.49 km².
      An extent product cannot see a volume-limited flood; only the marks can.
    - ⚠️ 6156/6133 are q3 (outside the q≤2 headline set); **6155 is q1 and IS in it**,
      contributing the largest single residual to `raritan_bay`'s RMSE 0.452.

    **Remedy adopted (user, 2026-08-20): the weir delta arm — and the smoke PASSED.**
    `sfincs.weir` = the protection line traced along the USACE-2010 lidar ridge (89
    vertices, lon −74.150..−74.128, crest = max(ridge, 2.9 m) — the 2.9 floor closes
    the Waackaack gate reach at the measured adjacent levee crest; cd 0.6; the line
    deliberately stops WEST of East Keansburg, which genuinely flooded to 3.57 m).
    No z/mask change — fingerprint UNMOVED, verified on the staged copy.
    - ⭐ **The quadtree Faber engine HONORS `weirfile`**: `diag-nowaves-keansburg-weir`
      logs `reading weir file` → `217 structure u/v points found`, output WHOLE.
      (Checked because of the obs-point silent-drop scar — an accepted-input log line
      is the only proof a staged file was read.)
    - **Effect at the pocket marks: 3.27–3.38 m → 2.48–2.49 m** (residual +1.7/+1.8 →
      **+0.9**). The pocket is now overtopping-limited instead of filling to bay
      level — half the error; the remainder says the real crest/gates outperform a
      2.9 m broad-crested weir at cd 0.6.
    - ⚠️ Marks 2–5 km WEST of the weir moved by −0.2..−0.3 m between the two nowaves
      runs. Do not attribute that to the weir: it is inside this basin's known
      arm-dependent seiche phase (§40). The local capping is 3–4× that band.
    - ✅ **The waves-on decision run agrees (2026-08-21,
      `diag-premier-keansburg-weir`; pre-reg
      `reports/keansburg/preregistration_weir_decision.md`).** Pocket marks
      3.27–3.38 → **2.45–2.46 m** (residual +0.87–0.91); Keansburg box
      (−74.155..−74.105, 40.425..40.455) CSI 0.761 → **0.783**, FA 1.28 →
      **0.52 km²**, miss 0.24 → 0.68 km² (MOTF floods the pocket too, so correctly
      drying it books misses against the reference's own error). Domain-wide: HWM
      Δ RMSE +0.007 m [−0.114, +0.120] paired n=46 — a wash inside the bay ringing
      band (§40); MOTF CSI 0.7108 → 0.7044
      with FAR improving 0.1764 → 0.1682. Promote-vs-delta is the user's decision.
    - ✅ **PROMOTED 2026-08-21 (user decision).** The weir is in the TEMPLATE so every
      arm inherits it; the verified weir runs were adopted as `naccs-premier` /
      `naccs-nowaves` (pre-weir runs banked as `preweir-*`;
      `metrics_2026-08-21_pre_weir_rebaseline.csv`). Headline now: HWM RMSE 0.4084 /
      bias −0.037, CSI 0.7044 / FAR 0.1682. Durable source
      `data/structures_v1_5/keansburg_weir.weir`; `model._ensure_weirfile_key` keeps
      the inp key alive across re-staging (`tests/test_weir_staging.py`).
    - 🔴 **v4 LOST the weir (found 2026-10-06; every v4-mesh run before the 10-06 re-baseline).**
      The weir was never a domain field: a hand-placed `frozen_mesh_v3/sfincs.weir` that staging
      copies; `frozen_mesh_v4` (09-28) got `sfincs.obs` by hand but not the weir. Run B: pocket
      marks 6133 / 6155 / 6156 peak 3.32–3.36 m vs v3's 2.60–2.61 (obs 1.55–1.58) — the pre-weir
      numbers again; 6155 is a headline mark. Restored 10-06: `data/structures_v4/sfincs.weir`
      (Keansburg byte-identical + the OVERPECK TIDAL DAM, crest 1.74 m NAVD88 = 6.7 ft NGVD29 via
      VDatum, Cd 0.6) copied into `data/frozen_mesh_v4/`; the engine keeps 212 + 4 crossings
      (`logs/refreeze_2026-10-06/structures/`). Not a fingerprint change (z, mask only).
    - 🔴 **Staging ROUNDED the weir (found 2026-10-07; every staged arm on every domain before
      it).** `finalize`'s `sf.write()` re-emits `sfincs.weir` through float32 at one decimal:
      crests ±0.05 m (Keansburg mean −0.001 m; the Overpeck dam 1.74 → 1.70 m on all 4 points),
      northings ≤ 0.5 m; the same three structures and point counts. v3's premier carries the
      rounded file. `model.restore_weir` now puts the pre-write bytes back
      (`tests/test_weir_restore.py`); the 7 `v4_refreeze` arms were restored by hand before
      their solves. A v3 arm staged after 10-07 differs from the premier by this rounding.
    - **v4 since 2026-10-24 (user): the full Keansburg system on the USACE NLD centreline**
      (`data/structures_v4/sfincs.weir` = `keansburg_thornes_nld_2026-10-23.weir`; why:
      `logs/thornes_creek_2026-10-23/README.md`) — + the Thornes Creek reach, the navigation gate
      on the NLD line, the Pews railroad stop logs CLOSED. Two ASSUMPTIONS: stop logs in, gate
      closed. Engine: 412 structure u/v points. As drawn the pocket is WATERTIGHT (it fills by
      rain only; observed ~1 m more — dune breaching is not modelled), so its three marks
      6133 / 6155 / 6156 are NOTED `leak` marks (`metrics.HWM_MARK_NOTES`): they no longer test
      the levees.
    The nowaves weir run scores HWM RMSE 0.3867 (`extent_admissible=False`). The weir
    lives in the TEMPLATE, not in the premier alone, because a premier-only weir would
    confound premier-vs-nowaves forever.
    Not indicated: bed burn (the bed already matches the lidar — nothing to burn
    short of inventing a crest the survey does not show). ⏸️ Raising the `bay_fringe` gate
    past zmax 2.0 (which excludes every berm crest on this shore) is a deliberate future
    change, declined for now: the user kept 2.0 verbatim on v3 and v4 for parity with v1.5
    (2026-08-31).

39. **The FA "disconnected = rain" classifier is VALIDATED against a rain-off run —
    and the rain share was an undercount.** The classifier (`validate/fa_decomp.py`): each
    false-alarm pixel is split by whether its water EVER had a wet surface path to tidal
    water — `hmax` is a running max, so its footprint is the union of everything ever wet,
    and a wet component that never touches the sea got its water from rain or runoff. MOTF
    is a surge-only bathtub and cannot contain rain ponding. First read (v1.5 rebaselined
    premier, pre-weir): FA connected 3.45 km² (30 %), never connected 7.96 km² (70 %);
    `motf_far_connected` 0.061 vs `motf_far` 0.176; `motf_csi_connected` 0.795 vs 0.711;
    `naccs-nowaves` disconnected 7.49 km² (rain is arm-independent). Measured 2026-08-21,
    `scripts/measure_rain_share.py` (retired 2026-09-21, in git history; pre-registered in
    its docstring) → `reports/rain/rain_share_v1_5_raritan.csv` (also retired);
    `naccs-premier` vs `diag-premier-norain`
    (both PRE-weir; byte-identical staging minus `netamprfile`), on the MOTF grid under the
    `motf_metrics` screens ∧ simulated-in-both. Ground truth: wet-in-premier ∧
    dry-in-norain (`DEPTH_MIN` threshold).

    | field | value |
    |---|---|
    | FA total | 11.40 km² |
    | **FA rain share (ground truth)** | **75.7%** (8.62 km²) |
    | `disc_precision` — P(rain-true \| labelled disconnected) | **0.991** |
    | `disc_recall` | 0.914 |
    | FA within 5 cm of the wet threshold (flip-marginal) | 1.35 km² |
    | rain share of the WHOLE premier wet extent | 19.7% |

    So `fa_decomp`'s connectivity heuristic is a near-perfect rain detector here:
    99% of what it excuses is genuinely rain, and it misses 9% of the rain-true FA
    (conservative in its claimed direction — the 70 %-of-FA first read above was an
    undercount of the true 75.7%). The `motf_csi_connected` /
    `motf_far_connected` keys therefore mean what they say. ⚠️ Conditions: one
    domain, one storm, infiltration OFF (`model._infiltration_keys` strips hydromt's keys
    on every domain but v4, §59), and both runs share `zsmax` sub-hourly behaviour except where rain
    itself changes it. ⚠️ Runs accepted on the user's visual inspection + the
    `output WHOLE` audit, 2026-08-21, waiving the >26 h three-clock re-audit
    (neither diag run ever had a halk submission against its directory).

    **v3 (2026-09-03, same script, `NJ_DOMAIN=v3`, premier vs `diag-premier-norain`, solve
    61190532):** FA 202.5 km², rain share **93.7%** (189.7 km²), `disc_precision` 0.992,
    `disc_recall` **0.620**, flip-marginal 28.2 km², rain share of the whole wet extent
    27.1%; `motf_csi` 0.710 → 0.809, `motf_pod` 0.894 → 0.824. The PRECISION claim holds
    on both domains; the RECALL does not carry — on v3, 84 km² of rain-true FA is
    "connected" (rain-fed marsh and creek cells contiguous with the surge-wet body), so
    `motf_far_connected` still contains rain there. The script now writes
    `reports/rain/rain_share_<domain>.csv`, one file per domain. Rain-off also costs v3
    real flooding: `motf_pod` −0.07, because 7 % of the MOTF-wet area (marsh platforms) is
    reached only with rain on, and Monmouth's coastal-lake marks are rain-filled
    (`south_coast` 4 of 4 dry rain-off, bias −2.19; `hwm_rmse_scored` 0.384 → 0.754;
    `atlantic_oceanfront` unchanged). On v3 `motf_csi_connected` (0.807 premier / 0.811
    norain) is the fairer extent number for a compound run, with the recall-0.62 caveat.
    ⚠️ A rain-off run also **re-rings the
    Raritan Bay seiche (§40)**: with rain OFF the bay peaks moved +0.3–0.4 m (Great Kills
    3.68 → 4.02 m) while ocean stations did not move, and the his difference is a 40–60
    min oscillation present from hour 3 of the window, before any rain fell. Never read
    bay HWM deltas off a rain-on/off pair.

    **v4, Model 1.1.0 (2026-11-12, infiltration ON, native 3.125 m floodmap, pixel cross-tab of
    1.1.0 vs its rain-off twin on the MOTF lattice; part 4 (o)):** rain-true FA 71.9 km² (64 % of
    113.3); `disc_precision` **0.85** (60.2 of 71.1 km² disconnected), `disc_recall` **0.84** —
    the precision claim is weaker here than on v1.5 / v3. The 10.5 km² that stays disconnected
    without rain is non-tidal lakes and river reaches fed by inflows or the start (Lake Lenape),
    which FEMA counts as land. Rain off again costs real flooding: POD 0.868 → 0.845, 31.4 km².

40. ⭐ **The Raritan Bay sub-hourly motion is a REAL, COHERENT basin oscillation — not
    numerical chatter. `zsmax` scoring in the bay STANDS; what is fragile is its PHASE
    between arms, not its envelope.** Measured 2026-08-21,
    `scripts/diagnose_bay_seiche.py` (retired 2026-10-15, in git history), pre-registered at
    `reports/seiche/preregistration_bay_seiche.md` (written before any number) →
    `reports/seiche/bay_seiche_{stations,pairs,windows}.csv`,
    `reports/figures/bay_seiche_diagnostic.png`. Read off `diag-nowaves-fasthis`
    (`dthisout=60 s`, 14 accepted obs points, six on the Raritan Bay deep axis over
    11.6 km; SLURM 60693810, hal0344, `output WHOLE`).

    **Primary field — where the excess lives in FREQUENCY.** No physical mode of a 12 km,
    6–16 m basin has a period under the 120 s Nyquist of a 60 s record, so if the
    `zsmax` excess is resolved at 60 s it cannot be sub-timestep noise:

    | | `zsmax` − hourly | 60 s max − hourly | `recovery_frac` |
    |---|---|---|---|
    | axis, median (5 clean pts) | — | — | **0.985** (min 0.950) |
    | `rb_axis_559k` ⚠️ | 1.867 m | 0.536 m | 0.287 |
    | open-coast control | 0.026–0.244 m | ≈ same | 0.98–1.00 |

    **≈ 98% of the excess is motion the record resolves.** The pre-registered threshold
    was 0.7.

    **Secondary — it is coherent, and organized at ALL times.** Magnitude-squared
    coherence between the axis ENDS (11.6 km apart) γ² = 0.934 at 10.4 min, band mean
    0.437 against a 95% noise floor of **0.084**. Split by window (post-hoc), every pair
    is coherent in the quiet pre-storm window as well as at the crest (band means
    0.48–0.80, floor 0.26) — so this is a persistent tidally-driven oscillation the storm
    amplifies 2–5×, not something the storm creates. Bay `hp_std` 0.067 m vs open-coast
    0.016 m, and 0.040 m in the bay even pre-storm (7× Shark River). Adjacent lags are
    **mixed-sign and only ~8% of a period**, i.e. quasi-standing rather than progressive;
    implied speeds 9.4–28.7 m/s straddle `sqrt(g·h)` = 11.7 m/s. Dominant periods 34–60
    min, 4 of 6 axis stations within ±20% of 40 min.

    🔴 **What this does and does not license.** It licenses reading a single arm's bay
    `zsmax` as real water. It does **not** retract the arm-comparison caution: a real
    seiche has a phase, `zsmax` is a running max that samples that phase, and a local
    perturbation re-rings the basin — which is exactly why instantaneous |Δzs| between
    two arms reaches 1.32 m while their crest PEAKS differ by only 0.03–0.15 m. **The
    envelope is robust; the phase is not.** Continue to compare bay arms paired and to
    treat a bay-wide Δ inside ±0.1–0.4 m as unattributable. The size of it, on v3 (pre-repair,
    container engine): Δpeak at the NY bay gauges for four single-flag perturbations —
    rain-off +0.27..+0.41, waves-off −0.18..−0.26, STWAVE for CORA −0.11..−0.26, buildings
    +0.15..+0.28 m. In the buildings pair the his difference exceeds 0.2 m from 44 h before
    the crest with mean Δ −0.005 m and an unchanged 3-h high-pass envelope.

    ⚠️ **`rb_axis_559k` is a discharge-injection artefact, flagged not dropped.** It sits
    **253 m** from the Raritan River source (Qmax 110 m³/s) and carries a single-face,
    sub-2-minute 1.33 m `zsmax` spike its own 60 s series never sees; neighbouring faces
    do not share it. ⭐ **No scored HWM mark is within 500 m of any discharge source**
    (closest 674 m, n=46), so this contaminates no score — but a station or mark inside an
    injection zone reads the source, not the basin.
    **Per domain** (`scripts/source_proximity.py`, staged sources, 500 m;
    `reports/source_proximity_<domain>.csv`): v1.5 0 of 46 (above); **v3 1 of 140
    in-region marks — HWM 6044, 49 m from the Absecon Creek source (01410500)**, 0 of 25
    gauges; **v4 0 of 166 marks, 0 of 48 gauges, closest mark 2.4 km** (6563, Darby
    Creek source 01475548) — v4 injects at the heads of tide where the ring cuts each
    river, so its Absecon source sits 3.2 km above 6044.

    ⚠️ Conditions: ONE arm (waves-off, PRE-weir), one storm. This establishes what the
    motion IS; it does not by itself explain why two arms ring differently. The axis
    follows the **dredged navigation channel** (10–16 m in a bay of ~6 m), so "coherent"
    is established along the channel — the flank points (Arthur Kill mouth, Great Kills)
    agree, which is the check that it is not channel-only. Peak-period resolution is
    limited by the 61-min high-pass: three stations peak at the 60-min band edge.
    ⚠️ The Merian consistency note in the script output (half-wave 33 min on the sampled
    channel vs observed 34.3 min) is **post-hoc with free parameters chosen after seeing
    the answer** — suggestive, never quotable as a match.

    ⚠️ **STATUS recorded that SFINCS silently dropped the six `rb_axis_*` points. That was
    wrong** — the run's own log lists `observation point 1..14` and `wc -l sfincs.obs` is
    14. The acceptance check (log lines vs `wc -l`) is still the right guard and now
    passes; no re-run was needed.

41. 🔴 **Bay-margin refinement is a WAVE-SETUP control, so a refinement change is a
    PHYSICS change — never just a sampling change.** When `refinement_v3.geojson`
    silently dropped v1.5's 25 m `bay_fringe` / `shrewsbury_navesink` /
    `coastal_corridor` bands (STATUS 08-31), SnapWave generated ~+0.5 m of setup at the
    peak inside the enclosed bays where v1.5 has ≈0 (Sandy Hook +0.51, Great Kills
    +0.52, premier − nowaves peak-to-peak) — waves breaking on a 50 m-resolved bay
    shore instead of 25 m. Restoring the bands VERBATIM and re-running (2026-09-01)
    **halved it** (0.19 / 0.26; open-coast control Sea Bright 0.14 → 0.13, unmoved —
    the pre-registered signature), pulled the spurious pre-storm tide-range deficit
    from −0.40 m to −0.04 m at Sandy Hook (setup was propping up the low waters), cut
    HWM RMSE ~0.03 m on every arm, and erased the systematic v3-above-v1.5 offset on
    the 46 shared marks (mean paired delta +0.122 → −0.065; Monmouth-side sign-test
    P 0.011 → 0.152). ⚠️ A residual ~+0.2 m of bay setup vs v1.5's ≈0 REMAINS,
    unattributed — candidates are the still-coarser bay interior (≈50 m vs ≈36 m mean
    face) and the 36-point wave boundary. Conditions: v3 vs v1_5_raritan, premier /
    nowaves arms, Sandy window, his-file peaks; STATUS 09-01. The operational rule this
    bought: **when a domain claims comparability with a predecessor, diff the two
    refinement polygon LISTS by name before freezing** (CLAUDE.md §5) — every
    fingerprint guard passed while the meshes disagreed, because the fingerprint seals
    the mesh you BUILT, not the one you meant.

42. **The two admissible wave sources are NOT separated on v3 HWM RMSE — the tie is
    paired-measured, not assumed.** CORA − STWAVE ΔRMSE −0.0156 m, 95% CI
    [−0.0407, +0.0107] on the 94 shared marks (B=200k,
    `logs/paired_bootstrap_v3_prem_stwave.log`, 2026-09-01): CORA leads every point
    estimate and the CI includes zero, the same shape as the v1.5 boundary comparison —
    quote the point estimate WITH the CI, argue any preference structurally. Where they
    DO differ is bias (−0.156 vs −0.218) and it is concentrated in the Raritan lobe
    (Great Kills peak err −0.07 CORA vs −0.60 STWAVE), consistent with STWAVE grid 07
    (NY Bight) running low against the other grids where they overlap: median max|ΔHs|
    2.5 m (02∩03), 2.6 m (02∩07), 3.7 m (03∩07); shared points took the grid whose centre
    they are nearest; `alpham` was read as nautical-FROM by inference (10-28 00:00: waves
    28°, wind 64°), not documentation. Both rows are CONTAINER-engine, waves misdirected (§43).
    Waves-on vs waves-OFF IS separated, on every engine: container (misdirected) ΔRMSE
    −0.0463 [−0.0718, −0.0170]; fixed engine, old band, IG off (`wave-noig` − nowaves)
    −0.051 [−0.073, −0.033]; fixed-engine premier, repaired mask −0.064 [−0.086, −0.042]
    (§48). Waves are real skill on this coast; which admissible product supplies them is
    not decidable from these marks.

43. 🔴 **SnapWave's wind mode REPLACES the imposed wave direction with the domain-mean
    wind direction** (SFINCS v2.3.3 through v2.4.1 and `main`; introduced by PR #194,
    2025-06-11, the one-day fix for issue #193). With `snapwave_wind = 1` the engine keeps
    the boundary Hs, Tp and spread we impose but launches the spectrum in the direction
    the WIND is blowing from. Measured on v3 (`wave-shelf-steps`, wind on, vs
    `wave-nowind+wave-shelf-steps`, same mesh, band and `.bwd`; energy-weighted mean of
    the boundary-cell `wavdir` vs the Hs-weighted mean of the imposed `.bwd`, ERA5 vector
    mean for the wind; `scripts/snapwave_direction_check.py direction`, 2026-09-11, full
    73-hour maps):

    | hour | imposed `.bwd` (from) | wind-ON `wavdir` | wind-OFF `wavdir` | ERA5 wind (from) |
    |---|---|---|---|---|
    | 10-28 06:00 | 155 | 45 | 155 | 52 |
    | 10-28 12:00 | 164 | 34 | 164 | 36 |
    | 10-29 00:00 | 175 | 35 | 175 | 40 |
    | 10-29 12:00 | 179 | **9** | 179 | 19 |
    | 10-30 00:00 | 167 | 97 | 167 | 145 |
    | 10-30 06:00 | 126 | 171 | 126 | 172 |
    | 10-30 12:00 | 116 | 176 | 116 | 179 |

    Wind-off matches the imposed direction to within the 5° bin on all 73 hours; wind-on
    matches it on 0 of 73 (worst |Δ| 170°) and tracks the wind instead. The wave FORCE on
    the −9 m shelf turns with it (wind-on alongshore, wind-off onshore), so the energy is
    rotated, not just the label. During Sandy's approach the swell came from the S–SSE and
    the wind from the NE, so wind-on sent the swell down the coast: entry-band transmission
    0.63–0.88 vs 0.82–0.99 wind-off, −9 m shelf 0.16–0.36 vs 0.22–0.44 of the imposed
    height; at landfall (wind and swell both from the SE) the two agree. Wind-on also hit
    the iteration cap on 36 of 145 SnapWave calls (8 wind-off) and carries hm0 blow-ups.
    The likely source (a hypothesis from reading the code, never tested): the interior
    solution is stored by bin index too, so a wind swing between calls rotates the
    previous solution used as the initial guess. The patched engine still caps (§44).

    **The mechanism** (`source/src/snapwave/snapwave_boundaries.f90`, tag `v2.3.3` =
    `091f531a`), in `update_boundary_conditions`: (a) `update_boundary_points` builds the
    per-support-point spectrum `eet_bwv` as a `cos^m` bump on a θ grid centred on the
    Hs-weighted imposed direction `wdmean_bwv`; (b) `update_wind_field` forms the
    speed-weighted mean wind direction `u10dmean`; (c) `if (wind) make_theta_grid(u10dmean)`
    re-labels the bins around the wind WITHOUT rebuilding `eet_bwv`; (d)
    `update_boundaries` copies the spectrum to the boundary cells BY BIN INDEX. Net: the
    imposed spectrum is rotated by `u10dmean − wdmean_bwv`. With `snapwave_sector = 360`
    nothing is clipped, only rotated; a narrower sector also clips swell more than
    sector/2 from the wind. There is no input-file workaround — the bump always lands on
    the grid centre whatever the `.bwd` says. Before PR #194 the guard was
    `if (ntwbnd > 0) make_theta_grid(wdmean_bwv)`, which was correct.

    **Breaking is NOT the sink and friction is unchanged**: Baldock reconstructed per
    depth bin from `hm0 / tp / snapwavedepth` with the engine's own `Hmax = γ·h` form
    gives Qb = 0.0000 (p90 ≤ 0.003) in every band bin in both runs, and the friction
    dissipation `0.28·ρ·fw·u_orb³` (0.6–12 W/m²) is identical between them. The
    wind-off run "won" on the shelf by getting the DIRECTION right, not by physics.

    **Consequence for the record**: every wind-on arm scored to 2026-09-10 — v1.5 and v3
    `naccs-premier`, `wave-stwave`, `bed-buildings`, `diag-premier-norain`,
    `wave-shelf-steps`, `wave-fw01+wave-shelf-steps` — imposed its waves in the ERA5
    domain-mean wind direction. Their numbers stay in the CSVs, flagged
    `snapwave_direction = wind`, and are re-baselined deliberately on the fixed engine
    (the native patched v2.3.3 build tagged `nj-winddir-fix-1` in its `Build-Revision`;
    STATUS 09-10 PM, the 09-10 evening plan). The §4 ΔCSI and every "waves-on" HWM
    number before that epoch are numbers for MISDIRECTED waves. Diagnostic:
    `scripts/snapwave_direction_check.py` (`direction` is the pass/fail table; `bands`,
    `breaking`, `convergence`, `force` are the supporting reads).

    **Measured effect of the fix (2026-09-13, `bed-nobuildings+wave-fw02+wave-noig` = the
    `wave-shelf-steps` configuration on the patched native build, full 73-hour window,
    STATUS 09-13):** direction 73 of 73 hours within 5° (worst 0.0°); the −9 m shelf at
    10-29 12:00 carries 1.01 / 0.83 / 0.70 / 0.64 of CORA's −10 m wave at Sea Bright /
    Atlantic City / Ocean City / Sea Isle against 0.48 / 0.47 / 0.36 / 0.34 unpatched and
    0.83 / 0.79 / 0.67 / 0.56 wind-off (`scripts/wave_shelf_reference.py`); spike
    cell-hours 63 k vs 599 k; cap-hits 55 of 145 (36 unpatched, 8 wind-off). The HWM score
    did NOT move: paired ΔRMSE +0.014 m [−0.006, +0.035] (n 94, median, 50 m). What moved
    is WHERE the water is: the NY bay gauge peaks (Great Kills, Arthur Kill mouth, the
    Narrows) drop back to the waves-off values and the open coast rises 0.03–0.09 m — the
    unpatched engine's 0.1–0.16 m bay-peak lift was the radiation-stress explosion of §44,
    not setup. In the bay the fixed engine still sits 0.24–0.69 m under CORA's SWAN at the
    peak (Lower Bay N, Sandy Hook Bay pocket, Raritan S; `scripts/snapwave_bay_census.py`
    boxes): SnapWave refracts but does not diffract, so little swell rounds Sandy Hook.

    **The patch** (`hpc/patches/snapwave_winddir_v2.3.3.patch`, engine lineage
    `nj-winddir-fix-1`, then `nj-winddir-igk-fix-1` for the wavemaker backport, §47)
    builds the boundary spectrum centred explicitly on the imposed mean direction, AFTER
    the final `make_theta_grid`, so PR #194's wind-centred grid is kept; a lobe outside a
    sector-limited grid gives zero energy, not NaN; a one-time WARNING fires for wind on
    with a sector under 360°. It is provably a no-op with wind OFF (G2w0: every field
    bit-identical over 5.14 M wave cells × 13 steps, 25/25 iteration counts). **Not fixed,
    on either engine, wind on or off:** each boundary point is launched in ONE mean
    direction (`thetamean`), not its own `wdt_bwv(ib)`, so CORA's along-boundary spread
    (≈140–182° at one hour) collapses to its mean — mild, but real. Filed upstream as
    Deltares/SFINCS issue #362 and PR #363 (2026-09-14; `docs/upstream/`); FIXED upstream by Deltares
    PR #371 (merged 2026-10-08; spectra built on the final grid, centred on `wdmean_bwv`). Bay wind-sea on
    the fixed engine is physically sized (Lower + Raritan Bay subtidal median hm0
    0.26–0.51 m, 0.65–0.68 once the wind passes 10 m/s; wind-off 0.06–0.10), and wind-off
    removes a real process: every back-bay gauge reads hm0 0.00–0.07 m against 0.2–0.5 m
    with wind (Sandy raised ~0.5 m fetch waves in Barnegat Bay).

44. 🔴 **With IG on, SnapWave does not repeat itself unless the engine is SEEDED; seeded, it repeats
    bit-for-bit, across machines too — but a waves-on run still amplifies a NULL input change
    to decimetres at the NY-bay gauges, so every waves-on paired Δ carries a noise band.**
    (a) **Why an unseeded run never repeats.** `compute_herbers` (`snapwave_infragravity.f90`)
    builds the Herbers IG boundary from `RANDOM_NUMBER` draws for 400 wave components on every
    call; nothing seeds it and libgfortran seeds itself from the OS, so each IG-on run draws a
    different sample. The IG source is subtracted from the INCIDENT energy
    (`snapwave_solver.f90:664`, `snapwave_shinc2ig` read with default **1.0** at
    `sfincs_snapwave.f90:644`; the solver's "0=default" comment is stale), so the sample reaches
    breaking, the wave force and zs. Every bit-identical repeat on record had IG off (G1: no
    SnapWave; the `repro/` cuts incl. `G3_patched_rep`: `snapwave_igwaves = 0`); every
    non-repeating one had IG on. The bug is on upstream `main` too, still on `f3647fc` (2026-10-22), with the wavemaker draws of (j)
    (issue draft `docs/upstream/sfincs_reproducibility_issue.md`, tested on `main`:
    `logs/upstream_repro_2026-10-26/`).
    (b) **What the unseeded noise looks like** (engine `…winddir-fix-1…`, v4). Packing test
    (`logs/pack_test_2026-10-07/`, 3 h cut of run B, 13 byte-identical copies): copies differ from
    each other at the FIRST wave solve (t = 0: point hm0 Sea Bright 1.7 m, Ship John Shoal 1.0 m)
    and in point zs from the first 10 min; over 3 h, max over 6 pairs: Keansburg 0.41, Sandy Hook
    0.40, Great Kills 0.36, Arthur Kill mouth 0.25, South Amboy 0.17 m; zsmax p90 ~1 cm, p99
    ~3 cm. Lone 64-thread copies back to back on one exclusive node differ as much
    (`logs/det_test_2026-10-09/`), and 1-thread copies differ at the first call — the draw, not
    co-tenancy or an OpenMP race. On FULL runs (10-11 premier pair, `logs/premier_2026-10-11/`):
    `naccs-premier` vs `+rain-noinfil` differ 0.12 m at Keansburg in the first hour (rain
    0.008 mm/h; the waves-off pair 0.2 mm), 0.54 m at the Narrows by 12 h, a Delaware River pulse
    (Delaware City +1.4 m at 10-29 20:00) sits in one and not the other, and at the marks the noise
    is a COHERENT NY-bay shift (+0.037 m, 44 of 46 one sign) that the paired bootstrap reads as
    significant (CI [+0.028, +0.044]) — a noise band does not average out over marks.
    (c) **The fix: engine `v2.3.3-winddir-igseed-1-gf11`** = the premier's source (same compiler
    and flags) + a fixed `random_seed(put=…)` before the draws, re-set on EVERY call: the same
    component sample at every point and call, independent of restarts, `dtwave` and boundary
    count. Diff sha `02aa32005413ad5c`; source `/scratch/tpj8/sfincs-build/src-igseed-1`
    (`git diff 091f531`). User 2026-10-15: IG stays ON in the premier, fixed by seeding. A new
    binary is a new engine label — re-baseline every arm on it, never Δ against a pre-seed run.
    (d) **Seeded, it repeats** (2026-10-16, 6 h cut of `v4_refreeze/naccs-premier`, IG on,
    `logs/ig_det_2026-10-15/`, jobs 62670893 on `main` hal0396 and 62670930 on Camden halc073,
    icelake 8352Y): two identical copies are STRICT (zs, zsmax, hm0 maps, 48 points, SnapWave
    iterations 50 11 42 6 50 13 16 in both), and every seeded and waves-off `sfincs_his.nc` is
    byte-identical BETWEEN the two clusters.
    (e) **Seeded, it is still ill-conditioned waves-on.** `rhoa` 1.25 → 1.2501 (wind stress
    ×1.00008), same jobs. Waves ON: 7 of 48 points > 10 cm within 6 h (Narrows SI 0.31,
    Narrows Bkln 0.28, Murderkill 0.17, Ship John Shoal 0.13, Brandywine 0.12, Bivalve 0.11 m),
    18 > 5 cm, 27 > 1 cm; zsmax map p90 7.9 mm, p99 3.1 cm; point hm0 up to 1.4 m (Atlantic
    City). (Seeded vs UNSEEDED — one IG sample vs another — is the same size: Narrows Bkln 0.36,
    Arthur Kill mouth 0.26, Great Kills 0.22, Keansburg 0.20 m.) Iterations split from the second call (50 11 42 6 50 13 16 → 50 50 22 7 50
    50 20) — a call that converges in one run ends at the cap in the other. Waves OFF: zsmax p99
    0.18 mm; 2 of 48 points > 1 cm (Great Kills 4.7, Narrows Bkln 3.9 cm), growing after hour
    3.5. ⇒ **Seeding makes a run REPEATABLE; it does not make two waves-on ARMS comparable to
    the centimetre.** A waves-on paired Δ in the NY bays carries mm–cm on the map and cm–dm at
    single gauges in the calm first 6 h. **Through the peak (Phase 4, 2026-10-28, two full-length
    null copies `rhoa` 1.2501 / 1.2499 on `v4_refreeze` `p4-premier`, `logs/rebaseline_2026-10-19/read/out/`):**
    gauge PEAK band median 1.4 cm, max 9.5 cm (Lower Bay / Raritan / Sandy Hook 6–9 cm, Delaware
    2–6 cm, open coast and NJ back bays ≤ 2 mm); the band over the whole SERIES is larger (up to
    0.3 m mid-storm, Delaware upper river, Cape May). HWM: copy − copy ΔRMSE −0.0015 [−0.0046,
    +0.0009]; per basin, NY bays Δmean −0.03 / −0.08 m (copy − premier) — **a NY-bay mark shift
    under ~8 cm is noise**; open coast, inlets and back bays ≤ 4 mm. Face `zsmax`, all wet faces:
    p05–p95 band 0.081 m. ⚠️ Measured on the old wave bed; the swz band is re-measuring (STATUS).
    **Not the iteration cap** (2026-10-17, job 62678718 on Camden, `logs/ig_cap_2026-10-17/`; same
    cut, seeded, one null pair per setting — one draw of the noise each). `snapwave_niter` 800
    (the log's 200): calls 0 and 4 still end at the cap (the t = 0 limit cycle), the `rhoa` pair
    still splits (iterations 200 13 18 6 200 33 19 vs 200 14 25 30 19 67 11), 7 of 48 points
    > 10 cm (Narrows Bkln 0.49, Narrows SI 0.26, Keansburg 0.23 m), zsmax p90 4.3 mm / p99 2.4 cm
    (vs 7.9 mm / 3.1 cm at 200 — within what one draw can tell apart), wall +12 %. And the knob
    itself moves the answer by a noise-sized amount: niter 800 vs 200, same inputs, Keansburg
    0.39, Narrows 0.24 m. `snapwave_crit` 0.01 (the old default) is WORSE: the pair splits at 21 of
    48 points > 10 cm, zsmax p90 24 cm, and the answer moves 0.44 m (Narrows SI) from the 0.001
    run. ⇒ The amplifier is the coupled wave–flow solve itself, not unconverged calls: any change
    in the inputs or the solver settings moves waves-on bay gauges by 0.1–0.5 m in 6 h.
    (f) **Across binaries the same amplifier works on rounding.** The v3 12 h wind-on cut (IG
    off) on the container vs the unpatched native build (2026-09-12) differed by Δzs max 5.9 m,
    p99 36 cm, p90 8.6 cm, 15–20 % of active cells > 5 cm apart from hour 1, traced to a
    34,000 N/m² wave force under a spurious 20 m wave in Lower Bay (a physical force is
    O(1–10)). Every pre-09-12 wind-on row (container engine) is such a sample; every
    `metrics.csv` row carries `engine`.
    (g) **The Sandy Hook limit cycle** (a few hundred cells at the period floor cycling with
    period 2–3; STATUS 09-12) persists on the patched engine — 55 of 145 calls capped on a full
    v3 run — and the period-floor lever `snapwave_sigmax` (2 s and 3 s cuts) relocates the
    blow-ups onto the open shelf rather than removing them; the engine-side interior
    initial-guess remap is the open follow-up.
    (h) 🔴 **On v4 a capped call CAN put a ~1 m pulse into the Delaware River (2026-10-11).** In the
    premier the 10-29 18:00 call ended at the cap (error 0.88, %ok 96.1; 606 s vs ~300) and its
    field held for the hour: hm0 up to 11.3 m, 50,730 faces > 3 m within 40–50 km of Reedy Point
    (17:00 / 19:00: max 2.5–2.8 m); 20:00 capped again (error 0.32; max 6.6 m). The water answers
    with a long wave from Reedy Point / Delaware City at ~19:30 (+0.8…+1.3 m in an hour) to
    Philadelphia at ~21:30–22:00 (~8 m/s); the waves-off twin falls smoothly through it and
    observations show nothing. It rides the ebb 0.3–0.5 m under the crest at these gauges, so
    their PEAKS are unaffected; elsewhere unchecked. **Capping alone does not make a pulse
    (2026-10-27, `logs/capped_calls_2026-10-27/`):** the Phase 4 premier (seeded wavemaker engine,
    creek beds) caps 26 of 73 calls — 10-29 20:00 at %ok 93.0, 10-30 00:00 at 88.1 (capped in
    every Phase 4 waves-on arm) — yet against `p4-nowaves` the eight Delaware gauges show no
    hump: Δ ≤ 0.10–0.20 m, all on the steep flood rise after the 10-30 low, and +0.01…+0.09 m at
    the peaks (the 10-11 pair, same read: +1.25…+1.62 m). The log does not say WHERE a call's
    unconverged nodes sit, so which capped call pulses is not predictable from the log.
    ⚠️ `snapwave_niter` counts SWEEPS; the log prints `iteration` = sweep / 4, so niter 200 caps
    at a logged 50 (and prints `ended at iteration 50`).
    (i) **Pace when sharing a node** (packing test, 3 h cut of run B, one emeraldrapids node):
    1×64 threads 56 min, 4×16 copies 58–60 min each, 8×8 65–72 min each. 🔴 Side-by-side copies
    need DISJOINT cores: `engine_gate.py run` sets `OMP_PROC_BIND=spread` + `OMP_PLACES=cores`,
    so unpinned copies stack on the same cores and their serial SnapWave masters share core 0
    (~¼ speed, 2026-10-16); run each under `taskset` on its own block
    (`logs/ig_det_2026-10-15/igseed_sens3.slurm`).
    (j) **The wavemaker draws too, and a resume is a different run (2026-10-17,
    `logs/wmseed_2026-10-17/`).** `sfincs_wavemaker.f90` draws the IG (and incident) phases with an
    unseeded `random_number` once at init. Engine `v2.3.3-winddir-igk-igseed-wmseed-1-gf11`
    (`hpc/patches/snapwave_igseed_wmseed_v2.3.3.patch`, diff sha `32410c2a5f74f8d0`, binary md5
    `cbf497dc…`) = igseed + igk-fix + `nj-wmseed-1`: a fixed seed (`20121030 + 7919·i`) before
    the phase draws, and the phase computed from model time (`2πft + φ0 + dφ·t`, double) instead
    of a running single-precision sum — identical on an uninterrupted run with tstart = tref
    (toy: ≤ 0.15 mm), and it makes a resumed run's IG FORCING the uninterrupted one's (the stock
    sum restarts at the resume and scrambles every phase). Toy wavemaker case, run twice: every
    field max |Δ| 0 (old igk-fix engine: point zs 0.32 m, hm0ig 0.13 m). Resumed from a restart
    file, max |Δzs| over 2 h at the IG stations: new engine 0.10–0.17 m (r 0.91–0.92), seed without
    the phase fix 0.22–0.30 (r −0.36…0.20), old engine 0.18–0.28 (r 0.09–0.22); a toy with IG but
    no wavemaker loses 8 mm on a 3 mm signal (r 0.78–0.90). The rest is state the restart file
    does not carry (wavemaker flux filter, advection velocities, the SnapWave field, `zsm`).
    `metrics.csv` `engine_seed` reads `os-random:wavemaker` for a wavemaker run on a build
    without `nj-wmseed`.
    **On v4 (2026-10-19, job 62734681, `logs/wm_repeat_2026-10-19/`):** the 10-11 premier's inputs
    + the `snapbeach` line (8 polylines, 7,940 wavemaker u/v points; 0.4 % of run time), 6 h cut, two
    copies side by side on Camden: **bit-identical** — 30 / 31 map and 38 / 39 his variables (only the
    wall-clock `total_runtime` differs), both restart files byte-identical, the same SnapWave
    iteration counts. A copy RESUMED at 03:00 from the uninterrupted one's restart file: IG band
    (zs − 10-min mean) at 44 surf-zone points r median 0.79 (0.58–0.87) over 3 h — 0.83–0.93 in
    the first 30 min, 0.98–0.99 in the last hour, so the IG field re-synchronises within ~2 h — but
    the Narrows gauges differ by **1.99 m** (`sss_narrows_si`) and 1.05 m (`sss_narrows_bkln`), and
    Sea Bright by 0.35 m, in a CALM pre-storm window; map zs p99 0.10 m. A resumed waves-on v4 run is
    a different run: never read one in place of an uninterrupted arm.

    **The native build reproduces the container** (2026-09-11, `scripts/engine_gate.py`):
    G1 (hydromt `sfincs_compound` example, no SnapWave) is STRICT — zs / zsmax / h max|Δ| 0
    on every cell and step, patched and unpatched alike — so waves-OFF numbers are
    bit-identical across container and native. G2 (`v1_monmouth`, 12 h, SnapWave) PASSES by
    user decision: zs p99 0.32 mm, zsmax max 5.4 mm, identical boundary `wavdir` and
    iteration counts; the 0.19 m max is three boundary-ring cells 112 m inside the forced
    boundary (53 of 395,574 cells ever exceed 8 mm). Half the bulk residual is glibc's libm
    (the same binary inside the container: p99 0.08 mm), the rest the compiler/runtime.
    `engine_gate.py`'s instantaneous-max bars stay as written and fail at threshold cells by
    design; the envelope, boundary direction and iteration counts are the evidence.
    **Reading the SnapWave log:** `error` is the single worst cell's change relative to the
    field max; `%ok` is CUMULATIVE within a call (a converged cell is skipped thereafter). A
    capped call at %ok 96–99 means a few thousand of the ~3.4 M nodes never settle; at the
    storm peak it is far more. **Model 2.0.1, 2012-bed premier (job 64341533): 21 of 73 calls
    capped, including hours 42–49 consecutively (10-29 18:00 → 10-30 01:00 UTC, the NY-bight
    peak ~h 49), at %ok 99.1 / 99.9 / 95.7 / 93.2 / 99.0 / 97.7 / 89.0 / 95.2 with final error
    0.07–1.0 — at h 48 ~370,000 of 3,386,040 nodes unconverged.** The rain-off twin caps 22 / 73
    (lowest 88.3 %), the 2026-bed premier 22 / 73 (89.8 %), Irene 58 / 100 (84.0 %), Dec 2022
    70 / 103 (84.8 %) (`logs/paper_tables_2026-11-30/out/t2_snapwave_caps.txt`; audit A3 F1). The
    field from a capped call forces the flow for the next hour. The logged
    cap is `snapwave_niter / 4` (niter 200 = 50 logged iterations); raising niter 100 → 200
    bought no convergence. The limit cycle: capped calls are periodic (period 2–3, identical
    to the last digit for 30+ iterations), on cells along the channel axis in the Sandy Hook
    shadow sitting at the period floor (`tp` 1.1–1.6 s, hm0 6–23 m) — a different few hundred
    cells each hour. On a capped hour the `tp` field is not trustworthy. On a wind-on field a
    shelf |Δhm0| p99 criterion is unmeetable (the control's own spikes give p99 1.57 m); use
    site medians on cap-hit-free hours.

45. 🔴 **`snapwave_igwaves = 1` without a WAVEMAKER reaches the water only THROUGH THE SHORT
    WAVES, and on v3 that path measured nil at the marks; the IG field itself is never handed to
    the flow.** The wave force SFINCS receives is built from the short-wave breaking dissipation
    alone (`snapwave_solver.f90:908`, `F = Dw·k/σ/ρ/h`); the IG balance (§A2 of Leijnse et al.
    2025, Coastal Eng. 199:104726) runs beside it and its output `hm0ig`/`tpig` is consumed by
    exactly one module, `sfincs_wavemaker.f90` — the van Dongeren & Svendsen absorbing-generating
    boundary on a `wavemaker_wvmfile` polyline (~5 m depth at high tide), which takes `hm0ig` at
    its points and `tp_ig = snapwave_tpigmean` and injects a randomly phased long-crested signal
    landward of the line. No run on the premier lineage carries a wavemaker (`grep wvm
    experiments/*/*/sfincs.inp`). BUT the IG source term is SUBTRACTED from the incident
    short-wave energy (`snapwave_shinc2ig`, default 1.0; §44 (a)), so IG on lowers the incident
    energy and moves breaking — a real path to zs, and the route by which the unseeded IG draw
    made runs differ. Its measured size at the marks, v3, 2026-09-17: premier (IG on) vs
    `wave-noig` (IG off), same binary, paired ΔRMSE +0.0005 m, 95 % CI [−0.0024, +0.0036] on 94
    marks (one IG sample of the unseeded engine). IG on costs ~4 h of a 25 h solve. User
    2026-10-15: IG stays ON in the premier, seeded (§44 (c)). What IG WOULD inject through a
    wavemaker is not yet credible: at the surge peak 976,804 cells carry `hm0ig` > 1 m (215,992
    of them SFINCS-active, median 1.24 m in the −10..−5 m band, max 2.0 m), against 0.67 m at the
    bar in Leijnse's SFINCS and 0.33 m in XBeach for a comparable storm. Any wavemaker arm is
    therefore two changes — the line AND the IG shoaling/breaking knobs (`snapwave_alphaigfac`,
    `snapwave_gammaig`, `snapwave_fwig`) — and the toy plane-beach case
    (`scripts/make_snapwave_reproducer.py`, ~1 s) is where the injected signal is read first.
    STATUS 2026-09-17, 2026-10-15.

46. ⭐ **Extending the SnapWave band north across the Sandy Hook–Rockaway apron to the Long
    Island shore is a real, one-flag HWM improvement on v3 and is the premier's boundary
    from 2026-09-17.** Paired against the Sandy-Hook-cut band on the same binary (94 marks,
    median, 50 m): ΔRMSE **−0.0145 m, 95 % CI [−0.0249, −0.0053]**, P 1.000; `sandy_hook_bay`
    bias −0.250 → −0.109, `raritan_bay` −0.296 → −0.234, `lower_bay_si_shore` −0.166 → −0.257
    (the one basin that worsens); Great Kills peak −0.56 → −0.43, Sandy Hook pre-fail −0.20 →
    −0.14; extent CSI unchanged (0.706). Mechanism: the apron (18–29 m deep, 1,671 CORA
    nodes) was wave-inactive, so nothing reached the Lower Bay entrance from the E–SE; with
    it active, Lower Bay N hm0 is +0.14 m on average over the window (≥ +0.1 m on 43 of 73
    hours, +0.3 m at 14:00/16:00 on 10-29) — but the bay still sits ~40 % under CORA at the
    surge peak (1.53 vs 2.67 m at 10-30 01:00), so the entrance is A supply path, not THE
    deficit. ⚠️ Two reads that looked like failures were the §44 limit cycle: the single
    pre-registered hour (10-29 12:00, Δ +0.05) is a trough of the hourly series, and the
    southern shelf sites differ by 0.2–0.4 in ratio only on hours where one arm had just hit
    the iteration cap — on cap-hit-free hours the four NJ sites agree to ±0.01. Any
    single-hour criterion on a wind-on SnapWave arm must name a cap-hit-free hour. The runs
    made on the old band are `wave-band-sandy-hook[+…]` in `metrics.csv`; the table before
    the rename is `metrics_2026-09-17_pre_apex_rebaseline.csv`. STATUS 2026-09-17.

47. **SFINCS v2.4.0 (Galibier) changes SHORT-WAVE BREAKING and shoreline setup far more than
    it changes IG.** On the plane-beach toy (Hs 2 m, Tp 10 s, shore-normal, wind off, IG off,
    identical `snapwave_gamma 0.7` / `alpha 1.0`), main (v2.4.2-alpha) keeps hm0 0.34 m in the
    last metre of depth where v2.3.3 keeps 0.22, and the mean water level at the shoreline is
    0.136 m against 0.026 m — five times the setup. Galibier's `snapwave_baldock_exponent`
    (default 2), `snapwave_gamma_fac_br` (0.45) and the RF-table solver are the candidates.
    Its IG-side changes (the IG wavenumber built from the short-wave frequency in v2.3.3,
    `snapwave_solver.f90:77`; `snapwave_gammaig` 0.2 → 0.7; the wavemaker orientation factor)
    move the toy by ≤ 0.02 m of hm0ig and 0.002 m of injected IG amplitude; the backport is
    `hpc/patches/snapwave_igk_wavemaker_v2.3.3.patch`, engine `v2.3.3-winddir-igk-fix-1-gf11`.
    The wavemaker itself behaves the same on both engines FOR A LINE WITH LAND ON ITS LEFT:
    nothing seaward of the line, an IG signal of ~0.3 m Hs-equivalent at −2 m from a 0.4 m
    `hm0ig` at the −4 m line. 🔴 **Orientation is the whole game, and the engines differ on a
    reversed line (2026-09-18):** land on the RIGHT of the vertex order makes unpatched v2.3.3
    inject NOTHING anywhere (a mis-oriented piece dies silently), while the backport and
    Galibier inject SEAWARD. The backport therefore carries upstream's semantics; the rule is
    "land on the LEFT", and every piece of a line must be checked against the bed
    (`logs/engine_gate_2026-09-18_wvm_orientation_v3_pieces.txt`: all 10 v3 pieces pass). Consequence:
    moving the premier to v2.4.x is a breaking/setup epoch, not an IG fix, and it must go
    through the 12 h G3 gate (`engine_gate.py`) before any score is compared across it.
    STATUS 2026-09-17, `logs/engine_gate_2026-09-17_igk_toy.txt`.
    **On v3 the epoch is REFUSED (the G5 gate, three 24 h cuts of the apex premier to 10-29 00:00,
    read 2026-09-18 against a pre-registration).** Unclamped main (`snapwave_gammax` 999) explodes at
    hour 1 with CORRECTLY directed swell — 440 k spike cells, hm0 to 38 km, |Δzs| > 1 m on 218 k
    open-ocean cell-hours, the back bays +2 m — so July's explosion was the missing clamp, not §43.
    Clamped main (`gammax 2`) is stable offshore (|Δzs| p99 0.07 m, no cell-hour > 1 m), holds the −9 m
    shelf within 0.03 of v2.3.3 at three of four sites, and lifts shoreline setup by only 1.1–1.4×
    (0.14–0.18 m against 0.13 at hour 24, Sea Bright / Atlantic City) — in the open-coast basins
    (+0.03..+0.10) and not the NY bays (−0.02..−0.10). It runs 1.7× faster with no cap-hits because
    it STOPS on `%ok ≥ 99` (`converged at iteration 3 error = 85`) where v2.3.3 iterates the error
    down, and its IG solve reports `%ok_ig 48` at "converged". The toy's 5× does not transfer to the
    real coast. v2.3.3 stays the premier engine; the wavemaker arm goes on it. STATUS 2026-09-18,
    `logs/engine_gate_2026-09-17/`.

48. **The Sandy Hook shadow marks feel the waves as much as the rest of the domain — and
    most of what they feel is OCEAN setup carried in through the entrance, not the bay wave
    field.** Paired per-mark Δ (modelled level, `naccs-premier` − `naccs-nowaves`, fixed
    engine, median estimator, 50 m, q ≤ 2) on the 28 scored marks in the zone box (lon
    −74.30..−73.95, lat 40.38..40.52): median **+0.113 m** [+0.079, +0.158], mean +0.121
    [+0.097, +0.145], all 28 positive; the 66 marks of the rest: median +0.113 [+0.102,
    +0.147]. By basin: Raritan Bay +0.08 (n 19), Sandy Hook Bay +0.21 (4), Shrewsbury–
    Navesink +0.18 (5); the two spit marks 6106 / 6140 are the largest, +0.27 / +0.24. The
    gauge series say where it comes from: over 10-29 12:00 → 10-30 06:00 the Δ at the NY bay
    gauges averages ~0 and swings ±0.4–0.8 m (the FINDINGS §40 seiche re-ring) but is
    +0.09..+0.19 at the peak hour at every one of them, matching the ocean-side lift at
    `usgs_stormtide_sea_bright` (+0.12 at peak, +0.15 mean); the back bays behind the
    barrier islands carry a PERSISTENT +0.10..+0.14 (never negative) — imported setup. So the
    zone's +0.11 is the domain-wide peak-hour lift with a local excess of ~+0.05–0.10 m in the
    pocket (`sandy_hook` +0.185 vs the oceanfront +0.118; spit marks +0.13 above the domain
    median). Consequence for Phase 4b: D3's pre-registered "< 0.05 m → drop D4/D5" line is
    NOT met, so the spread cut D4 stays on the list — but the number a diffraction fix can
    move is the local excess (≤ 0.1 m at the two spit marks and the pocket gauge), not the
    +0.11. Pooled: ΔRMSE −0.066 m [−0.087, −0.046] (waves are worth 7 cm of HWM RMSE on this
    engine). `logs/phase4b_2026-09-17/D3_paired_zone_premier_vs_nowaves.log`; STATUS.
    **On the repaired mask (§50; re-read 2026-09-30, `paired_hwm_bootstrap.py --by-basin`,
    94 marks, median, 50 m):** ΔRMSE **−0.064 m [−0.086, −0.042]** (0.329 vs 0.393); by group,
    Δ modelled level median / ΔRMSE: open coast (n 23) +0.137 / −0.082 [−0.139, −0.039];
    inlets (14) +0.134 / −0.089; NJ back bays (19) +0.133 / −0.075 [−0.124, −0.019]; NY bays
    (38) +0.048 / −0.035 [−0.067, −0.004]. The wave gain is as large in the NJ back bays as on
    the open coast — imported setup — and about half that in the NY bays.
    **The shadow is GEOMETRY-limited, not spread-limited (D4, 2026-09-18):** doubling the boundary
    directional spread (`snapwave.bds` 30° → 60°, one 24 h cut on the premier's engine) leaves the
    pocket's median hm0 unchanged (−0.005 m at the five swell hours cap-hit-free in both runs, no
    hour ≥ +0.10) while taking ~0.05 of the CORA ratio off the Atlantic City shelf. Only a diffraction
    term can fill the pocket, and §48's ceiling (≤ 0.1 m at the spit) is all it could be worth.
    Diffraction (Holthuijsen et al. 2003, as in SWAN) is therefore a POTENTIAL later engine fix, not a
    current need (user, 2026-09-21); SnapWave v2.3.3 has no diffraction term.

49. ⭐ **The IG lever, measured (v3 `wave-wavemaker`, 2026-09-20; ⚠️ one random draw of BOTH the
    Herbers sample and the wavemaker phases — unseeded engine, §44 (j)): a wavemaker on the MHW − 5 m
    contour injects ~1 m infragravity crests into the 100–400 m surf zone between the line and
    the beach, and an INTACT DUNE keeps them off the street — so the HWM and MOTF scores barely
    see it, and a line closer to shore is not a lever.** Setup: the apex premier + `wvmfile`
    (10 pieces, 142.8 km, 600 m inlet setback, land on the left; engine
    `v2.3.3-winddir-igk-fix-1-gf11`), full 73 h window, 0.96× the premier's wall. Paired against
    the premier (94 marks, median, 50 m, B 200 k): open-coast basins (n 23) paired median
    **+0.021 m [+0.006, +0.054]**, mean +0.084, 20 of 23 up — the CI excludes zero, the
    pre-registered +0.05 line is missed; the movers are BEACHFRONT marks 260–500 m from the line
    (`south_coast` +0.28, `atlantic_oceanfront` +0.10, `shark_river` +0.16, `manasquan` +0.06),
    every mark on a street behind a dune ≤ +0.03. NJ back bays +0.007 [+0.002, +0.014] (the
    setback holds); the NY seiche basins −0.049 [−0.078, −0.021] (every Raritan / Sandy Hook Bay
    mark down — the §40 re-ring, a 1–2 h oscillation with whole-window mean −0.007 m, not a
    shift); pooled ΔRMSE +0.002 [−0.020, +0.023]; MOTF POD +0.004. Mechanism, binned by DISTANCE
    from the line (binning by depth lumps the surf zone with the back bays and misreads it):
    landward the bed climbs −3.9 → −1.9 → +1.5 m over 0–400 m, and Δzsmax over the peak block is
    **+0.97 / +0.97 / +1.04 (p50, 0–200 m; p10 ≥ +0.63)**, +0.40 at 200–400 m, then +0.017 at
    400–800 m and +0.007 beyond; 9,686 dune-crest faces at 2.2–3.5 m are newly wet. The crest is
    the 6-h maximum of a random-phase signal of ~0.28 m std (the Sea Bright storm-tide sensor,
    170 m off piece 9: modelled peak 2.91 → 3.30 against 3.47 observed — a surf-zone sensor is
    the one gauge where IG is the right comparison). Seaward of the line, from 100 m out, zs and
    zsmax are unchanged (p50 ≤ +0.02, p90 ≤ +0.05). ⚠️ Three consequences. **The size of the
    injection is §45's open question, not answered here**: a 0.28 m std shoreline IG is the
    `hm0ig` already flagged as 2–3× Leijnse's, and the score cannot arbitrate because the dune
    hides it. **The physically important IG effect in Sandy — dune erosion and breaching that let
    the ocean into the back — is morphology SFINCS does not have**, so "IG reaches the streets"
    is a `bed-` lever (lower the dune where post-storm lidar says it failed), not a wave lever.
    And **the `igk-fix-1` build is not a no-op on the real shelf**: `hm0ig` +0.14..+0.23 m
    seaward of the line, whole-run max 6.2 vs 3.0 m, with `zs` unchanged there — invisible at the
    marks (§45, uncoupled), but the seiche trigger (line vs build) is not separable from this
    pair. **Size and consequence, measured the same day (steps 2 + 3, pre-registered):** the
    crest is the right ORDER and on the LOW side. Stockdon (2006) on NDBC 44025 / 44065's Sandy
    maxima (Hs 9.65 / 9.86 m, DPD 14.8 / 13.8 s; `data/validation_v3/ndbc/`) gives a dissipative
    beach (ξ0 0.11–0.12 with the model's 0.006–0.02 foreshore) with an IG 2 % swash excursion of
    1.8–2.0 m and R2 2.4–2.6 m; the USGS sandline-change transects (doi:10.5066/F71Z42HN,
    `data/validation_v3/usgs_sandline/`, 2,348 lines, USGS's own Stockdon Runup / TWL on 1,356)
    put Runup − Setup at 1.85 m (p50), and the wavemaker lifts the model's beach level by
    +1.00 m (p50) on the 1,007 transects with a line — **0.46× Stockdon's swash**, against a
    no-line control south of piece 1 that is identical between arms (Δ 0.00). The model sits
    −1.60 m (premier) → −0.64 m (wavemaker) under USGS TWL at the beach. Observed washover
    (sandline ≥ 20 m landward) on 49 % of transects; the model's beach level clears the transect
    maximum on 6 % → 10 % (POD 0.096 → 0.175, FAR 0.174 → 0.110). The MOTF sheet scored by
    distance from the line moves only within 1.5 km of it (0–400 m: POD 0.729 → 0.803, FAR
    0.114 → 0.214; ≥ 1.5 km unchanged) — and ⚠️ a storm-tide sheet interpolated from marks books
    beach-face swash as a false alarm by construction, so it cannot arbitrate the strip; the
    sandline can. So §45's "2–3× Leijnse" is
    reversed at the shoreline (an `alphaigfac` arm would be an INCREASE, not a cut), and the
    physically decisive step is still the fixed bed: half of Sandy's transects lost their
    sandline, which no wave setting can reproduce. ⚠️ On the Sandy Hook spit (lat > 40.41) the
    premier's 4–6 m "beach levels" are the §44 limit-cycle spikes, not runup — exclude them from
    any beach read. STATUS 2026-09-20, `logs/wavemaker_reads_2026-09-20/`.
    ⚠️ **§49's beach numbers predate the 2026-09-22 mask repair (§50).** The post-repair
    baseline (`logs/wave_cost_2026-10-01/transects_baseline_postrepair.txt`; all 1,356
    transects with USGS TWL, not §49's 1,007-with-a-line subset) reads level − TWL p50
    **−1.45 → −0.66 m** (premier → wavemaker), overwash POD **0.115 → 0.165**, FAR
    **0.348 → 0.239**, beach-level lift p50 +0.63 m over all 2,348 transects. The direction
    and the 0.46×-Stockdon reading stand; quote these, not §49's, as a baseline.

61. ⭐ **The cheap SnapWave settings, measured on v3 (2026-10-01 → 10-03): HOURLY wave updates
    (`dtwave` 3600, 5° bins kept) halve the solve and change nothing at the marks; the 10°
    bins cut another third but make an artefact in the Cape May jetty lee; a looser stop and
    wind-off are not savings.** All on the premier binary (`bin:v2.3.3-winddir-fix-1-gf11`),
    emeraldrapids, full 73 h, audit `output WHOLE`; marks median, 50 m, n 94, paired
    (B 200 k). Times are the solver's own (§20's `snapwave_cost.py`).

    | arm | solve (× premier) | ΔRMSE vs premier | ΔRMSE vs waves-off |
    |---|---|---|---|
    | `naccs-premier` | 25.5 h | — | −0.064 [−0.086, −0.042] |
    | `wave-dt3600` | 13.6 h (0.53×) | +0.0003 [−0.004, +0.004] | −0.064 [−0.087, −0.041] |
    | `wave-dt3600+wave-dtheta10+wave-noig` | 9.3 h (0.36×) | −0.002 [−0.007, +0.003] | −0.066 [−0.088, −0.044] |
    | `wave-dt3600+wave-dtheta10+wave-wavemaker` | 10.6 h (0.41× its full-cost twin) | −0.004 [−0.016, +0.010] vs `wave-wavemaker` | −0.077 [−0.101, −0.053] |

    (a) **`dtwave` 3600 is half the calls at the same per-call cost** (426 vs 453 s median).
    Every NJ group moves 2–4 mm; the NY bays rise +0.040 m (Raritan +0.047, Sandy Hook Bay
    +0.062; bias −0.125 → −0.084, ΔRMSE −0.003 [−0.015, +0.006]) — NY-bay `zsmax` depends on
    the TIMING of the wave forcing at the 4 cm level, the phase sensitivity of §40; the 10°
    bins undo most of it (+0.007 net). (b) 🔴 **`snapwave_dtheta` 10° makes a ~1 m set-up in
    the lee of the Cape May Inlet south jetty**: 1,572 faces (−74.888…−74.863, 38.937…38.949,
    zb p50 −3.5) stand 3.0–3.1 m against 2.0 m in every 5° arm for 3–4 h at the peak, sloping
    back over ~500 m; not a sub-output spike, not an hm0 blow-up; present in both dtheta10
    arms, absent (−0.01 m vs the premier, 0 faces > 0.5 m) with hourly updates alone. Read as
    SnapWave's lack of diffraction: what reaches a jetty lee hangs on the bin layout. It
    lifts the two Cape May marks +0.09 m and 35 Cape May transects; the harbor gauge (731 m,
    behind the jetty) +0.12 m. A 10° arm needs that pocket flagged. (c) **`snapwave_crit`
    0.01 leaves the field UNCONVERGED HIGH, not frozen low** (12 h cuts, per-cell hm0 ratio to
    the control p50/p90: NY bays 1.23/2.70, NJ back bays 1.02/1.64; zs NY bays p50 +0.08 m), so
    its 0.60× SnapWave time is not a clean saving. (d) 🔴 **Wind growth OFF diverges on this
    engine**: faces with hm0 ever `inf` or > 20 m 1,511 (premier) → 34,845 (`wave-nowind`) →
    83,273 (all four levers), brief sub-hourly spikes that `zsmax` catches (294 m near Cape
    May; 22–48 m at Coney Island and Brigantine); the clean part of wind growth looks like
    ~1 cm at the marks. Mechanism not read. (e) **IG off measures nil at the marks** without a
    wavemaker (§45), so it was free to drop here (the premier keeps IG on, seeded — §44 (c)). (f) **The wavemaker's gain survives the cheap settings**:
    beach level p50 3.75 vs 3.80 m, ~0.92 of the wavemaker's per-transect lift (0.85
    Ocean City–Brigantine … 0.95 Barnegat–Monmouth), but **Sea Bright keeps about half**
    (storm-tide peak 3.16 vs 3.35; obs 3.47). ⚠️ Every 12 h cut ends before the Cape May
    pocket forms, so short cuts cannot screen a bin change. STATUS 10-01 → 10-03;
    `logs/wave_cost_2026-10-01/`, `-10-02/`, `-10-03/`.
    (g) **The NY-bay waves-on "swing" is the harbour basin's own seiche, pumped by coarse wave
    updates — not a step at each update** (2026-10-07, `logs/waves_swing_2026-10-07/README.md`,
    from his files): period ~2.3–2.6 h (v3) / ~3.0 h (v4, Newark Bay and the Kills computed);
    it rings waves-OFF too (zs std about its 3 h mean 0.08–0.10 m at the NY gauges); waves add
    +25–35 % at dtwave 1800 (v3) and 3600 (v4 run A), ×2.3–2.5 at 3600 on v3. NJ back bays and
    the open coast: none. At the crest the NY-bay waves-on `zsmax` lift is ~all seiche PHASE
    (v4 run A, South Amboy +0.151 = slow set-up −0.002 + oscillation +0.153; Keansburg and the
    Arthur Kill mouth alike), whereas Waretown +0.21 and Atlantic City +0.06 are real set-up.
    Read NY-bay waves-on crests ±0.1–0.15 m. The decisive restart test (10-29 18:00 → 10-30
    06:00 at dtwave 3600 vs 600, job 62328665) finished only the 3600 leg — the 600 leg is 6×
    the wave calls and hit 14 h; and §44's run-to-run noise now has to be subtracted from any
    such pair.

62. **The waves-on lift in the NJ back bays is OCEAN SWELL breaking between the MHW − 5 m line
    and the bays, carried in through the inlets — not wind sea made inside the bays, and not
    the lift on that line.** `naccs-premier` − `naccs-nowaves`, median over 10-29 18:00 →
    10-30 03:00 (`logs/wave_setup_2026-10-03/`): on the 1,439 wavemaker-line vertices (zb p50
    −5.0 m; hourly map) p10/p50/p90 **0.007 / 0.035 / 0.065 m**; at the in-bay gauges
    0.06–0.22 m (Barnegat Light 0.22, Mantoloking 0.12, Ocean City 0.10, Ship Bottom 0.10,
    Stone Harbor 0.07), **2–8× the line facing them**; the 7 m-deep Atlantic City pier
    0.06 against 0.06 on its line (ratio 0.9). With wind growth off (`wave-nowind`: in-bay
    hm0 0.00–0.03 m against 0.1–0.5 m) the bays keep **0.75–1.03** of the lift. So a level
    imposed on that line can carry setup into the bays, but the value it needs is the setup
    at the INLET MOUTHS — several times the line's own, and far below a shoreline formula's
    maximum (Stockdon at the boundary lifts the bays ~0.25–0.3 m, §57). A setup-only line
    (test 8) is therefore a per-inlet calibration, not a physics substitute. Median reads,
    because `wave-nowind` diverges in spikes (§61d). Absecon Creek (−0.00) and Shark River
    (+0.00) see none of it. The literature agrees on the mechanism (back-bay setup is made at
    the inlet — ebb shoal and mouth — and sized by inlet geometry, a few % of offshore H at
    jettied entrances; no setup-only nearshore forcing with back-bay skill is published):
    `reports/literature_review_2026-10/B2_back_bay_setup_followup.md`, 2026-10-03.

63. 🔴 **SnapWave takes its WHOLE bed from the mesh's face `z`, never from the subgrid — so a
    subgrid-only bed edit reaches the flow but not the waves.** Read in the v2.3.3 source of the
    premier's engine (`…igseed-wmseed-1-gf11`; none of its 4 patches touch `zb` / `quadtree_zz` /
    `z_zmin`), 2026-10-28, `logs/modern_bed_2026-10-28/engine_face_z.md`. (a) **Flow:** with a
    subgrid and `nonh` off (default, `sfincs_input.f90:190`) SFINCS never copies face `z` into its
    `zb` (`sfincs_domain.f90:1605-1726`); continuity, momentum, initial conditions, boundaries,
    weirs (`sfincs_structures.f90:277-284`), infiltration, meteo and obs points all take the
    subgrid tables; the map file's `zb` is `subgrid_z_zmin` (`sfincs_ncoutput.F90:1488-1497`).
    (b) **Waves:** `snapwave_domain.f90:2102` sets `zb(nac) = quadtree_zz(ip)` (the `depfile` line
    above it is commented out); wave depth is `zs − face z` (`sfincs_snapwave.f90:120`, `:353-367`),
    refraction bed slopes (`snapwave_domain.f90:249`) and the IG source slope
    (`snapwave_solver.f90:1082`) are face-`z` slopes. That reaches the WATER through the wave force
    (`Fx·rho·depth`, `sfincs_snapwave.f90:559-560`) and the hm0 / hm0_ig handed to the wavemaker
    (`:422-423`; the wavemaker's own geometry uses the subgrid, `sfincs_wavemaker.f90:1628`).
    (c) **The slopes are CACHED in `snapwave.upw`** and read back unchecked
    (`snapwave_domain.f90:220-238`): a new face `z` needs that file deleted. (d) **Build time** reads
    face `z` too: the SnapWave mask (`model.py:1532-1590`) and the wave-boundary support points
    (`z < −5`, `model.py:1641-1647`). (e) **On the v4 premier:** face `z` is bit-identical to
    `data/frozen_mesh_v4/sfincs.nc` (0 of 4,881,654 faces differ) = the 09-28 `bed_v4_coarse_25m`.
    None of the 11 subgrid overlays since (eHydro, the river hierarchy and the Cohansey, lakes,
    Little Egg, Sayreville, unpave, buildings) reach SnapWave; face `z` − subgrid `z_zmin`: median
    0.21 m, p95 1.49 m, p99 3.34 m (`z_zmin` is the face's LOWEST pixel, so part of that gap is
    definitional, not stale). **Measured against the subgrid's MEAN ground** (`z_zmax − z_volmax /
    area`; `logs/snapwave_bed_2026-10-28/face_z_gap.py`, 10-28), on SnapWave-active faces with mean
    ground < 2 m (4,631 km²): p5 / p50 / p95 **−0.13 / 0.00 / +0.20 m**; 96 km² (2.1 %) off by > 0.5 m,
    52 km² by > 1 m. The big gaps are the post-freeze bed fixes, face `z` too HIGH: the river
    hierarchy (Maurice at Port Elizabeth: face `z` +3.6…+3.9 m on a −1.3…−1.8 m river; the Mullica;
    Great Egg), the Delaware-shore creeks (Cohansey mouth, ~−0.1 vs −3…−5 m), and the **Little Egg
    Inlet channel** (−2 vs −6…−7 m) — the one that sits where back-bay setup is made (§62). The open
    coast, the NY bays and the open Delaware Bay agree to ±0.2 m. ⚠️ hydromt floors the VOLUME table at
    −20 m (`workflows/subgrid.py:58`; conveyance uses true depths), so mean ground reads −20 on the
    289,715 faces deeper than that, where SnapWave's face `z` (to −37 m at the Delaware mouth) is the
    right one — leave them out of any such comparison. Same for every `bed-*` arm (the breach, `bed-nobuildings`): their
    waves see the unedited bed. How much this moves the water is UNMEASURED (it needs a waves-on
    pair; §44 (e): a few cm in the bays is inside the noise). (f) **A waves-OFF run is a complete
    bed swap via `subgrid_from`**; a waves-ON bed change needs a new face `z` — half the fingerprint
    (`premier.py:449-463`), so a new registered domain (CLAUDE.md §2), plus a fresh `snapwave.upw`.
    (g) **Measured (10-29): face `z` = the subgrid mean ground (`v4_refreeze_swz`, `90cc7468614a5814`)
    moves the water a few cm, coherently, and changes HWM skill only at the Monmouth coastal lakes.**
    `p4-premier` on both domains, seeded engine, 16 threads, uninterrupted (`logs/snapwave_bed_2026-10-28/`,
    read in `read/`). Control: `p4-nowaves` BIT-IDENTICAL across the two (the swap reaches SnapWave only).
    Gauges (Δpeak, window 10-29 12:00 → 10-30 12:00 UTC): median |Δ| 0.017 m, max 0.085; 30 / 48 outside
    the Phase 4 null band (the back-bay band is 0–6 mm). Face `zsmax` (wet faces, median per basin): NJ
    back bays −0.02…0 (Barnegat −0.021 against a 0.218 wave contribution), Delaware Bay / river
    +0.01…+0.04, Raritan / Sandy Hook Bays −0.05…−0.08 (inside their 0.12 band); 16 / 26 basins outside
    the band (as many as `p4 − old`). HWM (median, 50 m, n 110, paired): RMSE 0.408 → 0.439, ΔRMSE
    +0.031 [−0.002, +0.075]; **on the 105 marks not `lake_outlet_blocked`: 0.261 → 0.259, ΔRMSE −0.003
    [−0.009, +0.005]**. The whole loss is five lake-flagged marks — 6121 −1.43 → −2.03, 6130 −1.94 →
    −2.09, 6124 −0.50 → −0.69, 6122 −2.23 → −2.27, 6129 −0.31 → −0.05 — lakes filled by waves over the
    beach; mechanism unread (the beach / dune face `z` SnapWave now sees). ⚠️ `barnegat_bay`'s ΔRMSE
    +0.06 is 6130 (Wreck Pond, mislabelled by the v1 basin box), not the bay. **The premier moves to
    `v4_refreeze_swz`** (user 10-29: no premier on a SnapWave bed known to be wrong).
    (h) **Why the lakes drop: SnapWave now sees the BUILDING BURN as ground** (10-29,
    `logs/lakes_facez_2026-10-29/transects.py`; 150 m strips from each lake mark to 2 km offshore).
    Seaward of the beach crest face `z` and peak hm0 barely change (≤ 0.1 m / few cm). Landward, between
    lake and crest, the new face `z` is higher — median +1.19 m (6124, Asbury Park) / +1.22 m (6129),
    of which the building burn (`bed_buildings_v4_cap10`: premier bed − the same recipe without
    buildings, mean ground) is +1.13 m; the no-buildings mean ground matches the old face `z` to ±0.05 m.
    At 6121 / 6122 / 6130 the land rise is 0.16–0.25 m, mostly not buildings. The small overwash waves
    over that ground die out (e.g. Wreck Pond town 0.09 → 0.04 m hm0) and the lakes peak lower: Wreck
    Pond and Wesley Lake ~0.12 m, Deal Lake 0.02–0.04 m. 6121 sits on high ground (its face's `z_zmin`
    3.5 m); its 50 m window takes a closed hollow 50 m south (floor ~1.7 m, hm0 0 in both runs) whose
    peak fell 2.42 → 2.11 m — overland supply, not waves. So the swz loss is the waves meeting the
    burned blocks on the developed barrier, a modelling choice (face mean ground includes buildings),
    not a bed error.

64. ⭐ **The 3.0 SnapWave setup (user 2026-12-18): apex-hole mask closure + flux form (miche-2,
    `snapwave_nj_fluxform=1`), COLD start, `snapwave_gammax` 2 — gammax 2 is a stated NUMERICAL SAFEGUARD
    (the engine default), not physics, and the Sandy marks do not choose it.** Full 72 h 2012-bed premiers on the nj2w
    mesh, scored on the p26 protocol (median, 50 m, n 163; gauges n 47; MOTF on normally-dry land);
    `logs/snapwave_score_2026-12-17/README.md`, `logs/snapwave_gammax_2026-12-17/README.md`; the gammax mechanism:
    independent review `logs/gammax_review_2026-12-18/REPORT.md`.
    (a) **Mask + flux removes the water-moving spikes and costs no skill:** HWM RMSE 0.312 / gauges 0.217 /
    CSI 0.716 vs 2.1.0 0.317 / 0.214 / 0.719 and a rhoa null copy 0.316 / 0.218 / 0.717; paired ΔRMSE vs
    2.1.0 −0.005 [−0.018, +0.003] (hm0 > 10 m face-hours 8,430 → 186, the Highlands start-up flood 1,010 → 1
    faces). (b) **Warm start (`snapwave_nj_warmstart=1`) buys nothing:** 0.313 / 0.224 / 0.715, paired vs
    cold +0.0013 [+0.0002, +0.0032]; it hits the iteration cap MORE (41 vs 34 of 73 calls).
    (c) **The ceiling (Hrms ≤ gammax·h, i.e. hm0 ≤ √2·gammax·h) binds in the last 1–3 wet faces at the shore at
    EVERY value tried, because breaking saturates:** v2.3.3 feeds Baldock min(Hrms, 0.78 h)
    (`snapwave_solver.f90`, the sweep's `Hk`), so D/E falls as (γh/H)² just where it should grow; with ~13 s swell the
    decay length (25–35 m) exceeds the distance over which the beach loses its depth. Faces at the clip at 10-30 00:00:
    9,489 (gammax 2) / 15,666 (1.0) / 18,363 (0.6); median depth 0.35 m, 96 % under 1 m, 92 % on normally-dry ground;
    the same in converged and capped calls. Seaward of them the three runs have identical waves (hm0/depth 0.55–0.92).
    (d) **What acts on the water is the flow solver's hard-coded force cap** (`sfincs_momentum.f90:600–602`,
    `fwmax = 0.8·h^1.5/15`, ≈ the force of Hrms ≈ h at 15 s): the shore faces ask for 4.8× it at gammax 2 and 1.06× at
    1.0 (both get the cap), 0.22× at 0.6 (energy the ceiling deletes exerts no force, so 0.6 under-supplies setup).
    (e) **Scores:** gammax 1.0 → 0.373 / 0.222 / 0.713 (paired vs 2: +0.061 [+0.008, +0.139]); 0.6 → 0.410 / 0.215 /
    0.713 (+0.098 [+0.027, +0.186]). The gammax-1.0 difference is four marks: HWM 6121 (flagged "runup"; a thin film on
    one 50 m face going wet → dry) carries 62 % of it, and the Monmouth coastal lakes 6122 / 6124 / 6130 (filled over
    the berm) most of the rest; without the four, +0.005 [+0.001, +0.009], 80 marks better / 80 worse.
    (f) **Sea Bright cannot choose a gammax:** every face near the sensor sits on the ceiling at all three values, so
    the apparent match to USGS's Hs ~1.16 m at gammax 1.0 is the ceiling times the face depth.
    **Rules:** do not map or quote hm0 where hm0 / SnapWave depth > √2·0.78 (≈ 1.1; breaking is not in control there);
    report the runup- and lake-flagged marks in their own row.
    (g) **Breaking cannot be made to bind with the formulas tried (65476805, hours 40–52, read 2026-12-23), so gammax 2 stays a
    stated safeguard:** faces at the clip at 10-30 00:00: 9,735 as is / 4,242 with Baldock on the real H / 2,604 with the cubic form too
    (27 %; wanted < 10 %); p99 of hm0 / depth 2.83 / 1.96 / 1.60 (wanted ≤ ~1). The planned 72 h run was not made.
    `logs/breaking_fix_2026-12-18/README.md`.
    (h) **The solver does not settle at the storm peak.** In a replay of hour 47 (2012b bed, nj3r mesh) its largest energy cycles
    every 3 iterations over a few cells of the Delaware channel (hm0 3 → 15 → 4.5 m, 21–45 m deep); whether an output holds a spike
    depends on where the iteration cap stops it. A 0.008 % change of air density removes the spike as well as 400 iterations do, so one
    spike-free run is NOT evidence of a fix. `miche` and a steepness ceiling in the final cap do not cure it.
    `logs/steepness_cap_2026-12-23/README.md`, `logs/wave_test_2026-12-22/README.md`. Solver damping
    (`snapwave_nj_relax` 0.25) and the long-wave source built inside the call were tested over hours 36–54 (65793320, 2012b bed, waves on; `logs/wave_storm_2026-12-23/README.md`):
    damping does NOT stop the cycling and all three cuts spike more than the default (up to 26 m). Building the long-wave source inside the call DOES remove the hour-48 drop
    off Monmouth (0.31 → 1.69 m), so that drop is the lag of one hourly call; it raises long waves along the whole coast (+13 % at hour 47). Neither is adopted.

50. ⭐ **An outflow edge on HIGH GROUND is a drain too, once the surge tops it — v3's NY edge
    was leaking the Raritan / Lower Bay surge, and walling it closes about half of the
    west-bay deficit.** v3 left 629 `mask==3` faces along the Staten Island and
    Brooklyn/Rockaway shores, the Arthur Kill corner and the Raritan River cut. Dry at build
    (p50 +2.4..+2.9 m), so §10's wet-cell seal never saw them; at the surge peak they carried
    **~40,000 m³/s** out of the model (gk11 edge-flux estimator, order of magnitude; the Raritan
    cut ~10,700 of it). The repair (`V3.mask_overrides`, four `3 → 1` boxes;
    `premier.V3 = 1596ce1ecc71b374`) makes them ordinary active cells; nothing else changes.
    Paired against the same arms on the old mask (`mask-drain-edge+…`; inputs byte-identical
    but `mask`, same engine), **three configurations agree** — waves-off / premier /
    wavemaker: Arthur Kill mouth Δpeak **+0.25 / +0.22 / +0.24 m**; open-water zsmax +0.2..+0.26
    at the west end of Raritan Bay; `raritan_bay` marks up in 16 of 19, scored bias −0.32 →
    −0.20 / −0.23 → −0.13 / −0.29 → −0.15 (median, 50 m); NY seiche-basin ΔRMSE **−0.11 / −0.09 /
    −0.11** (CI < 0 in all three); every basin south of Sandy Hook ≈ 0; lower Raritan
    +0.4..+0.7 m through the storm; HWM 6102 (1.07 km from the cut) +0.57..+0.66. The Raritan
    cut alone is ~1/5 of the Arthur Kill gain and all of the lower-Raritan gain (cut-split
    test, 09-22). **What it leaves:** the repaired premier's Arthur Kill mouth peak is −0.22 m
    against the gauge, Great Kills ≈ −0.11 (the raw −0.45 with
    the measured −0.34 m sensor correction, below), and the EAST bay sits ~0.2 m low in all three repaired runs
    (`sandy_hook_bay` −0.21..−0.27). ⚠️ **The old premier's good east-bay score was not
    robust**: on the drained mask its Sandy Hook Bay sat ~0.15 m above every other run
    (Sandy Hook gauge 3.48 vs 3.31–3.37; `sandy_hook_bay` −0.11 vs −0.21..−0.31), so its pair
    reads as an east-bay DROP and a flat NY-bay median (−0.015) — a mix of 19 marks rising and
    16 falling, not a null. The §40 seiche phase is the candidate. ⚠️ Waves-on pairs are not
    bit-quiet far from a change (open water south of 40.0: p50 0.000, p1/p99 ±0.02..0.03 premier,
    wider with the wavemaker; Atlantic City +0.03) — that is SnapWave's iterative solve, not a
    second change. Unexplained, small, in every pair: the whole-window mean at Great Kills /
    Arthur Kill / Sandy Hook drops 1–3 cm with the wall, through ordinary tides too.
    STATUS 2026-09-22 → 09-24, `logs/mask_repair_2026-09-22/`.
    **The forcing is not what is low.** The Narrows arm forces 3.42 m, the observed
    `sss_narrows_si` peak; the Arthur Kill arm forces 4.04–4.11 m, ABOVE the AK-mouth gauge's
    3.81 m 1.5 km away. The drain flattened the along-bay tilt (model 0.12 m against ~0.3 m of
    steady wind tilt from ERA5 20–21 m/s over 8 m of water); walled, the tilt is 0.37 → 0.59 m
    against ~0.4–0.6 at the gauges. At Great Kills the wall is worth only +0.06 m (the entrance
    resupplies the central bay). **Why a wall and not a moved edge:** the MOTF raster cannot
    arbitrate (Staten Island is off the NJ-only sheet), 9 of the 17 HWMs in the SI window
    stand outside the model, and moving the edge inland puts NYC land in the model — a domain
    change. A wall ponds, so the walled run is the upper bound on the edge's worth and the
    drain the lower; the drain removed ~3 × 10⁸ m³ against ~2–3 × 10⁷ m³ of plausible SI storage.
    **The Great Kills sensor reads +0.34 m HIGH — its assigned elevation is wrong.**
    `sss_great_kills` (STN site 7560, a bulkhead in Great Kills Harbor, assigned 1.902 m) is
    +0.339 m above the co-located USGS rapid-deployment gage 403236074073983 on the SAME dock
    (sd 0.016, n 21, 10-29 11:00–22:45 UTC, the same at 0.1–1.2 m of water; that gage vs Sandy
    Hook −0.04, vs the Battery +0.10), and its wet/dry onsets — read off the gage and the AK-mouth
    sensor, not its own elevation — put the orifice at 1.56–1.60 m, before and after the crest.
    Baro (dry reading = assigned elevation; the two baros differ ~1 cm), water density (no depth
    dependence), a GEOID / GNSS bias (OFR 2013-1043 T2: wrong sign, a third the size) and a
    mid-storm move are ruled out; which step (RP survey, tape-down, mounting) failed is
    untestable (no 2012 survey rows in STN). USGS never re-published (the file still reads
    "provisional, 12/18/2012"); the 2014-bracket deployment reads right (Jonas 2016: −0.02 ±
    0.04 vs Sandy Hook over the whole record). Scored CORRECTED since 2026-10-23
    (`ObsGauge.obs_offset_m` −0.34 in v3 and the v4 family, applied in the obs loader; rows
    carry `obs_offset_sss_great_kills_m`; earlier rows are raw): observed peak ≈ 3.65–3.69 m,
    0.12–0.16 below HWM 6413 (1.6 km, q 1). NACCS's "0.35–0.39 m low at Great Kills and nowhere
    else" was the sensor (≈ 0–0.05 corrected). `logs/great_kills_offset_2026-10-23/`.

51. 🔴 **A NetCDF `inifile` is silently read as BINARY by SFINCS v2.3.3 (and `main`), and a
    `zsini` start floods every disconnected low spot — so a sea-level-offset run needs a
    BINARY, sea-connected start.** (1) `sfincs_initial_conditions.F90` picks the NetCDF
    reader with `if (zsinifile(nchar - 1 : nchar) == 'nc')`, where `nchar` is declared and
    never assigned; on the native -O3 build a `.nc` file went down the binary path and the toy
    model hit the minimum time step at t = 0 (2026-09-28). The binary reader takes a raw
    `real*4` stream, one value per ACTIVE point in quadtree face order (`msk > 0`,
    `sfincs_domain.f90`); verified on the toy: start +1.000 on every flagged-wet low cell,
    dry on every flagged-dry one, clean run. (2) `zsini` alone sets `zs = max(z_zmin, zsini)`
    on every active cell, connected or not. On v3 at +2 m that is 15,517 cells (1.0 % of the
    floodable ones) the sea cannot reach through the subgrid sills (`uv_zmin`) — the
    Keansburg levee, the Monmouth coastal lakes (Deal, Wesley, Como), Cape May's lakes —
    all starting flooded; 21,783 already do at +0 in every template start. The fix is
    `nj_sfincs/sea_level.py`: flood-fill from the forced cells across sills below the level,
    write that as the binary inifile, `zsini` = the level for the boundary ramp.

52. ⭐ **A SnapWave boundary that runs DIAGONALLY across the quadtree kills ~40 % of the
    cells inside it on the FIXED engine too — the dead ring is the staircase, not the §43
    bug — and that, not missing shelf, is why `wave-coupled` lost.** v3 `wave-coupled`
    (SnapWave on the SFINCS mask, boundary on the −10 m line, `winddir-fix-1`), at 10-29
    20:00: **2,607 of 6,848 cells touching the boundary dead (0.38; 0.43 on the south
    coast)**, dead cells touching 2.03 boundary cells vs 1.03 for live ones — the
    inner-corner signature, the same 39 % measured before the fix. The premier's
    grid-aligned stepped band: **0 of 2,466**. On the 19 map hours cap-hit-free in BOTH runs
    (§44), −9 m shelf hm0 / CORA at −10 m, median: Sea Bright **1.02 vs 0.59**, Atlantic
    City **0.95 vs 0.81**, Ocean City **0.93 vs 0.54**, Sea Isle **0.73 vs 0.56** (premier vs
    coupled). The coupled run imposes CORA AT −10 m and loses 20–45 % within ~300 m; the
    premier imposes CORA 14–41 km out at −22..−40 m and SnapWave's shelf transformation
    matches SWAN's (both keep ~0.75–0.8 across the band at Atlantic City). So the band's
    value is a boundary that FOLLOWS THE GRID, not shelf physics the −10 m line lacks — the
    measured cost is ΔRMSE +0.028 m [+0.015, +0.044] on 94 marks (STATUS 09-28). ⚠️ A drawn
    diagonal line (v4) inherits the same ring: v4's wave boundary must be stepped.
    `logs/wave_boundary_v4_2026-09-29/`. STATUS 09-29.
    The rule is in the source (v2.3.3): `inner(k) = .false.` for any direction that lacks an
    upwind pair, so a cell with boundary on two sides gets no wave state; the boundary
    spectrum is cut at ±90° around each point's mean direction; `snapwave.bds` is in degrees.
    Band-design facts: Sandy's imposed swell came from the SOUTH through the rise and peak
    (CORA median over the support points 146° → 181° at 10-29 12:00, 112° by 10-30 12:00), so
    a N–S coast band's supply edge is its BOTTOM edge until 10-30 06:00 — read the two halves
    of the window separately. CORA's own SWAN keeps 0.61–0.83 of Hs between v3's stepped line
    (−22..−40 m) and the −10 m line. An UNFORCED band edge drains (hm0 0.15–0.4 m in its first
    300 m). A stepped line hugging −13 m still leaves a 461 k-cell band 6.7 km wide on this flat
    shelf, with more friction loss per km, so pulling the boundary shoreward is not cheaper.
    Upstream has not been told about the corner rule (issue #362 covers only §43).

### Rivers, rings and inputs (harvested from the campaign log, 2026-09-30)

53. ⭐ **River cuts: what is settled.** (a) **A river takes a DISCHARGE, never an imposed
    level, and never free outflow.** An imposed ocean level across a tidal river PUMPS it;
    free outflow DRAINS it (§10: the Navesink lost 92.5 % of its inflow). `no_waterlevel_boxes`
    make an imposed level at a cut a build-time error. (b) **A DRY crossing is still an
    outflow edge** — every dry edge cell is (`OUTFLOW_MAX_BED`) — and drains once water
    reaches it (§50); v3 walled a Tuckahoe outflow cell at +1.22 m 480 m from its source, and
    v4 walls every outflow face within 500 m of a source (`wall_outflow_near_sources_m`;
    every v4 inflow sits 51–248 m from the ring edge). (c) **Sources exist so the model does
    not DRAIN the valleys, not because river flow floods them** in Sandy: peak daily-mean
    inflows on v3's southern rivers were 2.0–18.4 m³/s (Manasquan 18.4, W Br Wading 17.7,
    Toms 13.9 … E Br Bass 2.0); v4's 61 sources sum to 2,205 m³/s on 10-30 (Delaware at
    Trenton ~810, Schuylkill ~728), against ~40,000 m³/s through v3's edge drain and the
    4–5.5 × 10³ m³/s it takes to damp the Delaware tide (PNNL FVCOM). Sandy discharge is
    daily-mean, stamped at 00:00 and interpolated linearly (4 steps in `netsrcdisfile`), so it
    leads the real flow by ~12 h: at Sandy's peak the model carries the full 10-30 Schuylkill
    mean (725 m³/s) where the real flow was between 191 and 725. **USGS DOES hold 15-min (IV)
    discharge for Oct 2012 at 54 of the 61 gauges** (legacy NWIS `/nwis/iv`, 00060; 38 complete,
    16 gap-filled to the daily volumes; 7 small creeks have none), so the daily file leads the
    flood by ~16 h and carries 387 vs 320 Mm³ over 10-28 → 10-31 (crest 2,205 at 00:00 vs 2,420
    m³/s at 05:30) — `logs/paper_runs_2026-11-30/rivers/`; 2.1.0 uses the IV file (`…+river-iv`).
    A rivers-off arm is in the 2.1.0 paper set (`p4-nowaves+river-off+…`). (d) **Gauged flow is a LOWER bound** wherever a tributary joins below the gauge
    (Toms/Wrangle Brook; Batsto R 01409500 has no Sandy record; Middle River on the Great Egg;
    the South River, 94.6 mi², ungauged for Sandy — scaling puts it near 13 m³/s against the
    Raritan's 110, deliberately not synthesised). v4 scales by drainage area outside the ring
    (ratio ≤ 1.5 → ratio; > 1.5 → ratio^0.8; a dam at the gauge → 1.0), 10-30 total 2,179 → 2,205 m³/s
    (`scripts/build_river_table_v4.py`, `AREA_SCALE_V4`). (e) **A source is a property of the
    RING, not the river**: 150 m inside the crossing, on the lowest bed within 100 m; verify it
    lands on a wet `mask == 1` face of the FINAL bed (a queued Raritan point once sat on +8.99 m
    dry land) and ≥ 500 m from any station or scored mark (§40). (f) **Placement, three rules
    used so far:** v1.5 cut the Raritan on tidal water (a `no_waterlevel_box`, source at the
    cut); v3 put the landward edge through the head-of-tide GAUGES of the southern rivers,
    where the DEM is ≥ +1 m (Tuckahoe 1.0 … W Br Wading 6.3), so every crossing is dry with the
    source inside; v4 cut each river where the Sandy +3 m water ENDS, walled, flow from the
    nearest gauge — heads of tide move UP at +3 m (Delaware → Washington Crossing, 4.7 km above
    the drowned Trenton falls; Raritan → Manville; Schuylkill → Manayunk; Hackensack above
    Oradell), while the Passaic stays at Dundee Dam (pool 7.4 m > the 6.4 m level). v4's gate
    confirms its cuts: peak rise +3 m vs +0 m ≤ 0.044 m at all 15 (the 16th, Darby Creek,
    was walled after the gate found it leaking, §58f). (g) **A cut does not sit
    where a HUC-12 boundary does:** HUC boundaries never fall at heads of tide (a watershed
    walker put the upper Neshaminy and the Millstone IN and the Assunpink and the Saddle OUT).
    (h) Hydrography traps: the Great Egg and the Tuckahoe are two rivers that do not combine
    above a ring at lat ~39.306 (two sources, Folsom 57.1 mi², Head of River 30.8 mi²); the
    Mullica cluster (4 gauges, ≈ 211 mi²) sits entirely above a cut at lat 39.55; the v4
    cut first named `raritan_manville` was on the Millstone; the Rahway and the Maurice each
    crossed the ring 3× at a meander until vertices moved.

54. 🔴 **Elevation products fail by FILLING, not by leaving holes — and a NoData assert passes
    on a fill forever.** Every one of these is a bed that is present and wrong: (a) **CUDEM
    holds NON-TIDAL water as a flat ~0 m NAVD88 surface** (Union Lake 3.5 km², bed −0.16 under
    a 7.56 m lake surface; the Delaware from the Trenton falls to Yardley, where z_zmin −0.2..
    −0.8 made a fake trench and the v4 peak level 2.3 → 6.4 m; 15.6 km² in v4 overall); CoNED
    carries the same fill. (b) **CUDEM holds the WATER SURFACE, not the bed, on the Passaic /
    Hackensack above lat ~40.72** (CUDEM − eHydro +3.7 m Passaic, +8.5 m Hackensack; NOS H03725
    of 1915 agrees), while from Philadelphia to Trenton CUDEM matches the surveys (median
    −0.09 m). (c) **CUDEM cuts off Ward Point in a razor-straight line and backfills ~230 m of
    headland as −3 to −5.5 m of bay**, and has no tile west of lon −74.25 in the Arthur Kill /
    Raritan band, where the bed falls to 50 m GMRT — ~5 m too shallow in both western channels
    (−8.98 vs −13.56 m; −4.94 vs −9.85 m). When the drawn ring disagrees with the bed and the
    imagery agrees with the ring, suspect the bed. (d) **No public measured bed exists on the
    Delaware above the Trenton falls** (eHydro stops at the head of navigation; CUDEM is flat
    −0.6..−0.9 m to 40.25, then absent) or on the Raritan above New Brunswick; NOS H05647 (1934)
    reads 1.17 m shallower than the 2012 survey in the dredged channel. v4 fills these reaches
    as lidar surface − a gauge mean depth (Trenton 1.20 m, Manville 0.55 m; the Schuylkill at
    Philadelphia is bimodal, 4.15 m pool vs 0.88 m riffle), shallow for pools by ±0.5 m.
    (e) A POSTSTORM product may override a pre-storm one only on non-erodible ground inside a
    declared box: CoNED (2015, post-Sandy) is clipped to `coned_sw_raritan` and excludes
    Oakwood Beach, where CUDEM's −4.08 m pre-storm bed is the right one. Tier ORDER is
    load-bearing: CoNED above `cudem_nj` (phantom water is a value, not NoData), below the
    eHydro carve. (f) Coverage edges: GMRT is required south of lat 39.6; the 1/3″ CUDEM has no
    tile west of lon −74.75; USACE 2010 lidar stops at Cape May Point; `nj_10ft_dem` is NJ-only
    and its `zmin 0.001` screen cannot supply a bed below the waterline. (g) eHydro survey
    NAMES and DATUMS vary per survey ("Arthur Kill" surveys never touch its mouth; `NJ_03_SWO`
    is on COE Mean Low Water, `RR_01_RAR` on MLLW, ~0.17 m apart); CENAP `.xyz` files of
    2013–2016 hold only 2–30 % of the soundings (read the gdb `SurveyPoint` layer); VDatum's web
    API returns HTTP 412 on the tidal Delaware. **The defence is a POSITIVE check:** declared
    dry-land boxes whose bed must read above a stated elevation (`check_dry_land_boxes`) —
    and such a check must be SEEN to fail once, and an empty box is an error.
    **The 2026-10-05 channel sweep** (every NCF channel in v4's A+ ring vs the eHydro survey
    nearest Sandy, 10 m stations + 50 m transects; `logs/audit_v4_hot_plus_2026-10-05/
    channels_and_3dep/`) adds four more fills and one reassurance. (h) **The 2010 USACE
    topobathy lidar PAVES deep water where the laser missed the bottom** — a flat −0.4…+0.4 m
    surface that outranks CUDEM: a 3.3 km × 300 m band at −0.41 m straight across the 8 m
    **Great Egg Harbor Inlet** (Longport → Ocean City; soundings on it 9.2 m deeper), the
    **Inside Thorofare** at Atlantic City (+0.1…+0.2 m vs −4 m; the USGS gauge's face reads
    +3.47 m because of it), Compton Creek; ~15 smaller causeway-shaped patches Ocean City →
    Wildwood unconfirmed. v3 carries the same tier and the same defect; un-paving the Great
    Egg inlet on v3 (`bed-v4fixes`, waves off, 10-06) restores the southern back-bay tide —
    Great Egg range 0.70 → 1.31 m (obs 1.23), Ocean City 0.74 → 1.34 (obs 1.13), their peaks
    −0.34 / −0.41 → −0.13 / −0.14 m — and makes Inside Thorofare tidal (range 0.12 → 1.42, obs
    1.22); HWM RMSE 0.393 → 0.382 (median, 50 m, n 94). Its `great_bay_mullica` −0.08 → −0.25
    is TWO marks (6066 +0.75 → −0.19, 6053 +0.13 → −0.48): the `riverbeds_gmrt_v4` carve removed
    a +2.8…+3.9 m GMRT plug behind which v3's no-infiltration rain ponded — −0.25 is the honest
    number (§57's deficit). (i) **3DEP's flat
    water surface (−0.55…−1.13 m) becomes the bed wherever CUDEM 1/9″ is missing and the NJ
    lidar is masked** — 4.1 km², all in the Raritan / Arthur Kill corner (South River keeps
    35 % of its surveyed section); the catalog note that `dep3_v4` blanks tidal water was never
    implemented, and CoNED is no independent help there (its source is the same topographic
    lidar). (j) **CUDEM holds a ~0 m surface on small TIDAL rivers too** (the Cohansey for its
    whole length, Tuckerton, Matawan, the Lewes canal), and where NO measured bed exists at all
    (the Cohansey above its mouth: no eHydro, NOS stops at the mouth, ENC shows one 0–1.8 m
    band) a stated depth below MLLW is the only material; VDatum's API returns HTTP 412 along
    this whole coast, so MLLW comes from the CO-OPS stations that publish both datums.
    **The Cohansey fix (`riverbeds_hierarchy_v4c`, 2026-10-23; in every Phase 4 bed, user
    10-24; `logs/cohansey_fix_2026-10-23/`):** crowdsourced soundings + D00081 as a third tier
    and the ENC controlling depths as a thalweg floor take the lower 3.4 km from 0.4 to
    2.5–4.9 m below MLLW. Greenwich pre-storm range 0.605 → 1.129 of observed (1.244 m), lag
    +7.7 → −26.6 min, no other gauge moved > 1 cm (38 h waves-off cuts). Above 3.6 km the bed
    is still a SLOPE GUESS — the overshoot and early tide point at it being too deep / smooth.
    (k) **CUDEM has none of the dredged harbour trench**: the Kill van Kull, Newark Bay and the
    port channels read 4–16 m shallower than the 2012 surveys (~56 Mm³ of channel missing).
    (l) **The main federal channels are fine**: the Delaware from the mouth to Trenton, the C&D,
    Schuylkill, Raritan, Raritan Bay, Sandy Hook / Ambrose, the surveyed inlets and most of the
    NJIWW sit within ±0.2 m of their surveys and keep 96–100 % of the section. **The fix route
    for every one of these** is an overlay raster painted over the untouched merge
    (`rebuild_subgrid.py --overlay`), never a tier inserted in the list (CLAUDE.md §5).
    (m) 🔴 **The Sandy hindcast's BACK BAYS are post-storm ground (2013–14), and CUDEM's tile
    labels are build years, not survey years** (2026-10-28, `logs/modern_bed_2026-10-28/
    cudem_survey_dates.md`). NCEI published no per-pixel source metadata for our tiles; the dates
    are INFERRED from NCEI's source lists (the NJ 2018 report table, the 2014 Sandy 1/9″ lineage
    XML) + source footprints + a CUDEM-vs-lidar match at 11,331 points. Where CUDEM sets the
    `p4-premier` bed (9,587 km²): **61 % pre-Sandy, 1.6 % 2012–13, 36 % 2014 on**. The back bays
    (845 km², 98 %: marsh and shallow water) and the BAY SIDE of the barrier islands are the NOAA NGS
    topobathy of Nov 2013 – Jun 2014 (median |Δ| 2.0–2.4 cm), so Sandy's overwash fans, bay-side
    scour and first repairs are in the hindcast's bed in their 2013–14 state; the Raritan Bay floor
    and part of the nearshore are NOS 2013–14; NE NJ / NYC land is USGS CMGP 2013–14. Pre-Sandy as
    intended: the ocean beach and dune (the 2010 USACE tier sits above CUDEM) and the whole Delaware
    estuary (2014v1: 2004–11 lidar, NOS 1930–2012). 41 % of the "2018v2" tiles are pre-Sandy surveys
    (2008 Cumberland lidar, 2010 Ocean / Atlantic mainland, NOS 1951–2010). **No pre-Sandy topobathy
    covers the back-bay floor**; partial pre-storm sources exist (USGS EAARL-B Oct 2012 topo lidar,
    the 2010 ARRA land lidar, USGS DS-937 Barnegat swath sonar 2011–13, depth > 1.5 m only). User
    2026-10-28: **a known limitation of the Sandy test case, not to be fixed** — quote it beside the
    hindcast's scores, which do not show it by themselves.

55. **Buildings are subgrid POROSITY, and for Sandy they barely matter.** Decision in force
    (user + supervisor, 2026-09-03): footprints burned into the fine subgrid DEM (Building
    Block, Schubert & Sanders 2012), not mask holes (a lottery on 25 m cells) and not roughness
    (NLCD already carries developed n 0.10/0.13). NJDEP statewide footprints, NJ-only; 56 % of
    v3's are 2014 post-Sandy lidar vintage, so destroyed-and-not-rebuilt houses are absent.
    8 px per cell resolves them (exact coverage vs pixel burn: bias −0.0003, RMSE 0.017, r
    0.997 at 25 m). The height cap is ground + 4 m (clears 99.994 % of wet land pixels in
    Sandy; ⚠️ overtopped at +3 m SLR). hydromt spaces the uv tables by EQUAL DEPTH, so a cap
    stretches them: land uv `dlevel` p50 0.08 → 0.21 m at `nr_levels` 10. Score extent with
    footprints masked out of BOTH rasters (they are dry by construction in the model and wet
    in MOTF): v3 fixed engine, masked CSI 0.721 vs 0.723 without buildings. HWM:
    `bed-nobuildings` − premier ΔRMSE −0.021 [−0.048, +0.008] (fixed engine, old band; the
    v3; container-era, the whole effect sat in the Raritan seiche basins, Δbias +0.196). **v4, Phase 4
    (seeded, 2026-10-28, old wave bed):** `bed-nobuildings` − `p4-premier` ΔRMSE −0.003 [−0.057, +0.039]
    (n 110, median, 50 m); NY bays Δmean −0.067 m — INSIDE their null band (§44 (e)); other basins
    ≤ 1 cm. Its CSI 0.807 vs 0.785 is not a skill gain: `motf_metrics` does NOT mask footprints,
    so bare-ground footprints that MOTF calls wet score as hits. ⚠️ **FLOW only:** on that bed SnapWave
    read face `z` from `bed_v4_coarse_25m`, which has no buildings (§63), so neither arm had buildings in
    the WAVES. Measured on swz in part 4 (j): buildings in SnapWave's bed make no skill difference, and
    the premier keeps them in both (user 2026-11-01).

56. **SnapWave bottom friction: `fw` 0.01 is the premier's, and the engine's default.** Every
    arm before 2026-09-11 wrote 0.02, double the default. One-flag pair on the fixed engine
    (old band): `wave-fw02` − premier ΔRMSE +0.0095 [+0.0020, +0.0184], P(arm better) 0.006.
    In SnapWave's coefficient at Sandy's orbital velocities, SWAN's JONSWAP swell value ≈ 0.006,
    wind-sea ≈ 0.010, a 5 cm-ripple Madsen law ≈ 0.02. Friction is the only distributed shelf
    sink (`Dfk = 0.28·ρ·fw·u_orb³`; a 6 m / 13.6 s swell in 18 m keeps 0.87 of its height per
    10 km at 0.01, 0.77 at 0.02).

57. **The southern back-bay pre-storm deficit is bay-MINUS-ocean, and a uniform boundary lift
    cannot produce it.** Time-aligned obs − model over the quiet window 10-28 06:00 → 10-29
    12:00 (v3, 09-01 runs, container engine): Atlantic City NOAA pier **+0.006**, Sandy Hook
    +0.053, but Absecon Channel +0.246, Great Egg +0.397, Ocean City +0.554, Sea Isle +0.329,
    Stone Harbor +0.277, Tuckerton +0.227, Ship Bottom +0.179, with the tide range right to ~5 %.
    Observed bays sit 0.2–0.55 m ABOVE the ocean; model bays sit at it. Observed bay-minus-pier
    grows 0.3 → 0.5 m as boundary Hs grows 2.3 → 3.8 m and turns negative once the wind goes
    offshore — the wave-setup / lagoon-superelevation signature (Ocean City's size is also
    wind tilt, downwind end of Great Egg Harbor Bay). `BRACKET+setup-stockdon` (waves off,
    Stockdon η added at the boundary, β_f 0.03) lifts the bays by ≈ η AND the 7 m-deep pier 1:1
    (AC +0.006 → −0.320), so the mechanism must act between the pier and the bay; its scores
    (RMSE 0.358 / bias +0.074, CSI 0.763; paired vs premier −0.026 [−0.080, +0.027]) are the
    size of the prize for a mechanism inside the surf zone and inlets, never a candidate.
    ⚠️ The seven southern stations are one USGS network; a program-wide datum error is
    unlikely (sign and size agree with independent northern stations and with the wave
    dependence) but not excluded — the check is a calm month against the nearest NOAA gauge.

58. **Mask and ring construction — lessons with no other home.** (a) After a region clip,
    "outside" and "an inactive island inside" are topologically identical, so
    `_fill_inactive_holes` re-activates clipped ground (v1.5: 14,435 cells against 14,141
    outside); the clip is re-applied after the fill, and clip, re-clip and invariant share ONE
    `_outside_region` helper. (b) An always-active box EDGE across a deep channel becomes the
    boundary (v1.5's Narrows arm traced the box, 670 m south of the drawn cut). (c) A bracket
    wide enough to admit the defect it guards is not a bracket (`arthur_kill` passed [15..300]
    with 35 phantom cells; re-cut to [16..40]) — the mirror of §19. (d) Plot the built BC set
    against the drawn ring after EVERY mesh change; every invariant was green while the
    boundary was wrong in three places, and the figure that caught it was two builds stale.
    (e) Declare crossings as coordinate BOXES, never as ring-segment tags (the tagged Raritan
    segment was dry end to end; the real crossing was in the next segment). (f) 🔴 **A ring
    audit on a coarse bed cannot see a narrow channel:** a 75 m max-resampled walk missed a
    110 m-wide Cape May Canal crossing and a 54 m Metedeconk reach; v4's audit on the 25 m
    coarse bed missed Darby Creek, which leaked at +2/+3 m until walled. Walk any segment near
    a canal or creek at 10 m on 1/9″ CUDEM, and treat the SLR gate runs as the real sweep.
    (g) The quadtree builds the region's ROTATED BOUNDING BOX before the clip deactivates it
    (v1.5: 40.8 % of faces are `mask == 0`). (h) `_drop_detached_active_islands` keeps only the
    largest component and ate half of two narrow v1.5 cuts before the bay box; its BC-cell
    count is printed only when the mask already has BC cells (it runs before `create_boundary`). (i) Porting a domain
    drops more than refinement polygons: v3 silently lost v1.5's always-active / dry-land /
    no-water-level boxes (the Raritan lobe was severed), its two Raritan sources, and
    `open_coast_max_y` (the NY limb went under-supported) — diff the predecessor's Domain
    FIELDS and source list, not only its polygon list.

59. **Infiltration (v4 only, user 2026-09-28) has three traps.** (1) v2.3.3's `cna` accumulates
    `cumprcp` / `cuminf` only when `storecumprcp = 1`; otherwise every drop infiltrates — a
    silently rain-off model. (2) `NLCD_HSG.csv` gives open water CN 0, which hydromt clips to 1
    (S = 990 in) — rain on the bays vanishes; `build_cn_nj.py` sets water / NoData CN 100 and
    staging refuses any active face with S ≥ 900 in. (3) Restart files do not carry `cumprcp`
    / `cuminf`, so a solve resumed during the rain restarts with an empty soil (warned, not
    gated). `cna` only ever subtracts from RAIN, never from surge or river water. Check the log
    for "Curve Number method - A". (4) On a QUADTREE mesh every spatial infiltration input must
    come through `infiltration_file` (netCDF, one value per face on `mesh2d_nFaces`, ALL faces) +
    `infiltration_type`; the binary `scsfile` / `smaxfile` / `sefffile` / `ksfile` are
    regular-grid only and STOP the run at startup ("can only be specified using the
    infiltrationfile Netcdf format"). `cnb` reads `smax` / `seff` / `ks` from its own small
    `sfincs_cnb.nc` (`nj_sfincs/infiltration.py`); its soil state survives a restart (rsttype 4).
    Log: "Curve Number method - B". Phase 4's first attempt lost 12 arms to the binaries (10-23).
    **Which methods drain STANDING water (engine source, `sfincs_infiltration.f90`, 2026-10-15):**
    `cna`, `cnb` and `gai` (Green-Ampt) act on each step's RAIN only — infiltration stops when
    the rain stops, so no curve-number premier drains surge or ponded rain; `hor` (Horton)
    infiltrates wherever the cell holds water OR it rains (it would drain bays / marsh too
    unless its rates are 0 there); `con` / `c2d` take a constant rate from any wet cell. One
    method per run. Peak-based scores (HWM, MOTF) barely feel post-peak drainage; closed basins
    (the rain-pond lakes, rising at tstop) do — their real drain is outfalls / sewers, which no
    infiltration method represents.

60. **Gauges, sensors and marks.** (a) USGS storm-tide sensors are mounted ABOVE normal water
    and read their own floor below it, so their statistics are HIGH-WATER statistics; tidal
    range is unmeasurable at every v1.5 sensor. A sensor on ground above normal water (2255,
    +1.45 m) is an HWM with a clock. (b) Pick a NACCS comparison node by DEPTH, not distance
    (a −1.25 m node produced a +1.7 m spurious "product error"). (c) Basin rules are per
    domain: v1's unbounded `sandy_hook_bay` swallowed all of Raritan Bay on v1.5, and
    `unclassified` must stay empty. (d) A mark the boundary cannot move is a constant, not a
    test: 4 `v1_monmouth` `south_coast` marks moved 0.0005 m under a +0.115 m uniform boundary
    offset — detect it with that offset. (e) The q ≤ 2 cut removes the tallest open-coast marks
    (the 5.79 m mark is q 3; q ≤ 2 tops out at 4.18 m on v1.5). (f) 🔶 12 USGS tidal gauges have
    NO data 2012-10-29 04:00 → 10-30 04:00 UTC (the EDT day) in USGS's published archive —
    legacy NWIS IV = OGC `continuous`, one water-level series per site, no revisions; not a
    fetch artefact. Their PUBLISHED crests exist (USGS OFR 2013-1043 Table 4, NAVD88 / GMT; SIR
    2016-5085 Table 3 and the NWIS peak file agree within 0.05 ft; SIR's times are partly EDT
    despite the "GMT" label) and are scored since 2026-10-23 as `peak_err_pub_*` (model
    FULL-window peak − published; `ObsGauge.published_peak`, v3 + the v4 family) for the 12 +
    Shark River / Sea Bright / Absecon Channel, which only LOOK like they die (they restart
    11-02 / 11-02 / 2013-01-16). Never take the 10-29 daily "tidal high" as a peak: at 6 of them
    it is the first post-gap sample. Hydrographs through the gap exist only as SIR 2016-5085
    Fig. 18 (vector-digitised, RMSE 1–4 cm on overlap, EDT clock, possibly USGS-reconstructed):
    Tuckerton, Absecon Ck, Keansburg, Manasquan (+ Sea Bright) — shape / timing only, never tide
    statistics. OFR's Waretown row (7.3 ft) contradicts NWIS / SIR (≈ 5.5): wrong.
    `logs/usgs_gap_2026-10-23/`; `gauge_series_frame` now leaves gaps as NaN instead
    of bridging them (`_in_obs_gap`). 🔴 **Seven of them carry NO `record_ends`, so their
    `peak_err` is invalid on every arm, v3 and v4** (2026-10-06): Inside Thorofare, Tuckerton,
    Absecon Creek and Avalon score the first post-gap sample (already falling, e.g. Inside
    Thorofare 1.713 m at −0.37 m/h) as the peak; Ship Bottom, Sea Isle and Stone Harbor score a
    pre-storm tide. Their "errors" (+0.2…+1.0 m) are artefacts. Only `v4_refreeze` (2026-10-06) gives them
    `record_ends` (`_V4_REFREEZE_HOLE_ENDS`, domain-level); every other domain's rows keep the
    artefact, so a re-freeze − run B or − v3 gauge delta there (−1.1…−1.6 m) is the scoring. On the fixed bed Inside
    Thorofare's falling limb fits (mean −0.004 / RMSE 0.12 m, v3 twin) and its three nearest
    HWMs (6056 / 6054 / 6057: 2.35 / 2.23 / 2.10 vs model 2.15 / 2.15 / 2.10) say the model
    crest is, if anything, LOW. `logs/morning_2026-10-06/per_mark/`. (g) A gauge on a dry bank or an un-carved creek reads a
    flat, smoothed series (v4: Sluice Creek, Cohansey at Greenwich, Murderkill at Frederica,
    Christina at Newport — the creek channels are not in the bed).

### Closed — do not re-open

Each of these cost a campaign and is settled. The evidence is in the archive's
`docs/campaigns/`, indexed in [ARCHIVE.md](../ARCHIVE.md).

- **Infragravity waves at a −5 m wavemaker line are a SMALL lever, not a null — measured
  2026-09-20, §49.** The pre-09-17 "null lever" (every metric ≤ 0.01 m; v3 paired Δ +0.0005 m)
  was `snapwave_igwaves = 1` with NO wavemaker, which reaches the water only through the
  short-wave energy it removes and measured nil at the marks (§45). With the line
  (v3 `wave-wavemaker`) the open-coast paired median is +0.021 m [+0.006, +0.054] — real,
  under the +0.05 bar, and confined to beachfront marks: ~1 m crests fill the surf zone and
  the dune holds them. What stays closed: the "IG caused blow-ups" verdict (a pre-sealed
  solver bug), and a LINE CLOSER TO SHORE (the line is already 100–400 m from the beach).
  The injection's SIZE is settled the same day: 0.46× Stockdon's IG swash against buoy and
  USGS-transect checks (§49), so the IG knobs are not a reduction lever either. Open: dune
  failure as the route by which IG reached the streets in Sandy — a `bed-` lever, the
  user's call.
- **The Raritan / Lower Bay deficit is NOT wind-limited at ERA5's shortfall size — measured
  2026-09-22, `wave-wavemaker+wind-x110` paired against `wave-wavemaker` (v3, native
  igk-fix-1 engine, drain edge still open on both).** ERA5 × 1.10 (+21 % stress; bay
  wind-sea hm0 +8..+10 %, boundary hm0 unchanged) moves the Great Kills / Arthur Kill mouth
  peaks by **+0.017 / +0.021 m**, the NY-bay paired median by +0.012 [−0.003, +0.021] (n 38,
  50 m), the open coast by −0.002 (control): dη/dU in the bay is ~0.02 m per 10 % of wind,
  an order of magnitude short of the −0.44 (pre-repair) / ~−0.25 m deficit. The ERA5 FILE
  (9 × 12-cell, ~25 km `netamuv` grid), correctly interpolated, is not low offshore — NDBC
  44065 / 44025 22.3 / 22.2 m/s at 5 m against ERA5 24.8 / 25.1 at 10 m, ≈ 1.0 after the
  height correction — and ~10 % low at the exposed coast (Robbins Reef 0.89, Cape May 0.90).
  Sheltered land stations (Bergen Point 0.59×, Kings Point 0.43×) are not over-water winds.
  🔴 **But the ENGINE does not apply the file as written (2026-10-06):** its `netamuv` /
  `netamp` reader takes the first x / y as a cell CORNER and adds half a cell
  (`sfincs_ncinput.F90` l.493–497, `sfincs_meteo.f90` l.843–844), while hydromt writes cell
  CENTRES — every point gets the wind (and pressure) from ~12.5 km W and ~12.5 km N. Probe
  run: the engine samples at x −12,516 / y +12,518 m; a Python emulation matches its applied
  wind to 0.001 m/s. Applied ÷ correct at the crest (10-29 18:00 → 10-30 03:00): speed 0.91–
  0.93 in Raritan Bay, 0.86 at the Narrows, 0.88 at NDBC 44065; E–W stress 0.82–0.86 / 0.73 /
  0.80. Every run, v1 → v4, carries it (`netampr` rain shifts only ~0.6 km on its ~830 m grid).
  Every active face of v3 and v4 lies inside the band where the engine applies wind at all.
  `logs/raritan_2026-10-06/wind_setup_toy/`. The engine itself reproduces analytical wind setup:
  closed 20 × 5 km basin, depth 3 / 6.5 / 10 m, wind 10 / 17 / 25 m/s, regular or
  quadtree + subgrid, `netamuv` or `wndfile` → 0.989–1.015 × the exact steady solution
  (Raritan case 6.5 m / 17 m/s: 0.211 vs 0.212 m); Cd at 17 m/s is 0.00192 from the run's
  `cdwnd / cdval` table. The ~0.04 m wind tilt above was measured on v3, whose west end is a
  NACCS-FORCED `arthur_kill` arm — a fixed level at the downwind end absorbs wind setup, so
  it understates what SFINCS builds; v4 (no such arm) builds ~0.18 m Narrows → South Amboy,
  ≈ the toy's ~0.19 m for the applied wind (0.24 m with the wind correctly placed). ⚠️ Read as a LOWER bound
  on dη/dU: both arms carried the NY edge drain at the downwind end. ⚠️ NOT a null on the NJ
  back bays: Barnegat Bay is wind-TILTED — Mantoloking (north end) sits −0.25 m for hours
  under the N/NE wind — so a mark's Δ there is set by which end of the bay it is on.
- **SnapWave blow-ups (~1e13) are boundary points OUTSIDE the mesh** → depth 0 → runaway.
  Any SnapWave-active cell that is SFINCS-inactive and dry is a candidate.
- **Surf-zone hm0 spikes are GEBCO integer bathymetry** filling nearshore NoData; offshore
  zs spikes are the 2Δx boundary ring. Neither is physics.
- **A wavemaker INSIDE a bay is a trap** — ocean-side only.
- **Measure a channel sill as the MAX over along-channel slices of each slice's MINIMUM.**
  Any other reduction finds a hole beside the obstruction and reports the channel open.
- **CORA is rejected for WATER LEVEL** (tide late, levels 0.14–0.31 m low) and **adopted for
  WAVES**. ❌ "CORA runs low" does NOT extend to its waves. 🔑 Its `*_map.zarr` are kerchunk
  reference files, not real zarr stores.
- **The Galibier engine is retired** — and re-tested on v3 2026-09-18 (§47: unclamped explodes, clamped buys 1.1–1.4× setup on a looser stop) and refused again. The Faber container (`sfincs-desktop.sif`, v2.3.3; the
  `sfincs-cpu.sif` image was Galibier v2.4.0, never an engine of record, deleted 2026-09-11) was
  the engine for every run to 2026-09-10; from the Phase-2 rebuild onward the engine is the
  native patched v2.3.3 build (the `nj-winddir-fix-1` lineage: `winddir-fix-1`, and
  `winddir-igk-fix-1` for wavemaker arms, §43/§47). Every metrics
  row carries an `engine` column from that epoch; do not compare across it without saying so.
- **The bridge-as-dam sweep on v3's premier bed found no dam — no carve** (2026-08-26,
  scripts retired). 47 wet bodies behind a wall < 300 m (43 with a crest in −1..0 m =
  shoals) and four crests above 0 m (Grassy Sound causeway, Brigantine/Absecon, Shrewsbury,
  Point Pleasant Canal) were all the −1 m threshold reading flats as a wall, or real land.
  CUDEM 1/9″ topobathy has no deck at any of 21 v4 bridges probed (2026-09-26). ⚠️ The sweep
  reports the body cell NEAREST the ocean, not the wall; on a long channel those differ.
  Re-run it on any new domain's merged bed before a freeze.

---

## 2. The v1.5 design record

**Why the boundary moves:** finding 24. **Why the margin is not the argument:** the paired
bootstrap does not separate the candidates (P = 0.706). The case is geometric.

### ⭐ The evidence, measured from NOAA harmonics — not from any model

M2 constituents from `/mdapi/prod/webapi/stations/<id>/harcon.json`, referenced to Sandy
Hook (amp 0.679 m, phase 5.60° GMT):

| station | lat | M2 amp | vs SH | lag vs SH |
|---|---|---|---|---|
| The Battery | 40.7006 | 0.671 | 0.99 | +26.1 min |
| **Port Reading** | 40.5550 | **0.761** | **1.12** | +11.0 min |
| **Keasbey, Raritan R** | 40.5083 | **0.752** | **1.11** | +11.8 min |
| Cheesequake Creek | 40.4533 | 0.732 | 1.08 | +13.7 min |
| South Amboy, Raritan R | 40.4917 | 0.723 | 1.06 | +11.0 min |
| Great Kills Harbor | 40.5433 | 0.715 | 1.05 | −2.1 min |
| Sandy Hook | 40.4669 | 0.679 | 1.00 | 0 (ref) |
| Red Bank, Navesink | 40.3550 | 0.513 | 0.76 | +96.7 min |

The two exterior anchors are the Battery (0.671) and Sandy Hook (0.679). **The interior
(0.732–0.761) exceeds both.** That is the whole argument, and it comes from published
harmonic constituents rather than from a model diagnostic, so it cannot be an artefact of
the thing it is being used to justify.

**The lobe is also mis-phased by BOTH previous options, in opposite directions.** True phase
is **+11 to +14 min** vs Sandy Hook. A Battery↔AC interpolant puts ≈+20 min there (6–9 min
too late); the phase-shifted variants impose ≈0 min (11–14 min too early). Relocating the
boundary removes the question rather than splitting the difference.

⚠️ **Do NOT reuse the tidal ratio for SURGE.** Everything above is tidal. Surge
amplification in that bay is **unobserved**, and a tidal amplification ratio is not evidence
about it.

⚠️ **An interior gauge is not automatically a good anchor — site it first.** The strongest
amplitudes are the worst sited: Keasbey and South Amboy are significantly up the Raritan
River, and Port Reading is on the Arthur Kill. Great Kills Harbor is the most open-bay of
the set and also the weakest signal. On v1.5 this matters less than it did — the interior is
computed rather than anchored — but the same siting caution applies to any gauge used as a
holdout.

### What the published studies actually do: they DRAW the boundary

- **Grimley et al. 2025** (Florence; WRR, PDFs + SI in `refs/`) specify BC cells "using a
  modified shapefile of the NHD Area". The −15 m contour is *where it lands on average, not
  the rule* — the opposite of a generative `mask_zmin`. 341 ADCIRC support points, nothing
  extrapolated past 2 km, and **outflow rather than an imposed level at lateral termini**.
- **Leijnse et al. 2025** force Parker-corrected GTSM at ~460 m spacing at −10 m.
  ⇒ **our boundary DEPTH is right; the support-point SPACING was the real gap** (two nodes
  39.6 km apart). That is what v1.5 and a dense product fix, and it is worth stating that
  way rather than as "we changed the depth".
- ⚠️ **No published study couples NACCS to SFINCS.** NACCS is used widely as a hazard
  resource and SFINCS is widely one-way coupled to ADCIRC, but this specific pairing appears
  to be new here — novel *and* unvetted. Say so in the paper.

### The Sandy Hook record gap

Gauge 8531680 stops at **2012-10-29 23:36 UTC**, on both products and both datums; GESLA-4
is dead for this. ⭐ **You do not have to validate a reconstruction AT Sandy Hook** — the
Battery and Atlantic City survived the crest and flank it at ~20 / ~40 km, so a forcing
product can be scored *there* on peak level, peak timing and tidal amplitude. That is the
independent constraint an earlier retirement argued did not exist.

⚠️ On v1.5 this changes meaning again: the Battery is ~10 km outside a forced boundary, so
it is a forcing INPUT, not a holdout. It is a **forcing-product diagnostic, and standard
practice rather than a gate** — report it alongside the incumbent interpolant's own numbers,
never against invented thresholds.

**The shape.** One ocean arm — v1's own Atlantic trace, **extended ~3.3 km straight north
to Rockaway Point** — plus two short forced cross-sections at Verrazzano Narrows and the
Arthur Kill MOUTH. Lower Bay, Raritan Bay and Sandy Hook Bay are computed. Staten Island's
south shore is a declared land boundary; Jamaica Bay is excluded; no NYC land in the model.
⭐ The ocean arm is a CONTINUATION, not new geometry: measured off the frozen mesh, v1's
ocean-side `mask==2` already runs at lon −73.936…−73.947 from lat 40.44 to its north edge at
40.5202, and one band sits exactly on Rockaway Point's longitude. v1.5 keeps v1's southern
limit (lat 40.150).

⚠️ **A −10 m isobath cannot BE the ocean arm** — contoured on CUDEM over this window it is a
**single 1,230 km path** threading the dredged channels straight into the bay. That is
finding 9 in picture form, and it is why the published practice (Grimley et al.) *draws* the
boundary and reports the contour as where it lands on average, not as the rule.

**Why a wall will not do at the NARROWS.** The omitted exchange is not bounded and local:
the Narrows carries the Upper Bay + Hudson tidal prism, drawn through Raritan Bay. The
domain must stay open there. ⚠️ Nor will a DISCHARGE boundary: a tidal strait's flux is a
*response* to the level difference across it, so prescribing Q over-determines it and kills
the feedback that computing Raritan Bay depends on — and it destroys the audit, since Q(t)
at the Narrows is the validation. Grimley's discharge inputs are NHD **rivers** (freshwater
inflow), an order of magnitude or two smaller and one-way; their free-outflow termini are
finding 10's drain. (Contrast a small bay cross-section, where a closed wall
omits a bounded local exchange and an imposed ocean level actively pumps the lagoon — there,
the wall is the honest choice.)

**Arthur Kill is cut at its MOUTH** (Perth Amboy / Ward Point) — the kill is OUT of the
domain. Decided 2026-08-13; it replaces an earlier north-end cut at the Kill Van Kull
junction, which had **zero** NACCS support within 9.56 km while the mouth has a point at
0.21 km. ⚠️ Cutting there walls off the Raritan Bay ↔ Newark Bay exchange and puts a forced
level on ~1 km of Raritan shoreline — a milder instance of the very defect v1.5 fixes, so
do not claim the interior is *wholly* computed. The Narrows carries the Upper Bay + Hudson
prism and stays open. The price: the full USGS STN set holds 8 marks in the Carteret /
Woodbridge / Elizabeth box (−74.30…−74.15, 40.52…40.68), judged acceptable for a domain whose
goal is forcing Raritan Bay correctly (2026-08-13). v4 computes that shore.

**Also recorded for v1.5** (frozen; details in `git show d70dd1e:docs/STATUS.md` L5498–6767):
dense NACCS forcing beats the 2-node NOAA interpolant on the marks — premier − `noaa-2node`
ΔRMSE **−0.0717 [−0.161, −0.013]** (n 46, pre-weir, container engine; a FORCING-DENSITY
result, not the boundary-move argument; 71 of 71 NACCS support points lie inside the domain
vs 0 of 2). Jamaica Bay's exclusion is a 1.20 km closed wall ON water (−4 to −7 m) that
removes its tidal prism by design; 17 forced cells in the Rockaway Inlet throat were kept
deliberately. v1.5's high-ground outflow edge is the §50 drain, never measured on v1.5 — every
v1.5 bay number carries it.

**What makes it auditable rather than asserted:** flux cross-sections just inside each arm.
SFINCS writes `crosssection_discharge` every 10 min, so Q(t) through the Narrows is the
Upper Bay + Hudson tidal prism — a number comparable against literature. Without it the
relocation is a claim.

⚠️ **The flanking-gauge convention changes meaning on this domain.** The Battery sits ~10 km
north of the Narrows — *immediately outside a forced boundary* — so it stops being an
independent holdout and becomes a forcing INPUT. Flanking gauges are a forcing-product
diagnostic only; the model holdouts are the interior Raritan gauges.

**Boundary depth is a DOMAIN axis.** `mask_zmin` is half of `sha(z, mask)`. −10 and −15 are
two registered domains sharing one `mesh_key`; −2 is dropped (finding 22).

---

## 3. NACCS boundary construction

The CHS portal grab is manual. **Record the query verbatim** so it is reproducible:
storm type `Tropical_Historical`, storm ID `001` (Sandy), the save points covering the
region, `SimB1HT` water level. Zips land in `data/NACCS/`.

**Parsing traps**, all handled in `scripts/build_naccs_boundary.py`:

1. **NUL padding.** Files are padded to a power-of-two size (4 MiB / 2 MiB). The content is
   complete — this is padding, not truncation — but `rstrip(b"\x00")` before decoding or the
   last record is garbage.
2. **Every file bundles all seven validation storms** (4,224 extratropical + 9,864 tropical
   rows). Sandy is `Tropical_Historical` **AND `Storm ID == 001`**. Type alone also gets
   Irene, Isabel, Josephine and Gloria.
3. **Dry flags** are `-99999`; anything below `-9000` is dry and must NEVER be interpolated
   across — doing so once produced a spurious ×0.613 range deficit. A point dry for even one
   step is DROPPED, not patched: SFINCS needs a complete series at every bnd node. The dry
   screen is evaluated only inside the padded window, so a point dry in mid-October but wet
   through the storm is perfectly usable.
4. **The records are 15-minute**, despite the readme saying "ADCIRC Record Interval: 10 min".
5. **The time pad.** Pad to 2012-10-24 … 2012-11-01, wider than the model window, so
   `np.interp` never extrapolates at `tstart`. A product starting exactly at `tstart` gets
   clamped flat and **fabricates both tidal range and lag**.

⭐ **How to confirm a MEMBER is ADCIRC and not STWAVE** — the CHS zips are mixed, ADCIRC
(`…_ADCIRC01_Timeseries.csv`, 15-min) and STWAVE (`…_STWAVE07_…`, 30-min) side by side, so
product is a per-MEMBER fact. The ADCIRC columns are `RMP00` pressure, **`ET00` water
elevation**, `UU00`/`VV00` velocity, `RMU00`/`RMV00` wind — and **no wave parameters at all**.
That absence is the check; the builder filters on `_ADCIRC01_` and looks `ET00` up by name
(column 9 is `TM` in STWAVE). The two products have DISJOINT save-point ID spaces (STWAVE
`SP0089` = ADCIRC `SP03584`): join on coordinates with a tolerance, never on id. After the
2026-09-26 merge, v3's NACCS boundary was byte-reproducible only from the pre-merge zips; those were
deleted 2026-11-03 (user: v3 retired), so it no longer is.

🔴 **The 2 km screen must live in the FILE**, not in a downstream selection.
`water_level.create` selects support points by buffering the **`mask==2` line** — not the
region — by `Domain.waterlevel_buffer`, which is 100 km. Ship an unscreened file and hydromt
takes every point, including ones deep inside the bay and up the Arthur Kill, and SFINCS
then weights interior water onto an open-ocean boundary. **Never retune the buffer for one
arm**; declare `n_waterlevel_support` on the arm.

**SFINCS weights the support points onto each boundary cell at runtime from the TWO NEAREST
points, by inverse distance** (`sfincs_boundaries.f90` l. 545–579 of the production source,
read 2026-11-30; audit A2 F4). The 2 km screen keeps both within ~2 km of nearly every cell;
a point outside the screen in the file cannot reach a cell unless it is one of its two
nearest (e.g. SP11893 at Hell Gate, on the Sound side of the tidal step, reaches none).

**VDatum per point.** NACCS is MSL epoch 1992; convert LMSL → NAVD88 per save point from
NOAA's 2019 NAVD88 separation grids sampled OFFLINE (`data/NACCS/vdatum_grids/*_tss.gtx`,
offset = −tss), falling back grid → web API → station plane, with a per-row `source`. The web
service fails south of lat ~39.34–39.47 (NOAA's March-2024 grids, whose `tss` reads +0.44 m
at Atlantic City); grid − web = 0.0000 m mean / 0.0009 max over 144 v1.5 points; AC +0.120,
Cape May +0.137, Lewes +0.121 vs gauges 0.122 / 0.137 / 0.122. A station plane errs 2–3 cm on
the shelf and up to 8 cm in the bays. ⚠️ **A scalar will not do**
— the separation drifts 0.065 m across v1.5 (~0.09 m across v3), **concentrated in the Raritan limb**,
which is exactly the water v1.5 is about. The script validates itself against an
independently known offset at Sandy Hook (−0.073 m, NOAA-published and reproduced by the
NACCS conversion key) and refuses to write past a 0.030 m disagreement; measured agreement
is 0.004 m, which also settles the *datum*-epoch worry (VDatum's LMSL is the 1983–2001
epoch). That is separate from the secular sea-level term below.

**Coverage arithmetic.** Walk candidate point sets computing the nearest-point distance from
every `mask==2` cell. There is a knee: past ~40 points you buy roughly 0.4 km of max gap per
36 further downloads. Density is the axis that matters — a previous candidate boundary had
**four** points on this coast and extrapolated a whole limb from >11 km away.

⚠️ **The frozen mesh's `crs` variable has no usable `epsg` attribute.** Read `crs_wkt` or
hardcode EPSG 32618; `pyproj.Transformer.from_crs(0, ...)` raises a confusing `CRSError`.
Cell coordinates are `mesh2d_face_x` / `mesh2d_face_y` and the mask variable is `mask`, not
`msk`.

**Steric is ALREADY APPLIED.** The CHS +0.155 m baroclinic adjustment for storm 001 is in
the released timeseries (measured +0.167 m quiet-window mean at a 22 m-depth save point).
Do **not** re-add it.

**The 1992 epoch term is not in the boundary; the rule is "NACCS as published, datum
conversion only, no bias correction" (user 2026-11-30, D2).** October 2012 water was not at
the 1992 mean — NOAA monthly MSL 1991–2012 gives 130 mm at Sandy Hook and 100 mm at the
Battery, mean 0.115 m — and the forced level is 0.13–0.30 m below 11 of 13 NOAA gauges in the
quiet day before the storm (mean −0.19 m; `logs/paper_audit_fable_2026-11-30/a2_forcing/prestorm_bias.out`).
The only test of the term (`--epoch-offset 0.115`) scored worse at P = 1.000 against its pair,
but on a predecessor domain (38 marks, August 2026; `~/nj_coast_sfincs/nj_sfincs/config.py`), before the wave-direction fix (§43), the
meteo corner fix, the seeded engine and the wavemaker; it has not been repeated on a current
model. It runs as a sensitivity pair (waves off + on) in the paper set, read on the gauges
first; do not describe the rule as score-based. The calm (tide / SLR) runs add the rise since
the 1983–2001 datum explicitly (§10 of MODEL.md), so the two uses differ by design.

**Depth screen: seaward only** — finding 23.

**Two things the builder now emits that it did not before:** per-arm coverage (aggregate
coverage hides an empty arm) and a **support-geometry sha16**, so a run can be traced to the
point set that forced it the way the domain fingerprint traces it to a mesh.

**The NACCS synthetic storms carry NO rain** — surge (and waves) only. A run forced by one
alone is a surge scenario, not a compound one; rain must come from somewhere else, and any
outward description (a proposal, a pitch) must say so.

---

## 4. The v4 design record

v4 = v3 + Delaware Bay and the tidal Delaware, the Raritan to Manville, the Arthur Kill NJ
shore and Newark Bay, with the far banks (DE / PA / Staten Island) COMPUTED, not walled.
Frozen 2026-09-28; registered `premier.V4 = (4881654, 4388, "23ea65f8b81ee1bd")` after four
post-freeze mask patches on the same mesh (Elizabeth source faces, forced-line flanks + the
Henlopen Atlantic beach, Darby Creek). Only waves-off runs exist.

**The rule that drew it (user, 2026-09-25): the ring contains the NACCS Sandy peak + 3 m,
connected from the ocean;** the edge sits on ground ≥ that level + 2 m, ≥ 500 m from it, or on
a declared line; rivers are cut where the +3 m water ENDS (walled, flow from the nearest
gauge); the neighbour basins with their own inlets (NY Upper Bay / Hudson, Jamaica Bay,
Rehoboth Bay, the Chesapeake) are shut off. ⚠️ Since 2026-10-05 the RIVERS follow A+ instead
(cut at today's head of tide, the Cohansey and Neshaminy keeping the +3 m reach; decisions
below); the +3 m containment rule applies within that ring. Traced once into
`data/v4_design/region_v4_vertices.csv` (194 named vertices, 22,860 km²) and edited by hand
since; `scripts/audit_region_v4.py` checks it (target land outside the ring 0.00 km²; MOTF
land inside 1.000 of 1,582 km²; 166 of 193 HWMs inside). Two generators (a rule-driven draft
and a HUC-12 walker) needed rule upon rule and still misplaced rivers, and were retired: an
algorithm CHECKS a ring, it does not make one.

**The forced sea line replaces the −10 m isobath** (user, 2026-09-27): one named-vertex line
node-to-node through NACCS save points, Cape Henlopen → Brooklyn
(`data/v4_design/waterlevel_line_v4.csv`, 99 vertices, 241 km); everything landward in the
ring is active at ANY depth (174 km² of water deeper than −10 m becomes active — the accepted
cost), arms are SECTIONS of the line plus three boxes (Narrows, Kill van Kull east, C&D
canal), 241 NACCS support points. The C&D canal carries a 0.6 m Sandy-peak gradient
(Reedy Point 1.76–1.83 → 1.15 m at Chesapeake City), so where its line sits matters.

**What a crossing needs:** a FORCED line needs NACCS nodes on it, a short crossing where the
level is uniform (a channel or mouth, never an amplifying basin), and both ends above the
forced level + SLR; a RIVER cut is §53; a LAND edge clears the +3 m target. Every DRY edge
cell is free outflow unless walled, so the gate (waves-off Sandy at +0 / +2 / +3 m,
`scripts/overflow_check.py … --compare`) is what finds leaks: it found the Lewes / Cape
Henlopen overflow (~120 outflow cells wet at +2/+3), outflow cells ON water at the ends of
the forced lines at every level (42 at +0), a +3 m-only numerical spike beside them on the
Narrows flank, and Darby Creek. Walls fixed each (`wall_outflow_near_forced_m = 500`,
`wall_henlopen_atlantic`, the `darby_creek` cut); the re-read left 8 / 8 / 12 wet outflow
cells at Breezy Point, overtopped land Sandy flooded. Walls standing in water rise with SLR
as designed (Bayonne +4.1, Jamaica Bay +3.1 m at +3).

**Cost.** 4.88 M faces, 3.97 M active (v3 3.41 M / 1.76 M): 1.90 M inside v3's ring + 1.78 M
Delaware bay / river / far banks + 0.20 M Newark Bay / Arthur Kill / new Raritan + 0.08 M
other; 25 m 1.42 M, 50 m 2.25 M, 100 m 0.26 M, 200 m 0.95 M (52 k active — the Track C coarse
shelf seaward of the line). `narrow_channels` (25 m within 50 m of any channel narrower than
50 m) costs +254 k active faces: 1,349 km of named channel is under 50 m wide, and a cell
wider than its channel mis-carries the flow (van Ormondt et al. 2025). 16 px subgrid
(`dep_subgrid_lev3.tif` 12.6 G). Freeze 4 h 39 / 72 GB; a waves-off solve 1 h 33 – 2 h 14;
the validate needs ~200 G on the 3.125 m scoring bed. **The river reaches are cheap in solver
time; their cost is bed data, mask patches and design effort** (§53, §54). Waves: the
SnapWave domain is v3's area + Delaware Bay below the Liston Point – Hope Creek line, with a
stepped band (`v4_shelf_steps`, 155,793 cells; 7 predicted dead corner cells) —
3.39 M SnapWave nodes, projected ~30 h at the v3 premier's settings (~half with hourly
updates, §61); the first waves-on runs were launched 2026-10-05 (STATUS).

**First waves-off look (validate 62039939, 2026-09-29; rain on, infiltration on;
`extent_admissible=False`; before any inland-water fix):** HWM RMSE 0.577 / bias −0.408
(median, 50 m, n 110), CSI 0.684. Basins shared with v3 read much lower than v3's own
waves-off run (Barnegat Bay −0.84 vs −0.38; Raritan Bay −0.42 vs −0.20; south_coast −1.07
vs −0.49) — different forcing, mesh and rain treatment, not yet paired or explained.
Delaware gauge peaks run 0.23–0.57 m low (Lewes −0.23 … Marcus Hook −0.57), Newark Bay
−0.71, Christina at Wilmington −0.91.

**Decisions in force since 2026-10-05 (user):** rivers cut at today's head of tide with the
Cohansey and Neshaminy keeping the +3 m reach (A+, `v4_hot_plus`) — upriver of a cut is out of
scope by design; waves = SnapWave, 5° bins, hourly updates (§61); buildings burned at
ground + **10 m** (at +3 m SLR 4.6 % of in-model buildings stood in water deeper than the old
4 m cap); the frozen v4 is **`v4_hot_plus_walls`** = A+ + the leak walls below
(`77b5eda1fcd51cf6`, same mesh). Bed fixes ride as overlays: the building burn, the §54
inland lakes (user's four 10-05 calls: the clamp on; the tidal Christina at Newport, Big
Timber, St Jones and four small items OUT; Manor Lake CLOSED — two NID earth dams — at 1.84 m;
43 low-surface lakes kept; `logs/inland_water_2026-10-05/DECISIONS.md`), the 2010-lidar sills
undone, the harbour and Raritan-corner creek surveys, and stated-depth beds (1.2 m below MLLW
where no soundings reach) on the Cohansey and the four GMRT reaches. **ONE bed-source
hierarchy for every channel (user, 2026-10-05 evening; consistency over a sensitivity test):
USACE eHydro surveys → CUDEM where it is a real bed (not a water-surface fill) → NOAA charts /
NOS surveys → a sloping-river approximation** (linear along the channel from the last
downstream control to 1.2 m below MLLW at the head of tide; a shaped section, mean ≈ 0.6 of the
centre depth, as natural sections here measure 0.55–0.65). **No measured bed exists above the
Trenton falls** — DRBC confirmed 10-05 it has no charts there either; moot for A+, which cuts
the Delaware at the falls.

**The A+ pre-freeze audit (2026-10-05, `logs/audit_v4_hot_plus_2026-10-05/`):**
(a) **Fine-bed edge walk** (3 m along all 1,280 km of ring; controls Darby Creek, the Cape May
Canal and the dam crest pass): 306 low stretches, 229 declared; **6 real leaks** (≥ 10 cm on a
free-outflow cell at +3 m: Breezy Point tip, which carries ~1,160 m³/s at +3 m; the Leipsic
millpond and the Tuckahoe head, where a river INFLOW ponds and spills past its 500 m inflow
wall even at +0 m; a Toms River tributary; a Raritan-side creek through a culvert; the
Broadkill headwater) and 6 marginal (< 10 cm, incl. a 300 m gap between the two Cape Henlopen
walls). A rule that compares edge ground with NACCS + 3 m + 2 m cannot see a level set by a
RIVER (it read Tuckahoe and the Swimming River `land_ok`). All walled in `v4_hot_plus_walls`.
(b) **GMRT fall-through is THE Maurice blockage**: no survey and no CUDEM 1/9″ tile
(`n39x50_w075x00`, `n39x75_w074x75`, `n40x00_w075x00` are absent from NOAA's set), lidar ≤ 0.001
masked as water, so four tidal channels take GMRT land heights — Maurice Mauricetown →
Millville 3.9 km² at +3–5 m (GMRT 3.94 vs lidar −0.05 m at −74.991, 39.268), Mullica above
~−74.46 5.1 km², Tuckahoe 0.7 km², Rancocas 1.0 km². v3 shares the Mullica and Tuckahoe holes.
(c) **Inflow placement**: the 10-02 rule (lowest-bed wet face within 300 m) picks banks and
islands wherever the bed is a flat fill — the Delaware at Trenton (808 m³/s) sat ON AN ISLAND
(lidar 7.0 m), White Clay and Rahway on banks, Hackensack / Pascack 27 m off the channel, the
Maurice on the dam abutment. Rule now: a face WET in the Sandy run, ≥ 40 m inside the ring,
whose 3DEP ground is within 0.5 m of the lowest candidate, nearest the old point. A
"ponding" screen (peak at the source vs the reach 0.3–1 km away) is NOT a defect signal: a
river's head stands above its own downslope reach.
(d) **The v4-vs-v3 waves-off gap in shared basins** (paired, median, 50 m, n 94): ~45 % is
nine marks beside coastal lakes (Wreck Pond etc.) that v3 fills with RAIN — v3 has rain with
no infiltration, its lakes keep rising for a day after the ocean falls; v4's curve-number
infiltration fills them to 0.3–0.9 m. v3 is right there for the wrong reason. ~30 % is a real
v4 low in Raritan Bay (−0.38 m, 16 of 19 marks); the rest 3–7 cm. Not the sea boundary: open
gauges agree within 0–3 cm.
(e) **The Raritan / harbour low, measured so far** (`logs/raritan_2026-10-05/`): the Raritan
Bay tide is RIGHT (South Amboy range / Sandy Hook 1.06 model, 1.06 obs, timing ±8 min) but
Newark Bay's is damped and late (0.70 vs 1.08; +124 vs +38 min), lost along the Kill van Kull;
the storm deficit is ~0 at the Narrows and grows westward to −0.55 m at South Amboy; during the
rise the Arthur Kill flows NORTH out of Raritan Bay at up to ~4,100 m³/s (~70 Mm³, the size of
the western bay's shortfall); harbour edge drains are ~150× smaller than §50's (A+ Sandy
235 m³/s); not wind. **The harbour trench test (`bed-harbour+naccs-nowaves`, A+ waves-off,
10-06) fixes Newark Bay and NOT Raritan Bay:** Newark Bay peak 2.99 → 3.50 m (obs 3.70), tide
range / Sandy Hook 0.68 → 1.04 (metrics window; obs 0.97), timing vs obs +67 → −6 min; Arthur
Kill marks bias −0.58 → −0.25 m (n 3). The Arthur Kill REVERSES (net 10-29 12:00 → 10-30 06:00
+9.9 → −24.2 Mm³, now INTO Raritan Bay) — yet South Amboy moves 3.56 → 3.57 (obs 4.09) and the
Raritan Bay marks −0.419 → −0.409 (median, 50 m, n 21). So the Arthur Kill drain is NOT the
Raritan cause; the trench is right for Newark Bay and stays in the bed. Open coast, Narrows
< 1 cm. `logs/raritan_2026-10-05/D_drain_census/kills_transects_harbour_2026-10-06.txt`.
**v3's better Raritan score was partly BORROWED from NACCS:** v1.5 / v3 force a NACCS
water level on the `arthur_kill` arm at the Arthur Kill MOUTH (Perth Amboy / Ward Point,
~4.05 m at the peak), i.e. at the downwind end of Raritan Bay — NACCS's own wind + STWAVE
setup entered there as a boundary value. v4 has no such arm (Narrows + `kvk_east` only), so
its west end must be built by SFINCS's own wind and SnapWave forcing, and it builds ~0.18 of
the observed ~0.67 m Narrows → South Amboy rise. The west-end deficit is in CALM-WATER
level: the South Amboy gauge (4.09 obs) and indoor seed/mud-line HWMs (quality 1–2,
3.9–4.15 m at Perth / South Amboy) agree, so it is not wave run-up at the marks.
**What is missing is mostly WIND, then waves (2026-10-06, `logs/raritan_2026-10-06/`):** the
engine builds analytical wind setup (0.99–1.02×, toy basin) and v4's ~0.18 m tilt ≈ what its
applied wind can build. Along the bay axis at the peak ERA5 as forced is 0.63–0.72× the NACCS
wind (17–21 vs 27–31 m/s); at Robbins Reef NACCS matches the observed wind (22.2 vs 21.9 m/s)
while the forced ERA5 is 0.70–0.82× (the half-cell reader shift included). hydromt's ERA5 regrid
is effectively NEAREST-neighbour (each written ~25 km cell copies one ERA5 cell up to 17 km away;
origin set by the domain's bounding box): v3's file reads +0.52 m/s bias / 1.85 RMSE vs ERA5
(1.2–1.8 m/s HIGH in Raritan / Lower Bay), v4's −0.06 / 1.11. Fixed 10-06:
`nj_sfincs/meteo_grid.py` (origin rule `centre − signed_step/2`, applied in `finalize`; option
`--era5-bilinear`: ERA5 bilinear in lon/lat onto a 5 km UTM grid, 0.05 m/s RMSE vs ERA5 on the
active faces); the real engine then samples at +0.0 / −1.7 m (`logs/raritan_2026-10-06/meteo_fix/`). Wind stress NACCS ÷ v4: 2.9–3.4× (2.2–3.2× on a common
drag law). Bay waves follow: SnapWave hm0 ≈ 0.65× STWAVE (117 matched points; Raritan W 0.60–0.64,
Lower Bay ~0.5 where STWAVE carries 13–14 s swell in). SnapWave's own setup at South Amboy: crest
+0.15 m but +0.02 m averaged over the peak window — the rest is a ±0.15 m bay-wide swing that
steps with the HOURLY wave update (untested: the wave force switches value each update). NACCS's
western-bay excess over v4 waves-off is depth-uniform (+0.53 / +0.49 / +0.51 m in < 2 / 2–4 /
≥ 4 m water) — a raised basin level, the shape of wind setup, not of breaking-wave setup.
Estimated wave share +0.05–0.1 m; wind share +0.15–0.4 m (scaling, to be tested by a run).
NACCS has no waves-off Sandy member; its STWAVE output (464 bay save points, 30 min) is in
`data/NACCS/naccs_repack_STWAVE0*.zip`.
**Wind products for Sandy, scored 2026-10-06** (`logs/wind_products_2026-10-06/`; peak window
10-29 12:00 → 10-30 06:00, mean ÷ observed at 10 m): no gridded product adds wind over the bays —
ERA5 (true positions) / RAP 13 km / NAM 12 km (3-hourly) / RTMA 2.5 km / CONUS404 4 km read 0.59–0.76
at Robbins Reef and 0.68–0.95 at the Delaware Bay lights, fine offshore (buoys 0.95–1.08); they
treat the narrow bays as land or rough ground (CONUS404 puts western Raritan and all of Barnegat Bay
on land). NACCS's save-point wind (1,957 local points, 15 min; Oceanweather IOKA analysis — the
gridded field is not on CHS) reads 0.99 at Robbins Reef (peak 28.2 vs obs 24.0 m/s), 1.08–1.12 at
the Delaware Bay lights, ~1.25 at sheltered coastal anemometers; over Raritan Bay its E–W stress is
2.06× ERA5's. Over Barnegat Bay NACCS's southward stress is 0.38× ERA5's (no over-water station
there to judge). NAM 4 km nest and H*Wind for Sandy: not obtainable. RAP's SLP is 2–7 hPa high.
(f) The dam-crest recut scores identically to the spliced cut (HWM bias Δ < 1e-6 m, worst gauge
0.3 mm, CSI +0.0001).
(g) 🔴 **Names (re-baselined 2026-10-11, user):** `naccs-premier` / `naccs-nowaves` on `v4_refreeze` now
ARE the NACCS-blend pair below (`wind-naccs+…`, renamed into place); the ERA5 pair below
(`naccs-premier` with the soil reset, `naccs-nowaves`, `naccs-nowaves+rain-noinfil`) is parked in
`experiments/v4_refreeze/_pre_rebaseline_2026-10-11/`, its rows in `metrics_2026-10-11_pre_rebaseline.csv`.
The names in this paragraph are the 10-09 ones. **First `v4_refreeze` results (2026-10-09; `reports/v4_first_results_2026-10-09/summary.md`;
median, 50 m, n 110; engine `bin:v2.3.3-winddir-fix-1-gf11@673ee3bf`; paired bootstrap B 200 000):**
`naccs-premier` (waves on, ERA5) RMSE 0.479 / bias −0.174 / CSI 0.713; its waves-off twin 0.539 /
−0.361 / 0.698; `wind-naccs+naccs-premier` 0.436 / −0.110 / 0.728; `wind-naccs+naccs-nowaves` 0.490
/ −0.240 / 0.718. **Wave lift** ΔRMSE −0.060 [−0.115, −0.019] (v3's §48: −0.064), modelled level
+0.11…+0.26 m in every basin group, the fit gain mostly NY bays (−0.148; seiche-phase and §44
noise included). **NACCS-blend wind vs ERA5** (waves off, both uninterrupted) −0.049 [−0.084,
−0.023]: NY bays −0.118, rivers / Newark Bay −0.182, open coast 0; Delaware gauge peaks +0.16…+0.27
m (Philadelphia −0.43 → −0.14 m vs obs). **Re-freeze vs run B** (levee, meteo corner, Lewes, bed
overlays): waves off −0.028 [−0.064, −0.002]; waves on −0.019 [−0.074, +0.029], NY bays −0.128,
rivers −0.127. **v4 vs v3 on the 94 shared marks** (v3 = `bed-v4fixes` re-run): +0.181 waves on
[+0.005, +0.343] and off [+0.047, +0.327] — from the open coast and the NJ back bays (`south_coast`,
`barnegat_bay`, `shark_river`), i.e. the rain-pond basins of (d). ⚠️ The `naccs-premier` solve was
preempted and resumed at 10-29 12:00 with the CN soil state RESET (§59): it reads `south_coast`
−1.335 against its waves-off twin's −1.308, where the uninterrupted NACCS pair shows waves +0.30 m
— the reset costs ~0.3 m there and enters every pair that uses it on rain-pond marks.
**Infiltration is most of the v4 − v3 rain-pond gap** (`naccs-nowaves+rain-noinfil`: rain kept,
CN keys stripped = v3's setup; vs `naccs-nowaves`, waves off): RMSE 0.539 → 0.407, bias −0.361 →
−0.294; `barnegat_bay` (n 6) 1.123 → 0.502, `south_coast` (n 4) 1.469 → 0.759, `shark_river` (n 2)
0.598 → 0.461, `great_bay_mullica` 0.484 → 0.411, every other basin +1…+3 cm; the price is extent —
CSI 0.698 → 0.689, FAR 0.144 → 0.186 (more inland rain ponding). With no infiltration v4's bias there
closes most of the way to v3's waves-off twin: `barnegat_bay` −0.43 vs −0.38, `south_coast` −0.58
vs −0.49, `shark_river` −0.46 vs −0.31 (from −0.81 / −1.31 / −0.59). Whether CN over-infiltrates or v3 is "right
for the wrong reason" ((d): its lakes keep rising a day after the ocean falls) is not separated by
the marks alone — **but the lake timelines do** (`logs/infiltration_2026-10-11/lake_timelines.txt`;
hourly zs at the lowest wet face within 150 m, waves off): with infiltration off the coastal
lakes fill with RAIN and are still rising at tstop (Wreck Pond by 6130: 0.05 → 2.38 m from 10-29
12:00 to 10-31 00:00, peak at the last step; Deal Lake 6122 0.37 → 1.79; 6124 0.36 → 2.97; Shark
River 6129 rises only after 10-30 06:00), whereas the sea NEVER enters Wreck Pond in either arm
(0.01–0.28 m with the curve number). Sandy's rain there is 5–12 cm in the forcing; USGS files all
these marks as `Coastal`. So the no-infiltration gain is closed-basin rain ponding (window-
dependent: a later tstop scores them higher still), not surge — the real defect is the sea–lake
connection (outfalls, overwash, dune failure: the deferred `bed-postsandy` lever). 6123 / 6188 /
6127 do not move with infiltration. **The Raritan Bay low of (e) is mostly closed on the re-freeze:** `raritan_bay`
bias (n 21) run B waves-off −0.409 → re-freeze waves-on +0.011 (NACCS wind +0.054), South Amboy
peak −0.52 → −0.03 m (obs 4.09) — the re-freeze's NY-bay change appears only with waves on and
the waves-on crest there carries the §61 (g) seiche phase and §44 noise, so the mechanism split
(levee / meteo corner / waves / phase) is not measured. **SLR design gate on the re-freeze** (`overflow_check`, rain off, +0/+2/+3 m): no
outflow edge cell gets wet at any level (max rise 0.006 m); the rise stacks against the walls as
designed (Bayonne 4.2, Cape Henlopen / Henlopen–Atlantic 3.5, Maurice 3.2, Hackensack 3.1 m at +3 m).
(h) **The 2026-10-15 reads** (median, 50 m, paired B 200 000; unseeded engine `…winddir-fix-1…` —
every waves-on Δ here carries the §44 noise band). **v4 = v3 once the rain is treated alike**
(`reports/v4_first_results_2026-10-11/`, job 62625293; v4 `+rain-noinfil` vs the NACCS-wind v3 on
the 94 shared marks): waves off ΔRMSE −0.001 [−0.037, +0.035], every basin group within ±0.02;
waves on +0.017 [−0.031, +0.057] (NY bays +0.027). The (g) "+0.181" was all infiltration.
**The premier's RMSE is two marks:** 6122 (Deal Lake) and 6130 (Wreck Pond) read −2.37 / −2.34 m;
without them 0.436 → 0.301 (n 108). **Premier candidates** (`logs/premier_2026-10-11/paired_*.txt`):
v3 `bed-v4fixes+wave-dt3600+wind-naccs` 0.300 / −0.097 (n 94) vs its ERA5 twin 0.323 / −0.157
(ΔRMSE −0.023 [−0.066, +0.014]; meteo AND the weir-crest rounding differ; bias +0.08 in the NY bays
and NJ back bays, 0 on the open coast); v3 wave lift with NACCS wind −0.057 [−0.088, −0.028]. v4
`naccs-premier+rain-noinfil` 0.307 / −0.034 (n 110), CSI 0.763 (FAR 0.143) vs the premier 0.436 /
−0.110, CSI 0.780: ΔRMSE −0.129 [−0.260, −0.010], the rain-pond basins again; v4 wave lift with no
infiltration −0.037 [−0.074, −0.004]. **MOTF gap box `salem_marshes`** (job 62561016): 418 km² of
ground the MOTF layer leaves blank, removed from the score; CSI +0.05 on every arm (premier 0.728 →
0.780, FAR 0.162 → 0.098), HWM unchanged. **The 12 moved inflows** (job 62561797, rain-off
waves-off copy): the old-face peak falls 1–10 m (source 46: 11.70 → 2.93 m within 3 km); > 10 km
away p99 0.2 mm; obs points ≤ 1.3 cm except `sss_great_kills` 7.6 cm (dry-bank sensor, §60); with
them 0 of 193 v4 marks lie within 500 m of a source (nearest 6208, 970 m). **The waves-on noise
reaches the zsmax MAP:** infiltration off − on, median zsmax per basin, waves on vs off: Delaware
Bay NJ shore +0.139 vs +0.003, DE +0.067 vs +0.005, Raritan Bay +0.050 vs +0.001.
**The coastal lakes (why 6122 / 6130 read −2.3 m).** In Sandy the dune breached at Wreck Pond beside
the outfall pipe and reopened a natural inlet (NJDEP Wreck Pond EA; it healed within ~2 weeks, and
the post-storm surveys do not show it; the expanded gated culvert is 2016, not 2012), and the ocean
overwashed Ocean Ave into Deal Lake at the flume (Asbury Park Sun, 2012). In the model the sea never enters
either. The MODEL's lowest ocean–lake connection (the minimax route through `z_zmin` and the uv
sills `uv_zmin` — the lowest subgrid pixel on a face edge, where water starts to pass; traced
2026-10-17, `logs/lake_flag_trace_2026-10-17/`) is **2.82 m at the Wreck Pond outfall beach**
(−74.0259, 40.1390; the 10-15 bed-profile read put the crest there at 3.10–3.65 m) and **3.11 m for
Deal Lake, overland through low ground in Asbury Park** (bottleneck −74.0098, 40.2272, 540 m S of
6122) — not the 3.62 m Ocean Ave flume crest; local sea peaks 2.78–2.80 m. Wreck Pond missed the sea by
2 cm in the model; Deal Lake's mark
(3.14 m) stands above the modelled sea, which needs run-up a fixed-bed SFINCS without a wavemaker
lacks. Post-storm lidar crest at the Wreck Pond outlet 1.65–2.49 m (pre-storm 4.89). **The model's
bed also cuts Wreck Pond in two:** inside the NHD outline a band 1.7–3.9 m (max 4.2) crosses the east
end (−74.0285…−74.0317, ~40.1385) where the 10 ft lidar reads water / < 1 m — the 1st Ave bridge deck,
removed by `lake_fix_v4` (10-20, below); premier zsmax sea
2.80, east end 1.88, mid pond 0.38, at 6130 0.86 (obs 2.74). **Lake-crossing audit**
(`logs/lake_audit_2026-10-15/`): 15 of 127 coastal NHD lakes carry a > 300 m² patch > 1 m above the
10 ft lidar, and in ALL 15 it is the USACE 2010 tier (`usace_nj_2010_v3`) interpolated across the
water (Wesley Lake 2.2 m on a 0.61 m surface), plus outlet crossings and a filled Point Pleasant
lagoon canal. User 10-15: fix 14, keep Lake of the Lilies. Overlay `lake_fix_v4`
(`scripts/build_lake_fix_overlay.py`; inside each outline, lidar where lidar < merged bed): 1.25 km²
lowered, 0.53 Mm³. Built 10-16 as `_subgrid_refreeze_lakes` (the 10-06 recipe + `lake_fix_v4` last):
vs `_subgrid_refreeze` 2,952 faces change `z_volmax`, every one inside a fixed lake; 112 got a
HIGHER `z_zmin` (max +1.35 m, Lake Louise) because nearest paint onto the rotated subgrid lattice
can overwrite a deeper subgrid pixel — a lower-only paint mode removes it. **It does:** the
lower-only rebuild `_subgrid_refreeze_lakes_min` (`--overlay lake_fix_v4:min`, 10-17) vs
`_subgrid_refreeze` raises NO `z_zmin` (1,926 lowered, max −2.92 m) and NO `uv_zmin` (3,594 lowered,
max −3.53 m); 2,927 faces change `z_volmax`, and every changed face lies inside the 10-16 build's set
(`logs/breach_2026-10-17/check_beds.txt`). **The breach beds** (`_subgrid_breach_wreck0` /
`_wreck165` = that bed + `breach_v4_<v>:min` + n 0.025, 10-17) vs it: no raise anywhere; 214 / 184
changed faces, all within 27 m of the three polygons. Crossing sill, ocean → bay inside each polygon's
own N–S band (minimax of `uv_zmin` and both faces' `z_zmin`): Wreck 2.82 → 0.01 / 1.66, manto_a
3.97 → 1.11, manto_b 4.00 → 0.48 m — at Mantoloking BELOW the 3 m overlay's own crossing (1.60 / 0.60),
because a uv sill is the lowest pixel in its uv area, not a continuous path. Sea-connection level at
6130 2.82 → 0.83 / 1.66; at 6129 2.82 → 2.27 in both — that 2.27 is the GROUND of the face nearest the mark (2.26 m; the lowest face within 50 m connects at 2.13), NOT a band in the pond (corrected 10-20, below).
**Wave overtopping cannot fill Deal Lake** (2026-10-17, `logs/overtopping_2026-10-17/`; EurOtop 2018
eq. 5.10/5.11, sloping beach + low crest; toe = first face seaward with mean bed ≤ −1 m, Hm0 2.4–3.7 m,
Tm−1,0 12.2–12.6 s, SWL 2.84–2.92 m incl. setup, from the unseeded premier; 260 m frontage, post-storm
USACE CZMIL crest 2.9–3.6 m on the north 110 m by the flume, 3.3–5.1 m south): peak 31.7 m³/s at
10-30 00 UTC, 0.29 Mm³ in ~5 h, 97 % over the north 110 m — against 1.78 Mm³ to lift the lake from its
0.61 m pool to the mark's 3.14 m: level pool ~1.25 m (premier 0.77). Crest −0.5 m: 0.88 Mm³ (2.15 m);
+0.5 m: 0.05; pre-storm crest: 0.017; Hm0 ±20 %: 0.21–0.39. Stockdon R2% 4.8–6.5 m — the REACH is there,
the VOLUME is not. Untested: a failed / overtopped flume outfall (~20 m³/s for hours at a 2 m head).
**The lakes do NOT start empty** (2026-10-20, `logs/lake_start_2026-10-20/`; bed `_subgrid_refreeze_lakes_min`,
pools `data/normal_surface_v4`): the lidar bed under them is mostly the WATER SURFACE, so filling to the
normal pool takes 5 cm spread over Deal Lake (35 × 10³ m³; median face `z_zmin` 0.61 m = the pool), 9 cm
Wreck Pond, 20 cm Lake Como, 43 cm Wesley / Takanassee / Lilies, 75 cm Lake Louise — against 1.78 Mm³
Deal Lake lacks to reach its mark. Lakes with a pool below 0 m (Wreck Pond −0.16, Louise −0.68) start
ABOVE it (`sfincs_ini_regional.bin` base 0.0). User 10-20: no pool start; the Wreck Pond outfall
culvert is not modelled either (the breach arms carry Sandy's route).
**The Wreck Pond "band" is the 1st Avenue bridge deck, and the lake fix already removed it** (2026-10-20,
`logs/wreck_pond_band_2026-10-20/`; Monmouth County bridge W-27, a concrete arch, Sea Girt–Spring Lake; ID from OSM
+ press, no imagery offline). The 2010 USACE lidar holds its deck top (lowest crossing 3.57–3.72 m; the premier bed
3.63–3.74) where NJ 10 ft reads water under the bridge (−0.08…+0.06) and CUDEM +0.06…+0.14 — the bridge-deck-as-dam
trap. The east-end-to-pond connection level: premier `_subgrid_refreeze` 2.55 m (3 m pixels) / 0.72 (model faces);
`_lakes_min` 0.14 / 0.10; `_wreck0` 0.01. In the PREMIER the deck held the wave-pushed overwash over the 2.82 m
outfall beach in the east end (peak 1.87 m) while the main pond rose only to 0.38 m (rain). **6129** sits on a yard
~200 m N of the pond's NE shore, in Wreck Pond's drainage (to Spring Lake the crossing is 3.52 m); its ground is
2.77 m vs the observed 2.774 — the water only just reached it. It is controlled by the POND LEVEL, not a band:
with a breach it wets once the pond passes 2.13 m and reads near the observation at ~2.75 m. Inferred (not run):
without a breach the overwash (~10⁴ m³) adds cm to the pond and 6129 stays dry. No bed fix needed (6 leftover deck
pixels outside the outline change nothing).
**Atlantic City's +0.5 m peak is the FORCING** (2026-10-20 desk check, `logs/atlantic_city_check_2026-10-20/`;
NOAA 8534720 verified, NAVD88): the 3 forced boundary points facing Atlantic City (3.1–3.6 km off, same on v3
and v4_refreeze) peak +0.43…+0.47 m above the 6-min obs peak (1.915 m, 10-30 00:24 UTC), NACCS's own save
point at the gauge +0.57; datum-free (minus each site's 10-28 quiet-window offset) NACCS's crest excess is
+0.56 at Atlantic City vs +0.17 Battery, +0.02 Cape May — LOCAL to Atlantic City; NACCS (and every run)
crests at 23:00, 1.4 h before the gauge. Datum ~0 (cache = API to 0.000 m; NAVD88 − MLLW 0.797 m checks);
the model adds +0.056 (waves; v4 waves-off +0.435, premier +0.491); obs-point placement ~0 (185 m seaward
of today's gauge, zsmax 2.417 vs 2.421 m). The scorer's `peak_obs` is the HOURLY series (1.877 m), which
inflates the error a further +0.04. Inferred: the AC HWM group's ~0 bias (+0.008, median, 50 m, n 9) is
a too-high ocean standing in for the back-bay excess the model lacks (§57) — do not lower the boundary
here without a second forcing product.
**NOAA gauges are scored from the 6-min record on v3 and the v4 family** (2026-10-20, user;
`data/gtsm/noaa_sandy_validation_6min.nc`, `download_noaa_sandy_wl.py --six-minute`, 13 stations): identical to the
hourly product at every whole hour (0.000 m, all stations); between hours it holds the crest. Re-scored v4_refreeze
naccs-premier peak error, hourly → 6-min: Atlantic City +0.529 → +0.491, Cape May −0.042 → −0.085, Ship John −0.067
→ −0.083, Newbold −0.132 → −0.154, the rest ≤ 1 cm; **Sandy Hook** kept reporting to 23:36 (3.175 m vs the last
hourly 2.808 at 23:00) → `record_ends` 23:36 and the pre-failure error −0.162 → −0.309. v1 / v1.5 / v2 keep hourly.
**The premier's MOTF false alarms are mostly RAIN** (2026-10-20, `logs/fa_rain_2026-10-20/`; pixel split on the
MOTF grid, same screens as `motf_metrics`, reproduces the row: 128.46 km², FAR 0.0979; unseeded engine, waves-on
vs waves-off carries the §44 noise): of 128.5 km², **rain 79.0** (wet only with rain on: `naccs-nowaves` wet,
`naccs-nowaves+rain-off+slr-0m` dry; 20.8 of it sea-connected — rain-fed creeks reach the bay), surge 27.4 (wet
with no rain, no waves), waves 22.1. FAR without the rain pixels 0.040. Infiltration CUTS them: no-infiltration
adds 75.4 km² and removes 0.7. Pits below 0 m (filled at t = 0 by the base-0 start) never enter the score
(`land_in` needs ground > 0). ⚠️ `motf_km2_fa_rainonly` (RETIRED 10-20) was 0 BY CONSTRUCTION (wet needs h ≥ 0.15 m, rainonly
needs h ≤ the local storm total, 5–12 cm here; and it reads the v1-era AORC file, lat 39.66–40.57), and
`fa_decomp.py`'s docstring still says infiltration is off; the connected / disconnected split cannot separate
rain from surge either (a rain-fed creek is connected).
**Paved channels Ocean City → Wildwood: the federal channels are clear** (2026-10-20 desk check,
`logs/paved_channels_check_2026-10-20/`, bed `_subgrid_refreeze_lakes_min` = `_subgrid_refreeze` in this region;
B = each face's lowest connection level to the forced boundary through `uv_zmin`, sampled every 10 m along NHD
flowlines + USACE NCF centrelines): ICW IW_11–16, Cape May Canal, Cold Spring Inlet, Cape May Harbor — 0 of
7,287 samples sill-held, worst B −0.80 m (≈ MLLW); the back-bay unpave boxes + Great Egg box connect below MLLW.
Left: **Beach Creek, North Wildwood** (−74.7994, 39.0141; 2010 USACE lidar TIN across the creek at +1.1 m vs
CUDEM −1.7; sill +0.85 m vs MHHW +0.65, 250 m of 3.6 m channel behind it; FIXED on the `*_creeks` beds by the
`beach_creek_nwildwood` unpave box — 253 of 261 channel faces behind it now connect below −0.5 m, 2026-10-22), and probably CUDEM
holding the water surface (§54 (j) class) at Cedar Swamp / Sluice Creek (−74.7047, 39.2678; sill +0.20 m,
~1.4 km) and Patcong Creek (−74.6240, 39.3280; +0.05 m); real embankments with culverts on Mill, Jones (+0.85 m),
Taylor, Run Creeks and the Cape May Harbor marsh road. Inferred: none moves a Sandy mark (every sill < +0.9 m
under a +1.7…+2.1 m back-bay crest; nearest marks to the artefacts 4.8–11 km). Sea Isle's damped tide (0.66
vs 1.21 m) is NOT a sill (its connection opens at −1.45 m). `audit_paved_channels.py` retired (v1 run dir only).
**Four v4 gauges sit on mostly-DRY faces** (checked 10-20 on the v4_refreeze premier's `sfincs_his.nc`: fraction of
outputs with zs ≤ zb + 1 cm): `noaa_cape_may` zb +1.29 m 43 %, `usgs_tidal_cape_may_harbor` +1.66 m 41 %,
`usgs_tidal_barnegat_light` +0.92 m 42 %, `usgs_tidal_sluice_creek` +0.92 m 33 % — their modelled series are
flat at the bed until the land floods, so a tide or peak read there is the face, not the water (all four NUDGED onto
sea-connected faces for Phase 4 — Sluice 10-22 on the `*_creeks` bed, at −0.2 m, below). v3 premier:
`noaa_cape_may` 27 %, `usgs_tidal_barnegat_light` 52 %, `usgs_tidal_absecon_creek` 28 %, `usgs_tidal_inside_thorofare`
28 %, `sss_great_bay` 22 %.
**NJ Delaware Bay marsh creeks: CUDEM holds the WATER SURFACE, so they cannot drain** (2026-10-20,
`logs/sluice_creek_2026-10-20/`, `logs/de_bay_creeks_2026-10-20/`; bed `_subgrid_refreeze_lakes_min`; B = lowest sea
level reaching a face, exact minimax over `z_zmin` + uv sills). Sluice Creek (USGS 01411435): Dennis Creek is −3…−5 m
and connected up to ~4.5 km below the gauge, then CUDEM rises smoothly −0.9 → +0.1 at the confluence → +0.5…+0.6
under the gauge; B there +0.68 (MHHW +0.88) and the model has NO tide (obs range 1.06 m, low water ≈ −0.2); the
crest is fine (peak error +0.04 waves-off / +0.16 on). The sweep: **55 named creeks, ~123 km** of tidal channel with
≥ 300 m held at CUDEM's water surface (biggest: Hope 7.7 km, Oranoaken 7.3, Dennis 7.0, Mad Horse 5.6, Little 5.3);
every sill < +0.75 m under a +1.8…+2.1 m crest, so it is low-tide drainage / marsh tidal prism, not the peak; no
USGS HWM within 1 km of any reach; a further 187 km is choked where NJ 10 ft is NOT hydro-flat. **The NJ 10 ft DEM
fills tidal water with a CONSTANT, −1.067 m = −3.5 ft NAVD88** (≈ the USACE MLW plane; 119,000 pixels round Sluice
alone; also local pool constants, −0.24 at the Sluice gauge, −1.332 on Alloway Creek) — a convention, not a water
level observed at flight time. Fix (user 10-20): `creek_bed_nj10ft_v4` (`:min`) paints that fill along the named
creeks — an ASSUMED bed at ≈ MLW, labelled so everywhere; all qualifying creeks except the Salem River and
Mannington Creek (stepped −0.822 / −0.411 / −0.111 levels may mark gates); NHD lakes excluded (Clint Millpond, a
dammed pond on Sluice Creek, is flat at its +0.859 pool). A tide match there afterwards partly reflects the
assumption. Built 10-21 (`*_creeks` beds): the Sluice / Dennis corridor fell from a median +0.34 to −1.07 m, but
the gauge pool takes NJ 10 ft's local −0.24 constant, so the gauge side connects at −0.23 m — just under its observed
low water (≈ −0.2); the modelled trough there is that assumed constant (`logs/creek_beds_2026-10-20/sluice_B.txt`).
**The v4 premier's 10 marks outside ±0.5 m, read against their USGS STN records** (2026-10-20,
`logs/stn_marks_2026-10-20/` — JSON, photos, field sheets; per-mark table `logs/dry_mark_2026-10-20/`, median, 50 m;
the STN API is now `https://api.waterdata.usgs.gov/stnservices/`). No datum / units problem: our `elev_m` = STN's ft ×
0.3048 to 0.5 mm, all NAVD88, field sheets within 1.5 cm. **Sound marks, so model failures:** 6122 Deal Lake, 6124
Wesley Lake, 6129 + 6130 Wreck Pond (debris lines ON THE GROUND at the lakes' inland ends; 6129/6130 agree within 3
cm — one water surface): the lakes do not fill through their outlets or over the beach. **Upper bounds for a still-
water model (wave run-up / splash / overwash):** 6121 Long Branch (debris on a lawn across Ocean Ave from the beach),
6398 Breezy Point (pen line atop debris spatter on house trim; indoor 6397 3.26 m is the still-water value), 6188
Ortley Beach (mid-island, 450 m behind the dune; no photos). **Behind a structure:** 6155 Keansburg is sound — a
footbridge over Waackaack Creek inside the levee + tide gate; two other inside marks read 1.554 m; the model floods
the pocket (+1.49). **Suspect marks (inference from photos):** 6202 West Creek (a faint smudge ~0.5 m up a
foundation wall; open marsh to the bay at 0.8 m, no dike; no STN mark within 3 km) and 6169 Manasquan (a clear seed
line, but ~1.0–1.3 m above a patio at ground ~1.5 m → ~2.6–2.9 m, like its neighbours, vs the stored 3.658).
**The `lake_outlet_blocked` flag** (`nj_sfincs/validate/lake_flag.py`, 2026-10-17; never reads the
observation): P = median `zsmax` on sea-connected faces within 1 km beyond the sea face nearest the
mark; C = the lowest level at which the sea reaches any face in the 50 m scoring window (through
`z_zmin` and the uv sills, the `connected_initial_zs` graph; weirs NOT in it, so it can only
under-flag behind a weir); F = the window's lowest `z_zmin`; flag = F < P ≤ C. On the unseeded v4
premier it flags 5 scored marks — 6121, 6122, 6124 (`south_coast`), 6129 (`shark_river`), 6130
(`barnegat_bay`) — plus q > 2 marks 6119, 6120, 6126, the same set at 500 / 1000 / 2000 m; all are
Monmouth coastal lakes and ponds. Headline (median, 50 m): n 110 RMSE 0.436 / bias −0.110 →
excluding them n 105 RMSE 0.281 / bias −0.050. ⚠️ 6129 and 6130 are BOTH Wreck Pond marks (6129 at
−74.0291, 40.1438, 1.1 km from 6130; the `shark_river` label is the v1-inherited basin box x < 584,300,
y < 4,450,800) and share P 2.799 / C 2.819 — the outfall-beach sill above; an independent flood
(connected components, no spanning tree) reproduces C to the mm. Flagged by 2 cm, inside the §44
waves-on noise: a paired comparison holds ONE mark set on both sides (the reference run's
`hwm_lake_outlet_blocked_ids`).

(i) **The Phase 4 reads** (2026-10-28, job 63094139 + read 63177634; `reports/v4_first_results_2026-10-24/`,
`logs/rebaseline_2026-10-19/read/out/`; `v4_refreeze`, seeded wavemaker engine, 13 arms, every one uninterrupted
and `output WHOLE`; median, 50 m, n 110, paired B 200 000). ⚠️ **On the OLD wave bed**: the premier has since moved
to `v4_refreeze_swz` (§63 (g)), which moves the water a few cm and the Monmouth lakes ~0.1 m. Non-lake effects below
should carry over; the wavemaker, breach and Deal answers on swz are (j); cnb was not re-run on swz. The repeat is bit-identical; the null band is §44 (e).
- **Waves** (`p4-premier` − `p4-nowaves`): ΔRMSE −0.150 [−0.244, −0.070]; marks rise +0.32 m open coast, +0.19
  inlets, +0.20 NJ back bays, +0.13 NY bays, +0.06 rivers (Δmean). Larger than v3's seeded −0.054 [−0.084, −0.025]
  on its 94 marks.
- **Wavemaker** (− `+wave-nowavemaker`): ΔRMSE −0.108 [−0.193, −0.022], nearly all at the lake marks (open-coast
  Δmean +0.15, median +0.02); NY bays +0.006, inside the band.
- **Rain**: on the marks, nothing (− `+rain-off` ΔRMSE +0.0005 [−0.019, +0.033]) except the NJ back bays (+0.04 m,
  ΔRMSE −0.021 [−0.042, −0.008]); on the extent, most of the false alarms (FAR 0.084 → 0.035 without rain, CSI
  0.785 → 0.798), as pre-registered.
- **Soil** (cnb): wetter (1.0) fits the marks better, ΔRMSE −0.022 [−0.046, −0.004], partly at the rain-fed lakes
  (non-lake RMSE 0.252 vs 0.261, unpaired), and adds false alarms (FAR 0.098, CSI 0.779); drier (2.38) +0.007
  [+0.002, +0.011]. A trade-off, not a winner.
- **Buildings** (flow only — no arm had buildings in the waves): §55.
- **Re-baseline** (`p4-premier` − the 10-11 `naccs-premier`, many changes): ΔRMSE −0.028 [−0.073, +0.034], not
  resolved; inlets −0.051 [−0.128, −0.002]; open coast median +0.009 m. Atlantic City's peak still +0.50 m
  (the forcing, above). **The four nudged gauges now see the tide** (modelled/observed range, old → p4): Cape May
  0.07 → 1.05, Cape May Harbor 0.01 → 1.33, Barnegat Light 0.39 → 1.15, Sluice Creek 0.01 → 0.43 (an assumed creek
  bed, above).
- **v3 reference repeats**: seeded − unseeded waves-off identical; waves-on ΔRMSE +0.003 [+0.001, +0.006] — one IG
  draw vs another (§44), not a change.

(j) **The swz reads: model 1.0.0** (2026-11-01, `logs/swz_read_2026-11-01/`, job 63385437; solves 63231557 + 63302336 +
63325606, all uninterrupted, seeded, `output WHOLE`; median, 50 m, n 110, paired B 200 000). Premier: `v4_refreeze_swz` /
`p4-premier`, buildings in flow and waves (user).
- **Band:** repeat bit-identical. Two `rhoa` nulls: ΔRMSE ≤ 0.001 pooled, Δmean up to 0.025; per-mark |Δ| median 0.014, p90
  0.083, max 0.181; gauge peak median 0.021, max 0.104 (Marcus Hook); wet-face `zsmax` 0.083. A floor, not a bound.
- **Arthur Kill sill** carved to −12.85 m (`bed-aknsill+p4-nowaves`, waves off): marks ≤ 3 mm, gauges ≤ 1 mm. No effect, bed left alone.
- **Buildings in the waves** (bare wave bed − premier): ΔRMSE −0.000 [−0.004, +0.004]; Δmean +0.012, inside the band;
  CSI masked 0.8041 vs 0.8046; 6129 −0.28, 6124 +0.09.
- **Buildings in the flow too** (none − bare wave bed): ΔRMSE −0.019 [−0.109, +0.049], excl noted +0.027 [−0.001, +0.077], excl
  lakes −0.003 [−0.018, +0.011]; NY bays Δmean +0.067. Set by 6121 +1.23 (noted run-up) and 6124 −0.78. Footprint-masked CSI
  0.8123 vs 0.8041 (centre), 0.8204 vs 0.8240 (touched), against the raw 0.8067 vs 0.7833. Its 0.27–0.39 m Narrows gauge
  peaks are a short burst about 1 h before the crest; the slow crest agrees to mm. Cause not identified.
- **Lakes**, residuals premier / breach 0 m / 1.65 m / Deal / no wavemaker: 6121 −2.03 / −2.03 / −2.03 / −2.03 / −2.35; 6122 −2.27 /
  −2.27 / −2.27 / −1.80 / −2.48; 6124 −0.68 / −0.69 / −0.69 / −0.69 / −1.99; 6129 −0.05 / +0.41 / +0.67 / −0.05 / −0.66; 6130 −2.09 /
  +0.48 / +0.74 / −2.09 / −2.41. A breach reaches 6130 and overshoots 6129: sensitivity, not in the premier.
- **Wavemaker** (with − without): ΔRMSE −0.077 [−0.145, −0.021]; excl lakes −0.005 [−0.011, +0.001]; open coast −0.174
  [−0.379, −0.019]; `usgs_stormtide_sea_bright` peak +0.72 m.

(k) **Calm runs on the modern bed** (2026-11-01, `logs/modern_bed_2026-11-01/`): a sloped MHHW + s start does not hold in a solve:
`still-4ft` 0 h → 24 h Newbold 2.64 → 1.86, Mantoloking 1.32 → 1.82, most of it in 6–12 h. On this bed the engine keeps 408 weir
points vs 412: it drops a point whose crest is at or below `uv_zmin` (ground already blocks it).

**Usual surface for depth maps (2026-10-19; CLAUDE.md §6).** v4 "flood depth" = water level −
pixel ground, drawn only where the ground is normally dry: ground ≥ W, W = the normal pool of a
non-tidal NHD lake, else MHHW, else undefined (no W = normally dry)
(`nj_sfincs/normal_surface.py`, `data/normal_surface_v4/`, `scripts/build_normal_surface_v4.py`).
MHHW = NOAA VDatum (epoch 1983–2001): MHHW above NAVD88 = mhhw.gtx − tss.gtx (tss = NAVD88 − LMSL;
each grid interpolated on its own lattice; |tss| > 0.5 m, 171 junk inland nodes, treated as
nodata). Against CO-OPS published datums: mean |Δ| 0.009 m, max 0.026 m (Marcus Hook) at the 14
stations with a NAVD88 tie (Sandy Hook 0.000, Trenton Marine Terminal 0.000 — MHHW 1.488 m, the
head of tide); the tidal part (MHHW − MSL) mean |Δ| 0.010 m, max 0.041 m at 26.
VDatum stops short of the upper tidal reaches, so MHHW is carried up connected water inside the
ring (along-water blend with the CO-OPS anchors Great Egg Harbor River and Bivalve; 376 km²), then
≤ 2 km onto land by nearest neighbour. Of v4_refreeze's normally-wet area (z < 0 m or a lake pool;
3,756 km²) 99.97 % has a W: 93.2 % VDatum, 2.5 % river fill, 0.8 % land extension, 3.4 % lake pools.
Lakes are tidal when ≥ 50 % of their area is on VDatum and the 3DEP surface ≤ MHHW + 0.25 m, or
when joined to tidal water with a surface below MHHW; non-tidal pools are the 3DEP 1/3″
hydro-flattened surface (NJ 10 ft fallback; the 14 Monmouth audit lakes reproduce exactly).
**The one wet/dry rule** (`normal_surface.normally_wet`): wet = in the NHD water mask (every river /
stream / canal area polygon ∪ every lake / pond / reservoir; 578.6 km² inside the ring;
`water_mask_v4.tif`) | a lake pool | ground < MHHW | (no MHHW & ground < 0 m NAVD88). The mask is
needed: where the DEM holds the lidar WATER surface, "ground < MHHW" alone calls 42 % of the Raritan
(Sayreville → Bound Brook) and 31 % of the Delaware (Fieldsboro → Trenton falls) centreline dry —
the mask makes both 100 % wet. ⚠️ The land extension is not a connectivity test: diked land below MHHW inside it (Salem,
Meadowlands, Keansburg) is measured from MHHW, so the map UNDER-shows depth there. ⚠️ A pool is the
lidar-day surface: 1,483 lakes (47 km²) sit > 0.3 m below local MHHW, incl. Lake Lenape at −0.15 m
on both DEMs (implausible for a dammed lake) — flagged in `lakes_v4.csv`, not corrected.

**Still open after the audit:** the Schuylkill backing up to 6.8 m BELOW the Fairmount Dam on a
~0 m bed (no river cut removes it; the box-MEAN Manning above `uv_zmax` is the suspect —
NLCD puts 29 % of its channel pixels in developed classes, n 0.10–0.13 — untested); the
Christina inflow ponds +0.9 m in a ~20 m channel narrower than its face; on the 10-11 premier six
more sources stand metres above a ~0 m bed (peak / bed at the source: Ridley 5.98 / 0.27, Chester
5.51 / 0.04, Red Clay 5.40 / −0.02, White Clay 4.62 / −0.16, Salem R. at Woodstown 4.38 / 0.01,
Frankford 6.70 / 2.56), while most high river heads are stage on a 4–8 m bed (depth 0.3–1.5 m;
the v3-inherited southern cuts sit at the gauges, above today's head of tide); no measured bed above
the 2010-lidar back-bay candidates; Little Egg
Harbor's 2024 survey reading 4–9 m deeper than the model (12 years post-Sandy; unresolved).

(l) **The v1.1 component reads** (2026-11-05; waves-off on `v4_refreeze_swz`, each paired against
`p4-nowaves`, median estimator, 50 m, n 110 unless noted; reads in each log's `READ.md`):
**Developed-land n 0.04 in NJ** (the double count with burned buildings removed;
`logs/developed_manning_2026-11-03/`): ΔRMSE −0.0033 [−0.0058, −0.0014]; MOTF CSI 0.771 → 0.779
with FA flat, Newark window 0.599 → 0.664; South Street wet 3 % → 42 % (MOTF 61 %); the cost is the
15 independent Newark-window marks, already high, rising (bias +0.112 → +0.132). **v4e (Christina
plug) + channel n 0.02** (`logs/tidal_reach_2026-11-04/`): Newport tide range 0.62 → 0.95 of
observed, HWM neutral; v4d + v4e + channel n together ΔRMSE −0.0021 [−0.0089, +0.0029]; v4d lowers
the Delaware Marcus Hook → Newbold ~2 cm. **Overpeck dam open** (`logs/ironbound_overpeck_2026-11-03/overpeck/`):
valley peak 0.93 → 2.37–2.44 m (NACCS 2.25), Hackensack −9 cm, nothing else moves; 23 independent
USGS marks ΔRMSE −0.009 [−0.020, +0.002]; no mark inside the valley. **Arthur Kill table noise**
(`logs/ak_table_2026-11-04/`; tide-only gates, replicate bit-identical): caused by the table cliff (a
face of high land with a sliver of deep channel); a 1V:3H bank cut removes most of it (named faces
~1.0 → 0.02–0.08 m rms), `wiggle_suppression` off makes it worse; the 2.0 fix is the bank cut.
**Measurement facts found on the way:** the Christina USGS gauges (Newport 01480065, Wilmington
01480120) published 2012 in NGVD29 and were read as NAVD88 — observed 0.31–0.33 m too high
(`logs/newport_datum_2026-11-05/`); every other `00065` gauge is NAVD88. Every NOAA subordinate-station
range we quote is NOAA's own prediction (rebuilt to ≤ 4 mm from h_high × MHW − h_low × MLW); scaling a
reference range by one ratio would err by up to 0.10 m.

(m) **Bed lessons from the 2026-11-05 deck and inland-water checks.** (1) A **flat "sill" across a
channel under a bridge is the lidar's blind spot**: the bare-earth product fills under the deck (and in
turbid marinas) with the water surface at the flight's tide, so it sits flat near low water (−0.5 to
−1.2 m), not on pilings. (2) **"Lower the deck to the bed either side" over-deepens and cuts
embankments**: taking ground as p25 of the bed 6–36 m out lands on the riverbed beside viaducts, and
OSM ways run onto approach fill — on v1.1's 525 deck sites, 212 over-deep (> 1 m below a
CUDEM-confirmed bed), 139 land-to-water, 21 embankment cuts, ~2 % of the carved volume
(`logs/deck_carve_audit_2026-11-05/`). The corrected rule (deck pixels only, each to its own bank,
ridge stations skipped, no paint where an overlapping way reads natural bed) keeps 588 of 597 wet
crossings open and removes all but Normandy Rd's deliberate override (`deck_fix_v4b`). (3) **Decks over
STREETS are a separate class**: lidar strips long high viaducts but often keeps a short span over a
street (Foundry St, Newark: a 4.7 m gap over a ~2 m street); a screen finds 273 bridges over a street
or rail line holding back water that stood above the street in 1.0.0's Sandy run, 41 with ≥ 0.5 m of
peak difference across them (`logs/underpass_sweep_2026-11-05/`). (4) **An impounded lake can sit in
the bed as a tidal arm**: Alloway Lake's arm (behind a 20 ft NID dam) was CUDEM's ~0 m fill, tied to
the tide at −0.36 m, with only a 1–2 px NHD outline tail painted at the 1.61 m pool by
`inland_water_bed_v4` (the "line down the creek"); fixed by raising the floor upstream of the dam to
the pool (`alloway_pool_v4`, 0.388 km², ~600,000 m³; `logs/inland_water_lines_2026-11-05/`).

(n) **Model 1.1.0 read** (`logs/v1_1_read_2026-11-06/READ.md`; both v1.1 arms on `v4_refreeze_swz_v11`, production
engine, 32 threads, uninterrupted, output WHOLE). Paired vs 1.0.0, median 50 m, B 200 000, seed 20261007, **native
3.125 m floodmaps** (job 63894123, `logs/native_rescore_2026-11-13/README.md`; the 11-07 6.25 m pairing reproduced line
for line first): levee arm on the 1.x mark file (n 119) 0.348 vs 0.421, ΔRMSE **−0.072 [−0.166, −0.007]**; on the v4
file (n 110) 0.360 vs 0.435, −0.075 [−0.174, −0.007]. (On the 6.25 m overview maps, 11-07: −0.069 [−0.158, −0.007] /
−0.072 [−0.165, −0.006]; the Overpeck-only arm −0.069 [−0.157, −0.006] on the 1.x file, not re-scored natively.) The
gain is the open coast (−0.221 [−0.575, +0.017], n 23) and the NJ back bays (−0.055 [−0.092, −0.008], n 19); inlets,
NY bays and rivers move by ≤ 0.015 (1.x file, native). MOTF CSI 0.791 → 0.802 native (6.25 m: 0.784 → 0.795 / 0.794
Overpeck-only). The upper Delaware gauges read 0.05–0.07 m lower than 1.0.0 (Marcus Hook → Newbold).
**Rain on 1.1.0** (same job, native, 1.x file, n 119): 1.1.0 − its rain-off twin `p4-premier+rain-off+weir-elizabeth-rahway`
(uninterrupted; inp differs only in rain + infiltration) ΔRMSE −0.017 [−0.028, −0.007] (0.348 vs 0.365): rain HELPS the
marks a little, most in the NJ back bays (−0.022 [−0.049, −0.007], n 19) and on the open coast (−0.022 [−0.038, −0.000],
n 23). On the extent it trades: rain off CSI 0.821 / POD 0.845 / FAR 0.034 vs 0.802 / 0.868 / 0.086 (excluded boxes
2,412.7 km²; the pixel accounting is (o)). Rain off is the MOTF standard since 11-09 (poster Fig 3).
**Waves on 1.1.0** (job 63895426, `logs/poster_diagnostics_2026-11-13/README.md` §3; native, median 50 m, 1.x file,
the same 119 marks, B 200 000): 1.1.0 − this domain's `p4-nowaves` RMSE 0.348 vs 0.534, ΔRMSE **−0.186 [−0.317,
−0.072]**. ⚠️ `p4-nowaves` here carries the Overpeck-only weir file, not the levees, so the pair also differs by the
Elizabeth / Rahway levees — which tie on the marks with waves off (+0.0000) and on (−0.0001, above). By basin: open
coast −0.459 [−0.883, −0.120] (n 23), inlets −0.124 [−0.166, −0.074] (14), NJ back bays −0.146 [−0.252, −0.006] (19),
NY bays −0.022 [−0.059, +0.008] (47), rivers / Newark Bay −0.007 [−0.020, +0.006] (15); median per-mark rise +0.21 /
+0.22 / +0.20 / +0.07 / +0.003 m. The four `south_coast` lake marks rise +1.35 m (the wavemaker's overwash) and carry
much of the total: `_excl_lake_blocked` (n 114, unpaired) 0.240 vs 0.298. The coast / inlet / back-bay rises are
10–15× the §44 null band's median and all one sign; the NY-bay rise is inside its p90. MOTF CSI 0.802 vs 0.790 (POD
0.868 vs 0.840, FAR 0.086 vs 0.071; waves-off flagged `extent_admissible=False`, finding 4).
**Gauge peaks on 1.1.0** (`logs/poster_diagnostics_2026-11-13/README.md` §1, `gauge_peaks_summary.csv`; the scorer's
own native-row keys, none recomputed). The **40 "fair" gauges** = the 48 in the domain minus 3 whose record ends
before the crest with no published crest (Sandy Hook, Brandywine Shoal, USGS New Castle) and 5 that read the forcing,
not the model (the two Narrows sensors, NOAA Lewes, the Sea Bright beach sensor, NOAA Atlantic City); each scored on
its full record (22), on USGS's published crest where the archive has the storm-day hole (15, §60 (f)), or before a
later failure that caught the crest (3: South Amboy, Cape May Harbor, the Cape May sensor). Peak error RMSE **0.226
m**, bias **−0.103 m**, **85 %** within ±0.25 m, 92.5 % within ±0.5, median |lag| 34 min; NJ only (29) 0.229 / −0.088
/ 86 %. Waves-off twin 0.274 / −0.205 / 63 %; waves raise the crest at all 40 (median +0.09 m, NJ +0.12). Without the
Cape May storm-tide sensor (−0.61 m, reading 0.44 m above the NOAA and USGS gauges 1–6 km away) 0.208 m (n 39).
**Levees vs Overpeck-only is a tie on everything observed**: ΔRMSE −0.0001 [−0.0034, +0.0031] (n 119); the
deterministic waves-off pair +0.0000; the waves-on arms differ by 5–8 cm in Raritan Bay, far from any levee
(SnapWave sensitivity). Scored one-sided, the 15 independent Newark marks move only within 15 m of a levee
(001WL +0.01 → −0.07, HWM-208 +0.21 → +0.09 m; Elizabeth RMSE 0.149 → 0.119, n 4). No observation lies inside the
leveed areas; Bayway substation is dry with levees, 97 % wet (median 0.79 m) without. The user chose the levee arm
(2026-11-09) as mapped flood-control structures (NLD), not on the scores.

(o) **Where 1.1.0 and the MOTF extent disagree** (statewide classification, job 63851106,
`logs/motf_classify_v11_2026-11-12/READ.md`; native 3.125 m floodmaps on the 15 m MOTF lattice; wet = peak depth ≥
0.15 m; scored = land > 0 m, active, inside the NJ validity raster; `motf_km2_excluded_boxes` 2,412.7 km²; self-check
reproduces both rows' CSI to 1e-9). Every miss and false alarm (FA) gets one class, first test wins (BED_QUALITY.md
§1; codes in the READ). Rain off (`p4-premier+rain-off+weir-elizabeth-rahway`, the MOTF standard) vs rain on (1.1.0):

| km², scored | rain on | rain off |
|---|---|---|
| hit / miss / FA | 1201.4 / 183.4 / 113.3 | 1170.4 / 214.4 / 41.7 |
| CSI / POD / FAR | 0.802 / 0.868 / 0.086 | 0.821 / 0.845 / 0.034 |
| miss: under a building footprint (scoring artefact) | 38.4 | 38.4 |
| miss: ground at / above the water, or within 15 cm under it (c1 + thin) | 96.4 | 114.4 |
| miss: held = c2 + d2 + d1 (below the water, dry; d1 = behind a crest above it) | 48.6 (d1 10.5) | 61.5 (d1 15.3) |
| FA: no wet path to the sea | 71.1 | 10.8 |

*MOTF numbers in this file are BEFORE the 4 Newark Bay / Arthur Kill cutoff boxes (`Domain.motf_exclude_boxes_ll` on V4, kept, user 11-15). With them: CSI 0.802 → 0.803 (1.1.0), 0.821 → 0.822 rain off, 0.791 → 0.792 (1.0.0); POD unchanged, FAR −0.002. Not re-quoted everywhere (user: not worth it for 0.001); rows in `logs/motf_cutoff_jc_2026-11-13/rescore/`.*

- **Rain off trades −72 km² of FA for +31 km² of misses**; it is not "the same map minus the rain ponds". 60.2 of
  the 71.6 km² FA drop is ground with no wet path to the sea; 31.4 km² that FEMA and the rain-on model both flood goes
  dry (Cape May 13.3, Cumberland 5.4, Atlantic 4.5, Gloucester 3.2). Whether that is real compound flooding or rain on
  ground FEMA paints as surge, these files cannot say; the rain-on POD 0.868 is partly carried by rain.
- **The misses are mostly not the bed.** Rain off, of 214 km² missed: 7 % (15.3 km²) is behind a crest above the
  water; 53 % ground at, above or within 15 cm of the local water; 18 % under buildings; 21 % low ground the water
  could have reached and did not. The largest single miss is Cape May (48.6 km² rain off), mostly c1 + thin: the
  water level is the suspect before the bed (its 8 marks read 0.20 m low, median 50 m, 6.25 m floodmap).
- **Levees barely touch the headline**: 41.6 km² of FEMA's flood (3 %) is inside the 81 NLD leveed areas; CSI outside
  them 0.822 vs 0.821 all (rain off). Inside, the errors are misses (CSI 0.76, POD 0.76) — FEMA's bathtub has no
  levees, so this cannot say whether a levee held.
- **Against 1.0.0** (6.25 m, job 63670241, `logs/motf_classify_2026-11-07/`): rain-on 1.1.0 misses 30 km² less,
  −27.7 km² of it held ground (Newark window held 23.4 → 10.4 km²); building, above-the-water and no-path classes do
  not move. Model and map resolution change together, so neither gets the credit.
- **Disagreement locators, not a fix list** (rain off): Cumberland's Delaware Bay marsh fringe (ground 0.3–1 m above
  the modelled water, c1: likely FEMA's product); d1 crests at Bridgeport / Logan Twp (2.29 m vs 1.44 m water) and the
  Maurice River marsh (2.50 vs 1.06; berms or dikes, need an independent source); deep model water where FEMA is dry
  at Bayonne (40.69 N 74.11 W) and Linden (40.60 N 74.21 W); the rain-off "no path to the sea" FA left is mostly
  non-tidal lakes and river reaches (Lake Lenape, 2.5 km²), a scoring-definition limit.

(p) **Model 2.0.0, 2012 bed** (2026-11-17 / 18; `nj2w_bed2012`, `0f87265091209585`; production engine, seeded,
uninterrupted; native 3.125 m floodmaps; median, 50 m; paired B 200 000). Design and freeze:
`logs/nj2_freeze_2026-11-14/README.md`; runs: `logs/nj2_waveson_prep_2026-11-16/` (`waveson_6400360{5,6}.out`, `out/`).
- **J3 gate** (waves-off, rain off, +0 / +2 / +3 m on `nj2_bed2012`, job 63973887): **one real leak class** — Astoria
  Park beside the forced Hell Gate cut (wet at +2 m h 0.62, +3 m h 1.19; ring z_zmin 4.71 m under a ~6.6 m forced crest)
  and a ring cell ~4 km E of Millville (+3 m only, h 0.13) → both walled (`domain._NJ2W_WALLS`, 11 faces; dry at +0, so
  Sandy itself is untouched). Chester Creek flows with the redrawn levee (+0.03 m at its source vs +3.41 m dammed by the
  11-12 line).
- **The dike set costs nothing measurable** (waves-off +0, paired, n 163, job 63997935): ΔRMSE −0.0003 [−0.0007,
  +0.0001]; CSI 0.787 → 0.785, POD 0.804 → 0.801.
- **The premier** (`p4-premier+struct-cohansey-checkvalve+weir-dikes-levees`, job 64003605): RMSE **0.322** / bias
  **−0.032** m (n 163, ±0.5 m 94 %); without the 6 noted marks 0.291 / −0.017 (n 157). New basins: `upper_bay_ny`
  +0.005 (16), `east_river` +0.106 (13), `hudson_nj` +0.079 (10), `upper_bay_islands` +0.013 (2). Rain-off twin
  (64003606): 0.331 / −0.046.
- **Against 1.1.0 on the 1.x mark file** (n 119, both native): 0.346 / −0.052 vs 0.348 / −0.067, ΔRMSE **−0.002
  [−0.007, +0.005]** — a tie: the new mesh, bed, boundary cuts, wavemaker redraw and dike set together leave the old
  marks where they were. Rain-off twins: −0.007 [−0.012, −0.003].
- **MOTF a little lower, and it is real** (`logs/csi_dip_2026-11-18/README.md`; the scorer's own path, every row
  reproduced to 5 decimals): CSI 0.795 vs 0.803 (1.1.0, 11-15 boxes); on the common scored footprint (4,837 km²)
  0.797 vs 0.803 rain on, 0.813 vs 0.822 rain off; FAR flat, the loss is POD; ~20 % of the native gap is the 54.6 km²
  only 2.0 scores. Net new misses 9.7 km² rain on (13.5 rain off): Hackensack Meadowlands 5.6, Newark Bay / lower
  Passaic / Elizabeth 3.0, Cumberland bayshore 0.8, NJ Hudson shore 0.4. At the new-miss pixels the bed is unchanged
  (median Δ 0.000 m) and 1.1.0 stood 0.30 m deep; the Meadowlands peak is −0.15…−0.17 m. Within 1 km of a structure
  only 2.0 has: 1.6 km² rain on (16 %), 3.4 rain off (25 %). The harbour share is split by reach (Experiment 1,
  `logs/csi_dip_design_2026-11-22/README.md` "Experiment 1 read": 2.0's mesh with 1.1.0's forced Narrows / KvK, waves
  off, job 64155573): in the harbour's own water it is the computed boundary (Bergen Point / Newark Bay / Arthur Kill
  peaks −5…−7 cm from it, 0–2 cm from the mesh); up the Hackensack and on the Meadowlands marsh the finer mesh is
  ~60–65 % of the drop (Little Ferry −0.131 mesh, −0.074 boundary); the harbour CSI dip is ~⅔ mesh, ⅓ boundary. The gauges agree on the sign (Newark Bay peak error −0.104 → −0.130 m; Battery −0.067), the marks do
  not (Newark Bay basin bias +0.114 → −0.002, n 7 → 8).
- **NY ring near-misses at +3 m hold** (`logs/nj2_freeze_2026-11-14/j3_walls/ny_spill*.txt`; pixel-bed minimax crest
  to each edge cell vs J3's +3 m water): Bensonhurst (the N cut) +4.0 m, Manhattanville +2.8, Flatbush +1.7, Maspeth
  +0.29 (decks ≤ 31 m shaved +0.25) on the 2012 bed; on the 2026 bed Maspeth +0.34 (+0.30), Flatbush shaved +0.74 —
  no mask change (user 11-17).
- **The East River marks read the Hell Gate forcing, and it is high at the PEAK only** (audit
  `logs/audit_2_0_hwm_2026-11-18/README.md` #2; test `logs/runs_2_0_followup_2026-11-18/`, job 64024900, arm
  `…+tide-hellgate-m025+…` = the premier with a constant −0.25 m on the cut's two NACCS support points 218 / 243).
  NACCS at the cut peaks 3.60 m (10-30 01:15) against Battery 3.44, mark 6386 (0.5 km inside) 3.32, Kings Point 3.08;
  before the storm it is LOW (daily mean −0.1 m vs the Battery, high waters −0.1…−0.5 m). The premier's East River
  residuals rise toward the cut (+0.26 at 6386, ~0 in the Upper Bay). With −0.25 m (paired, n 163, median 50 m):
  `east_river` bias +0.106 → +0.022 (n 13, all 13 down), `hudson_nj` +0.079 → +0.060, `upper_bay_ny` +0.005 → −0.024,
  `raritan_bay` +0.048 → 0.000 (n 21), `newark_bay` −0.002 → −0.028; NJ back bays and open coast Δ 0.000; headline
  0.3217 → 0.3193, ΔRMSE −0.0024 [−0.0066, +0.0009]. So the whole harbour and Raritan Bay feel the cut by ~3 cm.
  **Not adopted** (user 2026-11-22): a constant offset also lowers the already-low pre-storm tide, and any offset
  chosen to fit Sandy's marks is Sandy-specific tuning. Kept as a known limit (MODEL.md §4); the fix is a 2.1 item (a
  better level at the cut, or the cut moved into Long Island Sound — a new mesh).

**Head-of-tide variants on v4's mesh (`v4_hot` = A, `v4_hot_plus` = A+; mask-only, registered
2026-10-02; read 2026-10-03, `logs/v4_hot_2026-10-03/`).** Marks identical to v4 (RMSE 0.577 /
bias −0.407) — no mark or gauge lies in a trimmed reach; MOTF CSI 0.684 → 0.687 / 0.686;
active cells −10,751 / −9,032; solve time unchanged. **Below every new cut the peak matches
v4's** (whole-run zsmax, faces active in both and wet in v4, ≤ 1.5 km: p50 −0.01 … +0.07 m
at +0/+2/+3 m, the soft-limit Cohansey −0.01 and Neshaminy 0.00 at +3 m): walling a soft
tidal limit does not back the sea up below the wall. The exceptions are the two bed faults
above (Schuylkill +0.1 m once the 725 m³/s inflow is moved to the dam; Maurice +1.2 m at
+0 m, +0.1 at +2/+3). The wall-cell rise in `overflow_check` (Hackensack 2.94, Cohansey 2.37,
Neshaminy 2.24, Raritan 1.34, Trenton 0.61 m at +3 m) is the sea rising against the wall,
as at any tidal cut; whether it would have gone past is read from v4 above the line.
**The Union Lake dam holds at +3 m with metres to spare** (2026-10-05,
`logs/union_lake_2026-10-05/`; NJ statewide lidar 2014–2019): lake surface flat at **7.6 m**
NAVD88, embankment crest **~10 m** (9.3–10.8) on a diagonal from (−75.0555, 39.4004) to
(−75.0500, 39.4043), spillway at its south end (~−75.0545, 39.4012) dropping straight to the
tidal river (lidar −0.2 m at the toe); A+'s peak water within 600 m below it 1.93 / 2.51 /
**3.91 m** at +0 / +2 / +3 m — ≥ 3.7 m under the spillway. ⚠️ The spliced cut (a straight
line at lat 39.403) sits ~100 m INTO the lake: 61 active faces on the lake (lidar 7.56 m)
carry v4's fake-pit bed (zb p50 −0.17 m) and fill from the river to its own level (1.98 /
3.92 m) — negligible storage, wrong geometry. **A+'s ring follows the crest since 10-05**
(`hot_maurice_dam_*` vertices; the lake strip's active faces 55 → 2, all 39 Maurice edge cells
walled, the inflow 53 m below the spillway); `v4_hot` keeps the splice.
