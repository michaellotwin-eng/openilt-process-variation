"""Render the published panels from binary 2048 px masks and scored contours."""
import csv
import io
from pathlib import Path

import cv2
import numpy as np
import pypdfium2 as pdf
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

OUT = Path(__file__).resolve().parent / "results"
METHODS = ["target", "nominal", "variation"]
TITLES = ["Target as mask", "Nominal optimization", "Variation optimization"]
NAVY, GRAY, TEAL, RUST, PLUM = "#122D43", "#425D70", "#00776F", "#B13D18", "#843696"
BOX = 200


def read(name):
    with (OUT/name).open() as f:
        return list(csv.DictReader(f))


def image(folder, strategy, item):
    a = cv2.imread(str(folder/f"{strategy}_{item}.png"), 0)
    assert a.shape == (2048, 2048)
    return a > 0


def select_site(folder, data):
    # Post hoc illustration only. Rank withheld conditions by absolute gap in
    # full-clip EPE. Choose the most locally discordant differing probe site.
    def score(code, strategy):
        return int(next(r["epe"] for r in data if r["mask"] == strategy and r["condition"] == code))
    candidates = []
    for code in ("F098", "D100", "D102"):
        nom, var = [image(folder, s, code) for s in METHODS[1:]]
        vn, vv = [image(folder, s, code+"_violations") for s in METHODS[1:]]
        count = cv2.boxFilter((nom != var).astype(np.float32), -1, (101, 101), normalize=False)
        pts = vn ^ vv
        if not pts.any():
            pts = nom ^ var
        if not pts.any():
            pts = image(folder,"target","mask")
        y,x = np.unravel_index(np.argmax(np.where(pts, count, -1)), pts.shape)
        gap = abs(score(code, "nominal") - score(code, "variation"))
        candidates.append(((gap, int(count[y,x])), code, int(x), int(y), int(vn[y,x]), int(vv[y,x])))
    return max(candidates, key=lambda z:z[0])[1:]


def text(c,x,y,s,size=10,bold=False,color=NAVY,center=False):
    c.setFillColor(HexColor(color))
    c.setFont("Helvetica-Bold" if bold else "Helvetica",size)
    (c.drawCentredString if center else c.drawString)(x,y,s)


def panel(c, a, x, y):
    c.drawImage(ImageReader(Image.fromarray(a)), x, y, BOX, BOX)
    c.setStrokeColor(HexColor("#C0CFD7"))
    c.setLineWidth(.45)
    c.rect(x, y, BOX, BOX)


def overlay(target, printed, vio, region, close=False):
    canvas = np.full((*target[region].shape, 3), (248,250,251), dtype=np.uint8)
    t, p = target[region], printed[region]
    canvas[t & p] = (200,220,229)
    canvas[t & ~p] = (251,172,122)
    canvas[p & ~t] = (81,192,181)
    for which, color in [(p,(0,99,100)),(t,(25,44,69))]:
        # Crop a full-field edge map so that crop borders never become edges.
        source = target if which is t else printed
        width = 2 if close else 4
        stroke = cv2.morphologyEx(source.astype(np.uint8),cv2.MORPH_GRADIENT,
                                  np.ones((width,width),np.uint8))[region]
        canvas[stroke>0] = color
    for yy,xx in np.argwhere(vio[region]):
        cv2.circle(canvas,(int(xx),int(yy)),5 if close else 11,(140,26,134),-1)
    return canvas


def render(folder, scores, data):
    code,x,y,vn,vv = select_site(folder,data)
    summary = dict(clip=folder.name, condition=code, x=x, y=y,
                   nominal_violation=vn, variation_violation=vv)
    stream = io.BytesIO()
    c = Canvas(stream, pagesize=(690,880), invariant=1)
    text(c,30,852,"ICCAD 2013     /     OPENILT     /     "+folder.name,10,True,TEAL)
    text(c,30,823,"Mask geometry and simulated resist contours",21,True)
    text(c,30,804,"Dark outline = target     Green outline = print     Orange = missing area     Teal = excess area     Purple = EPE site",10,False,GRAY)
    target = image(folder,"target","mask")
    whole = np.s_[464:1584,464:1584]
    zoom = np.s_[y-120:y+120,x-120:x+120]
    assert target[whole].sum() == target.sum()
    for j, m in enumerate(METHODS):
        left = 30 + 215*j
        text(c,left+100,777,TITLES[j],12,True,NAVY,True)
        mask = image(folder,m,"mask")
        pic = np.full((1120,1120,3), (246,249,251), np.uint8)
        pic[mask[whole]] = (22,48,70)
        panel(c,pic,left,567)
        score = next(r for r in scores if r["mask"]==m)
        text(c,left+100,552,f'Mask perimeter  {int(score["perimeter_px"]):,} px',10,False,GRAY,True)
        for row, setting, area in [(331,"F100",whole),(94,code,zoom)]:
            p = image(folder,m,setting)
            v = image(folder,m,setting+"_violations")
            panel(c,overlay(target,p,v,area,setting!= "F100"),left,row)
            epe = next(r["epe"] for r in data if r["mask"]==m and r["condition"]==setting)
            caption = "Nominal" if setting=="F100" else f"{code} detail"
            text(c,left+100,row-15,f"{caption}    /    {epe} EPE violations in clip",9.4,True,NAVY,True)
        for row in (567,331):
            c.setStrokeColor(HexColor(PLUM))
            c.setLineWidth(1.7)
            c.rect(left+(x-584)*BOX/1120, row+(1464-y)*BOX/1120,240*BOX/1120,240*BOX/1120)
        c.setStrokeColor(HexColor(PLUM))
        c.setLineWidth(1.4)
        c.circle(left+100,194,12)
    setting = {"D100":"defocus, 1.00","D102":"defocus, 1.02","F098":"focus, 0.98"}[code]
    text(c,30,50,f"Held-out detail     /     {setting}     /     Center (x, y) = ({x}, {y}) px     /     Window 240 × 240 px",11,True,PLUM)
    text(c,30,32,"Boxes locate the enlarged region. Circles identify the same site in all three prints. Counts refer to the full 2,048 × 2,048 grid.",9.6,False,GRAY)
    c.save()
    with pdf.PdfDocument(stream.getvalue()) as d:
        d[0].render(scale=2.5).to_pil().save(OUT/f"{folder.name}-comparison.png")
    return summary


def feature():
    """M1_test1 component identified by its native upper-left point and bounds."""
    folder = OUT/"M1_test1"
    target = image(folder,"target","mask")
    _, lab, stats, _ = cv2.connectedComponentsWithStats(target.astype(np.uint8))
    idx, = np.where((stats[:,:4] == [1020,638,325,133]).all(axis=1))[0]
    part = (lab==idx)
    assert part.sum()==25545
    region = np.s_[598:808,976:1396]
    stream = io.BytesIO()
    c = Canvas(stream, pagesize=(690,365), invariant=1)
    text(c,30,339,"M1_test1      /      FEATURE RETENTION",10,True,TEAL)
    text(c,30,313,"Loss of a target feature under defocus",19,True)
    text(c,30,295,"Dark outline = target      Green outline = print      Orange = missing area      Teal = excess area",10,False,GRAY)
    for j,m in enumerate(METHODS):
        x = 30+215*j
        text(c,x+100,272,TITLES[j],11,True,NAVY,True)
        for pos,code in [(166,"F100"),(36,"D100")]:
            p = image(folder,m,code)
            roi = overlay(target,p,np.zeros_like(target),region,True)
            c.drawImage(ImageReader(Image.fromarray(roi)),x,pos,200,100)
            c.setStrokeColor(HexColor(PLUM))
            c.setLineWidth(1)
            c.rect(x+18,pos+14,161,71)
            frac = (p & part).sum()/part.sum()
            text(c,x+100,pos-13,f"{code}     /     {100*frac:.1f}% target overlap",9.6,True,
                 RUST if frac<.1 else TEAL,True)
    c.save()
    with pdf.PdfDocument(stream.getvalue()) as doc:
        doc[0].render(scale=2.5).to_pil().save(OUT/"feature-retention.png")


def bridge():
    """Check a specific gap in M1_test3 across the captured mask and prints."""
    folder = OUT/"M1_test3"
    t = image(folder,"target","mask")
    assert not t[860:965,1269:1320].any()
    assert t[860:965,1225].all() and t[860:965,1354].all()
    region = np.s_[819:999,1156:1426]
    stream = io.BytesIO()
    c = Canvas(stream, pagesize=(690,602), invariant=1)
    text(c,30,573,"M1_test3     /     CONNECTIVITY AT A HELD-OUT CONDITION",10,True,TEAL)
    text(c,30,547,"A bridge across a 51-pixel target gap",20,True)
    text(c,30,528,"Dark outline = target     Green outline = print     Orange = missing area     Teal = excess area",10,False,GRAY)
    checks=[]
    for j,m in enumerate(METHODS):
        x = 30+215*j
        text(c,x+100,504,TITLES[j],12,True,NAVY,True)
        for key,pos in [("mask",363),("F100",204),("D102",45)]:
            a = image(folder,m,key)
            if key=="mask":
                pic=np.full((180,270,3),(246,249,251),np.uint8)
                pic[a[region]]=(22,48,70)
                caption="Binary mask"
            else:
                pic=overlay(t,a,np.zeros_like(t),region,True)
                rows=np.flatnonzero(a[860:965,1225:1355].all(axis=1))+860
                num,ids=cv2.connectedComponents(a.astype(np.uint8), connectivity=8)
                left=set(np.unique(ids[860:965,1180:1269]))-{0}
                right=set(np.unique(ids[756:965,1320:1389]))-{0}
                state="merged" if left & right else ("separate" if left and right else "feature absent")
                checks.append(dict(mask=m,condition=key,connectivity=state,n_rows=len(rows),
                                   first=int(rows.min()) if len(rows) else "",last=int(rows.max()) if len(rows) else ""))
                caption=f"{key}   /   {state}"
            c.drawImage(ImageReader(Image.fromarray(pic)),x,pos,200,200*2/3)
            c.setStrokeColor(HexColor(PLUM))
            c.setLineWidth(1.35)
            c.circle(x+(1294-1156)*200/270,pos+(999-905)*200/270,24)
            text(c,x+100,pos-13,caption,10,True, RUST if "merged" in caption else NAVY,True)
    text(c,30,10,"The ring centers on (1294, 905). F100 = focus at 1.00. D102 = defocus at 1.02. All columns use the same scale.",9.4,False,GRAY)
    c.save()
    with pdf.PdfDocument(stream.getvalue()) as doc:
        doc[0].render(scale=2.5).to_pil().save(OUT/"bridge.png")
    with (OUT/"bridge.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=checks[0],lineterminator="\n")
        w.writeheader()
        w.writerows(checks)


if __name__ == "__main__":
    if (OUT/"M1_test3").is_dir():
        bridge()
    if (OUT/"M1_test1").is_dir():
        feature()
    details = []
    for clip in sorted({r["clip"] for r in read("per-clip.csv")}):
        details.append(render(OUT/clip,*[[r for r in read(file) if r["clip"]==clip]
                                         for file in ("per-clip.csv","conditions.csv")]))
    with (OUT/"sites.csv").open("w",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=details[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(details)
