#!/usr/bin/env python3
"""V10Ln1 compliance gate for the mixed-pool BC ONNX: G1 contract + G2 ORT parity.

Same conventions as work/distill_ab3f/scripts/gate.py (which mirrors the
verified V9Ln1-1 gate_distill.py).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(ROOT / "train" / "src"))

import onnx  # noqa: E402
import onnxruntime as ort  # noqa: E402
import torch  # noqa: E402

from tankgo_rl.models.networks import build_model_from_config  # noqa: E402
from tankgo_rl.models.onnx_io import validate_onnx_file  # noqa: E402
from tankgo_rl.config import ModelConfig  # noqa: E402

ONNX = HERE.parent / "runs" / "mixed_bc" / "bc_best.onnx"
CKPT = HERE.parent / "runs" / "mixed_bc" / "bc_best.pt"
report = {"G1": None, "G2": None}


def g1():
    meta = validate_onnx_file(str(ONNX))
    m = onnx.load(str(ONNX))
    ops = {n.op_type for n in m.graph.node}
    forb = sorted({"Loop", "Scan", "If"} & ops)
    sz = ONNX.stat().st_size / 1024 / 1024
    i0 = m.graph.input[0]; o0 = m.graph.output[0]
    ind = [d.dim_value or d.dim_param for d in i0.type.tensor_type.shape.dim]
    outd = [d.dim_value or d.dim_param for d in o0.type.tensor_type.shape.dim]
    ext = [n.name for n in m.graph.initializer if n.data_location == 1]
    n_init_elems = sum(int(np.prod(t.dims)) if t.dims else 1 for t in m.graph.initializer)
    ok = (not forb) and sz < 10 and meta.get("valid", True) and meta.get("opset") == 17 \
        and ind == ["batch", 22, 15, 15] and outd == ["batch", 7] and not ext
    report["G1"] = {"pass": bool(ok), "valid": meta.get("valid"), "opset": m.opset_import[0].version,
                    "input": ind, "output": outd, "nodes": len(m.graph.node),
                    "size_mb": round(sz, 3), "forbidden_ops": forb,
                    "initializer_elements": n_init_elems, "external_initializers": ext,
                    "sha256": meta.get("sha256")}
    print("G1", json.dumps(report["G1"], default=str))
    return ok


def load_model():
    ck = torch.load(ROOT / "train" / "runs" / "v8_c_distill_ppo" / "latest_model.pt",
                    map_location="cpu", weights_only=False)
    cfg = ck["config"]
    model = build_model_from_config(ModelConfig(
        mode="grid_v3", num_actions=7, arch="cnn",
        conv_channels=cfg["hidden_channels"], num_res_blocks=cfg["num_res_blocks"],
        proj_channels=cfg["proj_channels"], hidden_dim=cfg["hidden_dim"], opset=17))
    model.load_state_dict(torch.load(CKPT, map_location="cpu", weights_only=True), strict=True)
    model.eval()
    return model


def g2():
    model = load_model()
    sess = ort.InferenceSession(str(ONNX), providers=["CPUExecutionProvider"])
    iname = sess.get_inputs()[0].name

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

    ws, wr, mm, tot = 0.0, 0.0, 0, 0
    with torch.no_grad():
        for batch, seed in ((1, 1), (2, 2), (3, 3), (8, 4), (16, 5)):
            for kind, x in (("struct", struct_obs(batch, seed)),
                            ("rand", np.random.default_rng(seed+100).random((batch,22,15,15)).astype(np.float32))):
                t = model.forward_logits(torch.from_numpy(x)).numpy()
                o = sess.run(None, {iname: x})[0]
                d = float(np.abs(t - o).max())
                tot += batch; mm += int((t.argmax(-1) != o.argmax(-1)).sum())
                if kind == "struct":
                    ws = max(ws, d)
                else:
                    wr = max(wr, d)
    ok = bool(ws < 1e-4 and mm == 0)
    report["G2"] = {"pass": ok, "structured_max_abs_diff": ws,
                    "uniform_random_max_abs_diff": wr, "argmax_mismatches": mm,
                    "argmax_total": tot, "tolerance": 1e-4}
    print("G2", json.dumps(report["G2"]))
    return ok


if __name__ == "__main__":
    ok1 = g1(); ok2 = g2()
    report["all_pass"] = bool(ok1 and ok2)
    (HERE.parent / "meta" / "gate_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("G1+G2 ALL PASS" if report["all_pass"] else "GATE FAILED")
    sys.exit(0 if report["all_pass"] else 1)
