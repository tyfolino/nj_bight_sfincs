# AGU poster audit, 2026-12-01 (independent, read-only)

Object: `reports/agu_2026-12/` as rendered 12-01 10:13 (`poster_agu_2026.pdf`, 44 x 44 in, 1 page; the pptx embeds the
current `fig_*.png`, md5s match). Nothing was edited, staged or submitted.

**Bottom line.** Every number on the poster reproduces from its source file; no text / figure / footnote / takeaway
disagrees with another. What needs attention before print is WORDING on the power-site claim (one item I rate
BLOCKER because the fix is a few words and the claim is the poster's title result), plus a handful of SHOULDs.

## 1. Numbers: all reproduced

| on the poster | recomputed | source |
|---|---|---|
| ~3 h per 72-h storm, 64 cores | 11,182 s = 3.11 h, 64 of 64 threads, tstart 10-28 00:00 -> tstop 10-31 00:00, uninterrupted (segments 0) | premier `sfincs.log`, `sfincs.inp`, `restart_history.txt` (2026-bed run: 9,361 s = 2.6 h) |
| RMSE 0.32 m, n 163 | 0.31796, n 163 (158 + 5 lake marks = Fig. 2 legend) | `scores/hwm_per_mark_rainon.csv` |
| bias -0.04 m; 94.5 % within +-0.5 m | -0.04306; 0.94479 (154 of 163; <= and < give the same) | same |
| FEMA 76 % (tile), Fig. 3: 0.73 / 76% / 5% | POD 0.7598, CSI 0.7329, FAR 0.0460 from hit/miss/FA km2 696.0 / 220.1 / 33.6, rain-OFF twin, normally-dry NJ land | `scores/motf_rainoff.json` `dry_rule`; `fig_validation_fema.py` asserts raster CSI = JSON CSI |
| 62 of 186; 52 on today's ground | 62 wet (34 plants, 28 substations) / 52 wet (25 / 27); 186 = wet + dry + on_water, same set on both beds | `reports/poster_2026-11-13/exposure/v201_{2012,2026}bed_assets.csv` |
| "a third", 28 % | 62/186 = 33.3 %, 52/186 = 27.96 % | |
| +0.6 m 15, +1.2 m 31 of 186 | 15 and 31 (the 15 are a subset of the 31) | `maps/slr_plus{2,4}ft_still_assets.csv` |
| Changes a to b (12) | 12: 11 wet->dry, 1 dry->wet | `maps/power_changes.csv` |
| 4.3 million cells; 61 inflows | 4,300,646 active; 61 rows | `sfincs.log` / `maps/model_inflows.csv`, MODEL.md §4 |
| 25-200 m cells on 3 m ground | levels 25/50/100/200 m; subgrid 3.125 m | `maps/README.md` |

Model-version consistency: all Sandy numbers are Model 2.0.1, 2012 bed (premier or its rain-off twin), today's ground
= the 2.0.1 2026-bed premier. Two exceptions, see S6 and S7.

## 2. Findings

### BLOCKER (cheap text fix)

**B1. "62 of 186 NJ power sites flooded in Sandy" / "A third of NJ's modeled power sites flooded in Sandy" is not what was computed.**
(tile 4, takeaway 3, Fig. 4 caption, Fig. 5 heading). Three separate problems, each visible in the asset CSV:
- *The sites are TODAY's OpenStreetMap inventory, not 2012's.* At least one "flooded in Sandy" site did not exist:
  p954 DG Camden Holtec (859 wet px on the 2012 ground; its ground is +11.4 m on the 2026 bed, "filled / built after
  2012", `maps/README.md`). 21 of the 34 wet "plants" are solar (77 of the 102 computed plants are solar), many
  certainly post-2012. The statement is a counterfactual: today's sites under Sandy's water on 2012 ground.
- *Some of the 62 are rain ponding, not coastal flooding* (the title says "Coastal Flooding"; the premier is rain-on).
  7 of the 62 have a median water level of 4.5-12.7 m NAVD88, above any Sandy surge (highest scored HWM 4.66 m):
  p530 Delilah Road Landfill (level 12.68 m, 1 px), p158 Burlington Coat Factory Solar (10.52 m), p540 Cinnaminson
  Landfill Solar (10.33 m), p646 ACUA Solar Farm (7.52 m), p938 KDC Solar (6.73 m), p226 (4.81 m), p613 Forked River
  (4.51 m on 6.7 m ground, 3 px). On today's ground 5 of the 52 (incl. p146 at 14.2 m). The poster itself removes
  rain for the FEMA comparison for exactly this reason, and keeps it in the headline site count.
- *"Flooded" = any one 3 m pixel >= 0.15 m.* Of the 62: 11 have < 1 % of their land wet, 8 have <= 15 wet pixels
  (<= ~150 m2), 13 have max depth < 0.3 m; only 27 are >= half wet. Half of the 12 "changes" between the two grounds
  are such fringe sites (1-15 px), so 62 -> 52 is partly threshold noise, not defences.
Suggested minimum: tile "62 of 186 of today's NJ power sites get water in a Sandy on 2012 ground; 52 on today's ground";
takeaway "A third of today's NJ power sites are reached by Sandy's flood; 28 % on today's ground"; footnote 2 add
"any part of the outline; includes rain ponding (5-7 sites)". Or state the rain-ponding count out loud at the poster.

### SHOULD

**S1. Takeaway 2 "marks within 0.32 m" misstates an RMSE.** RMSE is not a bound: 89.0 % of marks are within 0.32 m, and
the worst are -1.95, -1.87, -1.24 m. Use "typical error 0.32 m" (as tile 2 does) or "94 % of marks within 0.5 m".

**S2. No datum anywhere for water levels.** Fig. 2 axes read "(m)"; footnote 1 gives none. Add "m NAVD88" to both axis
labels or the caption.

**S3. "today's high tide (MHHW)" (footnote 2) is the 1983-2001 tidal-epoch MHHW from VDatum** (`fig_slr.py` docstring,
`maps/slr_recount.txt`). The project's own decision D3 (CHANGELOG 2.1.0) puts today's sea level ~0.23 m above that
datum, so "+1.2 m more sea" is ~1.0 m above today. Say "above MHHW (1983-2001 datum)" and drop "today's". Fig. 5
caption could add "still water" (it is a connected bathtub, not a simulated tide).

**S4. HWM estimator wording, and one property a reviewer will ask about.** Footnote 1: "median of flooded ground within
50 m" should read "median water level over flooded pixels within 50 m". The window is a +-16-pixel square (~100 x 100 m),
so "within 50 m" is a half-width, corners 71 m (`scores/README.md`). And the estimator keeps only pixels with ground
<= observed + 0.5 m (`metrics.py` l. 842), i.e. it uses the observation to choose the model pixels. Not for the poster
text, but have the answer ready (how much RMSE moves without the cap).

**S5. Fig. 4's light-blue "Sandy's flood extent" is (a) the MODEL's extent, not an observed one, and (b) drawn on all land
> 0 m, not on normally-dry land** (`maps/run_wet15.py`: "land = bed > 0 m"; `fig3_wet_layer.py` l. 108). 40 % of that
footprint is tidal marsh below MHHW (478 of 1,201 km2 of hits, `scores/README.md`), which Fig. 3 on the same poster
draws as "Water & tidal marsh". It is also the rain-ON run, while Fig. 3 is rain-off. Breaks the repo's flood-depth
convention (CLAUDE.md §6). Minimum: legend "Modeled Sandy flooding"; better: re-mask with `normally_dry`.

**S6. The sea-level bars are not the 2.0.1 structure set.** `fig_slr.py` docstring: "PRELIMINARY: the 11-22 normal-weather
weir file, the base 2026 bed" (pre-dates the 11-27 Sea Bright wall and the North Wildwood bulkhead of 2.0.1). Footnote 2
says "Preliminary" but footnote 1 says "Model 2.0.1"; fine if said aloud. Also 1 site (PSEG Sewaren, 0.1 % of its land)
is already wet at +0 in the 11-22 tidal product, so the 15 / 31 are not all "new" with sea-level rise.

**S7. The QR target shows different numbers for the same claims.** The live site (checked 12-01, last push 09:56) is
headed "Model 2.0.0": HWM RMSE 0.322 / bias -0.032 (poster 0.32 / -0.04), FEMA CSI 0.811 / POD 0.834 / FAR 0.033 on
all land > 0 m (poster 0.73 / 76 % / 5 % on normally-dry land), and no power-site results at all. A visitor who scans
the code sees "83 %" where the poster says "76 %". Update the site before the session, or add one line there.

**S8. Stale artifacts beside the poster say something else.** `scores/README.md` ("Poster strip: fema_pod = 79 %
(premier, normally-dry). Map: the premier (rain on)"), `scores/numbers.json` (`"fema_pod": "79 %"`), and
`scores/build_numbers.py` l. ~150 still describe the rain-ON choice; the poster switched to rain-off 76 % on 12-01.
`fig_validation_fema_rainoff.{png,pdf}` (11-30) is now a stale twin of the default figure. `maps/README.md` and
`fig_validation_hwm.py`'s docstring quote older slot sizes (20 x 15.1 in). Clean before anyone copies 79 %.

**S9. FEMA extent is not a fully independent check.** MODEL.md l. 141: developed-land Manning n 0.04 is "a calibrated
value: found from the Newark MOTF miss, accepted on MOTF CSI". "It reproduces Sandy" over POD 0.76 / CSI 0.73, with
inset A (Newark Bay, the calibrated area) at CSI 0.58, invites the question. Also not printed: 2,534 km2 of exclude
boxes (CLAUDE.md §6 asks for it beside any CSI) and the 0.15 m wet threshold on the FEMA side (it is in footnote 2 only
for sites). "Reproduces" -> "matches" would be easier to defend; your call.

**S10. Mixed runs inside takeaway 2.** Marks = rain-on premier (0.318); extent = rain-off twin. Footnote 1 says so, but
reads as if "Model 2.0.1, 2012 ground" were one run. For reference the rain-off twin's marks are RMSE 0.334, bias -0.10.
Add "(marks: with rain)" or be ready to quote it.

### NIT

- N1. Fig. 1 caption "25 m at the shore": in panel a the Delaware Bay shore is drawn mostly 50-100 m; 25 m is the ocean
  coast, the harbor and the creeks. "25-200 m" (methods row) is the safe wording.
- N2. Novelty sentence, factual only: the model starts north of the Narrows (Hudson to 40.86 N, East River), so "from
  the Narrows" understates it; the NJ Hudson shore north of 40.86 N is not covered. Not wrong enough to change.
- N3. Version labels: heading "Model 2.0", legend "Forced before 2.0", footnote "Model 2.0.1"; repo HEAD is "Freeze
  2.1.0" (no 2.1.0 number is on the poster, correctly). "Forced before 2.0" is insider jargon; consider dropping it.
- N4. Fig. 3: white (not modeled, inside NJ and in inset B's corner) has no legend entry.
- N5. Colour-blind check (Machado deuteranopia / protanopia on the role palette): all key pairs stay apart (hit vs
  miss dE 122 / 110; flooding site vs dry site 63 / 56). Weakest: "Model only" purple vs the grey "Outside NJ"
  (dE 19 deutan) and vs water (28); it is 5 % of the map, in thin slivers. Roles are consistent across figures
  (blue = model, sky = water on land, vermillion = flooding site, orange = FEMA only); Fig. 1 reuses blues for cell
  size, unavoidable.
- N6. Print sizes (from the pptx): title 81 pt, tiles 96 / 34, takeaways 48, methods 38, captions 32, contact 28,
  footnotes 20, references 18. In-figure text is 28 pt except Fig. 3 (scale "2 km" 22, sub-labels and inset CSI 24,
  legend 26), below the stated 28 pt floor. Fig. 4 site dots are ~6-8 pt across, "not computed" crosses ~5 pt:
  readable up close only. Figures are embedded at 300 dpi at slot size.
- N7. QR: no decoder is installed (no zbar / pyzbar / opencv), so not decoded. Instead: re-encoding
  `https://tyfolino.github.io/sandy-flood-model/` with segno (same settings) gives a pixel-identical image to
  `qr_site.png` (version 4, 1480 px; a control URL differs); the same file is in the pptx; the URL loads. Printed
  2.81 in square, ~1.9 mm modules: fine. Quiet zone is 2 modules (spec asks 4); it sits on white, so harmless.
  Scan the proof with a phone once.
- N8. References: all seven check out (Roelvink 2025 GMD 18, 9469-9495 confirmed at the publisher; Eilander, Leijnse,
  McCallum, Cialone as known). Format is uneven: Leijnse lists four authors, the rest "et al."; ERA5 has no author /
  year (Hersbach et al. 2023); Cialone's title drops "North Atlantic Coast Comprehensive Study"; the FEMA entry has
  no URL. AORC, CORA and VDatum are credited but not referenced (fine for a poster).
- N9. Spelling mix: "modeled" (US) vs "defences" (UK) in footnote 2. "76 %" (tile) vs "76%" (Fig. 3).
- N10. Credits: OSM ODbL and GMRT CC BY present. Fonts: Source Sans 3 licence file is in `fonts/`; PT Serif (also
  OFL) has none there; neither font nor the Okabe-Ito palette is credited on the poster (not required by OFL; the
  group's own preference is to credit). No funding line; OARC usually asks for its acknowledgment sentence. Check
  with the supervisor.
- N11. "Power plants" will be read as generating stations; 77 of the 102 are solar arrays (>= ~1 MW). One word
  ("incl. solar") in footnote 2 pre-empts it.
- N12. Gauge validation (47 gauges, RMSE 0.22 m) is computed and drawn (`fig_validation_gauges.png`) but not on the
  poster; Fig. 1 shows the gauges. Not a problem, just an unused strong number.

## 3. Not checked
Author names / affiliations, AGU-specific requirements (abstract ID, size rules), print colour (CMYK) proof, and the
five sites' post-2012 build dates beyond the one the repo documents.
