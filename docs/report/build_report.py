"""Fills the department template (GML_Report_Format_2026) with the project report.

    python docs/report/build_report.py            # -> docs/report/AUV_Link_Guardian_Report.docx
    python docs/report/build_report.py --pages 1,2,3,5,9,23,49,53   # fill the TOC page numbers

Formatting rules from the template: chapter titles 16 pt, sub-headings 14 pt, paragraphs 12 pt,
Times New Roman, chapters numbered 1, 2, 3 ...  Code listings use Courier New so indentation stays readable
(set CODE_FONT = "Times New Roman" to follow the font rule literally).
"""
import argparse
import copy
import json
import pathlib
import re

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEMPLATE = HERE / "src" / "GML_Report_Format.docx"
OUT = HERE / "AUV_Link_Guardian_Report.docx"
FIG = HERE / "fig"
IMG = ROOT / "docs" / "presentation" / "img"
FONT, CODE_FONT = "Times New Roman", "Courier New"

TITLE = "AUV Link Guardian"
SUBTITLE = "Predicting Underwater Acoustic Communication Loss using Time-Sensitive SVM and Weighted KNN"
FULL_TITLE = f"{TITLE}: {SUBTITLE}"
STUDENTS = [("Mohammed Umar", "1MS24AD041"), ("Rishi Bhattacharjee", "1MS24AD051"),
            ("Syed Zainuddin", "1MS24AD063"), ("Yadavi Bhatia", "1MS24AD066")]

res = json.loads((ROOT / "reports/results.json").read_text())["results"]
ana = json.loads((ROOT / "reports/analysis.json").read_text())
stats = json.loads((ROOT / "reports/dataset_stats.json").read_text())


# ================================================================== low-level helpers
def set_font(run, size=12, bold=None, italic=None, name=FONT, color=None):
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), name)
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    run.font.color.rgb = RGBColor.from_string(color or "000000")
    return run


def rich(p, text, size=12, bold=False, italic=False):
    """Adds text with **bold** and *italic* spans."""
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", text):
        if not part:
            continue
        if part.startswith("**"):
            set_font(p.add_run(part[2:-2]), size, True, italic)
        elif part.startswith("*"):
            set_font(p.add_run(part[1:-1]), size, bold, True)
        else:
            set_font(p.add_run(part), size, bold, italic)
    return p


def fmt(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, before=0, after=6, line=1.15, keep_next=False, indent=None):
    pf = p.paragraph_format
    pf.alignment, pf.space_before, pf.space_after, pf.line_spacing = align, Pt(before), Pt(after), line
    pf.keep_with_next = keep_next
    if indent is not None:
        pf.left_indent = Inches(indent)
    return p


def outline(p, level):
    ppr = p._p.get_or_add_pPr()
    o = OxmlElement("w:outlineLvl")
    o.set(qn("w:val"), str(level))
    ppr.append(o)


class Report:
    def __init__(self, doc):
        self.d = doc
        self.chapter = 0
        self.fig = 0
        self.tab = 0
        self.sub = 0

    # -------------------------------------------------------------- structure
    def chapter_title(self, title):
        self.chapter += 1
        self.fig = self.tab = self.sub = self.eq = 0
        p = fmt(self.d.add_paragraph(), WD_ALIGN_PARAGRAPH.LEFT, 0, 18, 1.0, True)
        p.paragraph_format.page_break_before = True
        set_font(p.add_run(f"{self.chapter}. {title}"), 16, True)
        outline(p, 0)

    def heading(self, title):
        self.sub += 1
        p = fmt(self.d.add_paragraph(), WD_ALIGN_PARAGRAPH.LEFT, 12, 6, 1.0, True)
        set_font(p.add_run(f"{self.chapter}.{self.sub} {title}"), 14, True)
        outline(p, 1)

    def minor(self, title):
        p = fmt(self.d.add_paragraph(), WD_ALIGN_PARAGRAPH.LEFT, 8, 4, 1.0, True)
        set_font(p.add_run(title), 12, True)

    def para(self, text, **kw):
        return rich(fmt(self.d.add_paragraph(), **kw), text)

    def bullets(self, items, numbered=False):
        for i, it in enumerate(items, 1):
            p = fmt(self.d.add_paragraph(), after=3, indent=0.3)
            p.paragraph_format.first_line_indent = Inches(-0.25)
            rich(p, (f"{i}.\t" if numbered else "•\t") + it)
            p.paragraph_format.tab_stops.add_tab_stop(Inches(0.3))

    def equation(self, text, number=True):
        self.eq = getattr(self, "eq", 0) + 1
        p = fmt(self.d.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 4, 8, 1.0)
        set_font(p.add_run(text), 12, italic=True)
        if number:
            set_font(p.add_run(f"\t\t({self.chapter}.{self.eq})"), 12)

    # -------------------------------------------------------------- figures and tables
    def figure(self, path, caption, width=6.3):
        self.fig += 1
        p = fmt(self.d.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 6, 2, 1.0, True)
        p.add_run().add_picture(str(path), width=Inches(width))
        c = fmt(self.d.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 2, 10, 1.0)
        set_font(c.add_run(f"Figure {self.chapter}.{self.fig}: "), 12, True)
        rich(c, caption)
        return f"Figure {self.chapter}.{self.fig}"

    def next_fig(self, k=1):
        return f"Figure {self.chapter}.{self.fig + k}"

    def next_tab(self, k=1):
        return f"Table {self.chapter}.{self.tab + k}"

    def table(self, header, rows, caption, widths, size=11, align=None):
        self.tab += 1
        c = fmt(self.d.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 8, 4, 1.0, True)
        set_font(c.add_run(f"Table {self.chapter}.{self.tab}: "), 12, True)
        rich(c, caption)
        t = self.d.add_table(rows=1 + len(rows), cols=len(header))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        tblpr = t._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for b in ("top", "left", "bottom", "right", "insideH", "insideV"):
            e = OxmlElement(f"w:{b}")
            e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:color"), "808080")
            borders.append(e)
        tblpr.append(borders)
        for j, w in enumerate(widths):
            for cell in t.columns[j].cells:
                cell.width = Inches(w)
        for i, row in enumerate([header] + rows):
            for j, val in enumerate(row):
                cell = t.cell(i, j)
                p = cell.paragraphs[0]
                a = (align[j] if align else ("L" if j == 0 else "C"))
                fmt(p, {"L": WD_ALIGN_PARAGRAPH.LEFT, "C": WD_ALIGN_PARAGRAPH.CENTER, "R": WD_ALIGN_PARAGRAPH.RIGHT}[a], 1, 1, 1.0)
                rich(p, str(val), size, bold=(i == 0))
                if i == 0:
                    shd = OxmlElement("w:shd")
                    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), "D9E2F3")
                    cell._tc.get_or_add_tcPr().append(shd)
        # repeat header row on page breaks
        trpr = t.rows[0]._tr.get_or_add_trPr()
        h = OxmlElement("w:tblHeader"); h.set(qn("w:val"), "true"); trpr.append(h)
        fmt(self.d.add_paragraph(), after=4)
        return t

    def code(self, rel):
        text = (ROOT / rel).read_text().rstrip("\n").expandtabs(4)
        n = text.count("\n") + 1
        self.minor(f"Listing {self.chapter}.{self.sub}.{getattr(self, 'lst', 0) + 1}: {rel}  ({n} lines)")
        self.lst = getattr(self, "lst", 0) + 1
        p = fmt(self.d.add_paragraph(), WD_ALIGN_PARAGRAPH.LEFT, 0, 8, 1.0)
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), "F2F2F2")
        p._p.get_or_add_pPr().append(shd)
        lines = text.split("\n")
        for i, ln in enumerate(lines):
            r = set_font(p.add_run(ln), 8, name=CODE_FONT)
            if i < len(lines) - 1:
                r.add_break()


# ================================================================== front matter (template pages)
def copy_run(paragraph, like, text, bold=None):
    r = paragraph.add_run(text)
    if like is not None and like._element.rPr is not None:
        r._element.insert(0, copy.deepcopy(like._element.rPr))
    if bold is not None:
        r.bold = bold
    return r


def fill_front_matter(d):
    # ---- cover: project title
    cover = next(p for p in d.paragraphs if "PROJECT TOPIC" in p.text)
    runs = cover.runs
    runs[0].text = TITLE
    for r in runs[1:]:
        r.text = ""
    sub = copy_run(cover, runs[0], "")
    sub.add_break()
    sub.add_text(SUBTITLE)
    sub.font.size = Pt(14)
    sub.bold = True

    # ---- cover: submitted-by table (template has 3 rows, we need 4)
    t0 = d.tables[0]
    t0._tbl.append(copy.deepcopy(t0.rows[-1]._tr))
    for row, (name, usn) in zip(t0.rows, STUDENTS):
        for cell, val in zip(row.cells, (name, usn)):
            p = cell.paragraphs[-1]
            copy_run(p, p.runs[-1], " " + val, bold=False)

    # ---- certificate text
    cert = next(p for p in d.paragraphs if p.text.startswith("This is to certify"))
    plain = next(r for r in cert.runs if not r.bold)
    bold = next(r for r in cert.runs if r.bold)
    plain_rpr, bold_rpr = copy.deepcopy(plain._element.rPr), copy.deepcopy(bold._element.rPr)
    for r in list(cert.runs):
        r._element.getparent().remove(r._element)

    def add(text, b):
        r = cert.add_run(text)
        r._element.insert(0, copy.deepcopy(bold_rpr if b else plain_rpr))

    add("This is to certify that ", False)
    for i, (name, usn) in enumerate(STUDENTS):
        add(f"{name} (USN: {usn})", True)
        add(", " if i < len(STUDENTS) - 2 else (" and " if i == len(STUDENTS) - 2 else " "), False)
    add("have completed the ", False)
    add(f"“{FULL_TITLE}”", True)
    add(" as part of Technical Project Report.", False)

    # ---- certificate: submitted-by table (rows 3 and 4 are blank in the template)
    t1 = d.tables[1]
    for k in (2, 3):
        new = copy.deepcopy(t1.rows[1]._tr)
        t1.rows[k]._tr.addprevious(new)
        t1._tbl.remove(t1.rows[k + 1]._tr)
    for row, (name, usn) in zip(t1.rows, STUDENTS):
        for cell, val in zip(row.cells, (name, usn)):
            p = cell.paragraphs[-1]
            copy_run(p, p.runs[-1], " " + val, bold=False)

    # widen the name column so long names stay on one line
    grid = t1._tbl.tblGrid.findall(qn("w:gridCol"))
    for col, tw in zip(grid, (3000, 2200)):
        col.set(qn("w:w"), str(tw))
    for row in t1.rows:
        for cell, tw in zip(row.cells, (3000, 2200)):
            tcw = cell._tc.get_or_add_tcPr().get_or_add_tcW()
            tcw.set(qn("w:w"), str(tw)); tcw.set(qn("w:type"), "dxa")

    # ---- evaluation sheet
    t3 = d.tables[2]
    for i, (name, usn) in enumerate(STUDENTS, 1):
        for j, val in enumerate((str(i), usn, name)):
            p = t3.cell(i, j).paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_font(p.add_run(val), 10)


def fill_toc(d, pages):
    toc = d.tables[3]
    for i, pg in enumerate(pages):
        p = toc.cell(2 + i, 2).paragraphs[0]
        for r in list(p.runs):
            r._element.getparent().remove(r._element)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(p.add_run(str(pg)), 12)


def start_body_section(d):
    """Drop the template's instruction page and start a new section with page numbers from 1."""
    body = d.element.body
    toc = d.tables[3]._tbl
    sect = body.sectPr
    kids = list(body)
    for el in kids[kids.index(toc) + 1:]:
        if el is not sect:
            body.remove(el)
    p = OxmlElement("w:p")
    ppr = OxmlElement("w:pPr")
    ppr.append(copy.deepcopy(sect))
    p.append(ppr)
    toc.addnext(p)
    for tag in ("w:titlePg", "w:headerReference", "w:footerReference"):
        for e in sect.findall(qn(tag)):
            sect.remove(e)
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:start"), "1")
    cols = sect.find(qn("w:cols"))
    (cols.addprevious if cols is not None else sect.append)(pg)
    s = d.sections[-1]
    s.footer.is_linked_to_previous = False
    fp = s.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = set_font(fp.add_run(), 11)
    for kind, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        if kind:
            e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), kind)
        else:
            e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt
        r._element.append(e)


# ================================================================== content
def r1(k, key, f="{:.0f}"):
    return f.format(res[k][key])


def write(rp):
    B = ana["bootstrap_time_sensitive_minus_static"]
    lat = ana["latency_ms_per_sample"]
    lab = stats["labels"]

    # ------------------------------------------------------------------ 1 ABSTRACT
    rp.chapter_title("Abstract")
    rp.para(
        "Autonomous underwater vehicles (AUVs) talk to their control station through acoustic modems, because radio and "
        "satellite signals do not travel through sea water. This acoustic link is fragile: storms and passing ships raise the "
        "background noise, thermoclines bend sound away from the receiver, absorption grows with range and a draining battery "
        "lowers the transmit power, and operators normally discover a lost link only after it has dropped. This project, "
        "*AUV Link Guardian*, forecasts the loss of the link before it happens and recommends an action (continue, monitor, "
        "deploy a relay or return to the station) from seven onboard measurements: depth, distance, water temperature, salinity, "
        "acoustic signal strength, background noise and battery level. Because no large public dataset of AUV modem logs exists, "
        "we built a big-data pipeline in Apache Spark that simulates 8,000 one-hour missions (28.8 million rows at 1 Hz) inside "
        "7,185 real temperature and salinity profiles from the NOAA World Ocean Atlas 2023, using published acoustic models "
        "(Mackenzie sound speed, Ainslie–McColm absorption, Wenz ambient noise and the sonar equation). Spark also computes 28 "
        "causal features and forecast labels per mission, and Spark MLlib trains a logistic-regression baseline on all 18 million "
        "labelled training rows. Our contribution is to make two classical algorithms time-sensitive: a support vector machine "
        "whose kernel is a weighted sum of a snapshot kernel and a trend kernel, approximated with random Fourier features, and a "
        "weighted k-nearest-neighbour classifier that searches neighbours in the same composite space with a FAISS HNSW index and "
        "also estimates the time left before the loss. On 600 unseen test missions containing 416 loss events, with every model "
        f"held to at most 0.5 false alarms per hour, the time-sensitive SVM warns {B['svm']['mean_diff_s']:.0f} s earlier on "
        f"average than its static version (95 % confidence interval {B['svm']['ci95'][0]:.0f}–{B['svm']['ci95'][1]:.0f} s) and "
        f"the time-sensitive KNN {B['knn']['mean_diff_s']:.0f} s earlier ({B['knn']['ci95'][0]:.0f}–{B['knn']['ci95'][1]:.0f} s); "
        f"the share of losses warned at least 30 s ahead rises from {r1('svm_static', 'warned_30s_pct')} % to "
        f"{r1('svm_time_sensitive', 'warned_30s_pct')} % for the SVM. The complete system runs in real time (about 13 ms per "
        "sample) and is demonstrated through an interactive web application.", line=1.5)

    # ------------------------------------------------------------------ 2 INTRODUCTION
    rp.chapter_title("Introduction")
    rp.para(
        "Autonomous underwater vehicles are used for ocean surveys, pipeline and cable inspection, environmental monitoring and "
        "defence. Under water, electromagnetic waves are absorbed within metres, so GPS and radio are unavailable and the vehicle "
        "exchanges commands and status with a surface buoy or ship through an acoustic modem [1], [2]. The acoustic channel is one "
        "of the most difficult communication channels in use: its bandwidth is only a few kilohertz, sound travels at about "
        "1,500 m/s, and the signal-to-noise ratio (SNR) changes continuously with range, frequency-dependent absorption, "
        "refraction in layered water and ambient noise from wind, waves and shipping [1], [3]–[5]. When the SNR falls below the "
        "modem's decoding threshold the link is lost: the operator can no longer redirect the vehicle, call it home or reposition "
        "a relay, and the vehicle must fall back on pre-programmed behaviour. In current practice the loss is noticed only after "
        "it has happened. The problem addressed in this project is therefore to forecast, from the vehicle's own sensor readings, "
        "whether the acoustic link will be lost within the next few minutes, and to turn that forecast into a concrete "
        "recommendation such as deploying a relay node or returning to the station.", line=1.5)
    rp.para(
        "We frame the task as a three-class forecasting problem, STABLE, DEGRADED (loss within 180 s or a weak SNR) and HIGH LOSS "
        "RISK (loss within 60 s), over seven inputs sampled once per second. Our key observation is that the current SNR is not "
        "enough: two links with the same SNR can have very different futures if one is steady and the other is falling. We "
        "therefore design time-sensitive versions of the two classical methods required by the brief: a support vector machine "
        "whose kernel is a weighted sum of a state kernel and a trend kernel, and a weighted k-nearest-neighbour classifier that "
        "matches both the current state and its rate of change. To meet the big-data requirement and to obtain enough rare loss "
        "events, we use Apache Spark to generate and process 28.8 million rows of physically grounded telemetry driven by real "
        "NOAA ocean data. Models are compared fairly by fixing the false-alarm rate and measuring how many seconds of warning "
        "each gives. Chapter 3 reviews the literature, Chapter 4 presents the system design, Chapter 5 the novel algorithms and "
        "the complete implementation, Chapter 6 the results and Chapter 7 concludes.", line=1.5)

    # ------------------------------------------------------------------ 3 LITERATURE SURVEY
    rp.chapter_title("Literature Survey")
    rp.para(
        "**Underwater acoustic communication.** Stojanovic and Preisig [1] characterise the underwater acoustic channel: path "
        "loss depends on both distance and frequency, ambient noise falls with frequency, and the usable bandwidth and SNR vary "
        "with the environment. We adopt their link-budget view, SNR = source level − transmission loss − noise. Stojanovic [6] "
        "derives the relationship between capacity and distance, which explains why mid-frequency modems around 10–15 kHz suit "
        "kilometre ranges, so our modem uses a 12 kHz carrier. Akyildiz et al. [2] and Partan et al. [7] survey underwater "
        "networks and identify long delay, high and variable loss and intermittent connectivity as the main practical obstacles, "
        "which motivates predicting link availability. For the physics we use three standard empirical models: Mackenzie's "
        "nine-term sound-speed equation [3], the Ainslie–McColm absorption formula [4] and Wenz's ambient-noise spectra [5], as "
        "summarised in the textbooks of Urick [8] and Coates [9]. Real temperature and salinity profiles come from the World "
        "Ocean Atlas 2023 [10], [11]. Refraction across a thermocline can create shadow zones that need ray tracing such as "
        "Bellhop [12]; we approximate it with a heuristic penalty. From these papers we learnt which physical quantities drive "
        "link quality, and therefore which inputs and derived features a model needs.")
    rp.para(
        "**Machine-learning methods.** Cortes and Vapnik [13] introduced the soft-margin support vector machine, where a kernel "
        "defines similarity; a non-negative weighted sum of valid kernels is again a valid kernel, the basis of multiple kernel "
        "learning reviewed by Gönen and Alpaydın [15], and of our composite state-plus-trend kernel. Exact kernel SVMs scale "
        "quadratically with data size, so we use the random Fourier features of Rahimi and Recht [14], which let a linear SVM "
        "trained by stochastic gradient descent approximate an RBF-kernel SVM on hundreds of thousands of rows. Cover and Hart [16] "
        "showed that the nearest-neighbour error is at most twice the Bayes error, and Dudani [17] that weighting neighbours by "
        "distance improves it; our KNN weights votes by a distance kernel and, optionally, by how close each neighbour was to a "
        "loss. Real-time search over 300,000 points uses the HNSW graphs of Malkov and Yashunin [18] in FAISS [19]. Histogram "
        "gradient boosting, following LightGBM [20], is our strong non-kernel reference. Class imbalance can be handled by "
        "oversampling such as SMOTE [21]; we use stratified sampling and class weights instead. Apache Spark [22] and MLlib [23] "
        "give distributed processing and learning, scikit-learn [24] the in-memory learners, and the bootstrap [25] confidence "
        "intervals. We did not find prior work that forecasts the loss of an operational AUV link minutes ahead with classical, "
        "explainable algorithms that account for the rate of change, which is the gap this project addresses.")

    # ------------------------------------------------------------------ 4 DESIGN
    rp.chapter_title("Design")
    rp.heading("System architecture")
    rp.para(
        f"The system has an offline big-data part and an online part ({rp.next_fig()}). Offline, real ocean profiles feed a "
        "physics simulator that Apache Spark runs for thousands of missions in parallel; Spark then computes features and "
        "forecast labels for every second of every mission and stores them as Parquet, split by mission into training, validation "
        "and test sets. The models are trained on this store. Online, a FastAPI web application streams telemetry at 1 Hz through "
        "the same sensor-cleaning and feature code, scores it with the trained model and passes the risk to a rule-based "
        "decision layer that recommends an action. Using identical feature code offline and online guarantees that the model sees "
        "the same inputs in the demo as in training.")
    rp.figure(FIG / "fig_architecture.png", "System architecture: offline Spark pipeline (top) and online inference (bottom).")

    rp.heading("Inputs and data source")
    rp.para(
        f"All seven inputs from the problem statement are used ({rp.next_tab()}). Real ocean conditions come from the NOAA World "
        "Ocean Atlas 2023 (1° grid, annual mean temperature and salinity, down to 2,000 m). We keep the 38,143 ocean columns whose "
        "seafloor is deeper than 300 m; each simulated mission is placed in one of them, and 7,185 distinct locations were used.")
    rp.table(["Input", "Unit", "Why it affects the link"], [
        ["Water depth", "m", "Changes sound speed, absorption and whether the vehicle is above or below a thermocline"],
        ["Distance from station", "km", "Spreading and absorption grow with range"],
        ["Water temperature", "°C", "Main driver of sound speed; sharp changes (thermoclines) refract sound"],
        ["Salinity", "PSU", "Affects sound speed and absorption"],
        ["Acoustic signal strength", "dB", "Received level at the modem"],
        ["Background noise", "dB", "Wind, waves and ships raise the noise floor"],
        ["Battery level", "%", "Below 30 % the transmit power sags; also decides whether the vehicle can get home"],
    ], "The seven sensor inputs", [1.7, 0.6, 4.0])

    rp.heading("Acoustic simulation")
    rp.para(
        "Each mission is one hour of 1 Hz telemetry. The vehicle cruises at 1.2–2.5 m/s on an outbound, patrol or out-and-back "
        "track, dives between random target depths at 0.4 m/s, and is heaved by internal waves. In 35 % of missions a storm ramps "
        "the wind up by 6–15 m/s over 10–25 minutes; ships pass at random (on average 0.8 per mission), adding a noise bump of "
        "5–22 dB; the battery starts between 12 % and 100 % and drains with speed. The link budget follows the sonar equation:")
    rp.equation("SNR = SL − TL − NL")
    rp.equation("TL = 15·log₁₀(r) + α(f, T, S, z)·r + P_refraction")
    rp.equation("P_refraction = 12 dB · min(|c_station − c_vehicle| / 30, 1) · (1 − e^(−r / 2 km))")
    rp.para(
        "Here SL = 165 dB re 1 µPa at 1 m, reduced by up to 12 dB when the battery is below 30 %; TL uses practical spreading "
        "(k = 1.5), Ainslie–McColm absorption α at the 12 kHz carrier, and a refraction penalty that grows with the "
        "sound-speed contrast c (Mackenzie equation) between the station and the vehicle; NL is the Wenz/Coates noise spectrum "
        "(turbulence, shipping, wind and thermal noise) integrated over a 4 kHz band. Slow fading is an AR(1) process "
        "(ρ = 0.95, σ = 2 dB), and every sensor reading carries realistic measurement noise. The source level was calibrated "
        "so that about half of the missions experience a loss (47 %).")

    rp.heading("Big-data pipeline with Apache Spark")
    rp.para(
        f"{rp.next_tab()} lists the Spark stages. The whole pipeline runs on an 8 GB laptop (Spark 4.1 in local mode) under a hard "
        "10 GB disk budget that the code checks before every stage; changing one configuration value scales it to a cluster.")
    rp.table(["Stage", "Spark API", "Output", "Time"], [
        ["Simulate missions", "spark.range(8000).mapInPandas", "28.8 M raw rows (1.4 GB Parquet)", "144 s"],
        ["Features + labels", "groupBy(mission).applyInPandas", "28 features + labels (3.5 GB Parquet)", "395 s"],
        ["Dataset statistics", "Spark SQL", "class counts, losses per split, locations", "—"],
        ["Full-data baseline", "MLlib LogisticRegression", "trained on 18,006,358 rows", "502 s"],
    ], "Spark stages and run times", [1.45, 2.15, 2.1, 0.6])

    rp.heading("Label design")
    rp.para(
        "A **loss event** is a period of at least 10 s with true SNR below 5 dB (the modem cannot decode); recoveries shorter than "
        "60 s are merged into the same event. Labels look into the future and are used only for training and evaluation: "
        "**HIGH LOSS RISK** if a loss starts within 60 s, **DEGRADED** if a loss starts within 180 s or the smoothed SNR is "
        "below 12 dB, otherwise **STABLE**. Seconds already inside an outage are excluded, since there is nothing left to "
        f"predict. The classes are highly imbalanced ({rp.next_fig()}): only {lab['2'] / 1e6:.2f} M of the 25.7 M usable rows "
        "(1.9 %) are high risk.")
    rp.figure(FIG / "fig_class_balance.png", "Class distribution of the 28.8 M rows.", 5.2)

    rp.heading("Feature design")
    rp.para(
        f"Features are split into two blocks ({rp.next_tab()}). The **state block** describes the current moment; the **trend "
        f"block** describes how fast things are changing. {rp.next_fig()} shows why the trend matters: both links read 15 dB "
        "now, so a model that sees only the state must give them the same answer. All features are causal (they use only the "
        "present and past), which a unit test verifies by changing future samples and checking that past features do not change.")
    rp.table(["Block", "Features"], [
        ["State (10)", "SNR, signal, noise, distance, depth, temperature, salinity, battery, sound speed (Mackenzie), absorption (Ainslie–McColm)"],
        ["Trend (18)", "SNR slope over 10/30/60/120 s, SNR acceleration, SNR volatility (30 s), drop from the last minute's peak, "
         "fast-minus-slow moving-average gap, noise slope 30/120 s, signal slope 30/120 s, range rate, depth rate, temperature "
         "slope, sound-speed slope, battery drain rate, time-to-threshold (seconds until SNR reaches 5 dB at the current slope)"],
    ], "Feature blocks", [1.1, 5.2])
    rp.figure(FIG / "fig_same_snr.png", "Two links with the same SNR now but different futures.", 5.2)

    rp.heading("Model design")
    rp.para(
        "Six models are compared. The **static KNN** and **static SVM** see only the state block. The **time-sensitive KNN** "
        "and **time-sensitive SVM** (our contribution, Chapter 5) see both blocks through a weight α: α = 1 gives exactly the "
        "static model, so the comparison isolates the value of the trend information. **Gradient-boosted trees** "
        "(HistGradientBoosting, all 28 features, balanced classes) are a strong non-kernel reference, and a multinomial **Spark "
        "MLlib logistic regression** trained on all 18 M training rows shows that the pipeline trains at full scale.")

    rp.heading("Evaluation design")
    rp.bullets([
        "**Split by mission, not by row** (70/15/15): neighbouring seconds are almost identical, so a row split would leak.",
        "**Stratified training sample** of 600,000 rows (about 200,000 per class) for the in-memory models.",
        "**Hyper-parameters chosen on validation missions** (α ∈ {0.4, 0.6, 1}, urgency γ ∈ {0, 3}).",
        "**Matched false alarms:** an alert fires when the high-risk score stays above a threshold θ for 3 s. θ is tuned on "
        "validation missions so that each model makes at most 0.5 false alarms per hour (an alert more than 300 s before any loss).",
        "**Lead time** of a loss = seconds between the first alert in the 300 s before it and the loss (0 if missed). We report "
        "mean and median lead, the share of losses warned at all and at least 30 s ahead, plus per-second macro F1, recall, "
        "precision and the confusion matrix.",
        "**Significance:** paired bootstrap over whole test missions (2,000 resamples) for the improvement over the static model.",
    ])

    rp.heading("Decision layer")
    rp.para("The forecast is turned into an action by rules checked in order (first match wins):")
    rp.bullets([
        "Link already lost → **AUTONOMOUS RETURN** (the station can no longer send commands).",
        "Battery ≤ energy needed to get home → **RETURN TO STATION**, where needed % = (distance / cruise speed) × drain rate × 1.3 + 10 % reserve.",
        "HIGH LOSS RISK → **RETURN TO STATION** if the battery is within 5 % of that need, otherwise **DEPLOY RELAY**.",
        "DEGRADED → **MONITOR**; STABLE → **CONTINUE**.",
    ], numbered=True)

    rp.heading("Web application design")
    rp.para(
        "The demo is a FastAPI back end with a single-page front end. The user picks one of five real ocean locations, injects "
        "events (storm, passing ship, dive through the thermocline, 40 s sensor dropout), sets battery and mission length and "
        "launches a mission. The back end runs the real simulator, feature code, trained models and decision layer and returns "
        "the time series; the page animates the vehicle, the SNR chart, the risk, the countdown to loss, the recommended "
        "action, the battery check and a \"warning race\" comparing the time-sensitive and static models.")

    # ------------------------------------------------------------------ 5 IMPLEMENTATION
    rp.chapter_title("Implementation (Novel Idea, Algorithm)")
    rp.heading("Novel idea: time-sensitive kernels and neighbourhoods")
    rp.para(
        "Every sample a is split into a standardised state vector a_s (10 values) and trend vector a_t (18 values). The "
        "**time-sensitive SVM** uses the composite kernel")
    rp.equation("K(a, b) = α·exp(−γ_s‖a_s − b_s‖²) + (1 − α)·exp(−γ_t‖a_t − b_t‖²),   γ_s = 1/10, γ_t = 1/18")
    rp.para(
        "A non-negative weighted sum of positive semi-definite kernels is itself positive semi-definite, so K is a valid kernel "
        "and the usual SVM theory holds. To scale to 600,000 rows we approximate each RBF kernel with D = 400 random Fourier "
        "features, φ(x) = √(2/D)·cos(Wx + u) with W ~ N(0, 2γI) and u ~ U(0, 2π), and concatenate")
    rp.equation("z(a) = [ √α·φ_s(a_s),  √(1 − α)·φ_t(a_t) ],   so that  z(a)·z(b) ≈ K(a, b)")
    rp.para(
        "A linear SVM (hinge loss, one-vs-rest, L2 penalty 2·10⁻⁶) on z is then equivalent to a kernel SVM with K. The "
        "**time-sensitive weighted KNN** embeds each sample as e(a) = [√(α/10)·a_s, √((1 − α)/18)·a_t], so the squared "
        "Euclidean distance is α times the mean squared state difference plus (1 − α) times the mean squared trend difference. "
        "For a query it retrieves the k = 50 nearest training moments with a FAISS HNSW index and weights them by")
    rp.equation("w_j = exp(−d_j / h) · (1 + γ·exp(−ttl_j / τ)),   score_c = Σ_j w_j·[y_j = c] / Σ_j w_j")
    rp.para(
        "where d_j is the squared distance, h the median neighbour distance (an adaptive bandwidth), ttl_j the neighbour's "
        "recorded seconds until its loss, and τ = 60 s. The urgency term lets moments that were close to a loss vote louder. "
        "The neighbours' weighted mean ttl gives a live countdown to the expected loss. With α = 1 both models reduce to their "
        "ordinary static versions.")

    rp.heading("Algorithms")
    rp.minor("Algorithm 1: Training the time-sensitive SVM")
    rp.bullets([
        "Input: stratified training rows (state block S, trend block T, labels y), weight α, components D = 400, epochs E = 3.",
        "Standardise S and T with means and deviations from the training data.",
        "Draw random Fourier maps φ_s (γ = 1/10) and φ_t (γ = 1/18), each with D components.",
        "Compute balanced class weights w_c = n / (3·n_c).",
        "For each epoch, shuffle the rows; for each chunk of 50,000 rows build z = [√α·φ_s(S), √(1 − α)·φ_t(T)] and update a "
        "linear SGD classifier with hinge loss and sample weights (partial_fit).",
        "Output: the classifier; its decision value for the HIGH LOSS RISK class is the risk score.",
    ], numbered=True)
    rp.minor("Algorithm 2: Prediction with the time-sensitive weighted KNN")
    rp.bullets([
        "Fit: embed all training rows with e(·), add them to an HNSW index (32 links per node, efConstruction 80) and store "
        "labels and time-to-loss.",
        "For a new 1 Hz sample, compute its 28 features from the last 300 s of telemetry and embed it with e(·).",
        "Search the k = 50 nearest neighbours (efSearch 96) and compute weights w_j as in Equation 5.3.",
        "Class scores = weighted vote; countdown = weighted mean time-to-loss of neighbours that lost the link within 15 min.",
    ], numbered=True)
    rp.minor("Algorithm 3: Alert threshold tuning and event evaluation")
    rp.bullets([
        "Score every validation second; candidate thresholds θ = 90 quantiles (50 % to 99.99 %) of the risk score.",
        "Raise an alert when the score is ≥ θ for 3 consecutive seconds outside an outage.",
        "Count false alarms (alert onsets more than 300 s before any loss) per hour of working link.",
        "Choose the most lenient θ that keeps false alarms ≤ 0.5 per hour; apply it unchanged to the test missions.",
        "For each test loss with at least 120 s of working link before it, lead = seconds from the first alert in the preceding "
        "300 s to the loss, or 0 if none.",
    ], numbered=True)
    rp.minor("Algorithm 4: Decision layer")
    rp.bullets([
        "If the link is lost, return AUTONOMOUS RETURN.",
        "need ← (distance / 0.108 km per min) × max(drain rate, 0.05 % per min) × 1.3 + 10.",
        "If battery ≤ need, return RETURN TO STATION.",
        "If risk is HIGH, return RETURN TO STATION when battery ≤ need + 5, else DEPLOY RELAY (with the likely cause: noise, "
        "thermocline or range).",
        "If risk is DEGRADED return MONITOR, else CONTINUE.",
    ], numbered=True)

    rp.heading("Tools and environment")
    rp.table(["Component", "Technology"], [
        ["Language", "Python 3.12"],
        ["Big data", "Apache Spark 4.1.4 (PySpark, Spark SQL, MLlib), OpenJDK 17, Parquet via PyArrow 26"],
        ["Machine learning", "scikit-learn 1.9 (RBFSampler, SGDClassifier, HistGradientBoosting), FAISS 1.16 (HNSW)"],
        ["Data", "NOAA World Ocean Atlas 2023 NetCDF (netCDF4), NumPy 2.5, pandas 3.1, SciPy 1.18"],
        ["Application", "FastAPI 0.165 + Uvicorn, HTML/JavaScript front end with Plotly charts"],
        ["Testing", "pytest (12 tests: physics, causality, labels, cleaning, decision rules, API)"],
        ["Hardware", "Apple M1 laptop, 8 GB RAM; project capped at 10 GB of disk"],
    ], "Implementation environment", [1.5, 4.8])

    rp.heading("Complete source code")
    rp.para(
        "The project is organised as a Python package (src/auvcomms) used by the pipeline scripts (scripts/s01–s06), the web "
        "application (app/) and the tests. Run order: make setup, make ocean, make data, make train, make web. The complete "
        "source code follows; the third-party Plotly library bundled with the front end is not reproduced.")
    rp.lst = 0
    for f in ["config.yaml", "Makefile", "pyproject.toml", "requirements.txt",
              "src/auvcomms/config.py", "src/auvcomms/budget.py", "src/auvcomms/sparkutil.py", "src/auvcomms/physics.py",
              "src/auvcomms/ocean.py", "src/auvcomms/simulate.py", "src/auvcomms/features.py", "src/auvcomms/models.py",
              "src/auvcomms/evaluate.py", "src/auvcomms/decision.py", "src/auvcomms/scenario.py",
              "scripts/s01_ocean_profiles.py", "scripts/s02_generate_spark.py", "scripts/s03_features_spark.py",
              "scripts/s04_spark_lr.py", "scripts/s05_train_evaluate.py", "scripts/s06_analysis.py",
              "app/server.py", "app/static/index.html", "tests/test_core.py", "tests/test_api.py", "scripts/record_demo.py"]:
        rp.code(f)

    # ------------------------------------------------------------------ 6 RESULTS
    rp.chapter_title("Results and Discussions")
    rp.heading("Dataset")
    sp = {r["split"]: r for r in stats["by_split"]}
    rp.para(
        f"{rp.next_tab()} summarises the dataset produced by the Spark pipeline and {rp.next_fig()} shows the pipeline output. "
        "About 47 % of missions contain at least one loss, giving 8,218 loss events in total: enough rare events to train on "
        "and to evaluate with confidence intervals.")
    rp.table(["Split", "Missions", "Rows", "Loss events", "Share of seconds in outage"], [
        [s.capitalize(), f"{sp[s]['missions']:,}", f"{sp[s]['rows']:,}", f"{sp[s]['loss_events']:,}", f"{sp[s]['outage_share'] * 100:.1f} %"]
        for s in ("train", "val", "test")] + [["Total", "8,000", "28,800,000", "8,218", "10.8 %"]],
        "Dataset generated with Spark (7,185 distinct ocean locations, 4.9 GB of Parquet)", [1.0, 1.0, 1.4, 1.1, 1.8])
    rp.figure(FIG / "snap_spark.png", "Pipeline output: disk-budget checks, dataset size and the Spark MLlib full-data model.")

    rp.heading("Hyper-parameter selection on validation missions")
    rp.para(
        f"{rp.next_fig()} shows the grid search on 300 validation missions (218 loss events). Moving from α = 1 (static) to "
        "α = 0.6 increases the mean lead time from 32 s to 45 s for KNN and from 21 s to 42 s for SVM, so mixing 60 % state and "
        "40 % trend similarity is best for both models. Putting even more weight on the trend (α = 0.4) helps less, because "
        "the current level of the SNR still matters. The urgency weighting (γ = 3) helped only at α = 0.4 (37 s to 41 s) and "
        "slightly hurt at α = 0.6 (45 s to 41 s), so the final KNN uses γ = 0; we report this negative result honestly.")
    rp.figure(FIG / "fig_ablation.png", "Validation grid: mean lead time for each α and γ.", 5.6)

    rp.heading("Test results")
    names = {"knn_static": "KNN static", "knn_time_sensitive": "KNN time-sensitive", "svm_static": "SVM static",
             "svm_time_sensitive": "SVM time-sensitive", "gbm_all_features": "GBM (all features)", "spark_lr_full_data": "Spark MLlib LR (18 M rows)"}
    rows = []
    for k, n in names.items():
        r = res[k]
        b = "**" if "time_sensitive" in k else ""
        rows.append([f"{b}{n}{b}", f"{r['mean_lead_s']:.0f}", f"{r['median_lead_s']:.0f}", f"{r['warned_pct']:.0f}",
                     f"{r['warned_30s_pct']:.0f}", f"{r['false_alarms_per_h']:.2f}", f"{r['macro_f1']:.3f}",
                     f"{r['recall_high_risk']:.2f}", f"{r['precision_high_risk']:.2f}"])
    rp.para(
        f"{rp.next_tab()} and {rp.next_fig()} give the results on 600 unseen test missions (2.16 M rows, 416 loss events). At a "
        f"comparable false-alarm rate, the time-sensitive SVM raises the mean warning from {r1('svm_static', 'mean_lead_s')} s to "
        f"{r1('svm_time_sensitive', 'mean_lead_s')} s and the share of losses warned at least 30 s ahead from "
        f"{r1('svm_static', 'warned_30s_pct')} % to {r1('svm_time_sensitive', 'warned_30s_pct')} %; it also has the best "
        "macro F1 of the kernel and instance-based models (0.696). The time-sensitive KNN raises the mean warning from "
        f"{r1('knn_static', 'mean_lead_s')} s to {r1('knn_time_sensitive', 'mean_lead_s')} s while cutting false alarms from "
        "0.71 to 0.51 per hour. Gradient-boosted trees using all 28 features are the strongest model overall (66 s); the Spark "
        "MLlib model, trained on 30 times more rows, is limited by being linear (35 s).")
    rp.table(["Model", "Mean lead (s)", "Median lead (s)", "Warned (%)", "Warned ≥ 30 s (%)", "False alarms / h",
              "Macro F1", "Recall (high)", "Precision (high)"], rows,
             "Test results (600 missions, 416 loss events)", [1.55, 0.6, 0.65, 0.6, 0.7, 0.65, 0.55, 0.6, 0.7], size=9.5)
    rp.figure(FIG / "fig_results.png", "Mean warning time and share of losses warned at least 30 s ahead (test missions).")
    rp.figure(FIG / "snap_train.png", "Training and evaluation output (make train).")

    rp.heading("Confusion matrices")
    rp.para(
        f"{rp.next_fig()} shows the per-second confusion matrices, normalised by row (true class), at the tuned alert threshold. "
        "STABLE and DEGRADED are recognised well (88–95 %). HIGH LOSS RISK is the hard class: most high-risk seconds are "
        "predicted as DEGRADED, the neighbouring class, which still triggers MONITOR. The time-sensitive SVM more than doubles "
        "high-risk recall (12.2 % to 30.2 %) and improves precision (42 % to 57 %), while the dangerous error of calling a "
        "high-risk second STABLE falls from 126 to 37 seconds out of 35,940. Per-second recall looks low because the threshold "
        "is deliberately strict (≤ 0.5 false alarms per hour); for an operator the event-level lead time is what matters.")
    rp.figure(FIG / "fig_confusion.png", "Row-normalised confusion matrices on the test missions (rows: true class).")

    rp.heading("Statistical significance")
    rp.para(
        f"{rp.next_fig()} shows the paired bootstrap confidence intervals of the extra warning time. For the SVM the gain is "
        f"{B['svm']['mean_diff_s']:.0f} s (95 % CI {B['svm']['ci95'][0]:.0f}–{B['svm']['ci95'][1]:.0f} s) and for the KNN "
        f"{B['knn']['mean_diff_s']:.0f} s ({B['knn']['ci95'][0]:.0f}–{B['knn']['ci95'][1]:.0f} s); none of the 2,000 "
        "resamples for the SVM, and only 0.05 % for the KNN, showed no gain, so both improvements are statistically significant. "
        f"The same test for gradient boosting (all features versus state features only) gives {B['gbm']['mean_diff_s']:.0f} s "
        f"({B['gbm']['ci95'][0]:.0f}–{B['gbm']['ci95'][1]:.0f} s): the trend features help every model family.")
    rp.figure(FIG / "fig_bootstrap.png", "Extra warning time of the trend-aware model over its static version, with 95 % CIs.", 5.4)

    rp.heading("Which losses can be predicted")
    rp.para(
        f"Each test loss was attributed to its dominant cause ({rp.next_fig()}). Approaching ships and building storms raise the "
        "noise over minutes, which the trend block sees early: for ships the mean warning jumps from 17 s to 55 s (KNN) and "
        "from 18 s to 57 s (SVM). Thermocline crossings improve from 0 s to 44 s for the SVM, though there are only 13 such "
        "events. Losses caused by random deep fades at long range remain hard for every model and form the honest ceiling of "
        "the approach.")
    rp.figure(FIG / "fig_by_cause.png", "Mean warning time by cause of the loss (test missions).")

    rp.heading("Real-time performance")
    rp.table(["Step (per 1 Hz sample)", "Latency (ms)"], [
        ["Feature computation (last 300 s)", f"{lat['features_ms']:.1f}"],
        ["Time-sensitive KNN inference", f"{lat['knn_time_sensitive_ms']:.2f}"],
        ["Static KNN inference", f"{lat['knn_static_ms']:.2f}"],
        ["Time-sensitive SVM inference", f"{lat['svm_time_sensitive_ms']:.2f}"],
        ["Static SVM inference", f"{lat['svm_static_ms']:.2f}"],
    ], "Latency per telemetry sample", [3.2, 1.3])
    rp.para("A full prediction takes about 13 ms, far below the 1,000 ms sampling interval, so the system can run on board.")

    rp.heading("Application snapshots")
    rp.para(
        f"{rp.next_fig()} shows the key moment of the demo mission (North Atlantic, storm from minute 12). At minute 28 the "
        "time-sensitive model already reports HIGH LOSS RISK with a countdown and recommends DEPLOY RELAY because the battery "
        "can cover it, while the static model still reports DEGRADED.")
    rp.figure(IMG / "mission_control.png", "Mission control at minute 28: time-sensitive model in HIGH LOSS RISK, static model still DEGRADED.", 5.6)
    rp.para(
        f"{rp.next_fig()} shows the same mission after the link is lost. The vehicle switches to AUTONOMOUS RETURN, and the "
        "warning race records 139 s of warning from the time-sensitive model versus 40 s from the static model for the first "
        "loss, and 265 s versus 166 s for the second.")
    rp.figure(FIG / "snap_mission.png", "After the loss: SNR chart with alerts and outages, and the warning race.")
    rp.para(f"{rp.next_fig()} shows the \"How it works\" section, which explains the pipeline, physics and ML idea, and "
            f"{rp.next_fig(2)} the results section of the application.")
    rp.figure(FIG / "snap_how.png", "\"How it works\" section of the application.")
    rp.figure(FIG / "snap_results_top.png", "Results section of the application (test-set charts and table).")
    rp.figure(FIG / "snap_tests.png", "All 12 automated tests pass (make test).")

    rp.heading("Discussion")
    rp.para(
        "The results support the central hypothesis: the rate at which the link deteriorates carries information the current "
        "snapshot does not. Making SVM and KNN time-sensitive gives significantly earlier warnings at the same false-alarm "
        "rate, and the same trend features add 44 s to gradient boosting. Gradient boosting remains the best single model, "
        "which is expected for tabular data with interacting features; our contribution is showing how to bring temporal "
        "information into kernel- and distance-based methods, which are easier to explain (similar past situations, a "
        "similarity weight α) and also provide a countdown. The median lead time is low for some models because many losses "
        "are sudden fades that no model can foresee. The main limitations are that the telemetry is simulated (the ocean data "
        "and acoustic formulas are real, but no large public dataset of AUV modem logs exists), refraction is a heuristic rather "
        "than ray tracing, the ocean data are annual averages without seasons, and only deep water (seafloor > 300 m) is modelled.")

    # ------------------------------------------------------------------ 7 CONCLUSION
    rp.chapter_title("Conclusion")
    rp.para(
        "This project built AUV Link Guardian, an end-to-end system that forecasts the loss of an underwater vehicle's acoustic "
        "link and recommends whether to continue, monitor, deploy a relay or return to the station. Using Apache Spark we "
        "generated and processed 28.8 million rows of physically grounded telemetry in 7,185 real ocean locations and trained "
        "models up to the full 18 million-row training set. Our novel time-sensitive SVM (a composite state-plus-trend kernel "
        "with random Fourier features) and time-sensitive weighted KNN (a composite metric with FAISS HNSW search and a "
        f"time-to-loss countdown) gave {B['svm']['mean_diff_s']:.0f} s and {B['knn']['mean_diff_s']:.0f} s more warning than "
        "their static versions at the same false-alarm rate, both statistically significant, and the time-sensitive SVM warned "
        f"{r1('svm_time_sensitive', 'warned_30s_pct')} % of losses at least 30 s ahead compared with "
        f"{r1('svm_static', 'warned_30s_pct')} %. The system runs in about 13 ms per sample and is demonstrated in an interactive "
        "web application. Future work is to validate the models on real sea-trial modem logs, replace the refraction heuristic "
        "with Bellhop ray tracing, add seasonal and shallow-water conditions, and compare with sequence models such as LSTMs "
        "and temporal convolutional networks.", line=1.5)

    # ------------------------------------------------------------------ 8 REFERENCES
    rp.chapter_title("References")
    refs = [
        "M. Stojanovic and J. Preisig, “Underwater acoustic communication channels: Propagation models and statistical characterization,” *IEEE Communications Magazine*, vol. 47, no. 1, pp. 84–89, 2009.",
        "I. F. Akyildiz, D. Pompili and T. Melodia, “Underwater acoustic sensor networks: research challenges,” *Ad Hoc Networks*, vol. 3, no. 3, pp. 257–279, 2005.",
        "K. V. Mackenzie, “Nine-term equation for sound speed in the oceans,” *Journal of the Acoustical Society of America*, vol. 70, no. 3, pp. 807–812, 1981.",
        "M. A. Ainslie and J. G. McColm, “A simplified formula for viscous and chemical absorption in sea water,” *Journal of the Acoustical Society of America*, vol. 103, no. 3, pp. 1671–1672, 1998.",
        "G. M. Wenz, “Acoustic ambient noise in the ocean: Spectra and sources,” *Journal of the Acoustical Society of America*, vol. 34, no. 12, pp. 1936–1956, 1962.",
        "M. Stojanovic, “On the relationship between capacity and distance in an underwater acoustic communication channel,” *ACM SIGMOBILE Mobile Computing and Communications Review*, vol. 11, no. 4, pp. 34–43, 2007.",
        "J. Partan, J. Kurose and B. N. Levine, “A survey of practical issues in underwater networks,” *ACM SIGMOBILE Mobile Computing and Communications Review*, vol. 11, no. 4, pp. 23–33, 2007.",
        "R. J. Urick, *Principles of Underwater Sound*, 3rd ed. New York: McGraw-Hill, 1983.",
        "R. F. W. Coates, *Underwater Acoustic Systems*. London: Macmillan, 1990.",
        "R. A. Locarnini et al., “World Ocean Atlas 2023, Volume 1: Temperature,” *NOAA Atlas NESDIS 89*, 2024.",
        "J. R. Reagan et al., “World Ocean Atlas 2023, Volume 2: Salinity,” *NOAA Atlas NESDIS 90*, 2024.",
        "M. B. Porter, “The BELLHOP manual and user's guide: Preliminary draft,” Heat, Light, and Sound Research, Inc., La Jolla, CA, 2011.",
        "C. Cortes and V. Vapnik, “Support-vector networks,” *Machine Learning*, vol. 20, no. 3, pp. 273–297, 1995.",
        "A. Rahimi and B. Recht, “Random features for large-scale kernel machines,” in *Advances in Neural Information Processing Systems 20 (NIPS)*, pp. 1177–1184, 2007.",
        "M. Gönen and E. Alpaydın, “Multiple kernel learning algorithms,” *Journal of Machine Learning Research*, vol. 12, pp. 2211–2268, 2011.",
        "T. Cover and P. Hart, “Nearest neighbor pattern classification,” *IEEE Transactions on Information Theory*, vol. 13, no. 1, pp. 21–27, 1967.",
        "S. A. Dudani, “The distance-weighted k-nearest-neighbor rule,” *IEEE Transactions on Systems, Man, and Cybernetics*, vol. SMC-6, no. 4, pp. 325–327, 1976.",
        "Y. A. Malkov and D. A. Yashunin, “Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs,” *IEEE Transactions on Pattern Analysis and Machine Intelligence*, vol. 42, no. 4, pp. 824–836, 2020.",
        "J. Johnson, M. Douze and H. Jégou, “Billion-scale similarity search with GPUs,” *IEEE Transactions on Big Data*, vol. 7, no. 3, pp. 535–547, 2021.",
        "G. Ke et al., “LightGBM: A highly efficient gradient boosting decision tree,” in *Advances in Neural Information Processing Systems 30 (NeurIPS)*, pp. 3146–3154, 2017.",
        "N. V. Chawla, K. W. Bowyer, L. O. Hall and W. P. Kegelmeyer, “SMOTE: Synthetic minority over-sampling technique,” *Journal of Artificial Intelligence Research*, vol. 16, pp. 321–357, 2002.",
        "M. Zaharia et al., “Apache Spark: A unified engine for big data processing,” *Communications of the ACM*, vol. 59, no. 11, pp. 56–65, 2016.",
        "X. Meng et al., “MLlib: Machine learning in Apache Spark,” *Journal of Machine Learning Research*, vol. 17, no. 34, pp. 1–7, 2016.",
        "F. Pedregosa et al., “Scikit-learn: Machine learning in Python,” *Journal of Machine Learning Research*, vol. 12, pp. 2825–2830, 2011.",
        "B. Efron and R. J. Tibshirani, *An Introduction to the Bootstrap*. New York: Chapman & Hall, 1993.",
    ]
    for i, r in enumerate(refs, 1):
        p = fmt(rp.d.add_paragraph(), WD_ALIGN_PARAGRAPH.LEFT, 0, 6, 1.15, indent=0.45)
        p.paragraph_format.first_line_indent = Inches(-0.45)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(0.45))
        rich(p, f"[{i}]\t{r}")


def crop_results_snapshot():
    from PIL import Image
    im = Image.open(FIG / "snap_results.png")
    w, h = im.size
    im.crop((0, 0, w, int(h * 0.42))).save(FIG / "snap_results_top.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", default="", help="comma-separated page numbers for the 8 TOC entries")
    a = ap.parse_args()
    crop_results_snapshot()
    d = Document(str(TEMPLATE))
    fill_front_matter(d)
    if a.pages:
        fill_toc(d, a.pages.split(","))
    start_body_section(d)
    write(Report(d))
    d.core_properties.title = FULL_TITLE
    d.core_properties.author = ", ".join(n for n, _ in STUDENTS)
    d.save(str(OUT))
    print("written", OUT)
