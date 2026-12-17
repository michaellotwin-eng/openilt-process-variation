# Pattern fidelity under lithographic process variation

**[Read the full paper (PDF)](paper.pdf)**

## Introduction

Lithography projects a mask onto a light-sensitive layer. Diffraction can round corners, narrow gaps or erase small features. Inverse lithography alters the mask to compensate. A mask that prints consistently at different settings can still reproduce the wrong shape, so this study compares consistency with placement accuracy and printed connectivity in simulation.

## Methodology

Four metal-layer clips from ICCAD 2013 [1] were processed with OpenILT [2]. Each target served as an unmodified control. Two optimizations started from the same 512 × 512 geometry and ran 36 updates. One minimized squared image error at nominal focus. The other averaged error across nominal focus, focus at 1.02 dose and defocus at 0.98 dose, adding half the squared difference between the two corner images.

The lowest-loss binary state for each objective was expanded to 2,048 × 2,048 for scoring with 24 optical modes. The variation band counts pixels where the two corner prints disagree. Edge placement errors count failed checks at a 15-pixel offset. Focus at 0.98 and defocus at 1.00 and 1.02 were withheld from both objectives and selection. Clip 1 informed pilot development.

## Results

The variation band narrowed on all four clips. The variation masks tied the nominal masks on one clip and accumulated more held-out edge errors on the other three. Excluding the pilot leaves 155 versus 147 failed checks. Held-out mismatch area across all clips increased from 548,605 to 554,972 pixels. The unmodified targets had the smallest total band despite the largest edge error count.

*Totals over four clips, with three reserved settings per clip. Errors count failed edge probes.*

| Mask | Nominal errors | Band (pixels) | Held-out errors |
|---|---|---|---|
| Target | 359 | 115,657 | 1,098 |
| Nominal | 46 | 229,360 | 172 |
| Variation | 52 | 211,979 | 183 |

## Discussion

On clip 3 at defocus and 1.02 dose, six consecutive rows crossed a 51-pixel target gap in the variation print. The nominal print retained separate components. A local bridge can alter connectivity while contributing little to total area error. The withheld settings recombine existing kernels and doses, so this result measures sensitivity within the simulator. Printed wafer data would be required to assess physical transfer.

## Conclusion

Nominal optimization gave the better aggregate edge score for these clips. A variation penalty should be evaluated alongside independent edge checks and explicit gap tests. A smaller band alone provides insufficient evidence that the intended circuit geometry survives.

## Supporting analysis

[Research note and four comparison plates](OpenILT-study.pdf) · [Per-clip results](results/per-clip.csv) · [All 72 condition records](results/conditions.csv) · [Experiment](study.py)

<details>
<summary>Detailed measurements, assumptions and source notes</summary>

| Strategy | Nominal EPE | Nominal error area | PV band area | Held-out EPE | Held-out error area | Mask perimeter |
|---|---:|---:|---:|---:|---:|---:|
| Target as mask | 359 | 478,869 | 115,657 | 1,098 | 1,473,898 | 23,880 |
| Nominal | 46 | 165,546 | 229,360 | 172 | 548,605 | 30,832 |
| Variation | 52 | 175,936 | 211,979 | 183 | 554,972 | 30,480 |

Areas count pixels, perimeter counts pixel edges and EPE counts failed probes. Values are sums over four clips, with three conditions per clip for held-out columns. The 12 held-out measurements per mask strategy are correlated. Excluding the development clip gives 147 versus 155 held-out violations for nominal and variation optimization, respectively.

### Results and interpretation

The ranking depended on the metric and condition. The pooled EPE ordering reversed from 46 versus 52 at F100 to 88 versus 78 at D098 (nominal versus variation). D098 was included in the variation objective. No held-out condition produced a strict reversal in pooled EPE. At F098 the two strategies tied at 50. At D100 and D102 the nominal mask had fewer violations. The nominal mask also had a smaller total mismatch area across the three held-out settings. The variation mask had a smaller pooled mismatch area at F098 and D100 individually.

On M1_test2 the error area shifted from 33,198 versus 35,143 pixels at F100 to 40,575 versus 39,110 at D100. The latter area improvement coincided with one more failed edge probe for the variation mask. On M1_test3, a gap remained open for both optimized masks under nominal conditions. The variation mask printed a bridge under D102. Six consecutive rows (902 through 907) were completely printed from x = 1225 through 1354, crossing a 51-pixel background gap. The nominal mask retained two distinct components. [Connectivity measurements](results/bridge.csv)

![Clip 3, marked bridge at D102](results/bridge.png)

On M1_test1 the unmodified target lost an entire 25,545-pixel feature at D100. The two optimized prints retained 85.0% and 88.8% overlap with that target component, respectively. These fractions refer to the target area covered, without penalizing excess material elsewhere. On M1_test4, the unmodified target had a PV band of just 101 pixels because almost nothing printed at either default corner. All three target features were absent at F100 and in all withheld settings. Small PV band area alone can therefore reward persistent failure.

![Clip 1, feature loss under defocus](results/feature-retention.png)

The nominal masks had 1.2% more total perimeter than the variation masks and 29.1% more than the targets. No isolated mask component fell below any tested area cutoff. Thin protrusions attached to a larger component are not counted as islands. The result does not establish a minimum printable feature size.

### Experimental design

The input layouts are the public M1 clips distributed with [OpenILT](https://github.com/OpenOPC/OpenILT/tree/dabb97c6ca3dfd159362e48273c436444c77353b/benchmark/ICCAD2013), from the [ICCAD 2013 mask optimization contest](https://doi.org/10.1109/ICCAD.2013.6691131). M1_test1 served as the pilot. Clip numbers follow benchmark order. The comparisons are paired within a clip. No training corpus or neural network is involved.

#### Optical conditions

Inspection of [LithoSim.forward](https://github.com/OpenOPC/OpenILT/blob/dabb97c6ca3dfd159362e48273c436444c77353b/pylitho/exact.py) and the [ICCAD configuration](https://github.com/OpenOPC/OpenILT/blob/dabb97c6ca3dfd159362e48273c436444c77353b/config/lithoiccad13.txt) established two discrete kernel banks. OpenILT multiplies the mask amplitude by the configured factor before convolution. Intensity therefore scales quadratically with that factor in this model. A software setting of 1.02 does not establish a calibrated 2% change in physical exposure energy.

| Code | Kernel bank | Multiplier | Role |
|---|---|---:|---|
| F100 | Focus | 1.00 | Default nominal, both objectives |
| F102 | Focus | 1.02 | Default maximum, variation objective |
| D098 | Defocus | 0.98 | Default minimum, variation objective |
| F098 | Focus | 0.98 | Held out of both objectives |
| D100 | Defocus | 1.00 | Held out of both objectives |
| D102 | Defocus | 1.02 | Held out of both objectives |

The reserved settings recombine existing banks and multipliers through the same simulator. None entered the objectives or checkpoint ranking. The parity check uses unoptimized reference masks only. These are **within-benchmark condition holdouts**. No new focus plane, continuous focus response, independent wafer measurements or external layouts are represented. The default maximum and minimum outputs are two prescribed conditions. Their disagreement area need not equal the envelope over all combinations.

#### Paired inverse optimization

OpenILT's GLP reader centered each layout on the native 2,048 × 2,048 grid. The unmodified target served directly as the first mask. For optimization, nonoverlapping 4 × 4 block averages produced a 512 × 512 target with the same field of view. A preliminary 24-update trial on M1_test1 with uniform logit magnitudes of 0.45 and constant learning rate 0.14 failed to improve either starting mask. The fourth update produced a large loss increase. Its traces and scores are archived under `pilot/` and excluded from the final comparison. Initialization and step scheduling were then revised using the optimization traces. M1_test1 remains a development clip.

In the final protocol, thresholding cell averages at 0.5 defined the initial geometry. Signed distance d in optimization pixels, positive in the mask, was calculated by differencing the inside and outside OpenCV L2 distance transforms (5 × 5 stencil). Each initial logit was 0.24 [d − 0.5 sign(d)]. The central 256 × 256 cells were editable, with zero transmission elsewhere. Both optimizers used Adam with a cosine learning-rate schedule from 0.14 to 0.012 over 36 updates, no restarts, the same initialization and the same binary forward pass. Thresholding at 0.5 after the sigmoid used a straight-through derivative through the sigmoid. Both runs retained the earliest lowest-loss binary mask among the initial state and 36 subsequent states. Equal update counts do not imply equal wall time.

Let T denote the block-averaged target and N, H and L the continuous resist images at F100, F102 and D098. Let S(A,B) denote the sum of squared pixel differences. The two loss functions were fixed before scoring.

- **Nominal objective**     S(N,T)
- **Variation objective**     [S(N,T) + S(H,T) + S(L,T)] / 3 + 0.5 S(H,L)

The variation objective penalizes both image error and disagreement between the two default corners. It does not minimize the discrete EPE count directly. All 24 optical modes were retained in the native differentiable simulator. Each optimized binary pixel expanded to a 4 × 4 block for scoring. No smoothing, morphology or mask repair followed optimization. The target baseline retains its native resolution.

#### Evaluation and complexity

OpenILT's 24-mode convolution was accumulated in groups of four for memory efficiency at 2,048 × 2,048. The intensity threshold was 0.225, sigmoid steepness 50 and print threshold 0.5. Full-grid measurements use the following definitions.

- **EPE** counts failed inner and outer probes in [OpenILT's checker](https://github.com/OpenOPC/OpenILT/blob/dabb97c6ca3dfd159362e48273c436444c77353b/pyilt/evaluation.py). The probe offset is 15 pixels. Short segments receive a central sample and longer segments are sampled inward from the ends with 40-pixel spacing. Counts are not distances. The script loads the original metric definitions before the optional mask-fracturing import.
- **Image error** counts mismatched target and print pixels, equivalent to binary squared error. It measures area disagreement even if the EPE count is zero.
- **PV band** counts the exclusive OR of thresholded F102 and D098 images. Lower area alone is insufficient evidence of correct printing. Reserved-condition EPE is reported as a sum and a maximum across F098, D100 and D102. Mean area error gives each reserved condition equal weight.
- **Mask complexity** uses exposed four-neighbor pixel edges (including holes), total eight-connected foreground components and counts of components smaller than 400 pixels in area. Cutoffs of 100 and 900 pixels provide sensitivity checks. These descriptive measures do not estimate writer shot count, process design-rule compliance or fabrication cost.
- **Connectivity** uses eight-connected foreground labels. A printed component overlapping more than one target component is a candidate bridge. A target component with no overlap is missing, one with multiple printed components is split, and an isolated printed component without target overlap is extra. These tests can miss local notches and partial line loss. They do not constitute electrical verification.

#### Figures and archived data

Each panel compares identical coordinates across the three strategies. The highlighted condition maximizes the absolute full-clip EPE difference between optimized masks among the three reserved settings. Within each condition the selected site maximizes local pixel disagreement in a 101 × 101 neighborhood among probes whose violation status differs. If no probe differs, the selection falls back to unequal print pixels. The feature selection is descriptive and occurs after scoring. The top two rows show a common 1,120 × 1,120 crop. Counts refer to the full canvas.

The results folder contains the pooled tables, site coordinates, per-clip optimization histories, source hashes, binary masks, prints and violation maps. The suffixes F and D identify the kernel bank. The three digits encode 100 times the multiplier. Pixel coordinates use a top-left origin with x increasing to the right and y increasing downward.

</details>

## Reproduction and verification

The reference run used Python 3.12.14 on a CPU with four PyTorch threads. The dependency file includes figure and report generation. A clean virtual environment and a short installation path are recommended on Windows. The following commands assume the extracted project directory as the working directory. The scripts require a clean checkout of the specified public OpenILT revision. Its code, optics and layouts are obtained from that checkout.

```sh
git clone https://github.com/OpenOPC/OpenILT.git OpenILT
git -C OpenILT checkout dabb97c6ca3dfd159362e48273c436444c77353b
python -m pip install -r requirements.txt
python study.py --repo OpenILT --clips 1
python study.py --repo OpenILT --clips 2 3 4
python figures.py
python verify.py --repo OpenILT --native
python paper.py
```

The included archive contains all reference results. A new run overwrites the selected clip folders and combines all completed folders in the results directory. For a pilot-only table, the scripts can be copied to an empty directory with the dependency file before the first run. The report formatter is specific to the four published clips and contains the original interpretation. It requires the complete set of verified results. Numerical variations may occur with other FFT implementations, versions or thread counts.

The verification program recalculates metrics from saved binary images. With the optional `--native` flag it compares the three default settings for each of the three M1_test1 masks to the unmodified 2,048-pixel OpenILT forward pass, which uses more memory. In the reference run all nine comparisons gave zero pixel disagreements. At 512 × 512, all 24 initial-mask checks (four clips and six settings) agreed after thresholding, with maximum absolute pre-threshold difference below 0.000001. These implementation checks do not validate the optics against physical wafer observations.

## References

1. S. Banerjee, Z. Li and S. R. Nassif. [ICCAD-2013 CAD contest in mask optimization and benchmark suite](https://doi.org/10.1109/ICCAD.2013.6691131). IEEE/ACM International Conference on Computer-Aided Design, 2013.
2. OpenOPC. [OpenILT](https://github.com/OpenOPC/OpenILT/tree/dabb97c6ca3dfd159362e48273c436444c77353b). The simulation source, metric implementation and configuration are linked in the methods. The archive contains original analysis code and derived results. The upstream repository retains its own license.
