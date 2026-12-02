// Builds AUV_Link_Guardian.pptx (12 slides).   cd docs/presentation && node build_deck.js
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const { applyTheme } = require("./apply_theme.js");

const THEME = {
  name: "Deep Ocean",
  headFontFace: "Arial",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "06121F", lt1: "FFFFFF", dk2: "0F2340", lt2: "E6F1FF",
    accent1: "3EE0CF", accent2: "5AA9FF", accent3: "FF5A5F", accent4: "FFB547", accent5: "3DDC97", accent6: "8AA4C4",
    hlink: "5AA9FF", folHlink: "C77DFF",
  },
};
const HEX = THEME.colors;
const MUTED = "8AA4C4", GRID = "1D3A5F", PANEL = "0F2340", PANEL2 = "16305A";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.title = "AUV Link Guardian - ML Project";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

// ------------------------------------------------------------------ layouts
pres.defineSlideMaster({
  title: "Title Dark",
  background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 2.0, w: 6.4, h: 1.6, fontSize: 48, bold: true, color: C.background2, valign: "top", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.7, y: 3.65, w: 6.2, h: 1.3, fontSize: 20, color: C.accent6, valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "Content Dark",
  background: { color: C.text1 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85, fontSize: 30, bold: true, color: C.background2, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: "AUV Link Guardian  ·  ML Project", options: { x: 0.6, y: 7.0, w: 5, h: 0.3, fontSize: 10, color: C.accent6, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent6, align: "right" },
});

// ------------------------------------------------------------------ helpers
const iconCache = {};
async function icon(name, color = "FFFFFF", size = 256) {
  const k = name + color;
  if (!iconCache[k]) {
    const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(fa[name], { color: "#" + color, size: String(size) }));
    const buf = await sharp(Buffer.from(svg)).png().toBuffer();
    iconCache[k] = "image/png;base64," + buf.toString("base64");
  }
  return iconCache[k];
}
async function iconCircle(slide, name, x, y, d, fill, id) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { type: "none" }, objectName: id + "-circle" });
  const p = d * 0.25;
  slide.addImage({ data: await icon(name, "06121F"), x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p, objectName: id + "-icon" });
}
function card(slide, x, y, w, h, id, fill = PANEL) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { color: GRID, width: 0.75 }, objectName: id });
}
function txt(slide, text, opts) {
  slide.addText(text, { isTextBox: true, margin: 0, fontSize: 14, color: C.background2, valign: "top", ...opts });
}
const chartText = { catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", titleFontFace: "+mn-lt", legendFontFace: "+mn-lt" };
const chartBase = () => ({
  ...chartText,
  catAxisLabelColor: MUTED, valAxisLabelColor: MUTED, catAxisLabelFontSize: 11, valAxisLabelFontSize: 10,
  valGridLine: { color: GRID, size: 0.75 }, catGridLine: { style: "none" },
  catAxisLineShow: false, valAxisLineShow: false,
  showTitle: true, titleColor: "E6F1FF", titleFontSize: 13,
  dataLabelColor: "E6F1FF", dataLabelFontSize: 11,
});

(async () => {
  // ================================================================== 1. TITLE
  pres.addSection({ title: "Introduction" });
  let s = pres.addSlide({ masterName: "Title Dark", sectionTitle: "Introduction" });
  txt(s, "MACHINE LEARNING PRESENTATION", { x: 0.7, y: 1.35, w: 6, h: 0.4, fontSize: 14, bold: true, color: C.accent1, charSpacing: 3, objectName: "eyebrow" });
  s.addText("AUV Link Guardian", { placeholder: "title" });
  s.addText("Predicting underwater communication loss before it happens, with time-sensitive SVM and weighted KNN", { placeholder: "body" });
  const tags = ["Big data · Apache Spark", "28.8 M telemetry rows", "Real NOAA ocean data"];
  tags.forEach((t, i) => {
    const x = 0.7 + i * 2.15;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 5.25, w: 2.0, h: 0.45, rectRadius: 0.22, fill: { color: PANEL2 }, line: { type: "none" }, objectName: `tag-${i}` });
    txt(s, t, { x, y: 5.25, w: 2.0, h: 0.45, fontSize: 12, align: "center", valign: "middle", color: C.background2, objectName: `tag-${i}-text` });
  });
  txt(s, "Mohammed Umar (1MS24AD041)  ·  Rishi Bhattacharjee (1MS24AD051)  ·  Syed Zainuddin (1MS24AD063)  ·  Yadavi Bhatia (1MS24AD066)", { x: 0.7, y: 6.05, w: 12, h: 0.35, fontSize: 13, color: C.background2, objectName: "team" });
  txt(s, "Machine Learning AD51  ·  Dept. of AI and Data Science, Ramaiah Institute of Technology  ·  Guide: Dr. Sowmya BJ  ·  Sept–Dec 2026", { x: 0.7, y: 6.5, w: 12, h: 0.35, fontSize: 12, color: C.accent6, objectName: "footer-course" });
  s.addImage({ path: "img/ocean.png", x: 7.45, y: 1.35, w: 5.3, h: 5.3 * 472 / 732, objectName: "hero-ocean",
    shadow: { type: "outer", color: "000000", blur: 12, offset: 4, angle: 90, opacity: 0.5 } });
  txt(s, "Live system: the time-sensitive model flags HIGH LOSS RISK minutes into a building storm", { x: 7.45, y: 4.95, w: 5.3, h: 0.5, fontSize: 11, italic: true, color: C.accent6, objectName: "hero-caption" });
  s.addNotes("Introduce the project as an ML project first. One sentence: we predict when an underwater vehicle's acoustic link to its control station will drop, early enough to act. The ML contribution is making SVM and KNN time-sensitive, i.e. aware of how fast the signal is deteriorating. It runs at big-data scale with Spark on 28.8 million rows built on real NOAA ocean data.");

  // ================================================================== 2. PROBLEM
  pres.addSection({ title: "Problem" });
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Problem" });
  s.addText("Underwater, losing the link means losing control", { placeholder: "title" });
  txt(s, [
    { text: "Radio and GPS don't work underwater. ", options: { bold: true, breakLine: true } },
    { text: "Autonomous underwater vehicles (AUVs) talk to their control station with sound, through acoustic modems.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 8 } },
    { text: "The link fails often and without warning. ", options: { bold: true, breakLine: true } },
    { text: "When it drops, the operator can't redirect the vehicle, call it home, or reposition a relay. Today the loss is noticed only after it happens.", options: {} },
  ], { x: 0.6, y: 1.45, w: 5.3, h: 3.2, fontSize: 17, color: C.background2, paraSpaceAfter: 4 });
  card(s, 0.6, 4.95, 5.3, 1.65, "goal-card", PANEL2);
  txt(s, "GOAL", { x: 0.85, y: 5.12, w: 2, h: 0.3, fontSize: 12, bold: true, color: C.accent1, charSpacing: 2, objectName: "goal-label" });
  txt(s, "Warn early enough to deploy a relay or bring the vehicle home, using only data the vehicle already measures.", { x: 0.85, y: 5.45, w: 4.85, h: 1.0, fontSize: 16, color: C.background2, objectName: "goal-text" });
  const causes = [
    ["FaCloudShowersHeavy", "Storms", "Wind and waves raise ocean noise and drown the signal", HEX.accent2],
    ["FaShip", "Ship traffic", "Engine noise from passing vessels swamps the modem band", HEX.accent4],
    ["FaTemperatureLow", "Thermoclines", "Sharp temperature layers bend sound away from the station", HEX.accent1],
    ["FaRulerHorizontal", "Range", "Sound spreads and is absorbed with every kilometre", HEX.accent5],
    ["FaBatteryQuarter", "Battery", "Low charge reduces transmit power", HEX.accent3],
  ];
  txt(s, "WHAT BREAKS THE LINK", { x: 6.6, y: 1.45, w: 6, h: 0.3, fontSize: 12, bold: true, color: C.accent6, charSpacing: 2, objectName: "causes-label" });
  for (let i = 0; i < causes.length; i++) {
    const [ic, head, body, col] = causes[i];
    const y = 1.9 + i * 0.98;
    card(s, 6.6, y, 6.1, 0.84, `cause-${i}`);
    await iconCircle(s, ic, 6.78, y + 0.14, 0.56, col, `cause-${i}`);
    txt(s, head, { x: 7.55, y: y + 0.1, w: 4.9, h: 0.32, fontSize: 16, bold: true, objectName: `cause-${i}-head` });
    txt(s, body, { x: 7.55, y: y + 0.43, w: 4.95, h: 0.32, fontSize: 13, color: C.accent6, objectName: `cause-${i}-body` });
  }
  s.addNotes("Explain why this matters: no radio or GPS underwater, only sound. Five things break the acoustic link: storms (noise), ships (noise), thermoclines (refraction), range (spreading + absorption) and battery (transmit power). Today operators find out after the fact. Our goal: an early warning from the vehicle's own sensors.");

  // ================================================================== 3. ML FORMULATION
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Problem" });
  s.addText("Framing it as a machine-learning forecasting problem", { placeholder: "title" });
  txt(s, "INPUTS · 7 SENSORS AT 1 Hz", { x: 0.6, y: 1.45, w: 4, h: 0.3, fontSize: 12, bold: true, color: C.accent6, charSpacing: 2, objectName: "inputs-label" });
  const inputs = ["Water depth", "Distance from station", "Water temperature", "Salinity", "Acoustic signal strength", "Background noise", "Battery level"];
  inputs.forEach((t, i) => {
    const y = 1.85 + i * 0.6;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y, w: 2.9, h: 0.48, rectRadius: 0.1, fill: { color: PANEL }, line: { color: GRID, width: 0.75 }, objectName: `in-${i}` });
    txt(s, t, { x: 0.75, y, w: 2.7, h: 0.48, fontSize: 14, valign: "middle", objectName: `in-${i}-t` });
  });
  s.addShape(pres.shapes.RIGHT_ARROW, { x: 3.7, y: 3.65, w: 0.6, h: 0.5, fill: { color: HEX.accent1 }, line: { type: "none" }, objectName: "arrow-1" });
  txt(s, "OUTPUT · RISK CLASS (FORECAST)", { x: 4.5, y: 1.45, w: 4, h: 0.3, fontSize: 12, bold: true, color: C.accent6, charSpacing: 2, objectName: "outputs-label" });
  const outs = [
    ["STABLE", "No loss expected in the next 3 min", HEX.accent5],
    ["DEGRADED", "Loss within 180 s, or SNR < 12 dB", HEX.accent4],
    ["HIGH LOSS RISK", "Loss within the next 60 s", HEX.accent3],
  ];
  outs.forEach(([h, b, col], i) => {
    const y = 1.85 + i * 1.05;
    card(s, 4.5, y, 3.6, 0.9, `out-${i}`);
    s.addShape(pres.shapes.OVAL, { x: 4.68, y: y + 0.3, w: 0.3, h: 0.3, fill: { color: col }, line: { type: "none" }, objectName: `out-${i}-dot` });
    txt(s, h, { x: 5.12, y: y + 0.1, w: 2.9, h: 0.35, fontSize: 15, bold: true, color: col, objectName: `out-${i}-h` });
    txt(s, b, { x: 5.12, y: y + 0.47, w: 2.9, h: 0.35, fontSize: 12, color: C.accent6, objectName: `out-${i}-b` });
  });
  card(s, 4.5, 5.1, 3.6, 1.55, "action-card", PANEL2);
  txt(s, [
    { text: "+ Decision layer", options: { bold: true, color: C.accent1, breakLine: true } },
    { text: "Risk + battery needed to get home → CONTINUE · MONITOR · DEPLOY RELAY · RETURN", options: { fontSize: 13 } },
  ], { x: 4.7, y: 5.25, w: 3.25, h: 1.3, fontSize: 15, objectName: "action-text" });
  s.addChart(pres.charts.BAR, [{ name: "Rows", labels: ["STABLE", "DEGRADED", "HIGH LOSS RISK", "In outage (excluded)"], values: [22.14, 3.07, 0.49, 3.10] }], {
    x: 8.5, y: 1.45, w: 4.25, h: 3.9, barDir: "bar", objectName: "class-chart", ...chartBase(),
    title: "Class balance (millions of rows)", chartColors: [HEX.accent5, HEX.accent4, HEX.accent3, MUTED],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", showLegend: false, valAxisHidden: true, valGridLine: { style: "none" },
    catAxisOrientation: "maxMin", barGapWidthPct: 45,
  });
  txt(s, [
    { text: "High-risk is only 1.7 % of rows. ", options: { bold: true, color: C.accent3 } },
    { text: "Handled with stratified sampling, balanced class weights and a tuned alert threshold.", options: {} },
  ], { x: 8.6, y: 5.5, w: 4.1, h: 1.1, fontSize: 14, objectName: "imbalance-note" });
  s.addNotes("This slide turns the problem into ML. Seven sensor inputs at 1 Hz. The label is a FORECAST, not a detection: HIGH LOSS RISK means the link will drop within 60 s. A loss = SNR below 5 dB for at least 10 s. Seconds already inside an outage are excluded (nothing to predict). Class imbalance: high risk is only 1.7%, so we use stratified sampling, balanced class weights and a threshold tuned on validation data. A decision layer turns risk + battery into an action.");

  // ================================================================== 4. SOLUTION
  pres.addSection({ title: "Solution" });
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Solution" });
  s.addText("Solution: a physics-grounded, time-aware early warning", { placeholder: "title" });
  const steps = [
    ["FaGlobeAmericas", "Real ocean data", "NOAA World Ocean Atlas 2023 temperature + salinity profiles"],
    ["FaServer", "Spark simulation", "8,000 missions × 3,600 s with acoustic physics"],
    ["FaProjectDiagram", "Spark features", "28 causal features + forecast labels per mission"],
    ["FaBrain", "ML models", "Time-sensitive SVM + KNN vs static baselines"],
    ["FaRoute", "Decision", "Relay or return, using battery and distance"],
  ];
  for (let i = 0; i < steps.length; i++) {
    const [ic, h, b] = steps[i];
    const x = 0.6 + i * 2.48;
    card(s, x, 1.5, 2.2, 2.75, `step-${i}`);
    await iconCircle(s, ic, x + 0.75, 1.72, 0.7, i === 3 ? HEX.accent3 : HEX.accent1, `step-${i}`);
    txt(s, `0${i + 1}`, { x: x + 0.2, y: 1.65, w: 0.6, h: 0.3, fontSize: 11, bold: true, color: C.accent6, objectName: `step-${i}-n` });
    txt(s, h, { x: x + 0.15, y: 2.6, w: 1.9, h: 0.4, fontSize: 16, bold: true, align: "center", objectName: `step-${i}-h` });
    txt(s, b, { x: x + 0.15, y: 3.05, w: 1.9, h: 1.1, fontSize: 12.5, color: C.accent6, align: "center", objectName: `step-${i}-b` });
    if (i < 4) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 2.24, y: 2.75, w: 0.2, h: 0.25, fill: { color: HEX.accent6 }, line: { type: "none" }, objectName: `step-${i}-arrow` });
  }
  card(s, 0.6, 4.55, 6.0, 2.1, "physics-card", PANEL2);
  txt(s, "PHYSICS IN THE SIMULATOR", { x: 0.85, y: 4.72, w: 5, h: 0.3, fontSize: 12, bold: true, color: C.accent1, charSpacing: 2, objectName: "physics-label" });
  txt(s, "SNR = SL − TL − NL", { x: 0.85, y: 5.08, w: 5.6, h: 0.4, fontSize: 18, bold: true, fontFace: "Courier New", objectName: "sonar-eq" });
  txt(s, "Source level − transmission loss − noise. Mackenzie sound speed · Ainslie–McColm absorption · Wenz ocean-noise curves · battery-dependent transmit power", { x: 0.85, y: 5.55, w: 5.55, h: 1.0, fontSize: 13, color: C.accent6, objectName: "physics-body" });
  card(s, 6.85, 4.55, 5.85, 2.1, "decision-card", PANEL2);
  txt(s, "DECISION RULES (FIRST MATCH WINS)", { x: 7.1, y: 4.72, w: 5.4, h: 0.3, fontSize: 12, bold: true, color: C.accent1, charSpacing: 2, objectName: "decision-label" });
  txt(s, [
    { text: "Link lost → AUTONOMOUS RETURN", options: { bullet: true, breakLine: true } },
    { text: "Battery below energy-to-home → RETURN TO STATION", options: { bullet: true, breakLine: true } },
    { text: "High risk → DEPLOY RELAY (or RETURN if battery is marginal)", options: { bullet: true, breakLine: true } },
    { text: "Degraded → MONITOR · Stable → CONTINUE", options: { bullet: true } },
  ], { x: 7.1, y: 5.08, w: 5.45, h: 1.5, fontSize: 13.5, paraSpaceAfter: 3, objectName: "decision-rules" });
  s.addNotes("The end-to-end system. Real ocean data feeds a physics simulator that Spark runs at scale. Spark builds causal features and forecast labels. Models predict risk; a rule-based decision layer turns risk + battery into an action. Physics: sonar equation with Mackenzie sound speed, Ainslie-McColm absorption and Wenz noise curves; all published standards.");

  // ================================================================== 5. BIG DATA
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Solution" });
  s.addText("Big data: 28.8 million rows built and processed with Spark", { placeholder: "title" });
  const stats = [["28.8 M", "telemetry rows at 1 Hz"], ["8,000", "simulated AUV missions"], ["7,185", "real ocean locations used"], ["18 M", "rows in full Spark MLlib training"]];
  stats.forEach(([v, l], i) => {
    const x = 0.6 + i * 3.08;
    card(s, x, 1.5, 2.85, 1.75, `stat-${i}`);
    txt(s, v, { x: x + 0.2, y: 1.65, w: 2.5, h: 0.95, fontSize: 44, bold: true, color: i === 0 ? C.accent1 : C.background2, fontFace: THEME.headFontFace, objectName: `stat-${i}-v` });
    txt(s, l, { x: x + 0.2, y: 2.62, w: 2.5, h: 0.5, fontSize: 14, color: C.accent6, objectName: `stat-${i}-l` });
  });
  const spark = [
    ["spark.range(8000).mapInPandas(simulate)", "Generates every mission in parallel on all cores", "144 s"],
    ["groupBy(mission).applyInPandas(features)", "28 causal features + labels, written as Parquet partitioned by split", "395 s"],
    ["Spark SQL", "Dataset statistics: class counts, losses per split, ocean coverage", "—"],
    ["Spark MLlib LogisticRegression", "Multinomial model trained on all 18 M labelled training rows", "502 s"],
  ];
  txt(s, "SPARK STAGES", { x: 0.6, y: 3.55, w: 4, h: 0.3, fontSize: 12, bold: true, color: C.accent6, charSpacing: 2, objectName: "spark-label" });
  spark.forEach(([code, what, t], i) => {
    const y = 3.95 + i * 0.66;
    card(s, 0.6, y, 8.3, 0.56, `spark-${i}`);
    txt(s, code, { x: 0.8, y, w: 4.25, h: 0.56, fontSize: 11, fontFace: "Courier New", color: C.accent1, valign: "middle", objectName: `spark-${i}-code` });
    txt(s, what, { x: 5.1, y, w: 3.05, h: 0.56, fontSize: 11.5, color: C.background2, valign: "middle", objectName: `spark-${i}-what` });
    txt(s, t, { x: 8.15, y, w: 0.65, h: 0.56, fontSize: 12, bold: true, color: C.accent6, valign: "middle", align: "right", objectName: `spark-${i}-t` });
  });
  card(s, 9.2, 3.95, 3.5, 2.6, "storage-card", PANEL2);
  await iconCircle(s, "FaDatabase", 9.45, 4.15, 0.6, HEX.accent2, "storage");
  txt(s, [
    { text: "4.9 GB Parquet", options: { bold: true, fontSize: 18, breakLine: true } },
    { text: "Runs on an 8 GB laptop under a hard 10 GB disk budget checked before every stage. One config value scales it to a cluster.", options: { fontSize: 13, color: C.accent6 } },
  ], { x: 9.45, y: 4.9, w: 3.05, h: 1.6, objectName: "storage-text" });
  s.addNotes("Big data part. Spark generates 8,000 one-hour missions in parallel (mapInPandas), then computes per-mission features and labels (groupBy + applyInPandas) and writes 4.9 GB of Parquet. Spark SQL computes dataset statistics. Spark MLlib trains a multinomial logistic regression on all 18 million labelled training rows in about 8 minutes. Everything fits a 10 GB disk budget on an 8 GB laptop; raising n_missions scales it to Databricks or Colab.");

  // ================================================================== 6. FEATURES
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Solution" });
  s.addText("Feature engineering: snapshot versus trend", { placeholder: "title" });
  const tAxis = [], steady = [], falling = [];
  for (let k = -120; k <= 0; k += 10) { tAxis.push(String(k)); steady.push(+(15 + Math.sin(k / 9) * 0.7).toFixed(1)); falling.push(+(15 - k * 0.05).toFixed(1)); }
  steady[steady.length - 1] = 15; falling[falling.length - 1] = 15;
  s.addChart(pres.charts.LINE, [
    { name: "Steady link", labels: tAxis, values: steady },
    { name: "Falling 3 dB/min", labels: tAxis, values: falling },
  ], { x: 0.6, y: 1.45, w: 6.2, h: 3.9, objectName: "same-snr-chart", ...chartBase(),
    title: "Same SNR now (15 dB), different future", chartColors: [HEX.accent5, HEX.accent3], lineSize: 3, lineDataSymbol: "none",
    showLegend: true, legendPos: "b", legendColor: MUTED, legendFontSize: 11, valAxisMinVal: 5, valAxisMaxVal: 25,
    showCatAxisTitle: true, catAxisTitle: "seconds before now", catAxisTitleColor: MUTED, catAxisTitleFontSize: 11, catAxisTitleFontFace: "+mn-lt",
    showValAxisTitle: true, valAxisTitle: "SNR (dB)", valAxisTitleColor: MUTED, valAxisTitleFontSize: 11, valAxisTitleFontFace: "+mn-lt" });
  txt(s, "A static model sees one identical point for both links. The trend block lets the model flag only the falling one.", { x: 0.6, y: 5.5, w: 6.2, h: 0.9, fontSize: 15, objectName: "features-insight" });
  card(s, 7.1, 1.45, 5.6, 1.95, "state-card");
  txt(s, [
    { text: "State block · 10 features (what is true now)", options: { bold: true, color: C.accent2, breakLine: true } },
    { text: "SNR, signal, noise, distance, depth, temperature, salinity, battery + derived sound speed and absorption", options: { fontSize: 13.5, color: C.background2 } },
  ], { x: 7.35, y: 1.6, w: 5.15, h: 1.7, fontSize: 16, objectName: "state-text" });
  card(s, 7.1, 3.6, 5.6, 3.0, "trend-card", PANEL2);
  txt(s, [
    { text: "Trend block · 18 features (how fast it changes)", options: { bold: true, color: C.accent1, breakLine: true } },
    { text: "SNR slope over 10 / 30 / 60 / 120 s, acceleration", options: { bullet: true, fontSize: 13.5, breakLine: true } },
    { text: "Volatility, drop from last minute's peak, fast-vs-slow average gap", options: { bullet: true, fontSize: 13.5, breakLine: true } },
    { text: "Noise, signal, range, depth, temperature and battery rates", options: { bullet: true, fontSize: 13.5, breakLine: true } },
    { text: "Time-to-threshold: seconds until SNR hits 5 dB at the current slope", options: { bullet: true, fontSize: 13.5 } },
  ], { x: 7.35, y: 3.75, w: 5.15, h: 2.75, fontSize: 16, paraSpaceAfter: 4, objectName: "trend-text" });
  s.addNotes("Feature engineering is where the time-sensitivity starts. State block: 10 snapshot features. Trend block: 18 features describing how fast things change: slopes at four windows, acceleration, volatility, rates of noise/range/temperature/battery, and an extrapolated time-to-threshold. All features are causal: a unit test proves that changing future data never changes a past feature. The same feature code runs in Spark and in the live demo.");

  // ================================================================== 7. ALGORITHMS
  pres.addSection({ title: "Algorithms" });
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Algorithms" });
  s.addText("Algorithms compared", { placeholder: "title" });
  const algos = [
    ["FaUsers", "Weighted KNN (static)", "Votes of the 50 most similar past moments, kernel-weighted. Sees the snapshot only.", "Baseline", false],
    ["FaVectorSquare", "Kernel SVM (static)", "RBF kernel via random Fourier features + linear SVM (hinge loss, SGD). Snapshot only.", "Baseline", false],
    ["FaTree", "Gradient-boosted trees", "HistGradientBoosting on all 28 features, class-balanced. A strong non-kernel reference.", "Reference", false],
    ["FaServer", "Spark MLlib logistic regression", "Multinomial, trained on all 18 M rows: proves the pipeline trains at full scale.", "Big data", false],
    ["FaClock", "Time-sensitive KNN", "Neighbours matched on state and trend; urgency-weighted votes; gives a countdown.", "Ours", true],
    ["FaChartLine", "Time-sensitive SVM", "Composite kernel α·K(state) + (1−α)·K(trend).", "Ours", true],
  ];
  for (let i = 0; i < algos.length; i++) {
    const [ic, h, b, tag, ours] = algos[i];
    const col = i % 3, row = Math.floor(i / 3);
    const x = 0.6 + col * 4.08, y = 1.5 + row * 2.6;
    card(s, x, y, 3.85, 2.35, `algo-${i}`, ours ? "0E3B45" : PANEL);
    await iconCircle(s, ic, x + 0.25, y + 0.25, 0.6, ours ? HEX.accent1 : HEX.accent6, `algo-${i}`);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 2.55, y: y + 0.32, w: 1.1, h: 0.36, rectRadius: 0.18, fill: { color: ours ? HEX.accent1 : PANEL2 }, line: { type: "none" }, objectName: `algo-${i}-tag` });
    txt(s, tag, { x: x + 2.55, y: y + 0.32, w: 1.1, h: 0.36, fontSize: 11, bold: true, align: "center", valign: "middle", color: ours ? C.text1 : C.background2, objectName: `algo-${i}-tagt` });
    txt(s, h, { x: x + 0.25, y: y + 1.0, w: 3.4, h: 0.4, fontSize: 16, bold: true, objectName: `algo-${i}-h` });
    txt(s, b, { x: x + 0.25, y: y + 1.42, w: 3.4, h: 0.85, fontSize: 12.5, color: C.accent6, objectName: `algo-${i}-b` });
  }
  s.addNotes("Six models. Two static baselines (KNN and SVM on the snapshot only), a gradient-boosted tree reference on all features, a Spark MLlib logistic regression trained on the full 18M rows, and our two time-sensitive models. Static and time-sensitive versions share code: alpha = 1 gives the static model, so the comparison isolates exactly the effect of the trend information.");

  // ================================================================== 8. INNOVATION
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Algorithms" });
  s.addText("Our ML innovation: making SVM and KNN time-sensitive", { placeholder: "title" });
  const cols = [
    ["Time-sensitive SVM", "K = α·K_state + (1−α)·K_trend", [
      "A sum of two RBF kernels is still a valid kernel, so the SVM theory holds",
      "Approximated with 400 + 400 random Fourier features, then a linear SVM (hinge loss, SGD) trains on 600 k rows",
      "Balanced class weights for the 1.7 % high-risk class",
      "α = 1 recovers the ordinary static SVM",
    ]],
    ["Time-sensitive weighted KNN", "w = e^(−d/h) · (1 + γ·e^(−ttl/τ))", [
      "Distance d mixes state and trend with the same α",
      "FAISS HNSW index on 300 k training points: about 1 ms per query",
      "Urgency term γ: past moments that were close to a loss vote louder",
      "Neighbours' recorded time-to-loss gives a live countdown",
    ]],
  ];
  for (let i = 0; i < 2; i++) {
    const [h, f, pts] = cols[i];
    const x = 0.6 + i * 6.2;
    card(s, x, 1.5, 5.9, 4.25, `innov-${i}`);
    txt(s, h, { x: x + 0.3, y: 1.7, w: 5.3, h: 0.45, fontSize: 20, bold: true, color: C.accent1, objectName: `innov-${i}-h` });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 0.3, y: 2.3, w: 5.3, h: 0.7, rectRadius: 0.08, fill: { color: "081627" }, line: { color: GRID, width: 0.75 }, objectName: `innov-${i}-fbox` });
    txt(s, f, { x: x + 0.45, y: 2.3, w: 5.05, h: 0.7, fontSize: 15, fontFace: "Courier New", color: "CFE8FF", valign: "middle", objectName: `innov-${i}-f` });
    txt(s, pts.map((p, k) => ({ text: p, options: { bullet: true, breakLine: k < pts.length - 1 } })),
      { x: x + 0.3, y: 3.2, w: 5.3, h: 2.45, fontSize: 14, paraSpaceAfter: 5, objectName: `innov-${i}-pts` });
  }
  card(s, 0.6, 5.95, 12.1, 0.75, "tuned-card", PANEL2);
  txt(s, [
    { text: "Tuned on validation missions: ", options: { bold: true, color: C.accent1 } },
    { text: "α = 0.6 (60 % state, 40 % trend) won for both models; γ helped only at α = 0.4, so the final KNN uses γ = 0." },
  ], { x: 0.85, y: 5.95, w: 11.7, h: 0.75, fontSize: 14.5, valign: "middle", objectName: "tuned-text" });
  s.addNotes("This is the core ML contribution. SVM: a composite kernel, the weighted sum of a state kernel and a trend kernel. Sums of positive semi-definite kernels remain valid kernels. Random Fourier features make it scale to 600k rows with a linear SVM. KNN: neighbours found in the same composite metric with FAISS HNSW, plus an optional urgency weighting. Be honest: the urgency term did not help at the best alpha, so the final KNN uses gamma = 0. The gain comes from the trend information.");

  // ================================================================== 9. PROTOCOL
  pres.addSection({ title: "Evaluation and Results" });
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Evaluation and Results" });
  s.addText("Training and evaluation designed so no model can cheat", { placeholder: "title" });
  const proto = [
    ["Split by mission", "70 / 15 / 15 train · validation · test. Neighbouring seconds never leak across sets."],
    ["Stratified sample", "600 k training rows, about 200 k per class, for the in-memory models."],
    ["Grid search", "α ∈ {0.4, 0.6, 1.0} and γ ∈ {0, 3}, chosen on validation missions."],
    ["Matched false alarms", "Each model's alert threshold is tuned to ≤ 0.5 false alarms per hour."],
    ["Unseen test", "600 test missions, 2.16 M rows, 416 real loss events."],
  ];
  proto.forEach(([h, b], i) => {
    const y = 1.5 + i * 1.02;
    s.addShape(pres.shapes.OVAL, { x: 0.6, y: y + 0.1, w: 0.62, h: 0.62, fill: { color: HEX.accent1 }, line: { type: "none" }, objectName: `proto-${i}-c` });
    txt(s, String(i + 1), { x: 0.6, y: y + 0.1, w: 0.62, h: 0.62, fontSize: 20, bold: true, color: C.text1, align: "center", valign: "middle", objectName: `proto-${i}-n` });
    txt(s, h, { x: 1.45, y: y + 0.05, w: 6, h: 0.38, fontSize: 17, bold: true, objectName: `proto-${i}-h` });
    txt(s, b, { x: 1.45, y: y + 0.45, w: 6.2, h: 0.45, fontSize: 13.5, color: C.accent6, objectName: `proto-${i}-b` });
  });
  card(s, 8.0, 1.5, 4.7, 5.1, "metrics-card", PANEL2);
  txt(s, "METRICS", { x: 8.3, y: 1.7, w: 4, h: 0.3, fontSize: 12, bold: true, color: C.accent1, charSpacing: 2, objectName: "metrics-label" });
  txt(s, [
    { text: "Lead time", options: { bold: true, breakLine: true } },
    { text: "Seconds between the first alert and the real loss (missed = 0 s). Headline metric.", options: { fontSize: 13, color: C.accent6, breakLine: true } },
    { text: "Warned ≥ 30 s ahead", options: { bold: true, breakLine: true } },
    { text: "Share of losses with useful time to act", options: { fontSize: 13, color: C.accent6, breakLine: true } },
    { text: "False alarms per hour", options: { bold: true, breakLine: true } },
    { text: "Held equal across models for fairness", options: { fontSize: 13, color: C.accent6, breakLine: true } },
    { text: "Macro F1, recall and precision", options: { bold: true, breakLine: true } },
    { text: "Per-second classification quality", options: { fontSize: 13, color: C.accent6, breakLine: true } },
    { text: "Bootstrap 95 % confidence intervals", options: { bold: true, breakLine: true } },
    { text: "2,000 resamples of whole missions", options: { fontSize: 13, color: C.accent6 } },
  ], { x: 8.3, y: 2.15, w: 4.2, h: 4.3, fontSize: 15, paraSpaceAfter: 5, objectName: "metrics-text" });
  s.addNotes("Evaluation rigour, which examiners care about. Split by mission, not row, to avoid leakage. Stratified training sample for the 1.7% minority class. Hyperparameters chosen on validation. Crucially, every model's alert threshold is tuned to the same false-alarm budget, so a model can't win by alerting more. Final numbers come from 600 unseen test missions with 416 loss events, plus bootstrap confidence intervals.");

  // ================================================================== 10. RESULTS
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Evaluation and Results" });
  s.addText("Results: earlier warnings at the same false-alarm rate", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [{ name: "Mean lead (s)", labels: ["KNN static", "KNN time-sens.", "SVM static", "SVM time-sens.", "Trees (all feat.)", "Spark LR 18 M"], values: [38, 53, 24, 55, 66, 35] }], {
    x: 0.6, y: 1.45, w: 7.4, h: 4.6, barDir: "col", objectName: "results-chart", ...chartBase(),
    title: "Mean warning before a loss (seconds) · 600 test missions", chartColors: [MUTED, HEX.accent1, MUTED, HEX.accent1, "5A6F8C", "5A6F8C"],
    showValue: true, dataLabelPosition: "outEnd", showLegend: false, valAxisMaxVal: 80, barGapWidthPct: 40,
  });
  txt(s, "All thresholds tuned to ≤ 0.5 false alarms per hour on validation missions", { x: 0.6, y: 6.15, w: 7.4, h: 0.4, fontSize: 12, italic: true, color: C.accent6, objectName: "results-caption" });
  const calls = [["+15 s", "KNN: time-sensitive vs static", "95 % CI 5 – 24 s"], ["+31 s", "SVM: time-sensitive vs static", "95 % CI 24 – 38 s"], ["46 %", "of losses warned ≥ 30 s ahead by time-sensitive SVM", "vs 16 % for static SVM"]];
  calls.forEach(([v, l, sub], i) => {
    const y = 1.45 + i * 1.6;
    card(s, 8.4, y, 4.3, 1.42, `call-${i}`, PANEL2);
    txt(s, v, { x: 8.65, y: y + 0.12, w: 1.75, h: 0.75, fontSize: 36, bold: true, color: C.accent1, fontFace: THEME.headFontFace, objectName: `call-${i}-v` });
    txt(s, l, { x: 10.45, y: y + 0.18, w: 2.1, h: 0.75, fontSize: 13, objectName: `call-${i}-l` });
    txt(s, sub, { x: 8.65, y: y + 0.92, w: 3.9, h: 0.35, fontSize: 12, color: C.accent6, objectName: `call-${i}-s` });
  });
  s.addNotes("Full table: KNN static 38 s mean lead, 25% warned >=30 s, 0.71 FA/h, macro-F1 0.615. KNN time-sensitive 53 s, 40%, 0.51, 0.606. SVM static 24 s, 16%, 0.53, 0.624. SVM time-sensitive 55 s, 46%, 0.46, 0.696. Gradient-boosted trees 66 s, 56%, 0.56, 0.742. Spark LR 35 s, 31%, 0.31, 0.673. The time-sensitive gains are significant: bootstrap confidence intervals exclude zero. Note the trees are best overall; next slide explains why.");

  // ================================================================== 11. CONFUSION MATRIX
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Evaluation and Results" });
  s.addText("Confusion matrix: where the SVM gets it right and wrong", { placeholder: "title" });
  const CM = {
    "SVM static (α = 1)": [[1572570, 102761, 10], [10312, 189789, 6037], [126, 31423, 4391]],
    "SVM time-sensitive (α = 0.6)": [[1571077, 104259, 5], [5587, 192272, 8279], [37, 25058, 10845]],
  };
  const mix = (p) => { // blend panel -> teal by share p (0..1)
    const a = [0x0F, 0x23, 0x40], b = [0x3E, 0xE0, 0xCF], t = Math.sqrt(p);
    return a.map((v, i) => Math.round(v + (b[i] - v) * t).toString(16).padStart(2, "0")).join("").toUpperCase();
  };
  const cls = ["STABLE", "DEGRADED", "HIGH RISK"];
  Object.entries(CM).forEach(([name, m], k) => {
    const x0 = 0.6 + k * 6.25;
    txt(s, name, { x: x0, y: 1.4, w: 5.9, h: 0.4, fontSize: 17, bold: true, color: k ? C.accent1 : C.background2, objectName: `cm-${k}-title` });
    const rowsT = [[{ text: "True ↓  /  Predicted →", options: { fontSize: 10.5, color: MUTED, fill: { color: "081627" } } },
      ...cls.map((c) => ({ text: c, options: { bold: true, fontSize: 11, color: MUTED, align: "center", fill: { color: "081627" } } }))]];
    m.forEach((r, i) => {
      const tot = r.reduce((a, b) => a + b, 0);
      rowsT.push([{ text: cls[i], options: { bold: true, fontSize: 12, color: "E6F1FF", fill: { color: "081627" } } },
        ...r.map((v, j) => { const p = v / tot; return { text: (p * 100).toFixed(1) + " %", options: {
          bold: i === j, fontSize: 14, align: "center", color: p > 0.45 ? "06121F" : "E6F1FF", fill: { color: mix(p) } } }; })]);
    });
    s.addTable(rowsT, { x: x0, y: 1.9, w: 5.9, colW: [1.9, 1.33, 1.33, 1.34], rowH: 0.62, valign: "middle",
      border: { type: "solid", color: GRID, pt: 0.75 }, objectName: `cm-${k}-table` });
  });
  txt(s, "Row-normalised over 2.16 M test seconds (each row sums to 100 %), at the alert threshold tuned for ≤ 0.5 false alarms per hour", { x: 0.6, y: 4.5, w: 12.1, h: 0.35, fontSize: 12, italic: true, color: C.accent6, objectName: "cm-caption" });
  const cmIns = [["12 % → 30 %", "High-risk recall per second"], ["42 % → 57 %", "High-risk precision"], ["126 → 37 s", "High-risk seconds called STABLE (the dangerous error)"], ["0.62 → 0.70", "Macro F1 over the three classes"]];
  cmIns.forEach(([v, l], i) => {
    const x = 0.6 + i * 3.08;
    card(s, x, 5.05, 2.9, 1.6, `cmins-${i}`, PANEL2);
    txt(s, v, { x: x + 0.2, y: 5.2, w: 2.6, h: 0.6, fontSize: 24, bold: true, color: C.accent1, fontFace: THEME.headFontFace, objectName: `cmins-${i}-v` });
    txt(s, l, { x: x + 0.2, y: 5.85, w: 2.6, h: 0.7, fontSize: 13, objectName: `cmins-${i}-l` });
  });
  s.addNotes("Rows are the true class, columns the predicted class, each row as a percentage. Read the bottom row: of all seconds that really were high risk, the static SVM calls only 12% high risk; the time-sensitive SVM calls 30%. Most of the rest are called DEGRADED, a neighbouring class, which still triggers MONITOR. The dangerous error, high risk called STABLE, drops from 126 seconds to 37. Per-second recall looks low because the threshold is set for very few false alarms; the event-level lead time on the previous slide is the operational metric.");

  // ================================================================== 11. ANALYSIS
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Evaluation and Results" });
  s.addText("What drives the gain: the rate of deterioration", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [
    { name: "KNN", labels: ["α = 1 (static)", "α = 0.6", "α = 0.4"], values: [32, 45, 37] },
    { name: "SVM", labels: ["α = 1 (static)", "α = 0.6", "α = 0.4"], values: [21, 42, 35] },
  ], { x: 0.6, y: 1.45, w: 5.0, h: 3.6, barDir: "col", objectName: "ablation-chart", ...chartBase(),
    title: "Ablation: mean lead (s) on validation, γ = 0", chartColors: [HEX.accent2, HEX.accent1], showValue: true, dataLabelPosition: "outEnd",
    showLegend: true, legendPos: "b", legendColor: MUTED, legendFontSize: 11, valAxisMinVal: 0, valAxisMaxVal: 55, barGapWidthPct: 50 });
  const rows = [["Cause", "Losses", "KNN static", "KNN time-sens."], ["Ship approaching", "125", "17 s", "55 s"], ["Storm building", "124", "51 s", "60 s"], ["Low battery", "115", "51 s", "56 s"], ["Thermocline", "13", "10 s", "19 s"], ["Range / deep fades", "39", "36 s", "26 s"]];
  s.addTable(rows.map((r, i) => r.map((c, j) => ({ text: c, options: {
    bold: i === 0 || j === 3, color: i === 0 ? MUTED : (j === 3 ? HEX.accent1 : "E6F1FF"), fontSize: i === 0 ? 11 : 13,
    align: j === 0 ? "left" : "right", fill: { color: i === 0 ? "081627" : PANEL } } }))),
    { x: 5.9, y: 1.5, w: 6.8, colW: [2.4, 1.2, 1.5, 1.7], rowH: 0.42, border: { type: "solid", color: GRID, pt: 0.75 }, objectName: "cause-table" });
  txt(s, "Lead time on test missions, by the dominant cause of each loss", { x: 5.9, y: 4.15, w: 6.8, h: 0.35, fontSize: 12, italic: true, color: C.accent6, objectName: "cause-caption" });
  const insights = [
    ["Trend features are the key", "Trees lose 44 s of warning without them (CI 36 – 52 s)"],
    ["Slow build-ups are caught early", "Approaching ships: 17 s → 55 s"],
    ["Honest ceiling", "Random deep fades at long range stay hard for every model"],
    ["Real time", "≈ 12 ms features + ≈ 1 ms inference per 1 Hz sample"],
  ];
  insights.forEach(([h, b], i) => {
    const x = 0.6 + i * 3.08;
    card(s, x, 5.3, 2.9, 1.35, `ins-${i}`, PANEL2);
    txt(s, h, { x: x + 0.2, y: 5.42, w: 2.55, h: 0.5, fontSize: 14, bold: true, color: C.accent1, objectName: `ins-${i}-h` });
    txt(s, b, { x: x + 0.2, y: 5.92, w: 2.55, h: 0.65, fontSize: 12.5, color: C.background2, objectName: `ins-${i}-b` });
  });
  s.addNotes("Why it works. Ablation: moving alpha from 1 (static) to 0.6 adds 13 s for KNN and 21 s for SVM on validation. The tree model is the best overall, but it gets its strength from the same trend features: it loses 44 s without them. So our key finding is that the rate of deterioration matters, for every model family. By cause: approaching ships and building storms raise noise over minutes, which the trend sees early. Random deep fades at long range remain unpredictable. Inference is real-time.");

  // ================================================================== PARAMETERS
  pres.addSection({ title: "Demo and Conclusion" });
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Demo and Conclusion" });
  s.addText("Parameters you can set, and their effect", { placeholder: "title" });
  const ptab = (rows, head) => [head.map((h) => ({ text: h, options: { bold: true, fontSize: 10.5, color: MUTED, fill: { color: "081627" } } })),
    ...rows.map((r) => r.map((c, j) => ({ text: c, options: { fontSize: j === 2 ? 10.5 : 11, bold: j === 0, color: j === 0 ? HEX.accent1 : "E6F1FF", fill: { color: PANEL } } })))];
  txt(s, "DEMO CONTROLS (LIVE IN THE APP)", { x: 0.6, y: 1.35, w: 6, h: 0.3, fontSize: 12, bold: true, color: C.accent1, charSpacing: 2, objectName: "p-demo-label" });
  s.addTable(ptab([
    ["Ocean location", "5 seas", "Real NOAA profile → sound speed, thermocline depth and strength"],
    ["Storm", "start 0–55 min", "Wind +6–15 m/s over 10–25 min → noise rises, SNR slides slowly"],
    ["Ship overhead", "0–60 min", "Noise bump of 5–22 dB around closest approach"],
    ["Dive", "0–55 min, 100–1000 m", "Crossing the thermocline bends sound (up to −12 dB)"],
    ["Sensor dropout", "40 s, 1–55 min", "Missing readings held at last value: robustness test"],
    ["Battery", "10–100 %", "< 30 % weakens transmitter; decides RETURN vs RELAY"],
    ["Mission length", "15–60 min", "Longer → further out → more range losses"],
    ["Model family", "KNN / SVM", "Which time-sensitive vs static pair runs"],
    ["Seed", "any number", "Changes track, weather, ships; same seed = same mission"],
  ], ["Control", "Range", "Effect"]), { x: 0.6, y: 1.7, w: 6.15, colW: [1.35, 1.45, 3.35], rowH: 0.47, valign: "middle",
    border: { type: "solid", color: GRID, pt: 0.75 }, objectName: "p-demo-table" });
  txt(s, "MODEL AND PIPELINE SETTINGS (FIXED IN TRAINING)", { x: 6.95, y: 1.35, w: 5.8, h: 0.3, fontSize: 12, bold: true, color: C.accent1, charSpacing: 2, objectName: "p-model-label" });
  s.addTable(ptab([
    ["α state vs trend", "0.6", "1 = static; 0.6 best; 0.4 overweights trend"],
    ["γ KNN urgency", "0", "Helped only at α = 0.4, so switched off"],
    ["k neighbours", "50", "More = smoother but blurrier and slower"],
    ["Fourier features", "400 + 400", "More = closer to exact kernel SVM, slower"],
    ["False-alarm budget", "≤ 0.5 / h", "Looser = earlier warnings, more false alarms"],
    ["Alert persistence", "3 s", "Longer = fewer flickers, later warnings"],
    ["Loss definition", "< 5 dB, ≥ 10 s", "What counts as a lost link"],
    ["Horizons", "60 s / 180 s", "Longer = earlier but harder to predict"],
    ["Missions", "8,000", "28.8 M rows; one value scales to a cluster"],
  ], ["Setting", "Value", "Effect of changing it"]), { x: 6.95, y: 1.7, w: 5.8, colW: [1.6, 1.15, 3.05], rowH: 0.47, valign: "middle",
    border: { type: "solid", color: GRID, pt: 0.75 }, objectName: "p-model-table" });
  s.addNotes("Two kinds of parameters. Left: what we change live in the demo to create a mission: location (real ocean profile), storm, ship, dive, sensor dropout, battery, length, model family and seed. Storms and ships build up over minutes, which is where the time-sensitive model gains most; battery also drives the return-or-relay decision. Right: settings fixed during training. Alpha is the key one: 1 is the static model, 0.6 was best. The false-alarm budget is the operator's trade-off: allow more false alarms and every model warns earlier. Playback speed and the 45 s dashboard alert hold are display only.");

  // ================================================================== 12. DEMO + CONCLUSION
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Demo and Conclusion" });
  s.addText("Live demo and conclusion", { placeholder: "title" });
  s.addImage({ path: "img/demo_moment.png", x: 0.6, y: 1.45, w: 6.9, h: 6.9 * 475 / 1078, objectName: "demo-img",
    shadow: { type: "outer", color: "000000", blur: 10, offset: 3, angle: 90, opacity: 0.5 } });
  txt(s, [
    { text: "Minute 28 of a storm mission: ", options: { bold: true, color: C.accent1 } },
    { text: "the time-sensitive model says HIGH LOSS RISK and recommends a relay; the static model still says DEGRADED. Warning: 139 s versus 40 s." },
  ], { x: 0.6, y: 4.65, w: 6.9, h: 0.85, fontSize: 14, objectName: "demo-caption" });
  txt(s, "Web app: FastAPI + live simulator · inject storms, ships, dives, sensor dropouts · decision layer with battery check", { x: 0.6, y: 5.6, w: 6.9, h: 0.6, fontSize: 12.5, color: C.accent6, objectName: "demo-features" });
  const concl = [
    ["CONCLUSION", HEX.accent1, ["Watching how fast the link degrades gives earlier, more useful warnings at the same false-alarm rate", "Time-sensitive SVM and KNN beat their static versions: +31 s and +15 s, both significant", "Full big-data pipeline: real ocean data, Spark at 28.8 M rows, MLlib on 18 M"]],
    ["LIMITATIONS AND NEXT STEPS", HEX.accent4, ["Simulated telemetry; validate on real sea-trial modem logs", "Add ray tracing (Bellhop), seasonal ocean data and shallow coastal water", "Sequence models (LSTM / temporal CNN) as a further comparison"]],
  ];
  concl.forEach(([h, col, pts], i) => {
    const y = 1.45 + i * 2.65;
    card(s, 7.85, y, 4.85, 2.45, `concl-${i}`, PANEL2);
    txt(s, h, { x: 8.1, y: y + 0.18, w: 4.4, h: 0.3, fontSize: 12, bold: true, color: col, charSpacing: 2, objectName: `concl-${i}-h` });
    txt(s, pts.map((p, k) => ({ text: p, options: { bullet: true, breakLine: k < pts.length - 1 } })),
      { x: 8.1, y: y + 0.55, w: 4.45, h: 1.8, fontSize: 13, paraSpaceAfter: 4, objectName: `concl-${i}-pts` });
  });
  s.addNotes("Switch to the live demo here (localhost:8000, North Atlantic, storm at minute 12, Launch, 60x speed; pause at minute 28). If the demo fails, play docs/demo_backup.mp4. Close with the three conclusions, then be upfront about limitations: simulated telemetry, heuristic refraction, no seasons, deep water only. Next steps: validate on real logs, add Bellhop ray tracing and sequence models.");

  // ================================================================== 14. REFERENCES
  s = pres.addSlide({ masterName: "Content Dark", sectionTitle: "Demo and Conclusion" });
  s.addText("References", { placeholder: "title" });
  const refs = [
    "Cortes & Vapnik, Support-vector networks, Machine Learning 20(3), 1995",
    "Rahimi & Recht, Random features for large-scale kernel machines, NIPS 2007",
    "Gönen & Alpaydın, Multiple kernel learning algorithms, JMLR 12, 2011",
    "Cover & Hart, Nearest neighbor pattern classification, IEEE Trans. IT 13(1), 1967",
    "Dudani, The distance-weighted k-nearest-neighbor rule, IEEE Trans. SMC 6(4), 1976",
    "Malkov & Yashunin, HNSW approximate nearest-neighbour search, IEEE TPAMI 42(4), 2020",
    "Johnson, Douze & Jégou, Billion-scale similarity search with GPUs (FAISS), IEEE Trans. Big Data 7(3), 2021",
    "Ke et al., LightGBM: a highly efficient gradient boosting decision tree, NeurIPS 2017",
    "Zaharia et al., Apache Spark: a unified engine for big data processing, CACM 59(11), 2016",
    "Meng et al., MLlib: Machine learning in Apache Spark, JMLR 17(34), 2016",
    "Stojanovic & Preisig, Underwater acoustic communication channels, IEEE Comm. Mag. 47(1), 2009",
    "Akyildiz, Pompili & Melodia, Underwater acoustic sensor networks, Ad Hoc Networks 3(3), 2005",
    "Mackenzie, Nine-term equation for sound speed in the oceans, JASA 70(3), 1981",
    "Ainslie & McColm, Simplified formula for absorption in sea water, JASA 103(3), 1998",
    "Wenz, Acoustic ambient noise in the ocean: spectra and sources, JASA 34(12), 1962",
    "Locarnini et al. / Reagan et al., World Ocean Atlas 2023, NOAA Atlas NESDIS 89–90, 2024",
  ];
  [refs.slice(0, 8), refs.slice(8)].forEach((col, k) => {
    txt(s, col.map((r, i) => ({ text: `[${k * 8 + i + 1}]  ${r}`, options: { breakLine: i < col.length - 1 } })),
      { x: 0.6 + k * 6.2, y: 1.5, w: 5.9, h: 5.2, fontSize: 13, color: C.background2, paraSpaceAfter: 9, objectName: `refs-${k}` });
  });
  s.addNotes("Key references. The full list with volumes and pages is in the project report. Thank the audience and invite questions.");

  await pres.writeFile({ fileName: "AUV_Link_Guardian.pptx" });
  await applyTheme("AUV_Link_Guardian.pptx", THEME);
  console.log("written AUV_Link_Guardian.pptx");
})().catch((e) => { console.error(e); process.exit(1); });
