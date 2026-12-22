"""V13-搬移2 · 迁移脚本公共库

被 parse_manifest.py / execute_migration.py / verify_migration.py / rewrite_sanitize.py 共用。
只放纯函数与常量；不含任何凭据值。

口径说明（全部来自三份只读清单）：
  - 清单A: migration/manifest-A-tank-game.md + migration/manifest-A-appendix-A.md
  - 清单B: migration/manifest-B-siblings.md
  - 清单C: migration/manifest-C-shared-and-privacy.md
"""
from __future__ import annotations

import hashlib
import os
import re

# ---------------------------------------------------------------- 路径常量

TANK_GAME = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ML_HOME = os.path.dirname(TANK_GAME)
SHARED = os.path.join(ML_HOME, "tank-game-shared")
SERVER = os.path.join(ML_HOME, "tank-game-server")
DST_ROOT = os.path.join(ML_HOME, "tank-game-refactored")

MIGRATION_DIR = os.path.join(TANK_GAME, "migration")
MANIFEST_A = os.path.join(MIGRATION_DIR, "manifest-A-tank-game.md")
MANIFEST_A_APPENDIX = os.path.join(MIGRATION_DIR, "manifest-A-appendix-A.md")
MANIFEST_B = os.path.join(MIGRATION_DIR, "manifest-B-siblings.md")
MANIFEST_C = os.path.join(MIGRATION_DIR, "manifest-C-shared-and-privacy.md")

PLAN_PATH = os.path.join(MIGRATION_DIR, "copy_plan.json")
EXEC_REPORT_PATH = os.path.join(MIGRATION_DIR, "exec_report.json")
REWRITE_REPORT_PATH = os.path.join(MIGRATION_DIR, "rewrite_report.json")
VERIFY_REPORT_PATH = os.path.join(MIGRATION_DIR, "verify_report.json")

# 目标目录内固定文件名
DST_MANIFEST_SHA = "MANIFEST.sha256"
DST_PRIVACY_AUDIT = "PRIVACY-AUDIT.md"

# ---------------------------------------------------------------- 档位

TIER_MUST = "必带"
TIER_OPT = "可选带"
TIER_SIB = "兄弟项目"
TIER_SHARED = "shared"

TIER_ORDER = {TIER_MUST: 0, TIER_OPT: 1, TIER_SIB: 2, TIER_SHARED: 3}

# ---------------------------------------------------------------- 通用工具


def sha12_of(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def sha256_of(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: str) -> str:
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def norm_rel(rel: str) -> str:
    """统一为 POSIX 相对路径，去掉前导 ./ 与多余分隔符。"""
    rel = rel.replace("\\", "/").strip()
    while rel.startswith("./"):
        rel = rel[2:]
    return rel.strip("/")


def safe_join(root: str, rel: str) -> str:
    """把 rel 拼到 root 下，并确保结果不逃出 root（防目录穿越）。"""
    rel = norm_rel(rel)
    target = os.path.normpath(os.path.join(root, rel))
    root_norm = os.path.normpath(root)
    if not (target == root_norm or target.startswith(root_norm + os.sep)):
        raise ValueError("path escapes root: %s" % rel)
    return target


# ---------------------------------------------------------------- 表格解析

CELL_RE = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*([0-9][0-9,\.]*)\s*\|\s*`([0-9a-f]{8,64})`\s*\|?\s*$")


def split_row(line: str):
    """把 markdown 表格行拆成单元格（不含首尾空壳）。"""
    s = line.strip()
    if not s.startswith("|"):
        return None
    parts = s.split("|")
    # parts[0] == '' ; parts[-1] 可能是 '' 或 '---'
    cells = [c.strip() for c in parts[1:]]
    if cells and cells[-1] == "":
        cells = cells[:-1]
    return cells


def parse_bytes(cell: str):
    c = cell.replace(",", "").replace(" ", "")
    if not c or not re.fullmatch(r"[0-9]+", c):
        return None
    return int(c)


def iter_table_rows(text: str):
    """产出 (lineno, cells)，只取以 | 开头的行。"""
    for i, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("|"):
            yield i, split_row(line)


def parse_path_bytes_sha(line: str):
    """解析 `路径` | 字节 | `sha12` 形态的行；失败返回 (None, reason)。

    reason 语义：
      'not_a_table_row'  —— 行不是表格行（调用方通常已过滤）
      'summary_row'      —— 「… 共 N 项」汇总行，正常跳过
      'not_backticked'   —— 首列不是反引号路径（非条目行：表头 / 聚合表）
      'path_not_backticked' —— 首列反引号但格式不对
      'bytes_not_int' / 'sha_not_hex' —— 形似条目但字段解析失败（真·解析失败）
    """
    cells = split_row(line)
    if cells is None or len(cells) < 3:
        return None, "not_a_table_row"
    first = cells[0]
    if not first.startswith("`"):
        if "共" in first and "项" in first:
            return None, "summary_row"
        return None, "not_backticked"
    if not first.endswith("`") or len(first) < 3:
        return None, "path_not_backticked"
    rel = first[1:-1].strip()
    if not rel:
        return None, "path_not_backticked"
    if "…" in rel:
        return None, "summary_row"
    nb = parse_bytes(cells[1])
    if nb is None:
        return None, "bytes_not_int"
    m = re.fullmatch(r"`([0-9a-f]{8,64})`", cells[2].strip())
    if not m:
        return None, "sha_not_hex"
    return {"rel_path": norm_rel(rel), "bytes": nb, "sha12": m.group(1)[:12]}, None


# ---------------------------------------------------------------- 映射规则
#
# 扁平化映射（任务书阶段1 明列）：
#   outputs/*.onnx 与 work/**/outputs/*.onnx  -> models/<规范名>.onnx
#   work/v11_*/, work/v12_*/ 的脚本与 JSON    -> work/<原目录名>/...
#   facts/*.md                               -> facts/
#   reports/**                               -> reports/
#   shared/research/*.md                     -> research/
#   docs/**                                  -> docs/
#   其余保持相对路径

DATE_DIR_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")
RUN_DIR_RE = re.compile(r"^runs?$|^run\d+$")


def canonical_model_name(rel: str, sha12: str, name_map: dict) -> str:
    """ONNX 规范名：优先用清单A §1.j 登记的建议规范名，否则按 §3c 生成 candidate_<sha12>。"""
    if rel in name_map:
        base = name_map[rel]
    else:
        base = "candidate_%s" % sha12
    if base.endswith(".onnx"):
        base = base[:-5]
    return base


def map_rel_path(rel: str, name_map: dict, sha12: str = "") -> str:
    """把源相对路径映射为目标相对路径（不含任何 IO）。"""
    rel = norm_rel(rel)
    parts = rel.split("/")
    fname = parts[-1]

    # 1) outputs/*.onnx 与 work/**/outputs/*.onnx -> models/<规范名>.onnx
    if fname.endswith(".onnx"):
        if rel.startswith("outputs/") or (rel.startswith("work/") and "/outputs/" in rel):
            return "models/%s.onnx" % canonical_model_name(rel, sha12, name_map)

    # 2) work/v11_*/ , work/v12_*/ 的脚本与 JSON -> work/<原目录名>/...
    if rel.startswith("work/v11_") or rel.startswith("work/v12_"):
        out = ["work", parts[1]] + parts[2:]
        # 去掉日期目录与 run 后缀
        out = [p for p in out if not DATE_DIR_RE.match(p)]
        while out and RUN_DIR_RE.match(out[-1]):
            out.pop()
        return "/".join(out)

    # 3) facts/ -> facts/
    if rel.startswith("facts/"):
        return rel

    # 4) reports/** -> reports/
    if rel.startswith("reports/"):
        return rel

    # 5) shared/research -> research/  (调用方会把 src_root 换掉)
    if rel.startswith("shared/research/"):
        return "research/" + "/".join(parts[2:])

    # 6) docs/** -> docs/
    if rel.startswith("docs/"):
        return rel

    # 7) 其余保持相对路径
    return rel


def write_json(path: str, obj) -> None:
    import json
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=False)
        f.write("\n")
