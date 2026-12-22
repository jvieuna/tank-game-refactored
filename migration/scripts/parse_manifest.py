#!/usr/bin/env python3
"""V13-搬移2 · parse_manifest.py

解析三份只读清单 -> 统一复制计划 JSON（migration/copy_plan.json）。

口径：
  必带    = 清单A 主表 §1 表格行 + 清单A 附录A 全部表格行
  可选带  = 清单A 主表 §2 表格行
  兄弟项目 = 清单B §2 中「推荐 / 可选」的 ONNX + §3 中建议搬的事实文件
  shared   = 清单C §1 research 6 个 + §1.3 COLLABORATION + §1.4 intelligence 3 个
             + §1.6 README + MEETING + §2 server PROTOCOL/run_inbox.sh/ladder_full.py
             + §3.3.4 干净项 issues/README.md, issues/BL-07-research-task.md
  skip     = 清单C 表 4（A 档禁入）中的全部路径 —— 一律不复制

幂等：重复运行覆盖 copy_plan.json，结果确定。
"""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (  # noqa: E402
    MANIFEST_A, MANIFEST_A_APPENDIX, MANIFEST_B, MANIFEST_C,
    ML_HOME, PLAN_PATH, SHARED, SERVER, TANK_GAME,
    TIER_MUST, TIER_OPT, TIER_SHARED, TIER_SIB,
    norm_rel, parse_path_bytes_sha, read_text, write_json,
)

# ------------------------------------------------------------------ 清单 A

SEC_RE = re.compile(r"^##\s+(\d+)[.]?\s+·?\s*(.*)$")
GROUP_RE = re.compile(r"^###\s+(\S+)\s+·\s+(.*)$")


def parse_manifest_a():
    """返回 (must_items, opt_items, name_map, notes)。

    must_items / opt_items: [{rel_path, bytes, sha12, group, manifest_line}]
    name_map: {rel_path: 建议规范名}（来自清单A §1.j 表）
    """
    notes = []
    must, opt = [], []
    name_map = {}

    # ---- §1.j 规范名对照表：两列表头 | 本地路径 | sha12 | 建议规范名 | ... |
    text_a = read_text(MANIFEST_A)
    lines_a = text_a.splitlines()
    in_name_table = False
    for i, line in enumerate(lines_a, 1):
        if line.startswith("### 1.j"):
            in_name_table = True
            continue
        if in_name_table and line.startswith("## "):
            in_name_table = False
        if in_name_table:
            if "建议规范名" in line and line.lstrip().startswith("|"):
                continue
            cells = [c.strip() for c in line.split("|")[1:-1]] if line.lstrip().startswith("|") else None
            if not cells or len(cells) < 3:
                continue
            src = cells[0].strip("`").strip()
            name = cells[2].strip("`").strip()
            if not src or not name or name == "—":
                continue
            if not src.endswith(".onnx"):
                continue
            name_map[norm_rel(src)] = name

    # ---- 主表：按 §1（必带）/ §2（可选带）分段抓表格行
    def scan_sections(text, tag):
        out = []
        section = None
        group = None
        for i, line in enumerate(text.splitlines(), 1):
            m = SEC_RE.match(line)
            if m:
                section = m.group(1)
                continue
            m = GROUP_RE.match(line)
            if m:
                group = m.group(1)
                continue
            if section != tag:
                continue
            if not line.lstrip().startswith("|"):
                continue
            item, reason = parse_path_bytes_sha(line)
            if item is None:
                if reason not in ("summary_row", "not_backticked"):
                    notes.append({"stage": "manifestA", "line": i, "reason": reason,
                                  "raw_head": line.strip()[:120]})
                continue
            item["group"] = group
            item["manifest_line"] = i
            item["src"] = "manifestA"
            out.append(item)
        return out

    must = scan_sections(text_a, "1")
    opt = scan_sections(text_a, "2")

    # ---- 附录A：全部表格行都是必带
    text_app = read_text(MANIFEST_A_APPENDIX)
    group = None
    for i, line in enumerate(text_app.splitlines(), 1):
        m = GROUP_RE.match(line)
        if m:
            group = m.group(1)
            continue
        if not line.lstrip().startswith("|"):
            continue
        item, reason = parse_path_bytes_sha(line)
        if item is None:
            if reason not in ("summary_row", "not_backticked"):
                notes.append({"stage": "manifestA_appendix", "line": i, "reason": reason,
                              "raw_head": line.strip()[:120]})
            continue
        item["group"] = group
        item["manifest_line"] = i
        item["src"] = "manifestA_appendix"
        must.append(item)

    # ---- 附录行数对账（附录声明的 "共 N 项" 行）
    for i, line in enumerate(lines_a, 1):
        m = re.search(r"…\s*共\s*(\d+)\s*项", line)
        if m:
            pass  # 声明值，仅用于人读；脚本按实际行解析

    return must, opt, name_map, notes


# ------------------------------------------------------------------ 清单 B

B_MODEL_HEADER = ("路径（兄弟项目内，相对路径）", "大小 B", "sha256 前12")
B_FACT_HEADER = ("路径", "大小", "sha256 前12")

SIB_PROJECTS = {
    "tank-game-codex": os.path.join(ML_HOME, "tank-game-codex"),
    "tank-game-yolo": os.path.join(ML_HOME, "tank-game-yolo"),
    "tank-game-yolo2": os.path.join(ML_HOME, "tank-game-yolo2"),
    "tank-game-yolo3": os.path.join(ML_HOME, "tank-game-yolo3"),
}


def parse_manifest_b():
    """兄弟项目：清单B §2 的 ONNX（推荐/可选）+ §3 的事实文件。

    返回 (items, notes)。item 形如
      {src_root, rel_path, bytes, sha12, tier, action, target_rel, canon_name, note}
    """
    notes = []
    items = []
    text = read_text(MANIFEST_B)
    lines = text.splitlines()

    current_project = None
    in_model_section = False
    in_fact_section = False

    # 事实文件里「建议搬」的判定：清单B §0 说「其中建议搬 17 份」；
    # §3 表中与 tank-game 重复=否 且 不是 SCOREBOARD/STATUS/RESEARCH 三份的，均为建议搬。
    NOT_MOVE_FACTS = {
        "tank-game-codex/SCOREBOARD.md",
        "tank-game-codex/STATUS.md",
        "tank-game-codex/RESEARCH.md",
    }

    for i, line in enumerate(lines, 1):
        # 项目小节标题：#### tank-game-codex — ...
        if line.startswith("#### "):
            head = line[5:].strip()
            proj = head.split()[0].split("—")[0].strip()
            current_project = proj if proj in SIB_PROJECTS else None
            in_model_section = "可复用模型 ONNX" in head
            in_fact_section = False
            continue
        if line.startswith("## "):
            head = line[3:].strip()
            in_model_section = head.startswith("2.") and "可复用模型 ONNX" in head
            in_fact_section = head.startswith("3.")
            current_project = None
            continue
        if line.startswith("### "):
            head = line[4:].strip()
            in_model_section = "可复用模型 ONNX" in head
            in_fact_section = "可复用事实" in head
            current_project = None
            continue

        if not line.lstrip().startswith("|"):
            continue

        cells = [c.strip() for c in line.split("|")[1:-1]]
        if not cells:
            continue
        if cells[0].startswith("路径（兄弟项目内"):
            continue
        if cells[0].startswith("---"):
            continue

        # §2 模型表：| 路径 | 大小 B | sha256 前12 | 与 tank-game 重复? | 建议规范名 | 建议 | 依据 |
        if in_model_section and len(cells) >= 6:
            rel = cells[0].strip("`").strip()
            if not rel.endswith(".onnx"):
                continue
            try:
                nb = int(cells[1].replace(",", ""))
            except ValueError:
                notes.append({"stage": "manifestB_model", "line": i, "reason": "bytes_not_int"})
                continue
            m = re.fullmatch(r"`([0-9a-f]{8,64})`", cells[2].strip())
            if not m:
                notes.append({"stage": "manifestB_model", "line": i, "reason": "sha_not_hex"})
                continue
            dup = cells[3].strip()
            canon = cells[4].strip("`").strip()
            advice = cells[5].strip()
            if not current_project:
                notes.append({"stage": "manifestB_model", "line": i, "reason": "no_project_context"})
                continue
            if dup != "否":
                continue
            if advice not in ("推荐", "可选"):
                continue  # 不搬
            if canon == "—":
                notes.append({"stage": "manifestB_model", "line": i, "reason": "no_canonical_name"})
                continue
            items.append({
                "src_root": SIB_PROJECTS[current_project],
                "src_root_name": current_project,
                "rel_path": norm_rel(rel),
                "bytes": nb,
                "sha12": m.group(1)[:12],
                "tier": TIER_SIB,
                "action": "copy",
                "target_rel": "models/%s.onnx" % canon,
                "canon_name": canon,
                "manifest_line": i,
                "src": "manifestB_model",
            })
            continue

        # §3 事实表：| 路径 | 大小 | sha256 前12 | 与 tank-game 重复? | 一句话摘要 |
        if in_fact_section and len(cells) >= 4:
            rel = cells[0].strip("`").strip()
            if "/" not in rel:
                continue
            m = re.fullmatch(r"`([0-9a-f]{8,64})`", cells[2].strip())
            if not m:
                continue
            dup = cells[3].strip()
            if not dup.startswith("否"):
                continue
            if rel in NOT_MOVE_FACTS:
                continue
            proj, _, sub = rel.partition("/")
            if proj not in SIB_PROJECTS:
                continue
            try:
                nb = int(cells[1].replace(",", ""))
            except ValueError:
                notes.append({"stage": "manifestB_fact", "line": i, "reason": "bytes_not_int"})
                continue
            # 目标：facts/ 下按原相对路径；inventory/ 三件套进 docs/
            if sub.startswith("inventory/"):
                target = "docs/" + sub
            elif sub.startswith("outbox/"):
                target = "facts/" + sub[len("outbox/"):]
            else:
                target = "facts/" + sub
            items.append({
                "src_root": SIB_PROJECTS[proj],
                "src_root_name": proj,
                "rel_path": norm_rel(sub),
                "bytes": nb,
                "sha12": m.group(1)[:12],
                "tier": TIER_SIB,
                "action": "copy",
                "target_rel": target,
                "manifest_line": i,
                "src": "manifestB_fact",
            })
            continue

    return items, notes


# ------------------------------------------------------------------ 清单 C

SHARED_RESEARCH = [
    ("00-SYNTHESIS.md", 4524, "b35690eccbe4"),
    ("01-academic-methods.md", 47800, "ca51e119f8f0"),
    ("02-oss-practices.md", 24930, "84a84dbf6f72"),
    ("03-diagnosis-frameworks.md", 22277, "91e01f28634a"),
    ("04-paradigm-bottlenecks.md", 23631, "1eb70a1c95ff"),
    ("05-克制环综合与下一步方向.md", 17716, "97a79378323f"),
]

SHARED_OTHER = [
    # (src_root, rel_path, target_rel, bytes, sha12)
    (SHARED, "COLLABORATION-CONVENTIONS.md", "docs/COLLABORATION-CONVENTIONS.md", 14707, "d04f36346ad2"),
    (SHARED, "intelligence/README.md", "docs/intelligence/README.md", 4251, "bcdb64ba3250"),
    (SHARED, "intelligence/HOWTO-fetch-replays.md", "docs/intelligence/HOWTO-fetch-replays.md", 5874, "5374c4a1673e"),
    (SHARED, "intelligence/teacher_match_scraper.py", "docs/intelligence/teacher_match_scraper.py", 16534, "21b970dbf9bf"),
    (SHARED, "README.md", "docs/shared-README.md", 2383, "e69d21ba3a7a"),
    (SHARED, "MEETING-2026-12-21.md", "docs/MEETING-2026-12-21.md", 3412, "ad010f4918a9"),
    (SHARED, "issues/README.md", "issues/README.md", 0, ""),
    (SHARED, "issues/BL-07-research-task.md", "issues/BL-07-research-task.md", 0, ""),
    (SERVER, "PROTOCOL.md", "docs/PROTOCOL.md", 4498, "ed7ea556f006"),
    (SERVER, "run_inbox.sh", "docs/run_inbox.sh", 1610, "cd6ebb8a2199"),
    (SERVER, "ladder_full.py", "work/v11_eval_panel/scripts/ladder_full.py", 8352, "8ca6582d4394"),
]


def parse_manifest_c():
    """shared 带入项 + A 档禁入路径集合。

    禁入清单来源：清单C §3.2.1/§3.2.2/§3.2.3 的表格（路径列）。
    额外：清单A §4.2 的黑名单（183 个）—— 交集里若落在必带/可选带，须改写而非直接禁入；
    这里只把「绝对不进 public」的结构性禁入与清单C §3.2 的 A 档纳入 skip。
    """
    notes = []
    items = []

    for name, nb, sha in SHARED_RESEARCH:
        items.append({
            "src_root": SHARED,
            "src_root_name": "tank-game-shared",
            "rel_path": "research/" + name,
            "bytes": nb,
            "sha12": sha,
            "tier": TIER_SHARED,
            "action": "copy",
            "target_rel": "research/" + name,
            "manifest_line": None,
            "src": "manifestC_research",
        })

    for src_root, rel, target, nb, sha in SHARED_OTHER:
        items.append({
            "src_root": src_root,
            "src_root_name": os.path.basename(src_root),
            "rel_path": norm_rel(rel),
            "bytes": nb,
            "sha12": sha,
            "tier": TIER_SHARED,
            "action": "copy",
            "target_rel": norm_rel(target),
            "manifest_line": None,
            "src": "manifestC_other",
        })

    return items, notes


def collect_forbidden_from_manifest_c():
    """从清单C §3.2 抓 A 档禁入路径（相对 tank-game / shared / server 各自根）。"""
    text = read_text(MANIFEST_C)
    lines = text.splitlines()
    forbidden = {"tank-game": set(), "tank-game-shared": set(), "tank-game-server": set()}
    section = None
    for line in lines:
        if line.startswith("#### 3.2.1"):
            section = "tank-game"
            continue
        if line.startswith("#### 3.2.2"):
            section = "tank-game-shared"
            continue
        if line.startswith("#### 3.2.3"):
            section = "tank-game-server"
            continue
        if line.startswith("####") or line.startswith("###"):
            if section and not line.startswith("#### 3.2."):
                section = None
            continue
        if not section:
            continue
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.split("|")[1:-1]]
        if not cells:
            continue
        p = cells[0].strip("`").strip()
        if not p or p.startswith("---") or "命中类型" in p:
            continue
        forbidden[section].add(norm_rel(p))
    return forbidden


# ------------------------------------------------------------------ 主流程


def main():
    notes = []

    must, opt, name_map, n1 = parse_manifest_a()
    notes += n1
    sib_items, n2 = parse_manifest_b()
    notes += n2
    shared_items, n3 = parse_manifest_c()
    notes += n3

    forbidden = collect_forbidden_from_manifest_c()
    forbidden_tg = forbidden["tank-game"]
    forbidden_sh = forbidden["tank-game-shared"]
    forbidden_sv = forbidden["tank-game-server"]

    items = []
    skipped = []

    def add(it, tier):
        it["tier"] = tier
        items.append(it)

    # --- 必带 ---
    for it in must:
        rel = it["rel_path"]
        if rel in forbidden_tg:
            skipped.append({"rel_path": rel, "tier": TIER_MUST, "reason": "A档禁入(清单C表4)",
                            "manifest_line": it.get("manifest_line")})
            continue
        add(dict(it, src_root=TANK_GAME, src_root_name="tank-game", target_rel=None), TIER_MUST)

    # --- 可选带 ---
    for it in opt:
        rel = it["rel_path"]
        if rel in forbidden_tg:
            skipped.append({"rel_path": rel, "tier": TIER_OPT, "reason": "A档禁入(清单C表4)",
                            "manifest_line": it.get("manifest_line")})
            continue
        add(dict(it, src_root=TANK_GAME, src_root_name="tank-game", target_rel=None), TIER_OPT)

    # --- 兄弟项目 ---
    for it in sib_items:
        add(dict(it), TIER_SIB)

    # --- shared ---
    for it in shared_items:
        root_name = it["src_root_name"]
        if root_name == "tank-game-shared" and it["rel_path"] in forbidden_sh:
            skipped.append({"rel_path": it["rel_path"], "tier": TIER_SHARED,
                            "reason": "A档禁入(清单C表4)", "manifest_line": None})
            continue
        if root_name == "tank-game-server" and it["rel_path"] in forbidden_sv:
            skipped.append({"rel_path": it["rel_path"], "tier": TIER_SHARED,
                            "reason": "A档禁入(清单C表4)", "manifest_line": None})
            continue
        add(dict(it), TIER_SHARED)

    # --- 映射目标路径 ---
    from common import map_rel_path
    for it in items:
        if it.get("target_rel"):
            continue
        it["target_rel"] = map_rel_path(it["rel_path"], name_map, it["sha12"])

    plan = {
        "src_root": TANK_GAME,
        "dst_root": os.path.join(ML_HOME, "tank-game-refactored"),
        "generated_by": "migration/scripts/parse_manifest.py",
        "tier_counts": {
            TIER_MUST: sum(1 for i in items if i["tier"] == TIER_MUST),
            TIER_OPT: sum(1 for i in items if i["tier"] == TIER_OPT),
            TIER_SIB: sum(1 for i in items if i["tier"] == TIER_SIB),
            TIER_SHARED: sum(1 for i in items if i["tier"] == TIER_SHARED),
        },
        "skipped_count": len(skipped),
        "parse_failure_count": len(notes),
        "items": items,
        "skipped": skipped,
        "notes": notes,
    }
    write_json(PLAN_PATH, plan)

    print("== copy plan ==")
    print("items        :", len(items))
    for t, c in plan["tier_counts"].items():
        print("  %-8s: %d" % (t, c))
    print("skipped      :", len(skipped))
    print("parse failed :", len(notes))
    if notes[:5]:
        for n in notes[:5]:
            print("  note:", n)
    print("plan ->", PLAN_PATH)


if __name__ == "__main__":
    main()
