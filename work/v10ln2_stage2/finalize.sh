cd ~/tankgo/ladder
echo "=== OUTBOX ==="
ls -ld ~/tankgo/server-agent/outbox 2>&1 || echo NO_OUTBOX
echo "=== ARTIFACT COUNTS ==="
echo -n "all.jsonl lines: "; wc -l < out_stage2/all.jsonl
echo -n "per-pair json count: "; ls out_stage2/*.json 2>/dev/null | grep -v -E '(all|capture)' | wc -l
echo -n "total files in out_stage2: "; ls out_stage2 | wc -l
echo "=== SHA256 ==="
sha256sum out_stage2/all.jsonl out_stage2/克制环分析.md out_stage2/cycle_analysis.json logs_stage2.log
echo "=== SIZES ==="
ls -la out_stage2/all.jsonl out_stage2/克制环分析.md out_stage2/cycle_analysis.json logs_stage2.log
echo "=== FINAL LOG TAIL ==="
tail -3 logs_stage2.log
echo "=== LOAD AFTER ==="
cat /proc/loadavg
