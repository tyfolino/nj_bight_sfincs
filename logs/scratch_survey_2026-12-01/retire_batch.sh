#!/usr/bin/env bash
# retire_batch.sh [--apply]: retire the run units of the 12-01 pull that are cleared NOW (all 24 VERIFIED on OneDrive,
# pull_result_2026-12-01.txt): T2 bed tests (6 runs), T5 Irene x2 + Dec 2022 x2, T6 three 1.1.0 runs.
# NOT here: T3 (old-weir SLR set; after the paper SLR runs are read), T4 2026 waves-off (after poster / site / paired
# reads), the two T2 tables (_subgrid_* refused by retire_arm; removed by hand after saving their records).
# Without --apply: manifests only (retire_arm default). Output: retire_<stamp>.log here.
cd /cache/home/tpj8/nj_bight_sfincs || exit 2
export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD
H=logs/scratch_survey_2026-12-01
APPLY=(); MODE=manifest
[ "${1:-}" = --apply ] && { APPLY=(--apply --reason "on OneDrive amarel_archive, VERIFIED 2026-12-01 (scratch_survey_2026-12-01)"); MODE=apply; }
LOG=$H/retire_${MODE}_$(date +%F_%H%M%S).log
run() { local dom=$1; shift
  echo "===== $dom: $*" ; NJ_DOMAIN=$dom python scripts/retire_arm.py "$@" ${APPLY[@]+"${APPLY[@]}"} 2>&1; echo "rc=$?"; }
{
run nj2w_bed2026 \
  'bed-final2026cooper+p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright' \
  'bed-final2026cooper+p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright' \
  'bed-final2026cooper+river-baseflow+tide-0ft-msl2026-noaacuts+weir-normalweather' \
  'bed-final2026c+tide-0ft-msl2026-spring6d+weir-normalweather' \
  'bed-final2026f2+tide-0ft-msl2026-spring6d+weir-normalweather200' \
  'p4-premier+storm-dec2022+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright' \
  'p4-premier+storm-dec2022+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright+wind-era5'
run nj2w_bed2012 \
  'bed-final2012f2+p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright' \
  'p4-premier+storm-irene2011+struct-cohansey-checkvalve+weir-dikes-levees' \
  'p4-nowaves+storm-irene2011+struct-cohansey-checkvalve+weir-dikes-levees'
run v4_refreeze_swz_v11 \
  'p4-premier+rain-off+weir-elizabeth-rahway' \
  'p4-nowaves+weir-elizabeth-rahway' \
  'p4-nowaves'
} > "$LOG" 2>&1
echo "$LOG"
