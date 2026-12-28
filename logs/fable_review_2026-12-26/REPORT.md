# Independent review of the rebuilt Model 3.0 mesh `nj30` and its two beds — 2026-12-26

## Verdict: NO BLOCKER

I found nothing that blocks a real Sandy flow path, opens a false one, breaks a levee line, or
puts the boundary, the inflows or the active area in the wrong place. The mesh can go to its
waves-off Sandy run as it is.

I did find **five real defects**. None needs a mesh change. One (Cape Henlopen) is the thing to
read first in the Sandy run; one (Fairmount Dam) is a one-line structure fix worth making before
the Philadelphia numbers are quoted.

Labels: **CONFIRMED** = I measured it and could not refute it. **PLAUSIBLE** = the model fact is
measured, the claim about the real world is not.

| # | What | Where (lon, lat) | Size | Touches | Label |
|---|---|---|---|---|---|
| C1 | Standing 3–4 m water-level hole beside the forced ocean line | −75.0898, 38.8025 (Cape Henlopen tip) | ~0.07 km², 55 cell links | cause unknown: bed tables or boundary cells | CONFIRMED (cause not) |
| C2 | Fairmount Dam missing: tide runs ~10 km up the Schuylkill pool | −75.1835, 39.9675 | pool bed at −3.65 m, real pool ~+1.7 m | structure file only | CONFIRMED in model, PLAUSIBLE on crest |
| C3 | Sloping-river rule over-deepens small tributaries at their mouths | Chester Cr. −75.3887, 39.8516; Pennypack −75.0201, 40.0450; Ridley, Crum, Poquessing | ~80 km of channel < 50 m wide given > 4 m depth | bed tables only | CONFIRMED |
| C4 | 2012 bed has river-level ground under the Riverbank State Park deck | −73.9566, 40.8255 (Manhattan) | 0.086 km² at +0.67 m; 2026 bed and Model 2.x have +19 m | bed tables only (2012 bed) | CONFIRMED in model, PLAUSIBLE that it is wrong |
| C5 | Chart rule digs a perched canal above Trenton to −3.2 m | −74.7934, 40.2358 and −74.8375, 40.2565 | 0.088 + 0.020 km², ground +17 m | bed tables only | CONFIRMED, harmless |

---

## The five defects

### C1. Cape Henlopen: a standing hole in the water surface next to the forced line
- **What.** About 300 m from the southern end of the forced ocean line, over the 10–34 m deep
  scour hole off the cape tip, a checkerboard of 50 m cells stands at −2 to −4.2 m beside cells at
  +0.4 / +0.6 m, while the forced cells 300 m away read −0.32 m. `14_hole_map.txt` is the map.
- **Evidence.** In the nj30 6 h tide run it appears at 1–1.5 h and stays: 55 links with a standing
  step > 0.5 m, largest 4.02 m. It is the ONLY such cluster on nj30 (domain-wide scan,
  `12_steps.py`: 135 links > 0.5 m on nj30 against 803 on nj3r; the next tile has ≤ 4).
  It is not new: nj3r's 72 h Sandy run carries it for all 72 h (minimum level −3.0 to −4.25 m,
  spread 1.78 m within 600 m). Model 2.x does not have it (spread 0.04 m).
- **Why it is not a blocker.** It is bounded, small, did not crash a 72 h run, and the gauges
  around it are unaffected: Lewes, Cape May, Brandywine and Ship John differ from Model 2.x by
  0.05 m rms with identical high-frequency noise (0.009 m in both).
- **Why it matters anyway.** A 4 m step means supercritical local velocities, which can hold the
  time step down for the whole run, and it sits where waves enter Delaware Bay. A link to the
  known Delaware-mouth wave problem is speculation: 2.1.0 has that problem without this hole.
- **Cause: not established.** Differences from 2.x at the spot: forced cells come within 313 m
  (2.x 502 m), the forced line here includes cells as shallow as +0.7 m (2.x none above −3.5 m),
  and in-cell relief reaches 20 m (2.x 11 m).
- **Smallest fix.** Unknown until the cause is. Cheapest tries, in order: drop the forced flag on
  the few forced cells shallower than about −2 m at the cape tip (this is a mask change, so a new
  fingerprint, but no mesh change); or smooth the bed tables in the scour hole.
- **What to do now.** Nothing before the run. In the Sandy run, look at the time step in
  `sfincs.log` and at `zsmax` / minimum level within 600 m of the point.

### C2. Fairmount Dam is not in Model 3.0
- **What.** The Schuylkill above the dam is connected to tide at bed level. Spill level of the
  pool: −3.65 m on nj30, −2.04 m on nj3r (so it predates this rebuild, and the new river rule
  made it deeper). Model 2.x ended at the dam.
- **Why it matters.** Sandy's surge and every tide run ~10 km further up the Schuylkill than they
  really do, through Philadelphia (Boathouse Row, Manayunk reach), and the river's own flood is
  drawn down by a missing 3–4 m step.
- **PLAUSIBLE part.** I did not look up the crest. From general knowledge it is roughly +1.5 to
  +2 m NAVD88, which Sandy's ~2.7 m local peak would have overtopped slightly; so the error is
  mostly in tides, low flows and timing, less in the Sandy peak.
- **Smallest fix.** One weir line across the river at the dam in the structure file
  (structure file only; no mesh, no bed). Check the crest against a surveyed value first.

### C3. Sloping-river rule: tributary mouths inherit the main river's depth
- **What.** A tributary's centre line starts inside the main river's polygon, so its first depth
  samples read the Delaware's dredged channel (Chester Creek: 12.8 m and 8.2 m in its first
  615 m; Pennypack 9.1 m). The rule then slopes from that depth to its 2 m floor at the head of
  tide. Chester Creek, about 20 m wide, is 8.4 m below low water 1.2 km up and 5.2 m at 5.5 km;
  the bed there is −5 to −6.2 m where nj3r had −2.05 m.
- **Size.** 6,403 samples, about 80 km of channel narrower than 50 m, are given more than 4 m.
- **Effect.** Too much conveyance in those creeks: tide and surge travel up them too easily, and
  the "opened" ground in the mesh comparison (0.21 km², all of it channel cells of Chester,
  Ridley, Crum, Pennypack and Poquessing creeks) is this. Land flooding changes little because
  the surge would reach these valleys anyway; the over-deep trenches may shorten the time step.
  The rule's "tidal" flag also runs past real heads of tide where the source DEM holds
  above-tide water flat at 0 m (Pennypack to −75.0361, 40.0465).
- **Smallest fix.** Start each tributary's profile where it leaves the parent polygon (or cap the
  mouth depth by channel width). Bed tables only.

### C4. Riverbank State Park (2012 bed only)
- **What.** At −73.9566, 40.8255 the 2012 bed is a flat +0.67 m over 0.086 km². The 2026 bed has
  +19.07 m and Model 2.x had +18.65 m. This is the wastewater plant with the park on its roof
  (built 1993), so the 2012 lidar source has the deck removed.
- **Effect.** A false 2 m deep flood patch on the Hudson shore in every 2012-bed Sandy map and in
  the MOTF extent score. It is on the river edge and feeds nothing behind it.
- **Related, same cause, not judged:** Keegan Landfill, Kearny (−74.1340, 40.7561, 0.19 km²): 2012
  bed +0.8 m, 2.x +15.6 m, 2026 bed +22 m. The landfill was active and growing in 2012, so the
  pre-Sandy lidar may be right. Worth one look at the lidar date.
- **Smallest fix.** A dry-land box or a pass-through of the later lidar for that footprint in the
  2012 bed. Bed tables only.

### C5. Chart rule on the perched canal above Trenton
- **What.** The chart-depth rule lowers 0.088 km² (−74.7934, 40.2358) and 0.020 km²
  (−74.8375, 40.2565) of canal standing at +16.7 / +17.0 m to −3.18 m.
- **Effect.** None on Sandy: the pits are isolated (spill level 10.2 / 12.6 m) and only store
  rain. Same in nj3r. Listed because it is the one place the rule acts where it should not.
- **Smallest fix.** Exclude chart cells whose DEM ground is above about +5 m. Bed tables only.

---

## What I checked and found sound

Method for most of this: a **spill level** for every cell — the lowest sea level at which water
from the forced line can reach it through the cell-to-cell sills, with the engine's own levee
links included. I compared it between nj30, nj3r and Model 2.x on a shared 12.5 m raster and
against the Sandy peaks of finished runs.

1. **Mesh, mask, boundary, inflows, gauges.** Active area 15,757 km² (nj3r 15,724). The 36 km²
   added is high ground and non-tidal valleys (Millstone 15.6 km² at +5 m, inland Brooklyn
   6.6 km² at +17 m); 3.0 km² removed. Forced line is the same line (4,817 cells against 4,680).
   Inflow and boundary files are identical to nj3r; all 65 inflows are on active cells. All
   gauges are on the mesh; only New Castle moved. Drain, cross-section and structure files are
   byte-identical to nj3r.
2. **Levees and gates, 2012 bed.** 5,780 links carry a crest. Every one of the 52 named lines
   raises the spill level behind it on nj30, by the same area and height as on nj3r to within a
   few percent (`08_weirs.txt`; e.g. Keansburg 0.512 against 0.514 km², Elizabeth right bank 0.821
   against 0.822). Against Model 2.x, ground within 600 m of a levee that 2.x keeps closed and
   nj30 lets the sea reach totals 0.29 km² in patches of ≤ 0.02 km² on the water side of the
   lines (`15_leak.txt`). No gap, no leak.
3. **Sandy flow paths.** All 163 protocol marks can be reached at their observed level, except
   mark 6155 in the Keansburg pocket (already known). No mark that was reachable in Model 2.x is
   closed. Against nj3r's Sandy run, all 6.9 km² of "blocked" ground is lakes now held at their
   pool (Union Lake 3.45 km²). Against Model 2.x's Sandy run, low ground closed by the bed is
   1.09 km², of which 1.07 km² was already closed on nj3r; the 0.02 km² that is new is one pond.
4. **Chart rule.** Acts on 77.5 km² of 9,646 km² charted. Never above its limit, nothing below
   −20 m; the large drops are dredged channels (Newark Bay −15.2 m, Hackensack −8.6 m,
   Schuylkill −7 m). Only misapplication found: C5.
5. **Lake rule.** 21,493 lakes held (210 km²). No held lake sits across a Sandy flow path.
6. **6 h level differences.** Reproduced (both wet 4,297 km²; > 0.5 / > 2 m: 0.62 / 0.03 km²).
   Traced: lakes now at pool, river trenches filling (Salem River at inflow 58), the Passaic and
   Hackensack where nj3r was noisier, and C1. Nothing untraced above 0.5 m that I could find.
7. **2026 bed.** Spill-level comparison with the 2012 bed, both without levees
   (`13_2026.txt`): the closures are landfills and fills that grew, dune and beach rebuilds
   (Mantoloking / Bay Head barrier, Sea Bright, Deal Lake outlet at +2.5 m); the openings are
   deeper surveyed channels in Delaware Bay. All plausible for 2012 → 2026. Read at this level only.

## Smaller notes (not defects to fix now)
- Inflow 42, Pennypack (−75.0324, 40.0500, peak 54 m³/s) enters a −3.55 m pit behind a 5.5 m
  sill 76 m away; inflow 58, Salem River (−75.3302, 39.6436) enters a −2.87 m trench with a
  2.04 m spill level. Both fill before they flow; they delay the first hours, not the peak.
- Gauge `sss_great_bay` sits on a cell whose lowest ground is +0.57 m (nj3r +0.05 m). It is a
  peak-only sensor, so it still reads Sandy's crest; it will read dry at low tide.
- Newbold Island pond (−74.7659, 40.1146, 0.32 km²) has spill level 3.18 m on the 2012 bed and
  1.48 m on the 2026 bed, against a Sandy peak of 2.1 m. Not built-up; I did not judge which is right.
- Deal Lake (−73.9906, 40.2503): open to the sea at −0.74 m on the 2012 bed, closed at +2.6 m on
  the 2026 bed. Consistent with the rebuilt outlet, but it decides whether the lake floods.

## What I did not check
- **Bridge decks one by one.** 1,729 decks were lowered; I saw them only through the spill-level
  comparisons, which would show a deck left as a dam on a path Sandy used, but not a deck
  lowered where it should not be on dry land.
- **The 2026 bed in depth**, and anything with levees on it (it has no structure file — known).
- **Waves, wind, rain, roughness, infiltration**, and the forcing values themselves.
- **Whether the Sandy run is stable.** The 6 h tide run is; C1 is the place to watch.
- **Real-world facts behind the PLAUSIBLE labels**: Fairmount Dam's crest, the lidar dates at
  Riverbank State Park and Keegan Landfill.
- The spill level is a static test: it says whether water CAN reach a cell, not how much gets
  there in the time a storm lasts.

## Files
Everything is in `logs/fable_review_2026-12-26/`: numbered scripts with their `.txt` outputs
(`02_mask`, `03_points`, `04_diff_*`, `05b_chart`, `06_levels`, `07_marks_*`, `08_weirs`,
`11_vs2x`, `13_2026`, `14_hole_map`, `15_leak`). Caches (3.9 GB) are in
`/scratch/tpj8/fable_review_2026-12-26/` and can be deleted.
