#!/usr/bin/env bash
# Compact stage2 progress probe (read-only).
cd ~/tankgo/ladder
PID=$(cat out_stage2.pid 2>/dev/null || echo NONE)
echo "=== TIME ==="; date -Is
echo "=== PID ==="; if [ "$PID" != NONE ]; then ps -p "$PID" -o pid,stat,etime,cmd 2>&1 || echo "PID NOT ALIVE"; else echo NOPID; fi
echo "=== DONE_PAIRS ==="; wc -l < out_stage2/all.jsonl 2>/dev/null || echo 0
echo "=== FAILURES ==="; grep -c '\[ladder\] 失败' logs_stage2.log 2>/dev/null || echo 0
echo "=== SKIPS ==="; grep -c '\[ladder\] 跳过' logs_stage2.log 2>/dev/null || echo 0
echo "=== LAST_LOG ==="; tail -6 logs_stage2.log 2>/dev/null
echo "=== LOAD ==="; cat /proc/loadavg
