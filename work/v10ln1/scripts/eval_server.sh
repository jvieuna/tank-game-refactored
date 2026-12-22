#!/bin/bash
# V10Ln1 server-side gauntlet eval (teaching server, GPU1 only, CPU threads limited).
# Runs in ~/tankgo/v10ln1/ ; writes eval/<tag>_vs_<opp>.json ; logs to eval/logs/.
# Never touches other projects' dirs; never kills other processes.
set -u
BASE="$HOME/tankgo/v10ln1"
export PYTHONPATH="$BASE/train/src"
export CUDA_VISIBLE_DEVICES=1
export OMP_NUM_THREADS=4
export MKL_NUM_THREADS=4
OUT="$BASE/eval"
mkdir -p "$OUT" "$OUT/logs" "$OUT/eval100" "$OUT/eval_diag"
cd "$BASE" || exit 1

MODELS="$BASE/models"
BASE_ONNX="$MODELS/residual_fusion_ppo.onnx"
CAND="$MODELS/mixed_bc.onnx"
PREV="$MODELS/prev_ab3f_bc.onnx"

bargs() {
  case "$1" in
    base_rusher)       echo "--model-b base_rusher" ;;
    rule_defend)       echo "--model-b $MODELS/rule_defend.onnx" ;;
    self_mirror)       echo "--model-b $BASE_ONNX" ;;
    rule_sniper)       echo "--model-b $MODELS/rule_sniper_suppress.onnx" ;;
    koth_aggressive)   echo "--model-b $MODELS/koth_aggressive.onnx" ;;
    teacher_faithful)  echo "--model-b-assault $MODELS/rule_rush.onnx --model-b-sniper $MODELS/teacher_crit_faithful.onnx" ;;
    goodd)             echo "--model-b-assault $MODELS/goodd_assault.onnx --model-b-sniper $MODELS/goodd_sniper.onnx" ;;
    teacher_combined)  echo "--model-b $MODELS/teacher_combined.onnx" ;;
    teacher_crit_sniper) echo "--model-b $MODELS/teacher_crit_sniper.onnx" ;;
    teacher_home_camp) echo "--model-b $MODELS/teacher_home_camp.onnx" ;;
  esac
}
OPPS="base_rusher rule_defend self_mirror rule_sniper koth_aggressive teacher_faithful goodd"
DIAG="teacher_combined teacher_crit_sniper teacher_home_camp"
MATCHES=100
MODE=all
if [ $# -ge 1 ]; then MODE="$1"; fi
if [ $# -ge 2 ]; then MATCHES="$2"; fi

run_one() {
  tag="$1"; A="$2"; opp="$3"; folder="$4"
  json="$OUT/$folder/${tag}_vs_${opp}.json"
  if [ -s "$json" ]; then echo "skip $tag vs $opp"; return 0; fi
  python3 -m tankgo_rl.cli.evaluate --model-a "$A" $(bargs $opp) \
    --matches "$MATCHES" --practice --mirrored-bo2 --seed 0 --json \
    > "$json" 2> "$OUT/logs/${tag}_vs_${opp}.err"
  code=$?
  if [ -s "$json" ]; then
    python3 -c "
import json;d=json.load(open('$json'))
print('$tag vs $opp: W/D/L=%d/%d/%d wr=%.1f%% exit=$code'%(d['wins_a'],d['draws'],d['wins_b'],d['win_rate_a']*100))"
  else
    echo "$tag vs $opp NO JSON exit=$code"; tail -3 "$OUT/logs/${tag}_vs_${opp}.err"
  fi
}

if [ "$MODE" = "eval100" ] || [ "$MODE" = "all" ]; then
  echo "=== $MATCHES-match base/cand/prev x 7 ==="
  for tag in base cand prev; do
    case "$tag" in
      base) A="$BASE_ONNX" ;;
      cand) A="$CAND" ;;
      prev) A="$PREV" ;;
    esac
    for opp in $OPPS; do run_one "$tag" "$A" "$opp" eval100; done
  done
fi

if [ "$MODE" = "diag" ] || [ "$MODE" = "all" ]; then
  echo "=== teacher-proxy group diagnostics ==="
  for tag in base cand prev; do
    case "$tag" in
      base) A="$BASE_ONNX" ;;
      cand) A="$CAND" ;;
      prev) A="$PREV" ;;
    esac
    for opp in $DIAG; do run_one "$tag" "$A" "$opp" eval_diag; done
  done
fi
echo "DONE"
