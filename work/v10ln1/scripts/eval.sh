#!/bin/bash
# V10Ln1 formal eval. CPU .venv, practice, mirrored-bo2, seed0.
# Tags: base (定版 residual_fusion_ppo rerun) / cand (V10Ln1 mixed BC) / prev (前身 ab3f BC)
set -u
PY=".venv/Scripts/python.exe"
ROOT="tank-game"
HERE="$ROOT/work/v10ln1"
OUT="$HERE/eval"
mkdir -p "$OUT/eval20" "$OUT/eval100" "$OUT/eval_diag"
cd "$ROOT/train" || exit 1
export PYTHONPATH=src
BASE="$ROOT/outputs/residual_fusion_ppo.onnx"
CAND="$HERE/runs/mixed_bc/bc_best.onnx"
PREV="$ROOT/work/distill_ab3f/runs/ab3f_bc/bc_best.onnx"

bargs() {
  case "$1" in
    base_rusher)       echo "--model-b base_rusher" ;;
    rule_defend)       echo "--model-b $ROOT/outputs/rule_defend.onnx" ;;
    self_mirror)       echo "--model-b $BASE" ;;
    rule_sniper)       echo "--model-b $ROOT/outputs/rule_sniper_suppress.onnx" ;;
    koth_aggressive)   echo "--model-b $ROOT/outputs/koth_aggressive.onnx" ;;
    teacher_faithful)  echo "--model-b-assault $ROOT/outputs/rule_rush.onnx --model-b-sniper $ROOT/outputs/teacher/teacher_crit_faithful.onnx" ;;
    goodd)             echo "--model-b-assault $ROOT/outputs/goodd/baseline_assault.onnx --model-b-sniper $ROOT/outputs/goodd/baseline_sniper.onnx" ;;
    teacher_combined)  echo "--model-b $ROOT/outputs/teacher/teacher_combined.onnx" ;;
    teacher_crit_sniper) echo "--model-b $ROOT/outputs/teacher/teacher_crit_sniper.onnx" ;;
    teacher_home_camp) echo "--model-b $ROOT/outputs/teacher/teacher_home_camp.onnx" ;;
  esac
}
OPPS="base_rusher rule_defend self_mirror rule_sniper koth_aggressive teacher_faithful goodd"
DIAG="teacher_combined teacher_crit_sniper teacher_home_camp"

MODE=all
if [ $# -ge 1 ]; then MODE="$1"; fi

if [ "$MODE" = "selfcheck" ] || [ "$MODE" = "all" ]; then
  echo "=== G3 selfcheck: base 20-match x 7 ==="
  for opp in $OPPS; do
    json="$OUT/eval20/base_vs_${opp}.json"
    if [ -s "$json" ]; then echo "skip $opp"; continue; fi
    "$PY" -m tankgo_rl.cli.evaluate --model-a "$BASE" $(bargs $opp) \
      --matches 20 --practice --mirrored-bo2 --seed 0 --json > "$json" 2> "$json.err"
    echo "$opp exit=$?"
  done
fi

if [ "$MODE" = "eval100" ] || [ "$MODE" = "all" ]; then
  echo "=== 100-match base vs cand/prev x 7 ==="
  for tag in base cand prev; do
    case "$tag" in
      base) A="$BASE" ;;
      cand) A="$CAND" ;;
      prev) A="$PREV" ;;
    esac
    for opp in $OPPS; do
      json="$OUT/eval100/${tag}_vs_${opp}.json"
      if [ -s "$json" ]; then echo "skip $tag vs $opp"; continue; fi
      "$PY" -m tankgo_rl.cli.evaluate --model-a "$A" $(bargs $opp) \
        --matches 100 --practice --mirrored-bo2 --seed 0 --json > "$json" 2> "$json.err"
      code=$?
      if [ -s "$json" ]; then
        "$PY" -c "
import json;d=json.load(open(r'$json',encoding='utf-8'))
print(f\"$tag vs $opp: W/D/L={d['wins_a']}/{d['draws']}/{d['wins_b']} wr={d['win_rate_a']*100:.1f}% exit=$code\")"
      else
        echo "$tag vs $opp NO JSON exit=$code"; head -3 "$json.err"
      fi
    done
  done
fi

if [ "$MODE" = "diag" ] || [ "$MODE" = "all" ]; then
  echo "=== teacher-proxy group diagnostics 100-match ==="
  for tag in base cand prev; do
    case "$tag" in
      base) A="$BASE" ;;
      cand) A="$CAND" ;;
      prev) A="$PREV" ;;
    esac
    for opp in $DIAG; do
      json="$OUT/eval_diag/${tag}_vs_${opp}.json"
      if [ -s "$json" ]; then echo "skip $tag vs $opp"; continue; fi
      "$PY" -m tankgo_rl.cli.evaluate --model-a "$A" $(bargs $opp) \
        --matches 100 --practice --mirrored-bo2 --seed 0 --json > "$json" 2> "$json.err"
      code=$?
      if [ -s "$json" ]; then
        "$PY" -c "
import json;d=json.load(open(r'$json',encoding='utf-8'))
print(f\"DIAG $tag vs $opp: W/D/L={d['wins_a']}/{d['draws']}/{d['wins_b']} wr={d['win_rate_a']*100:.1f}% exit=$code\")"
      fi
    done
  done
fi
