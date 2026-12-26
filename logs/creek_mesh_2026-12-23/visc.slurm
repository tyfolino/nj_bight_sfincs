#!/bin/bash
# Viscosity factor 1 on existing meshes: 0 = noise cut 6 h, 1 = frozen mesh 38 h, 2 = slope river bed 38 h.   README.md beside this file.
#SBATCH -J visc_test
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 24
#SBATCH --mem=60G
#SBATCH -t 5:00:00
#SBATCH --array=0-2
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/creek_mesh_2026-12-23/visc_%A_%a.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs; cd $REPO
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO NJ_DOMAIN=nj3r HDF5_USE_FILE_LOCKING=FALSE PYTHONUNBUFFERED=1
export PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal
R=${SLURM_RESTART_COUNT:-0}
echo "== job=$SLURM_JOB_ID restart=$R host=$(hostname) $(date)"
case "$(hostname)" in halk*) echo "on a halk node, refusing"; exit 3 ;; esac
if [ -z "${EXPECT_MD5:-}" ]; then echo "no EXPECT_MD5, refusing"; exit 3; fi
if [ "$R" -gt 0 ]; then md5sum -c "$EXPECT_MD5" 2>&1 | grep -v ': OK$' || true
else for i in $(seq 1 30); do md5sum -c --quiet "$EXPECT_MD5" && break; sleep 10; done
  md5sum -c --quiet "$EXPECT_MD5" || { echo "STALE FILES, refusing"; exit 3; }; fi
H=logs/creek_mesh_2026-12-23; S=/scratch/tpj8/engine_gate/creek_mesh_2026-12-23; mkdir -p $S
BIN=$(cat hpc/production_engine.txt); RUN3=$REPO/experiments/nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012
fin() { grep -q "Simulation finished" $1/sfincs.log 2>/dev/null; }
case $SLURM_ARRAY_TASK_ID in
 0) N=noise6_nvf1; SRC=/scratch/tpj8/engine_gate/mesh_buffer_2026-12-22/base; HR=6; MAP=300 ;;
 1) N=frozen_nvf1; SRC=$RUN3; HR=38; MAP=3600 ;;
 2) N=slope_nvf1; SRC=/scratch/tpj8/engine_gate/river_test_2026-12-22/river_slope; HR=38; MAP=3600 ;;
esac
[ -e $S/$N ] && fin $S/$N && { echo "$N already finished"; exit 0; }
D=$S/${N}_${SLURM_JOB_ID}_r$R   # a fresh dir per start; the plain name is linked only when finished
python scripts/engine_gate.py make $SRC $D --hours $HR --set nuviscfac=1 --set dtmapout=$MAP --set dthisout=60 --set storevel=0 --set dtmaxout=21600 || exit 4
python scripts/engine_gate.py run $D --bin $BIN --threads 24 || exit 8
fin $D || { echo "NOT finished"; exit 8; }
ln -sfn $D $S/$N; echo "== $N done $(date)"
[ $N = noise6_nvf1 ] && python logs/mesh_buffer_2026-12-22/compare.py base=$SRC nvf1=$D > $H/compare_noise.txt 2>&1; true
