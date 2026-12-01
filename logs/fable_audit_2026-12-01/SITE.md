# Independent audit of the public site preview (v2) — 2026-12-01

Object: `/scratch/tpj8/site_v2_preview/` (45,135 files, 107 MB apparent) built by `scripts/build_site_v2.py`.
Read-only audit: nothing edited, staged, submitted or copied. Compute ran on the session's own node (hal0401,
< 10 G); the holder job 64624959 named in the brief was no longer in the queue.
Scratch scripts: session scratchpad only (not kept).

Verdict: **not ready to publish as is.** Two blockers (a wrong legend; power-site maps in the public repo's
history), then a group of wording issues that change what a lay reader takes away. Geolocation, the card numbers,
the privacy grep and the tile contents all check out.

---

## BLOCKER

### B1. The legend's tick labels do not line up with the colour classes
`build_site_v2.py:773` draws the bar as 5 equal segments (class edges at 0/20/40/60/80/100 %);
`:906-911` (`ticks()`) spreads the 5 labels `0.15 · 0.5 · 1 · 2 · 3 m` at `100*i/(n-1)` = 0/25/50/75/100 %.
Five classes have six edges (0.15, 0.5, 1, 2, 3, open end). Visible in every screenshot
(`logs/site_v2_2026-12-01/shots/desktop_sandy2012.png`): "1" sits in the middle of the third colour, "3 m" at
the right end of the lightest colour. A reader takes the lightest colour as "2–3 m" (it is > 3 m) and the fourth
as "1–2 m" (it is 2–3 m). Fix: put tick i at `100*i/5 %` and end the bar with "3 m +" (same for the ft row), or
label each segment with its range.

### B2. Power-site LOCATION maps are in the public repo's git history
`~/sandy_flood_site` → `github.com/tyfolino/sandy-flood-model` (public). Not in HEAD, but:
`git log --all --oneline --name-only | grep -i power` → `figures/power_today.png`, `figures/power_today_full.png`
(commits `d2c9d74`, `1db6451`; removed in `e2dac60`). I extracted `1db6451:figures/power_today.png`: it is the
1.1.0 poster map with every site as a dot, coloured floods / stays dry. Anyone can browse those commits on GitHub.
If "no power-site location anywhere in what is published" includes the repo, pushing v2 on top of this history
does not meet it. Options: publish v2 to a fresh repo, or replace `main` with an orphan commit and force-push
(then ask GitHub support to purge cached views if it matters). An orphan-per-publish deploy also solves S9 below.
The preview tree itself is clean (see "Checked, no finding").

---

## SHOULD

### S1. "Normally-dry New Jersey land" is mostly salt marsh / wetland — the headline number misleads a lay reader
Sampled the wet NJ pixels of each `depth_cm.tif` (64 of every 1024 rows, then 400,000 random points) against
NLCD 2012 (`data/roughness_v4/nlcd_2012_v4.tif`):

| scenario | card | wetland (NLCD 90 + 95) | developed (21–24) |
|---|---|---|---|
| sea +2 ft | 381 km² | 89 % | 6 % |
| sea +4 ft | 620 km² | 74 % | 18 % |
| Sandy, 2012 ground | 874 km² | 71 % | 23 % |

The rule is the project's own (ground ≥ MHHW = normally dry) and is applied correctly, but "874 km² of
normally-dry New Jersey land … 15 times Manhattan" reads as neighbourhoods. The About page even says marsh "that
is normally under water at high tide" is left out, which a reader takes as "marsh is left out". Suggest: say
"land and high marsh above the normal high-tide line", or show the developed share beside it (Sandy ≈ 200 km²,
+2 ft ≈ 25 km² by the percentages above). The Manhattan comparison makes it worse; consider dropping it.

### S2. "Would flood at every ordinary high tide" overstates twice
(a) The level is VDatum MHHW + offset. MHHW is the AVERAGE of each day's higher high tide: roughly half the days'
highest tide stays below it, and the other daily high tide is lower still. "At every ordinary high tide" is not
what was computed; "on a typical day's highest tide" is.
(b) A site "floods" when ANY normally-dry footprint pixel is ≥ 0.15 m. In
`logs/slr_2_0_2026-11-22/results/nj2bed2026_plus2ft_still_summary.txt`: of the 15 sites at +2 ft, 0 have half
their land wet; 10 have ≤ 2 % wet, 7 have ≤ 0.4 % (a shoreline edge of the OSM outline). That file's own footer —
"Depth is not failure: floor heights, walls and site protection are unknown" — is not on the site. Suggest
"have water somewhere on the site" and carry that caveat onto the About page. Applies to the Sandy counts too.

### S3. Sea-level wording: the reference is right, but "+2 ft" will be read as "above today"
- Datum check: the product is VDatum MHHW (1983–2001 epoch) + 0.61 / 1.22 m
  (`…/slr_2_0/mhhw_plus2ft_stillwater_nj2bed2026_depth.json`: `offset_m 0.61`). The sentence "an ordinary daily
  high tide on a sea 2 ft (0.6 m) higher than its 1983–2001 average" is correct and consistent across both rows
  and the About page. 2 ft = 0.61 m, 4 ft = 1.22 m: fine.
- But the menu label is just "Sea level +2 ft (no storm)", next to a "Today's" ground menu. The project's own
  present-day level (D3, `docs/MODEL.md` §10) is 0.233 m (0.76 ft) above that datum, so "+2 ft" is about
  1¼ ft above today and "+4 ft" about 3¼ ft. Say so in the sentence ("about 1¼ ft above today's sea"), or the
  reader over-reads the rise by 60 %.
- No explicit "today's sea level" claim is made anywhere; "Sandy's own sea level" on the today's-ground row is
  correct (the run keeps the 2012 boundary).
- The page never says these are still-water (level-surface, sea-connected) maps rather than a tide simulation;
  "everywhere that water can reach from the ocean" covers connectivity only. One clause on the About page.

### S4. The shallowest depth class nearly vanishes on the basemap; worse with colour-vision deficiency
Measured on `shots/desktop_sandy2012.png` (land `rgb(79,87,110)` after the CSS filter): WCAG contrast of the
ramp against land = 1.16, 1.85, 2.81, 4.21, 6.14. Class 1 (0.15–0.5 m) under simulated deuteranopia 1.11,
protanopia 1.23, tritanopia 1.22. Class 1 is 24 % of Sandy's NJ area and 57 % of the +2 ft map
(`site_numbers.json` `km2_nj_by_class`). The ramp itself is fine (one hue, monotonic lightness, adjacent classes
1.46–1.6 apart, survives CVD); the problem is its dark end against a mid-dark land. Either start the ramp higher
(`ICE_RANGE` from ~0.55) or darken the land (drop `brightness(1.08)`, `:704`). The glow only helps at edges.

### S5. Esri basemap: terms and attribution need the owner's confirmation
- Service metadata (`…/Canvas/World_Dark_Gray_Base/MapServer?f=pjson`) `copyrightText`: "Esri, HERE, Garmin,
  (c) OpenStreetMap contributors, and the GIS user community". The site shows "Basemap © Esri, HERE, Garmin, FAO,
  NOAA, USGS, © OpenStreetMap contributors" with the ODbL link: the data credit is there.
- Missing: Esri's attribution rules also ask for "Powered by Esri" when its basemaps are shown outside its own
  APIs. Add it to `BASEMAP_ATTRIB` (`:167`).
- Terms: the keyless `services.arcgisonline.com` tiles answer without an account, but Esri's terms tie basemap
  use to an ArcGIS account / subscription (free Location Platform tier, or Rutgers' site licence). I could not
  read the legal text from here, so treat this as "verify", not as a ruling: confirm under which Rutgers / personal
  Esri account the public site runs, or switch to a basemap whose terms are explicit for keyless public use. The
  raster Canvas services are also in Esri's mature-support tier (no updates; can be retired).
- The CSS `filter` recolours Esri's tiles (`:704`); keep the attribution exactly as required when doing so.

### S6. Two dropdowns with an impossible combination, where the brief says one
The owner's requirement reads "one dropdown of scenario × ground"; the build has two (`index.html:27-39`), with a
disabled option, an auto-switch and a yellow note to handle "sea level on 2012 ground" (`app.js` `sync`). Side
effect: Sandy/2012 → Sea +2 ft → back to Sandy leaves Ground on "Today's" silently, so the reader is now looking
at a different Sandy map than the one they started with. There are only four maps: one menu with four entries
("Sandy, as it happened (2012 ground)", "Sandy on today's ground", "Sea +2 ft", "Sea +4 ft") removes the state
machine and the note. Also for the 10-second test: on a phone the panel + legend cover ~60 % of the first screen
(`shots/phone_sandy2012.png`) and the map opens at ~z7, where only 46 % of the z15 flooded area is drawn (S8).
"What happens" as a field label is odd; "Scenario" or "Show" is plainer.

### S7. The site says "Model 2.0.1" while 2.1.0 is frozen and being read
`MODEL_VERSION = "2.0.1"` (`:63`); `CHANGELOG.md:6` "2.1.0 — final beds FROZEN 2026-11-30"; STATUS line 10 says
the site goes out "on 2.1.0 when read". 2.0.1 was adopted but never tagged. Publishing now means every number and
45 k tiles are replaced within days. If it must go out now, fine, but decide it rather than drift into it.
Also: the two sea-level maps are the 11-23 still-water products (2.0.0-era normal-weather structures), under the
same "Model 2.0.1" label.

### S8. Map and card disagree slightly; overview zooms under-draw
- z15 tiles colour 1,182 km² (sandy-2012, all states) against 1,116 km² in the raster (+6 %); sea-2ft 541 vs 502
  (+8 %). Cause: `FRAC_MIN = 0.5` with 2 × 2 samples colours a pixel on a 2-of-4 tie (`:143`, `:366`).
- Lower zooms lose thin strips: coloured area z7 543, z8 732, z9 875, z10 984, z12 1,091 km² (sandy-2012);
  sea-2ft z7 175 of 541. The default phone view (z7) draws less than half.
- +4 ft power count 31 comes from `slr_recount.py` (per-footprint read of the staged level); the displayed map
  product gives 30 (`slr_recount.txt`: one Union County substation "here wet, product dry"). The count and the
  map come from two reads of the same level.
None of this moves a headline number; worth one line in the About page or a lower `FRAC_MIN` at z ≤ 10.

### S9. Repo growth
45,135 files / 107 MB is fine for Pages (1 GB limit; `.nojekyll` present; largest file 82 KB). But every rebuild
rewrites nearly all 45 k PNGs, so normal commits add ~100 MB of history each time (2.1.0 is days away). Deploy as
a single orphan commit per publish (or a `gh-pages` branch that is force-replaced). Same fix as B2.

---

## NIT

- **N1. Area membership.** 874.24 km² uses "nearest state polygon on a 100 m grid". With exact containment in the
  Census 500k NJ polygon on a 25 m grid I get 862.14 km² inside NJ, 238.90 in other states, 15.17 km² in no
  polygon (shore pixels seaward of the generalised outline) — the card assigns ~12 of those to NJ. 1.4 %.
- **N2. Denominator.** 2 of the 186 are `on_water` (cannot become "wet"); 4 have `covered_frac` < 1 (min 0.54).
- **N3. North edge.** The de-rotated lattice stops at y = 4,531,247 (lat ~40.93); the model runs slightly north of
  it (`slr_recount.py` docstring), so the top of the Hackensack is cut on the map but counted in the power read.
- **N4. OSM / ODbL.** The power counts derive from OSM (About: "OpenStreetMap outlines") and the buildings partly
  from Microsoft footprints (ODbL). Add "© OpenStreetMap contributors, ODbL" to those Data lines, not only to the
  basemap credit.
- **N5. Fonts.** Source Sans 3 is shipped subset to woff2 with its OFL text (`assets/fonts/LICENSE-SourceSans3.md`):
  good. The licence carries Reserved Font Name "Source"; a subset is formally a modified version. Common practice,
  low risk; noting it.
- **N6. Leaflet from cdnjs.** Pinned 1.9.4 with SRI; I re-hashed both files and they match (`sha512-puJW3E…`,
  `sha512-h9Fcoy…`). Self-hosting the 147 KB + 11 KB would remove the one third-party script host.
- **N7. Third parties see visitors.** Esri and cdnjs receive each visitor's IP and (for tiles) the page referrer.
  "Show my location" stays in the browser (`app.js:141-150`), but only a code comment says so; one sentence on the
  About page.
- **N8. Small a11y.** No `<h1>` on the map page (title is a `<span>`); no `<noscript>` text; phone attribution at
  9.5 px; `select:focus { outline: none }` relies on border + glow (visible, acceptable). Text contrast is fine:
  ink 13.8, ink-2 8.7, ink-3 5.2, pink 5.6, cyan 12.2 on the panel. Native `<select>`s and buttons are
  keyboard-operable; tab order follows the DOM.
- **N9. Debug hook.** `window.__map = map` (`app.js`, build `:867`) is only for `shot.py`.
- **N10. `check` does not test the owner's rules.** Add the leak grep (paths, site names, coordinates beyond the
  bounds) and a legend-edge assertion to `check()` so a rebuild cannot regress them.
- **N11. Contact.** The About page publishes a name, a Rutgers e-mail and four collaborators' names
  (`about.html:58-59`): intended, but confirm each person agreed. The public repo's commit metadata also carries a
  personal gmail address (pre-existing).
- **N12. RMSE wording.** "typical difference" for RMSE 0.32 m (0.318, n 163, rain-on premier, median 50 m —
  `reports/agu_2026-12/scores/numbers.json`) is acceptable for the public; 2.1.0 reads 0.317.

---

## Checked, no finding

- **Power sites in the preview tree.** `grep -rIinE 'substation|power|plant|asset|osm|lat|lon|coord'` over all
  non-PNG files: only the count sentences, the About text and Leaflet bounds (the NJ view box and the raster
  bounds). No `.csv / .geojson / .map / .git*` files. Tiles: parsed the chunks of 4,512 PNGs (every 10th):
  only `IHDR PLTE tRNS IDAT IEND`, one identical palette = transparent + the 5 depth colours; no text chunks, no
  sixth colour, so no marker layer can be burnt in. Tiles are built from `depth_cm.tif` alone (`:342-380`).
- **Privacy grep.** `grep -rIlE 'tpj8|/scratch|/cache/|/home/|amarel|hal0|6[0-9]{7}'` → nothing. E-mails: only the
  contact address (2 hits, `about.html`).
- **Power counts reproduce.** From the four CSVs in `SCENARIOS`: universe = NJ ∩ {wet, dry, on_water} in both
  Sandy tables = 186 (62 + 122 + 2; 52 + 132 + 2); wet = 62 / 52 / 15 / 31. Matches the cards and
  `reports/agu_2026-12/maps/slr_recount.txt`. No site missing from the sea-level tables.
- **Area reproduces.** sea-2ft straight from the source raster (`…mhhw_plus2ft_stillwater_nj2bed2026_depth.tif`,
  ≥ 0.15 m): all 502.16 km² (= `stats.json` `km2_all`, = the product's own `km2_land_ge_015` 502.166); NJ 380.18
  inside the polygon + shore pixels → card 381.37. mi² and Manhattan conversions check (874.24 / 2.59 = 337.5;
  / 58.7 = 14.9).
- **Validation numbers.** 0.32 m / 163 = `numbers.json` `hwm/premier_rain_on` (0.318, n 163); 76 % =
  `fema_motf_extent/rain_off_twin/normally_dry_land/pod` 0.760 (696.0 / 916.1 km²). The About text states the
  rain-off condition.
- **Geolocation.** Independent of the de-rotated raster: face centres computed from `sfincs_map.nc` node
  coordinates (2012 premier), faces clearly wet on land (mean bed > 1 m, depth > 0.6 m) vs clearly dry, against the
  z15 PNG at that point by pure Web-Mercator maths, in 8 boxes (Hoboken / Jersey City, Mantoloking–Seaside, LBI,
  Atlantic City, Moonachie, Sea Bright, Cape May, Fortescue). Zero shift is the best fit in every box (LBI ties
  with 50 m south); agreement falls with a 50 m shift everywhere and to ~0.3–0.55 at 300 m. Tiles are coloured on
  0 of the 2,269 dry faces, on 55–94 % of the wet faces (the rest: building gaps and pixels above the face mean),
  and on 0.2–2.5 % of faces with mean bed < −2 m (17 % in the Moonachie box: 50 m faces straddling the Hackensack
  bank, checked on a transect — the channel pixels are blank). The storm path refuses a rotated input (`:259`).
  Hoboken z15 screenshot: west side flooded, Castle Point and the Hudson blank.
