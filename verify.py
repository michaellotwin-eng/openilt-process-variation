"""Recount metrics from the archived rasters. Optionally run native 2048 pilot checks."""
import argparse
import csv
import json
from pathlib import Path

from study import OUT, CONDITIONS, HELD, NAMES, STEPS, setup, torch, cv2, np, labels, topology, mask_stats


def read(file):
    with file.open() as f:
        return list(csv.DictReader(f))


def raster(folder, mask, kind):
    a = cv2.imread(str(folder / f"{mask}_{kind}.png"), 0)
    assert a.shape == (2048,2048) and np.all((a == 0) | (a == 255))
    return a == 255


def audit(repo, native):
    _, glp, ev, sim = setup(repo)
    records = read(OUT/"conditions.csv")
    scores = read(OUT/"per-clip.csv")
    assert len(records)==6*len(scores)
    for name in sorted({s["clip"] for s in scores}):
        folder = OUT/name
        d = glp.Design(f"benchmark/ICCAD2013/{name}.glp")
        d.center()
        target = d.mat()
        truth = target.astype(bool)
        assert np.array_equal(truth,raster(folder,"target","mask"))
        t = torch.from_numpy(target)
        edges = ev["boundaries"](t)
        ref = labels(truth)[0]
        for m in NAMES:
            mask = raster(folder,m,"mask")
            s, = [s for s in scores if (s["clip"],s["mask"])==(name,m)]
            if m != "target":
                trace = read(folder/f"{m}_trace.csv")
                assert len(trace)==STEPS+1
                assert np.argmin([float(v["objective"]) for v in trace]) == int(s["selected_step"])
                assert np.array_equal(mask,mask[::4,::4].repeat(4,0).repeat(4,1))
            assert all(int(s[k])==v for k,v in mask_stats(mask).items())
            pv = raster(folder,m,"F102") ^ raster(folder,m,"D098")
            assert int(s["pv_band_px"]) == pv.sum()
            rows = {r["condition"]:r for r in records if (r["clip"],r["mask"])==(name,m)}
            assert rows.keys()==CONDITIONS.keys()
            for code,r in rows.items():
                a = raster(folder,m,code)
                i,o,v = ev["epecheck"](torch.from_numpy(a),t,*edges)
                assert np.array_equal(v.numpy()>0,raster(folder,m,code+"_violations"))
                assert all(int(r[k])==val for k,val in dict(inner=i,outer=o,epe=i+o,
                           error_px=(a^truth).sum(),**topology(ref,a)).items())
            assert int(s["nominal_epe"]) == int(rows["F100"]["epe"])
            assert int(s["nominal_error_px"]) == int(rows["F100"]["error_px"])
            assert int(s["held_epe_sum"]) == sum(int(rows[k]["epe"]) for k in HELD)
            assert int(s["held_epe_max"]) == max(int(rows[k]["epe"]) for k in HELD)
            assert float(s["held_mean_error_px"]) == round(sum(int(rows[k]["error_px"]) for k in HELD)/3,2)
        print(name, "verified", flush=True)
    if native:
        folder = OUT/"M1_test1"
        checks = {}
        with torch.no_grad():
            for m in NAMES:
                mask = torch.from_numpy(raster(folder,m,"mask").astype(np.float32))
                images = sim(mask)
                for code,native_image in zip(("F100","F102","D098"),images):
                    a = native_image.numpy() >= .5
                    diff = int((a ^ raster(folder,m,code)).sum())
                    checks[m+"_"+code] = diff
                    print(m,code,"pixel disagreements with native forward:", diff, flush=True)
                del images
        (folder/"native_check.json").write_text(json.dumps(checks,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",required=True,type=Path)
    parser.add_argument("--native",action="store_true")
    opts=parser.parse_args()
    audit(opts.repo.resolve(),opts.native)
