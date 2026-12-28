#!/bin/bash
# Acceptance of nj-fluxform-1 on the 4,560-face toy: switch off = the parent build byte for byte; switch on = independent of threads, and different from off.
cd /cache/home/tpj8/nj_bight_sfincs; export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH HDF5_USE_FILE_LOCKING=FALSE OMP_STACKSIZE=1G; ulimit -s unlimited
B=$HOME/nj_sandy_sfincs/sfincs-native; OLD=$B/up-2c4301b6-seeds-swomp-1-gf11/bin/sfincs; NEW=$B/up-2c4301b6-seeds-swomp-flux-1-gf11/bin/sfincs; T=/scratch/tpj8/engine_gate/engine_upstream_2026-12-21/swomp/toy_src; G=/scratch/tpj8/engine_gate/wave_engines_2026-12-28/toy; mkdir -p $G
one() { d=$G/$1__$2; rm -rf $d; cp -a $T/$1 $d; [ $5 = 1 ] && echo "snapwave_nj_fluxform = 1" >> $d/sfincs.inp; (cd $d && OMP_NUM_THREADS=$4 $3 > stdout.txt 2>&1); grep -q "Simulation finished" $d/sfincs.log || echo "🔴 $1 $2 did not finish"; }
C=logs/engine_upstream_2026-12-21/swomp_bitcmp.py
for c in ig_wm ig_wm_wind5; do one $c old_4 $OLD 4 0 & one $c off_4 $NEW 4 0 & one $c on_1 $NEW 1 1 & one $c on_6 $NEW 6 1 & wait
  echo "== $c: fix off against the parent build"; python $C $G/${c}__old_4 $G/${c}__off_4; echo "== $c: fix on, 1 against 6 threads"; python $C $G/${c}__on_1 $G/${c}__on_6; echo "== $c: fix on against off (must differ)"; python $C $G/${c}__off_4 $G/${c}__on_6; done
