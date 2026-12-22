#!/usr/bin/env python3
"""distill-ab3f BC trainer: masked soft-CE on ab3f-side last_action.

Student = TankGridCNN (v8_c_distill_u200 arch), initialised from the fixed
v8_c_distill_u200 checkpoint weights (train/runs/v8_c_distill_ppo/latest_model.pt),
identical to the historical BC pipeline (V9Ln1-1 distill_train.py).

Loss = mask-aware cross-entropy (logits.masked_fill(~mask,-1e9) + CE), which is
the standard bc_train.py convention for hard last_action labels.  Match-group
split (by match_id) 95/5 to avoid frame leakage.  Runs on local .venv-gpu.

Does NOT modify train/ source.  All new code lives in work/distill_ab3f.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent  # tank-game
sys.path.insert(0, str(ROOT / "train" / "src"))

from tankgo_rl.config import ModelConfig  # noqa: E402
from tankgo_rl.models.networks import build_model_from_config  # noqa: E402
from tankgo_rl.models.onnx_io import export_policy_to_onnx  # noqa: E402

ACTION_NAMES = ("up", "down", "left", "right", "shoot_assault", "shoot_sniper", "guard")
GUARD_IDX = 6
BASE_CKPT = ROOT / "train" / "runs" / "v8_c_distill_ppo" / "latest_model.pt"


def dist(counts, total):
    return {ACTION_NAMES[i]: round(float(counts[i]) / max(1, total), 4) for i in range(7)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(HERE.parent / "data" / "bc_ab3f.npz"))
    ap.add_argument("--out", default=str(HERE.parent / "runs" / "ab3f_bc"))
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--batch-size", type=int, default=256)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--val-frac", type=float, default=0.05)
    ap.add_argument("--patience", type=int, default=3)
    ap.add_argument("--drop-dead", action="store_true",
                    help="drop dead-tank samples (relabeled-to-guard); PPO filters dead tanks")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--device", default="cuda")
    args = ap.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    dev = torch.device(args.device if torch.cuda.is_available() else "cpu")

    d = np.load(args.data, allow_pickle=False)
    obs = d["obs"].astype(np.float32)
    acts = d["actions"].astype(np.int64)
    masks = d["masks"].astype(bool)
    mids = np.asarray(d["match_id"]).astype(str)
    keep = None
    if args.drop_dead and "alive" in d.files:
        alive = d["alive"].astype(bool)
        keep = np.flatnonzero(alive)
        obs, acts, masks, mids = obs[keep], acts[keep], masks[keep], mids[keep]
        print(f"drop-dead: removed {int((~alive).sum())} dead-tank samples, kept {len(keep)}")

    # group split by match_id
    umids = np.unique(mids)
    rng = np.random.RandomState(args.seed)
    rng.shuffle(umids)
    n_val = max(1, int(len(umids) * args.val_frac))
    val_mids = set(umids[:n_val].tolist())
    is_val = np.asarray([m in val_mids for m in mids])
    va, tr = np.flatnonzero(is_val), np.flatnonzero(~is_val)

    print(f"dataset total={len(acts)} train={len(tr)} val={len(va)} "
          f"matches={len(umids)} (train {len(umids)-n_val} / val {n_val})")
    print(f"train label dist: {dist(np.bincount(acts[tr], minlength=7), len(tr))}")
    print(f"val   label dist: {dist(np.bincount(acts[va], minlength=7), len(va))}")
    print(f"dataset guard_rate={float((acts==GUARD_IDX).mean()):.4f}")

    xtr = torch.from_numpy(obs[tr]); ytr = torch.from_numpy(acts[tr]); mtr = torch.from_numpy(masks[tr])
    xva = torch.from_numpy(obs[va]); yva = torch.from_numpy(acts[va]); mva = torch.from_numpy(masks[va])
    loader = DataLoader(TensorDataset(xtr, ytr, mtr), batch_size=args.batch_size, shuffle=True)

    # ----- init from fixed v8_c_distill_u200 checkpoint -----
    ck = torch.load(BASE_CKPT, map_location="cpu", weights_only=False)
    cfg = ck["config"]
    model = build_model_from_config(ModelConfig(
            mode="grid_v3", num_actions=7, arch="cnn",
            conv_channels=cfg["hidden_channels"], num_res_blocks=cfg["num_res_blocks"],
            proj_channels=cfg["proj_channels"], hidden_dim=cfg["hidden_dim"], opset=17))
    model.load_state_dict(ck["state_dict"], strict=True)
    model = model.to(dev)
    n_par = sum(p.numel() for p in model.parameters())
    print(f"student params={n_par} (<300K gate: {n_par < 300000}) device={dev} "
          f"init=train/runs/v8_c_distill_ppo/latest_model.pt")

    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    loss_fn = nn.CrossEntropyLoss()

    def masked_logits(xb, mb):
        return model.forward_logits(xb).masked_fill(~mb, -1e9)

    best_acc = -1.0
    best_loss = float("inf")
    best_ep = 0
    stale = 0
    hist = []
    t0 = time.perf_counter()
    for ep in range(1, args.epochs + 1):
        model.train()
        tot, cnt = 0.0, 0
        for xb, yb, mb in loader:
            xb, yb, mb = xb.to(dev), yb.to(dev), mb.to(dev)
            logits = masked_logits(xb, mb)
            loss = loss_fn(logits, yb)
            opt.zero_grad(); loss.backward(); opt.step()
            tot += float(loss.item()) * len(yb); cnt += len(yb)
        tl = tot / max(1, cnt)
        model.eval()
        with torch.no_grad():
            va_logits = masked_logits(xva.to(dev), mva.to(dev))
            vl = float(loss_fn(va_logits, yva.to(dev)).item())
            pred = va_logits.argmax(-1).cpu().numpy()
        yva_np = yva.numpy()
        acc = float((pred == yva_np).mean())
        pc, tc = np.bincount(pred, minlength=7), np.bincount(yva_np, minlength=7)
        row = {"epoch": ep, "train_loss": round(tl, 6), "val_loss": round(vl, 6),
               "val_acc": round(acc, 6),
               "majority_baseline": round(float(tc.max()) / max(1, len(va)), 6),
               "val_pred_guard": round(float(pc[GUARD_IDX]) / max(1, len(va)), 4),
               "val_true_guard": round(float(tc[GUARD_IDX]) / max(1, len(va)), 4),
               "val_pred_dist": dist(pc, len(va)), "min": round((time.perf_counter()-t0)/60, 2)}
        hist.append(row)
        print(f"ep {ep:3d} train {tl:.4f} val {vl:.4f} acc {acc:.4f} "
              f"guard p/t {row['val_pred_guard']:.3f}/{row['val_true_guard']:.3f} "
              f"min={row['min']}", flush=True)
        if acc > best_acc + 1e-9 or (abs(acc - best_acc) <= 1e-9 and vl < best_loss):
            if acc > best_acc + 1e-9:
                best_acc, best_ep, stale = acc, ep, 0
            else:
                stale += 1
            best_loss = vl
            torch.save(model.state_dict(), out / "bc_best.pt")
        else:
            stale += 1
        if stale >= args.patience:
            print(f"early stop at ep {ep} (val_acc plateau)")
            break

    model.load_state_dict(torch.load(out / "bc_best.pt", map_location="cpu", weights_only=True))
    model.eval()
    meta = export_policy_to_onnx(model, str(out / "bc_best.onnx"), mode="grid_v3", opset=17)
    # save a ckpt-format copy for potential PPO resume / gate parity load
    torch.save({"config": {"mode": "grid_v3", "arch": "cnn",
                           "hidden_channels": cfg["hidden_channels"],
                           "num_res_blocks": cfg["num_res_blocks"],
                           "proj_channels": cfg["proj_channels"],
                           "hidden_dim": cfg["hidden_dim"], "num_actions": 7},
                "state_dict": model.state_dict(),
                "metadata": {"source": "ab3f BC", "best_epoch": best_ep,
                             "best_val_acc": best_acc}},
               out / "bc_best_ckpt.pt")
    result = {"history": hist, "best_epoch": best_ep, "best_val_acc": best_acc,
              "best_val_loss": best_loss, "init": "v8_c_distill_u200 latest_model.pt",
              "loss": "mask-aware CE on ab3f-side last_action", "drop_dead": bool(args.drop_dead),
              "n_train": int(len(tr)), "n_val": int(len(va)), "n_matches": int(len(umids)),
              "params": n_par, "export": meta, "device": str(dev),
              "elapsed_min": round((time.perf_counter()-t0)/60, 2)}
    (out / "bc_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"DONE best_ep={best_ep} best_val_acc={best_acc:.4f} onnx={out/'bc_best.onnx'}")
    print("ONNX meta:", json.dumps(meta, ensure_ascii=False)[:400])


if __name__ == "__main__":
    main()
