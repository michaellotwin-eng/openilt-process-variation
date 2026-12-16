"""Typeset the four-clip research note and plates from the archived results."""
from pathlib import Path
import csv
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit

ROOT = Path(__file__).resolve().parent
R = ROOT/"results"
with (R/"per-clip.csv").open() as f:
    data = list(csv.DictReader(f))
assert len(data)==12
c = Canvas(str(ROOT/"OpenILT-study.pdf"), pagesize=(612,792), invariant=1)
c.setTitle("Nominal image fidelity and process variation in inverse lithography")
c.setAuthor("OpenILT benchmark study")
navy, teal, rust, grey = "#122D43","#006B62","#A03914","#40596C"


def text(x,y,s,sz=10,col=navy,b=False,right=False):
    font = "Helvetica-Bold" if b else "Helvetica"
    c.setFillColor(HexColor(col))
    c.setFont(font,sz)
    assert c.stringWidth(s,font,sz) <= (x-32 if right else 580-x),s
    (c.drawRightString if right else c.drawString)(x,y,s)


def para(y,s,sz=10.4,lead=13.6,colour=navy):
    for line in simpleSplit(s,"Helvetica",sz,528):
        text(42,y,line,sz,colour)
        y-=lead
    return y


def frame(pg,kind):
    text(42,754,"LITHOGRAPHY    /    ICCAD 2013",9,teal,True)
    text(570,754,kind,9,grey,True,True)
    c.setStrokeColor(HexColor(teal))
    c.setLineWidth(.9)
    c.line(42,744,570,744)
    c.line(42,46,570,46)
    text(42,29,"OPENILT     /     FOUR-CLIP SIMULATION STUDY",8.4,grey,True)
    text(570,29,f"{pg:02}    /    07",8.4,grey,True,True)


def heading(y,s):
    text(42,y,s,13,teal,True)
    return y-17


def tab(y):
    columns = [(46,"Clip"),(90,"Mask"),(208,"EPE"),(282,"Error area"),(356,"PV band"),
               (428,"Test EPE"),(501,"Perimeter"),(566,"Tiny")]
    for j,(x,title) in enumerate(columns):
        text(x,y,title,9,grey,True,j>=2)
    for k,r in enumerate(data):
        y-=15.3
        if k%3==0:
            c.setFillColor(HexColor("#EEF4F6" if (k//3)%2==0 else "#F8FAFB"))
            c.rect(42,y-34,528,45,stroke=0,fill=1)
        text(46,y,r["clip"].split("test")[-1] if k%3==0 else "",9.6,navy,True)
        text(90,y,r["mask"].capitalize(),9.6,[grey,navy,teal][k%3],k%3==2)
        for (x,_),key in zip(columns[2:],["nominal_epe","nominal_error_px","pv_band_px","held_epe_sum","perimeter_px","tiny_lt400"]):
            text(x,y,f"{int(r[key]):,}",9.6,navy,False,True)
    return y-18
frame(1,"RESEARCH NOTE    /    RESULTS")
text(42,711,"Nominal image fidelity and process variation",23,navy,True)
text(42,684,"in inverse lithography",23,navy,True)
y=para(heading(652,"Abstract"),"Four public ICCAD 2013 layouts were evaluated with OpenILT to determine whether a mask optimized at nominal conditions retained its advantage under changes in the simulated process. Across three withheld conditions, nominal optimization produced 172 edge-placement violations, compared with 183 for variation optimization. The latter reduced the combined process-variation band by 7.6%. A smaller band therefore did not consistently indicate better edge placement.")
y=heading(y-12,"Table 1. Mask performance by benchmark clip")
y=tab(y-3)
y=para(y,"EPE denotes nominal edge-placement violations. Error area is the nominal pixel mismatch. The PV band counts pixels that change state between the two default corners. Test EPE sums violations across three withheld settings. Perimeter is measured in pixel edges. The final column counts mask islands smaller than 400 pixels.",9.2,11.5,grey)
y=para(heading(y-11,"Condition-dependent ranking"),"Nominal optimization minimized nominal error area on every clip. Variation optimization reduced the band on all four clips, from 229,360 to 211,979 pixels in total. The nominal objective retained the lower withheld EPE total on clips 1-3 and tied on clip 4. Clip 3 contributed 126 of the 172 withheld violations under nominal optimization. These totals describe the four layouts and do not estimate a population average.")
y=para(y-4,"Clip 2 exhibited a reversal in area error. At nominal conditions, the nominal mask had 33,198 mismatched pixels and the variation mask had 35,143. Under withheld defocus at 1.00, the ordering reversed to 40,575 and 39,110. The corresponding edge counts favored the nominal mask, 3 to 4. Error area and sampled edge violations therefore support different decisions at this setting.")
y=para(heading(y-10,"Mask complexity"),"The nominal masks had a combined perimeter of 30,832 pixel edges, 1.2% above the variation masks (30,480) and 29.1% above the unmodified targets (23,880). Each strategy produced 33 foreground components across four clips. None was smaller than 900 pixels. Perimeter increased without evidence of additional isolated small features. Neither measure establishes mask writing cost.")
print("page 1 bottom",y)
assert y>43
c.showPage()

frame(2,"RESEARCH NOTE    /    METHODS")
text(42,710,"Simulation design and verification",21,navy,True)
y=para(heading(681,"Optical model"),"The exact OpenILT simulator uses 24 optical modes and two discrete kernel banks. Its nominal and maximum outputs use the focus bank. Its minimum output uses the defocus bank. The dose parameter multiplies mask amplitude before convolution, so intensity scales with the square of the multiplier. The settings do not specify physical exposure in energy per unit area or establish a continuous response to focus.")
y=para(y-4,"Three additional settings were formed by recombining the supplied banks and multipliers. They were excluded from both objectives and checkpoint selection. The test measures performance at new settings within the same simulator. It provides no external validation of wafer performance.")
y=heading(y-12,"Table 2. Totals by optical condition across four clips")
with (R/"conditions.csv").open() as f:
    cond=list(csv.DictReader(f))
for x,h in zip([42,104,229,309,394,476,566],["Code","Kernel / factor","Role","EPE N","EPE V","Area N","Area V"]):
    text(x,y,h,9,grey,True,x>229)
for k,(key,role) in enumerate(zip(["F100","F102","D098","F098","D100","D102"],["Both","Variation","Variation","Held out","Held out","Held out"])):
    y-=16
    if k==3:
        c.setStrokeColor(HexColor(teal))
        c.line(42,y+11,570,y+11)
    sub=[r for r in cond if r["condition"]==key]
    text(42,y,key,9.5,teal if k>2 else navy,True)
    text(104,y,sub[0]["bank"].capitalize()+" / "+format(float(sub[0]["multiplier"]),".2f"),9.5)
    text(229,y,role,9.5)
    values=[sum(int(r[v]) for r in sub if r["mask"]==m) for v in ["epe","error_px"] for m in ("nominal","variation")]
    for x,val in zip([309,394,476,566],values):
        text(x,y,f"{val:,}",9.5,navy,False,True)
y=para(y-17,"N and V denote nominal and variation optimization. Area counts mismatched pixels. The EPE ranking reversed at D098 relative to F100. D098 contributed to the variation objective. None of the three held-out settings reversed the pooled EPE ordering.",9.2,11.5,grey)
y=para(heading(y-11,"Optimization protocol"),"M1_test1 was evaluated first. A preliminary 24-update run with uniform logit magnitudes retained both initial masks. The final protocol used signed-distance initialization and 36 Adam updates with a cosine learning-rate schedule from 0.14 to 0.012. Both strategies optimized binary masks on a 512 × 512 grid with the same editable window, 0.5 threshold and straight-through sigmoid derivative. The lowest objective value determined the retained state. No neural network was trained.")
y=para(y-4,"The nominal loss was the sum of squared differences between the continuous nominal print and the target. The variation loss averaged this term across F100, F102 and D098 and added half the squared disagreement sum between F102 and D098. Both optimized masks were expanded by nearest-neighbor replication for scoring against the native 2,048 × 2,048 target.")
y=para(heading(y-11,"Measurement and verification"),"The simulator used an intensity threshold of 0.225 and sigmoid steepness of 50. Resist images were thresholded at 0.5. The OpenILT checker counts failed probes 15 pixels inside and outside sampled target edges. Grouping the 24 modes in blocks of four reduced peak memory during scoring. The nine default-condition pilot images matched native full-resolution binary output exactly. All six settings matched at 512 × 512 on each initial layout.")
y=para(y-5,"Sources     Banerjee, Li and Nassif, ICCAD 2013, doi.org/10.1109/ICCAD.2013.6691131. OpenOPC, OpenILT, revision dabb97c6ca3dfd159362e48273c436444c77353b. The analysis archive contains the protocol and executable checks.",8.8,10.5,grey)
print("page 2 bottom",y)
assert y>43
c.showPage()

frame(3,"RESEARCH NOTE    /    FEATURE ANALYSIS")
c.drawImage(str(R/"bridge.png"),50,290,512,512*602/690)
y=para(278,"Figure 1. Both optimized masks preserved separation at nominal exposure. Under withheld defocus at 1.02, the variation mask printed a continuous connection across the target gap on rows 902-907, from x = 1,225 through 1,354. The nominal mask retained two distinct printed components. The target mask failed to print the right feature.",10,12.5)
y=para(heading(y-10,"Why band area requires a fidelity check"),"The smallest band in the experiment occurred on clip 4 with the original target as the mask. Only 101 pixels changed between the default corners. At nominal conditions all three features disappeared and 64 edge probes failed. Both optimized masks reduced the nominal count to two, despite much larger variation bands.")
y=para(heading(y-10,"Interpretation"),"For these layouts, the nominal objective provided the lower total withheld edge count and smaller withheld error area (548,605 versus 554,972 pixels). The variation objective reduced band area and improved some individual conditions. A selection rule based on band area alone can reward consistent failure. Connectivity and feature retention require separate checks before ranking masks by sensitivity.")
y=para(y-4,"The four clips are deterministic examples, including one development clip. The cases share two optical banks and a single resist model. No distributions of exposure, defocus or manufacturing defects were sampled. Production yield cannot be inferred.",9.5,12,grey)
print("page 3 bottom",y)
assert y>43
c.showPage()
for i in range(1,5):
    frame(3+i,f"COMPARISON PLATE    /    M1_test{i}")
    c.drawImage(str(R/f"M1_test{i}-comparison.png"),42,64,528,528*880/690)
    c.showPage()
c.save()
