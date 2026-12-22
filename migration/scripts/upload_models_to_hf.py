#!/usr/bin/env python3
"""
把 tank-game-refactored/models/ 的 ONNX 上传到 HuggingFace Hub，并生成清单。
需要环境变量 HF_TOKEN（write 权限的 token）。
"""
import os, sys, json, hashlib, argparse, time
from pathlib import Path

DST = Path(r"tank-game-refactored")
MODELS = DST / "models"

def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()

def categorize(name: str):
    n = name.lower()
    if name.startswith('opponent_') or 'opponent' in n: return 'opponent-sparring'  # 蒸馏陪练对手
    if name.startswith('rule_') or 'koth' in n or n.startswith('teacher_'): return 'rule-anchor'
    if name.startswith('baseline_'): return 'baseline'
    if name.startswith('tg__') or n.startswith('bc_best') or n.startswith('bc_'): return 'bc-distill'
    if 'residual' in n: return 'residual-fusion'
    if 'cand' in n: return 'candidate'
    if 'puct' in n: return 'search-distill'
    if n.startswith('t_l7') or n.startswith('u0') or n.startswith('u1') or n.startswith('u2'): return 't_l7-series'
    if n.startswith('v5') or n.startswith('v8') or n.startswith('v9'): return 'v-series-legacy'
    if n.startswith('l3_') or n.startswith('pure_d'): return 'l3-scaling'
    if 'ab3f' in n: return 'ab3f-distill'
    if n.startswith('exploit') or n.startswith('assault') or n.startswith('sniper') or 'goodd' in n: return 'baseline-alt'
    if 'conformer' in n or 'cnn' in n or 'gmlp' in n: return 'architecture-probe'
    return 'other'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True, help='HF repo id, 例如 jvieuna/tank-game-models')
    ap.add_argument('--token', default=os.environ.get('HF_TOKEN'), help='HF token（默认读 env HF_TOKEN）')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--private', action='store_true')
    args = ap.parse_args()

    if not args.token and not args.dry_run:
        print('缺少 token：设置环境变量 HF_TOKEN 或用 --token 传入', file=sys.stderr)
        sys.exit(1)

    from huggingface_hub import HfApi, upload_file, create_repo

    files = sorted(p for p in MODELS.iterdir() if p.suffix == '.onnx')
    print(f'待上传 {len(files)} 个 ONNX，共 {sum(p.stat().st_size for p in files)/1048576:.1f} MB')

    manifest = []
    for p in files:
        h = sha256(p)
        manifest.append({
            'filename': p.name,
            'sha256': h,
            'sha12': h[:12],
            'bytes': p.stat().st_size,
            'category': categorize(p.name),
        })

    api = HfApi(token=args.token)
    if not args.dry_run:
        try:
            create_repo(args.repo, repo_type='model', private=args.private,
                        exist_ok=True, token=args.token)
            print(f'仓库就绪: {args.repo}')
        except Exception as e:
            print(f'仓库创建跳过（可能已存在）: {type(e).__name__} {e}')

    # 上传：先清单，再文件
    man_path = DST / 'migration' / 'models_manifest.json'
    man_path.write_text(json.dumps({
        'repo': args.repo,
        'count': len(manifest),
        'total_bytes': sum(m['bytes'] for m in manifest),
        'note': 'sha256 为文件真身校验；分类见 category 字段',
        'models': manifest,
    }, ensure_ascii=False, indent=2), encoding='utf-8')

    if args.dry_run:
        from collections import Counter
        print('分类分布:', dict(Counter(m['category'] for m in manifest)))
        print('清单已写:', man_path)
        return

    # README 给 HF 页面
    readme = DST / 'MODELS-README-HF.md'
    readme.write_text(f"""---
license: other
tags:
- reinforcement-learning
- tank-game
- opponent-pool
---

# TankGo 模型库

`tank-game` / `tank-game-refactored` 项目的 ONNX 模型集合。

- **opponent-sparring** — 从线上强手蒸馏的陪练对手（V12 对手集）
- **rule-anchor** — 规则族锚点（讲义用作对照基线，**不参选天梯**）
- **bc-distill** — 行为克隆蒸馏模型
- **residual-fusion** — 残差融合模型（历史上唯一过同分段涨分线的）
- **candidate** — 候选模型
- **search-distill** — 搜索蒸馏产物

## 完整性校验
`models_manifest.json` 里有每个文件的 sha256 与 sha12。

## 上下文
项目背景与结论见 GitHub: https://github.com/jvieuna/tank-game-refactored
""", encoding='utf-8')

    print('上传 README + 清单...')
    for f in [readme, man_path]:
        upload_file(path_or_fileobj=str(f), path_in_repo=f.name,
                    repo_id=args.repo, repo_type='model', token=args.token)

    ok = fail = 0
    t0 = time.time()
    for i, m in enumerate(manifest, 1):
        src = MODELS / m['filename']
        for attempt in range(3):
            try:
                upload_file(path_or_fileobj=str(src), path_in_repo=f"onnx/{m['filename']}",
                            repo_id=args.repo, repo_type='model', token=args.token)
                ok += 1
                break
            except Exception as e:
                if attempt == 2:
                    fail += 1
                    print(f'  FAIL {m["filename"]}: {type(e).__name__} {e}')
                else:
                    time.sleep(3)
        if i % 20 == 0:
            print(f'  {i}/{len(manifest)}  ({time.time()-t0:.0f}s)')

    print(json.dumps({'uploaded': ok, 'failed': fail, 'repo': args.repo,
                      'elapsed': round(time.time()-t0, 1)}, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
