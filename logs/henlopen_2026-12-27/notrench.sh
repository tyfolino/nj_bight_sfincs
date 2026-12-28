#!/bin/bash
# bed tables within 2 km of the cape rebuilt WITHOUT BlueTopo (the false trench), then the storm test with and without the 16 closed cells; Model 2.x beside them
cd /cache/home/tpj8/nj_bight_sfincs; T=/scratch/tpj8/henlopen_bed_2026-12-27; export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD HDF5_USE_FILE_LOCKING=FALSE END="20121029 040000"
X2=$PWD/experiments/nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
bash logs/henlopen_2026-12-27/storm_variants.sh 16 "x2|--src $X2" > $T/x2.txt 2>&1 &
read x0 y0 <<< $(python -c "from pyproj import Transformer as T; x,y=T.from_crs(4326,32618,always_xy=True).transform(-75.0880,38.8010); print(int(x),int(y))")
python -u scripts/build_subgrid_compose.py --mesh /scratch/tpj8/rebuild_nj30_2026-12-22/frozen_mesh_nj30_candidate --date 2012 --pdir $T/pdir2 --dst $T/box2 --work-dir $T/work2 --tables-only --workers 8 --box $((x0-2500)) $((y0-2500)) $((x0+2500)) $((y0+2500)) 2>&1 | grep -E 'products|DONE|rror' && python -W ignore logs/henlopen_2026-12-27/splice.py $T/box2 $T/src2/sfincs_subgrid.nc 2000 && bash logs/henlopen_2026-12-27/storm_variants.sh 16 "notrench|--src $T/src2" "notrench_s8m|--src $T/src2 --unforce 700 --above 8"; wait; cat $T/x2.txt
