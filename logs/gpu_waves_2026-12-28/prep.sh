#!/bin/bash
# The test cuts: the comparison job's `newflux` cut (nj30, 2012 bed, waves + rain on), hours 36-38, from its hour-36 restart file. Inputs are hard links.
cd /cache/home/tpj8/nj_bight_sfincs; G=/scratch/tpj8/engine_gate/gpu_waves_2026-12-28; T=/scratch/tpj8/engine_gate/wave_engines_2026-12-28
SRC="$T/stage/p4-premier+river-iv+struct-registry2012"; RST=$T/cuts/spin/sfincs.20121029.120000.rst
for c in ${*:-gpu nv64 gf64 nv32 nv16 nv16_null}; do
  [ -f $G/$c/.ready ] && { echo "$c ready"; continue; }; [ -e $G/$c ] && { echo "$c half made: look at it by hand"; exit 4; }
  X=""; [ $c = nv16_null ] && X="--set rhoa=1.2501"
  python scripts/engine_gate.py make "$SRC" $G/$c --set dtmaxout=3600 && python logs/breaking_fix_2026-12-18/set_window.py $G/$c --resume $RST --tstop "20121029 140000" $X && touch $G/$c/.ready || exit 4
done
