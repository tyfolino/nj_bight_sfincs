#!/bin/bash
# Wait for each sample tile's zip, unzip it into its own dir, compare (raw: geoid shift 0; the README adds it).
source /scratch/tpj8/ncei_tools_scratch/env.sh
L=/cache/home/tpj8/nj_bight_sfincs/logs/presandy_land_2026-12-01
S=/scratch/tpj8/presandy_land_sample
C=/cache/home/tpj8/nj_bight_sfincs/data/elevation/cudem/raw
W=$S/work; mkdir -p $W; cd $W
while read tile proj size cud; do
  z=$S/zips/ned19_${tile}_${proj}.zip
  until [ -f $z ] && [ $(stat -c %s $z) -ge $size ]; do sleep 5; done; sleep 2
  mkdir -p $S/tiles/$tile && (cd $S/tiles/$tile && unzip -o -q $z)
  python -I $L/compare_tile.py $tile $S/tiles/$tile/ned19_${tile}_${proj}.img $C/$cud 0.0 $W > $W/${tile}.log 2>&1
  echo "$tile done $(date +%T)"
done <<LIST
n40x75_w074x25 nj_northeast_2007 74995747 ncei19_n40x75_w074x25_2015v1.tif
n40x25_w074x25 nj_3coastalcounties_2011 179855790 ncei19_n40x25_w074x25_2018v2.tif
n39x25_w075x00 nj_south_2008 145479256 ncei19_n39x25_w075x00_2018v2.tif
n40x00_w074x25 nj_3coastalcounties_2011 97489908 ncei19_n40x00_w074x25_2018v2.tif
LIST
