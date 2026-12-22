#!/bin/bash
# The whole chain on a small box before the job (4 cores, a few GB). Compare tables there mean nothing.
export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=/cache/home/tpj8/nj_bight_sfincs
E=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/share; export PROJ_LIB=$E/proj PROJ_DATA=$E/proj GDAL_DATA=$E/gdal
cd /cache/home/tpj8/nj_bight_sfincs && SMOKE=1 bash logs/mesh_buffer_2026-12-22/steps.sh
