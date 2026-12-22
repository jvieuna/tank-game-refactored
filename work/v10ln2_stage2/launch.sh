#!/usr/bin/env bash
# V10Ln2-stage2 full ladder: 94 qualified models, pairwise, 20 matches each.
# CPU only, thread limit 4, own out_stage2 directory only.
set -u
cd ~/tankgo/ladder
OUT=~/tankgo/ladder/out_stage2
LOG=~/tankgo/ladder/logs_stage2.log
mkdir -p "$OUT"
: > "$LOG"
{
  echo "=== LOAD BEFORE ==="
  cat /proc/loadavg
  date -Is
  echo "=== CMD ==="
  echo "ladder_full.py --manifest manifest.tsv --stage2 --qualified qualified.tsv --stage2-matches 20 --seed 0 --max-ticks 120 --out out_stage2"
} >> "$LOG"

CUDA_VISIBLE_DEVICES="" \
OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4 \
  setsid nohup python3 ladder_full.py \
    --manifest manifest.tsv \
    --stage2 --qualified qualified.tsv \
    --stage2-matches 20 --seed 0 --max-ticks 120 \
    --out out_stage2 >> "$LOG" 2>&1 < /dev/null &
echo $! > out_stage2.pid
echo "LAUNCHED PID=$(cat out_stage2.pid)"
sleep 5
echo "=== first log lines ==="
tail -15 "$LOG"
echo "=== pid alive? ==="
ps -p "$(cat out_stage2.pid)" -o pid,stat,etime,cmd 2>&1 || echo "PID NOT ALIVE"
