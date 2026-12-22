#!/usr/bin/env python3
"""V12Ln1-1 ONNX compliance gate for all 7 target models.

G1 + G2 copied verbatim from work/distill_ab3f/scripts/gate.py (including the
exact pass criterion at line 92: `ws < 1e-4 and mm == 0`, tolerance 1e-4).
Each model's own bc_best_ckpt.pt is used as the torch parity source.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SC = HERE.parent
ROOT = SC.parents[1]
sys.path.insert(0, str(ROOT / "train" / "src"))

import onnx  # noqa: E402
import onnxruntime as ort  # noqa: E402
import torch  # noqa: E402

from tankgo_rl.models.networks import build_model_from_config  # noqa: E402
from tankgo_rl.models.onnx_io import validate_onnx_file  # noqa: E402
from tankgo_rl.config import ModelConfig  # noqa: E402


def struct_obs(batch, seed):
    rng = np.random.default_rng(seed)
    x = np.zeros((batch, 22, 15, 15), np.float32)
    for b in range(batch):
        sx, sy = rng.integers(0, 15, 2); ex, ey = rng.integers(0, 15, 2)
        cls = 0.5 if b % 2 else 1.0
        x[b, 13, 0, 0] = cls
        x[b, 1, sy, sx] = 1.0 if cls == 1.0 else 0.5
        x[b, 2, 7, 0] = 0.5; x[b, 3, ey, ex] = 0.5
        x[b, 7, 7, 0] = 1.0; x[b, 8, 7, 14] = 1.0; x[b, 17, ey, ex] = 1.0
    return x


def g1(onnx_path: Path):
    meta = validate_onnx_file(str(onnx_path))
    m = onnx.load(str(onnx_path))
    ops = {n.op_type for n in m.graph.node}
    forb = sorted({"Loop", "Scan", "If"} & ops)
    sz = onnx_path.stat().st_size / 1024 / 1024
    i0 = m.graph.input[0]; o0 = m.graph.output[0]
    ind = [d.dim_value or d.dim_param for d in i0.type.tensor_type.shape.dim]
    outd = [d.dim_value or d.dim_param for d in o0.type.tensor_type.shape.dim]
    ok = (not forb) and sz < 10 and meta.get("valid", True) and meta.get("opset") == 17
    return {"pass": bool(ok), "valid": meta.get("valid"), "opset": m.opset_import[0].version,
            "input": ind, "output": outd, "nodes": len(m.graph.node),
            "size_mb": round(sz, 3), "forbidden_ops": forb,
            "sha256": hashlib.sha256(onnx_path.read_bytes()).hexdigest()}


def load_model(ckpt_path: Path):
    ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    cfg = ck["config"]
    model = build_model_from_config(ModelConfig(
        mode="grid_v3", num_actions=7, arch="cnn",
        conv_channels=cfg["hidden_channels"], num_res_blocks=cfg["num_res_blocks"],
        proj_channels=cfg["proj_channels"], hidden_dim=cfg["hidden_dim"], opset=17))
    model.load_state_dict(ck["state_dict"], strict=True)
    model.eval()
    return model


def g2(onnx_path: Path, ckpt_path: Path):
    model = load_model(ckpt_path)
    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    iname = sess.get_inputs()[0].name
    ws, wr, mm, tot = 0.0, 0.0, 0, 0
    with torch.no_grad():
        for batch, seed in ((1, 1), (2, 2), (3, 3), (8, 4), (16, 5)):
            for kind, x in (("struct", struct_obs(batch, seed)),
                            ("rand", np.random.default_rng(seed+100).random((batch,22,15,15)).astype(np.float32))):
                t = model.forward_logits(torch.from_numpy(x)).numpy()
                o = sess.run(None, {iname: x})[0]
                d = float(np.abs(t - o).max())
                tot += batch; mm += int((t.argmax(-1) != o.argmax(-1)).sum())
                if kind == "struct": ws = max(ws, d)
                else: wr = max(wr, d)
    ok = bool(ws < 1e-4 and mm == 0)
    return {"pass": ok, "structured_max_abs_diff": ws,
            "uniform_random_max_abs_diff": wr, "argmax_mismatches": mm,
            "argmax_total": tot, "tolerance": 1e-4}


def main():
    funnel = json.loads((SC / "funnel_report.json").read_text(encoding="utf-8"))
    models_dir = SC / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    out = {"source_gate": "work/distill_ab3f/scripts/gate.py:92 (ws<1e-4 and mm==0, tol=1e-4)",
           "models": {}}
    all_pass = True
    for t in funnel["targets"]:
        sha12 = t["sha12"]
        rdir = SC / "runs" / sha12
        src = rdir / "bc_best.onnx"
        ckpt = rdir / "bc_best_ckpt.pt"
        dst = models_dir / f"opponent_{sha12}_bc.onnx"
        if not src.is_file():
            out["models"][sha12] = {"error": "missing onnx"}
            all_pass = False
            continue
        dst.write_bytes(src.read_bytes())
        g1r = g1(dst)
        g2r = g2(dst, ckpt)
        res = {"G1": g1r, "G2": g2r, "all_pass": bool(g1r["pass"] and g2r["pass"]),
               "model_path": str(dst), "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()}
        out["models"][sha12] = res
        all_pass &= res["all_pass"]
        print(f"[gate] {sha12} G1={g1r['pass']} G2={g2r['pass']} "
              f"ws={g2r['structured_max_abs_diff']:.3e} wr={g2r['uniform_random_max_abs_diff']:.3e} "
              f"mm={g2r['argmax_mismatches']} size={g1r['size_mb']}MB "
              f"sha256={res['sha256']}", flush=True)
    out["all_pass"] = bool(all_pass)
    (SC / "meta" / "gate_report.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("G1+G2 ALL PASS" if all_pass else "GATE FAILED")
    sys.exit(0 if all_pass else 1)


if __name__ == "__main__":
    main()
