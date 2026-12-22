#!/usr/bin/env python3
"""
tank-game → tank-game-refactored 批量搬迁脚本
幂等可重跑。不删除源文件，只在新目录建副本。
"""
import os, re, json, shutil, hashlib, time, sys
from pathlib import Path

SRC = Path(r"tank-game")
DST = Path(r"tank-game-refactored")
SHARED = Path(r"tank-game-shared")

# ---------- 脱敏规则 ----------
SANITIZE = [
    (re.compile(r'[Dd]:[/\\]fs[/\\]workspace[/\\]projects[/\\]ml_homework[/\\]tank-game[/\\]'), ''),
    (re.compile(r'[Dd]:[/\\]fs[/\\]workspace[/\\]projects[/\\]ml_homework[/\\]'), ''),
    (re.compile(r'[Dd]:[/\\]fs[/\\]home[/\\][^/\\\s"\']+[/\\]'), '<HOME>/'),
    (re.compile(r'[Cc]:[/\\]Users[/\\][^/\\\s"\']+[/\\]'), '<HOME>/'),
    (re.compile(r'\b(?:bupt|api)\.ibyteai\.com\b'), '<SERVER>'),
    (re.compile(r'\b39\.106\.67\.154\b'), '<SERVER_IP>'),
    (re.compile(r'team-[0-9a-f]{12}'), 'team-<REDACTED>'),
    (re.compile(r'acct-[0-9A-Za-z]{2}'), 'acct-<ID>'),
]
# 文本文件才脱敏
TEXT_EXT = {'.md','.py','.txt','.json','.jsonl','.yaml','.yml','.sh','.cfg','.ini','.toml','.html','.css','.js',''}
# 绝不带
NEVER_DIR = {'__pycache__','.git','.pytest_cache','venv','.venv','node_modules',
             'kanban_online_teacher_rules_scratch','kanban_online_v4_scratch',
             'kanban_online_v5_scratch','kanban_online_v6_scratch','kanban_online_v8_scratch',
             'kanban_v10ln4a_scratch','kanban_v10ln4b_scratch','kanban_v10ln4c_scratch',
             'kanban_v12ln1_scratch'}
NEVER_FILE_EXT = {'.pyc','.gz','.npz','.npy','.pt','.pth','.ckpt','.onnx.tmp'}
NEVER_TOP = {'data','train','.pms.yml','archive','kanban_online_teacher_rules_scratch'}
NEVER_FILE_NAMES = {'monitor/.secret.json','RESOURCES.md'}
# 任何 kanban_*_scratch 目录（训练观测数据，可重建，体积巨大）
SCRATCH_PREFIX = 'kanban_'

# ---------- 分类规则 ----------
def classify(rel: Path, src_p: Path):
    """返回 (动作, 目标相对路径) ; 动作 in copy/rename/skip"""
    parts = rel.parts
    top = parts[0]
    name = rel.name

    if top in NEVER_TOP or name in NEVER_FILE_NAMES:
        return ('skip', None)
    if top.startswith(SCRATCH_PREFIX) and top.endswith('_scratch'):
        return ('skip', None)
    if top.startswith('scratch_'):
        return ('skip', None)
    if any(p.startswith(SCRATCH_PREFIX) and p.endswith('_scratch') for p in parts):
        return ('skip', None)
    if any(p.startswith('scratch_') for p in parts):
        return ('skip', None)
    if any(p in NEVER_DIR for p in parts):
        return ('skip', None)
    ext = rel.suffix.lower()
    if ext in NEVER_FILE_EXT:
        return ('skip', None)

    # 模型：outputs/**/*.onnx 与 work/**/outputs/*.onnx → models/<name>__<sha12>.onnx
    # （扁平化会撞名：源里 t_L7_ctrl/u040.onnx 与 t_L7_teacher/u040.onnx 是不同模型）
    if ext == '.onnx':
        # 源里有文件名本身就是完整 Windows 路径的垃圾文件（: 与 \ 混排），不可用
        if ':' in name or '\\' in name or '/' in name:
            return ('skip', None)
        s = sha12(src_p)
        stem, e = name[:-5], '.onnx'
        return ('copy', Path('models') / f'{stem}__{s}{e}')

    # 文档层
    if top == 'facts':   return ('copy', Path('facts') / name)
    if top == 'atoms':   return ('copy', Path('atoms') / name)
    if top == 'reports': return ('copy', Path('reports') / name)
    if top == 'issues':  return ('copy', Path('issues') / name)
    if top == 'docs':    return ('copy', Path('docs') / rel.relative_to(top))
    if top in ('STATUS.md','CONVENTIONS.md','MEETING-NOTES.md','DEVLOG.md','HYPOTHESES.md',
               'SCOREBOARD.md','MODELS.md','GAME-RULES.md','RESEARCH.md','PLAN.md','timeline.md','sessions.md'):
        return ('copy', Path(name))

    # work/：按子线保留，但剔除重产物
    if top == 'work':
        if 'replays' in parts or 'ring65' in parts:
            return ('skip', None)
        sub = parts[1] if len(parts) > 1 else '_root'
        return ('copy', Path('work') / sub / Path(*parts[2:]))

    # 其余普通文件
    return ('copy', rel)

def sha12(p: Path):
    h = hashlib.sha256()
    with open(p,'rb') as f:
        for chunk in iter(lambda: f.read(1<<20), b''):
            h.update(chunk)
    return h.hexdigest()[:12]

def _write_file(src_p: Path, dst_p: Path, sanitize_log):
    """文本文件走脱敏；非文本直接 copy2。"""
    if src_p.suffix.lower() in TEXT_EXT:
        try:
            t = src_p.read_text(encoding='utf-8')
            t2, hits = sanitize_text(t)
            dst_p.write_text(t2, encoding='utf-8')
            for pat, n in hits:
                sanitize_log.append({'file': dst_p.name, 'rule': pat, 'count': n})
            return
        except (UnicodeDecodeError, OSError):
            pass
    shutil.copy2(src_p, dst_p)


def sanitize_text(t: str):
    hits = []
    for rx, rep in SANITIZE:
        n = len(rx.findall(t))
        if n:
            t = rx.sub(rep, t)
            hits.append((rx.pattern[:40], n))
    return t, hits

def main():
    t0 = time.time()
    DST.mkdir(parents=True, exist_ok=True)
    plan, skipped, sanitize_log = [], [], []
    dup_count = 0

    for root, dirs, files in os.walk(SRC):
        dirs[:] = sorted(d for d in dirs if d not in NEVER_DIR)
        for f in sorted(files):
            src_p = Path(root)/f
            rel = src_p.relative_to(SRC)
            action, target = classify(rel, src_p)
            if action == 'skip':
                skipped.append(str(rel).replace('\\','/'))
                continue
            plan.append((src_p, rel, target))

    # 执行
    seen_sha = {}
    copied = failed = 0
    for src_p, rel, target in plan:
        dst_p = DST / target
        try:
            dst_p.parent.mkdir(parents=True, exist_ok=True)
            if dst_p.exists():
                # 同名：sha 相同→跳过；不同→加后缀保留两份
                if sha12(dst_p) == sha12(src_p):
                    dup_count += 1
                    continue
                alt = dst_p.with_name(dst_p.stem + '__dup' + dst_p.suffix)
                _write_file(src_p, alt, sanitize_log)
                copied += 1
                continue
            _write_file(src_p, dst_p, sanitize_log)
            copied += 1
        except Exception as e:
            failed += 1
            print(f'  FAIL {rel}: {type(e).__name__} {e}')

    # shared 的 research（可复用调研事实）
    shared_copied = 0
    sh_res = SHARED/'research'
    if sh_res.exists():
        for f in sorted(sh_res.glob('*.md')):
            dst_p = DST/'research'/f.name
            dst_p.parent.mkdir(parents=True, exist_ok=True)
            if not dst_p.exists():
                t = f.read_text(encoding='utf-8')
                t2, hits = sanitize_text(t)
                dst_p.write_text(t2, encoding='utf-8')
                for pat,n in hits:
                    sanitize_log.append({'file': f'shared/research/{f.name}', 'rule': pat, 'count': n})
                shared_copied += 1

    elapsed = time.time()-t0
    total_bytes = 0; maxf = ('', 0)
    for r,_,fs in os.walk(DST):
        for f in fs:
            try:
                sz = os.path.getsize(os.path.join(r,f))
                total_bytes += sz
                if sz > maxf[1]: maxf = (os.path.relpath(os.path.join(r,f), DST), sz)
            except: pass

    rep = {
        'src': str(SRC), 'dst': str(DST),
        'copied': copied, 'failed': failed, 'skipped': len(skipped),
        'dup_same_sha': dup_count, 'shared_copied': shared_copied,
        'elapsed_sec': round(elapsed,1),
        'total_files': sum(len(f) for _,_,f in os.walk(DST)),
        'total_mb': round(total_bytes/1048576,2),
        'largest_file': {'path': maxf[0], 'mb': round(maxf[1]/1048576,2)},
        'skipped_examples': skipped[:40],
        'sanitize_ops': len(sanitize_log),
    }
    (DST/'migration').mkdir(exist_ok=True)
    (DST/'migration'/'exec_report.json').write_text(json.dumps(rep,ensure_ascii=False,indent=2), encoding='utf-8')
    (DST/'migration'/'sanitize_log.json').write_text(json.dumps(sanitize_log,ensure_ascii=False,indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in rep.items() if k!='skipped_examples'}, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
