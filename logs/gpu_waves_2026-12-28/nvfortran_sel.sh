#!/bin/bash
# FC for the GPU build: nvfortran, plus "-mp -Mrecursive" for the SnapWave sources only (and what they call from threads), and -mp at link time.
# The flow files carry !$omp AND !$acc on the same loops; NVIDIA's guide does not say what both switches do there, so those files never see -mp.
compile=0; wave=0
for a in "$@"; do
  case "$a" in
    -c) compile=1 ;;
    */snapwave/*.f90|*/snapwave/*.F90|snapwave/*.f90|snapwave/*.F90|sfincs_snapwave.f90|*/sfincs_snapwave.f90|*/hpsort_eps.f90) wave=1 ;;
  esac
done
if [ $compile = 0 ]; then exec nvfortran "$@" -mp; fi
if [ $wave = 1 ]; then [ -n "${SEL_LOG:-}" ] && echo "threads: ${!#} $(printf '%s ' "$@" | grep -oE '[^ /]+\.[fF]90')" >> "$SEL_LOG"; exec nvfortran "$@" -mp -Mrecursive; fi
exec nvfortran "$@"
