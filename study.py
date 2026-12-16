"""Paired OpenILT experiment on the public ICCAD 2013 clips. No learned model."""
import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = ""
import cv2
import numpy as np
import torch
from torch.nn import functional as F

PIN = "dabb97c6ca3dfd159362e48273c436444c77353b"
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
STEPS = 36
NAMES = ("target", "nominal", "variation")
CONDITIONS = dict(F100=("focus", 1.), F102=("focus", 1.02), D098=("defocus", .98),
                  F098=("focus", .98), D100=("defocus", 1.), D102=("defocus", 1.02))
HELD = ("F098", "D100", "D102")


def setup(repo):
    os.chdir(repo)
    if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != PIN:
        raise ValueError("Check out the pinned OpenILT revision first")
    sys.path.insert(0, str(repo))
    torch.set_num_threads(4)
    torch.manual_seed(7)
    cv2.setNumThreads(1)
    from pylitho import exact
    from pycommon import glp
    # Load the unmodified EPE and Basic definitions without optional mask-fracture
    # packages imported later in the same module. No adabox or shot proxy needed.
    path = Path("pyilt/evaluation.py")
    prefix, sep, _ = path.read_text().partition("from adabox import")
    assert sep
    ev = {"__name__": "openilt_metrics"}
    exec(compile(prefix, str(path), "exec"), ev)
    sim = exact.LithoSim("config/lithoiccad13.txt")
    cfg = sim._config
    assert [cfg[k] for k in ("KernelNum","DoseNom","DoseMax","DoseMin",
                              "PrintSteepness","TargetDensity","PrintThresh")] == [24,1.,1.02,.98,50.,.225,.5]
    return exact, glp, ev, sim


def optimize(target, sim, variation):
    # Same full field of view for both masks. A 4 x 4 cell is one mask variable.
    t = F.avg_pool2d(target[None,None], 4)[0,0]
    support = torch.zeros_like(t)
    support[128:384,128:384] = 1.
    # Distance initialization avoids synchronized flipping of whole mask interiors.
    a = (t.numpy() >= .5).astype(np.uint8)
    dist = cv2.distanceTransform(a,cv2.DIST_L2,5) - cv2.distanceTransform(1-a,cv2.DIST_L2,5)
    z = torch.from_numpy(.24*(dist - .5*np.sign(dist))).requires_grad_()
    opt = torch.optim.Adam([z], lr=.14)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt,STEPS,eta_min=.012)
    best, trace = float("inf"), []
    for step in range(STEPS + 1):
        soft = z.sigmoid()
        hard = (soft >= .5).float()
        # Exactly binary in the forward pass, sigmoid gradient in the backward pass.
        mask = (hard + (soft - soft.detach())) * support
        n, hi, lo = sim(mask)
        fidelity = (n - t).square().sum()
        loss = fidelity
        if variation:
            loss = (fidelity + (hi-t).square().sum() + (lo-t).square().sum())/3
            loss = loss + .5*(hi-lo).square().sum()
        value = loss.item()
        assert np.isfinite(value)
        trace.append(dict(step=step, objective=value, nominal_soft_sse=fidelity.item()))
        if value < best:
            best, choice, selected = value, mask.detach().clone(), step
        if step < STEPS:
            opt.zero_grad()
            loss.backward()
            opt.step()
            schedule.step()
        if step % 6 == 0:
            print("variation" if variation else "nominal", step, round(value, 2), flush=True)
    return choice.repeat_interleave(4, 0).repeat_interleave(4, 1), selected, trace


@torch.no_grad()
def print_image(mask, bank, dose, exact, sim):
    # Evaluate OpenILT's exact optical operator in 4-mode blocks for lower peak RAM.
    # Use the real amplitude multiplier before the FFT as in _LithoSim.forward.
    k, cfg = sim._kernels[bank], sim._config
    image = torch.zeros_like(mask)
    for start in range(0, cfg["KernelNum"], 4):
        scales = k.scales[start:start+4]
        field = exact._convMask(mask, dose, k.kernels[start:start+4], scales, len(scales))
        image += (scales[:, None, None] * field.abs().square()).sum(0)
        del field
    return torch.sigmoid(cfg["PrintSteepness"]*(image-cfg["TargetDensity"]))


@torch.no_grad()
def parity(mask, exact, sim):
    """Check both the built-in and recombined settings against LithoSim.forward."""
    errors = {}
    for codes in [("F100","F102","D098"), ("F098","F100","D100"), ("F098","F100","D102")]:
        cfg = dict(sim._config)
        for key, code in zip(("DoseNom","DoseMax","DoseMin"), codes):
            cfg[key] = CONDITIONS[code][1]
        standard = exact.LithoSim(cfg)(mask)
        for code, ref in zip(codes, standard):
            got = print_image(mask, *CONDITIONS[code], exact, sim)
            err = float((ref-got).abs().max())
            changes = int(((got >= .5) != (ref >= .5)).sum())
            assert err < 1.e-5 and changes <= 2, (code, err, changes)
            errors[code] = dict(max_abs_error=err, binary_disagreements=changes)
    return errors


def labels(img):
    _, lab, stats, _ = cv2.connectedComponentsWithStats(img.astype(np.uint8), connectivity=8)
    return lab, stats[1:,cv2.CC_STAT_AREA]


def mask_stats(mask):
    _, areas = labels(mask)
    m = np.pad(mask.astype(np.uint8), 1)
    edges = np.count_nonzero(m[1:] != m[:-1]) + np.count_nonzero(m[:,1:] != m[:,:-1])
    return dict(perimeter_px=edges, islands=len(areas), tiny_lt400=int((areas<400).sum()),
                tiny_lt100=int((areas<100).sum()), tiny_lt900=int((areas<900).sum()))


def topology(ref, printed):
    lab, areas = labels(printed)
    # Only pixels shared with the reference count for connectivity.
    common = (ref > 0) & (lab > 0)
    pair = np.unique(ref[common].astype(np.int64)*(len(areas)+1) + lab[common])
    hits = np.bincount(pair // (len(areas)+1), minlength=ref.max()+1)[1:]
    merges = np.bincount(pair % (len(areas)+1), minlength=len(areas)+1)[1:]
    return dict(merged=int((merges>1).sum()), missing=int((hits==0).sum()),
                split=int((hits>1).sum()), extra=int((merges==0).sum()))


def table(path, rows):
    with path.open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def png(path, arr):
    assert cv2.imwrite(str(path), arr.astype(np.uint8)*255)


def run(clip, exact, glp, ev, sim):
    start = time.perf_counter()
    name = f"M1_test{clip}"
    out = OUT/name
    out.mkdir(exist_ok=True, parents=True)
    src = Path(f"benchmark/ICCAD2013/{name}.glp")
    design = glp.Design(str(src))
    design.center()
    target = torch.from_numpy(design.mat())
    binary = target.numpy().astype(bool)
    ref, _ = labels(binary)
    bounds = ev["boundaries"](target)
    small = (F.avg_pool2d(target[None,None], 4)[0,0] >= .5).float()
    meta = dict(revision=PIN, clip=name, input_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
                python=sys.version, torch=torch.__version__, numpy=np.__version__, opencv=cv2.__version__,
                parity_512=parity(small, exact, sim))
    (out/"audit.json").write_text(json.dumps(meta, indent=2))
    print(name, "simulator verified", flush=True)
    masks = {"target":(target, 0, [])}
    for strategy in NAMES[1:]:
        masks[strategy] = optimize(target, sim, strategy=="variation")
        table(out/f"{strategy}_trace.csv", masks[strategy][2])
    # No 2048 evaluation is used for checkpoint selection.
    summary, data = [], []
    for strategy, (mask, step, _) in masks.items():
        assert torch.all((mask==1) | (mask==0))
        png(out/f"{strategy}_mask.png",mask.numpy())
        prints, measurements = {}, {}
        for code, (bank, dose) in CONDITIONS.items():
            p = print_image(mask, bank, dose, exact, sim) >= .5
            a = p.numpy()
            prints[code] = a
            i, o, vio = ev["epecheck"](p, target, *bounds)
            png(out/f"{strategy}_{code}.png",a)
            png(out/f"{strategy}_{code}_violations.png",vio.numpy())
            metrics = dict(clip=name, mask=strategy, condition=code, bank=bank, multiplier=dose,
                           held_out=int(code in HELD), epe=i+o, inner=i, outer=o,
                           error_px=int(np.count_nonzero(a != binary)), **topology(ref,a))
            measurements[code] = metrics
            data.append(metrics)
        e = [measurements[c]["epe"] for c in HELD]
        err = [measurements[c]["error_px"] for c in HELD]
        summary.append(dict(clip=name, mask=strategy, selected_step=step,
                            nominal_epe=measurements["F100"]["epe"],
                            nominal_error_px=measurements["F100"]["error_px"],
                            pv_band_px=int((prints["F102"] != prints["D098"]).sum()),
                            held_epe_sum=sum(e), held_epe_max=max(e), held_mean_error_px=round(sum(err)/3,2),
                            **mask_stats(mask.numpy())))
        print(summary[-1], round(time.perf_counter()-start,1), "s", flush=True)
        table(out/"scores.csv",summary)
        table(out/"conditions.csv",data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--clips", nargs="+", type=int, default=[1], choices=range(1,11))
    args = ap.parse_args()
    engine = setup(args.repo.resolve())
    for clip in args.clips:
        run(clip, *engine)
    for local, total in [("scores.csv","per-clip.csv"),("conditions.csv","conditions.csv")]:
        rows = []
        for f in sorted(OUT.glob(f"M1_test*/{local}")):
            with f.open() as stream:
                section = list(csv.DictReader(stream))
            if len(section) == (3 if local=="scores.csv" else 18):
                rows.extend(section)
        table(OUT/total,rows)


if __name__ == "__main__":
    main()
