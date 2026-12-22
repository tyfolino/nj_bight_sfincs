#!/bin/bash
# TEST build of the 2012 rule bed with the new chart rule in its own product folder + comparison (logs/chart_rule_2026-12-21/README.md)
#SBATCH -J chart_bed
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 16
#SBATCH --mem=110G
#SBATCH -t 1:00:00
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/chart_rule_2026-12-21/test_build_%j.out
set -uo pipefail
cd /cache/home/tpj8/nj_bight_sfincs; E=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs
export PATH=$E/bin:$PATH PYTHONPATH=$PWD PROJ_LIB=$E/share/proj PROJ_DATA=$E/share/proj GDAL_DATA=$E/share/gdal NJ_DOMAIN=nj3r
echo "$(hostname) $(date)"
for i in $(seq 1 30); do md5sum -c --quiet "$EXPECT_MD5" && break; sleep 10; done
md5sum -c --quiet "$EXPECT_MD5" || { echo "STALE FILES — refusing"; exit 3; }
python -u logs/chart_rule_2026-12-21/test_build.py build 16 || exit 5
python -u logs/chart_rule_2026-12-21/test_build.py compare 16 || exit 6
echo "== done $(date)"
