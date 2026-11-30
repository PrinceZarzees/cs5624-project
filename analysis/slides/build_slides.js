// CS 5624 progress talk (Dec 1): 12 slides built from analysis/progress_report.md.
const pptxgen = require("pptxgenjs");
const { applyTheme } = require("/home/zarzees5075/.claude/skills/synced/e6e7e161-5f15-40ec-a48f-80302669b31e_78562a39-86f7-4d7c-9e91-a7b2eeeecaa7/pptx/scripts/apply_theme.js");

const FIG = "/home/zarzees5075/cs5624-zarzees/analysis/figures/";
const OUT = process.argv[2] || "harness_graphs_dec1.pptx";

const THEME = {
  name: "Graph Harness",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B2430", lt1: "FFFFFF", dk2: "0B3C49", lt2: "EEF3F4",
    accent1: "0E7C86", accent2: "F2A541", accent3: "D1495B", accent4: "7A8B99",
    accent5: "2E5E8C", accent6: "6BAA75", hlink: "0E7C86", folHlink: "2E5E8C",
  },
};
const H = THEME.colors;           // hex, for hex-only options (charts, shadows)

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";       // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Harness Optimization for Graph Reasoning: progress";
pres.author = "CS 5624 team";
const C = pres.SchemeColor;

// ---------------------------------------------------------------- layouts
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 11.7, h: 2.0,
      fontFace: THEME.headFontFace, fontSize: 40, bold: true, color: C.background1, valign: "bottom" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.2, w: 11.7, h: 1.6,
      fontFace: THEME.bodyFontFace, fontSize: 18, color: "CADCE0", valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CLOSING_DARK",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 0.45, w: 11.7, h: 0.9,
      fontFace: THEME.headFontFace, fontSize: 36, bold: true, color: C.background1, valign: "middle", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.9,
      fontFace: THEME.headFontFace, fontSize: 34, bold: true, color: C.text2, valign: "middle", margin: 0 }, text: "" } },
    { text: { text: "CS 5624 · Harness optimization for graph reasoning · progress, Dec 1",
      options: { x: 0.6, y: 7.0, w: 9, h: 0.3, fontSize: 10, color: C.accent4, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent4, align: "right" },
});

// ---------------------------------------------------------------- helpers
const BODY = 16;
function text(slide, t, o) { slide.addText(t, Object.assign({ isTextBox: true, fontSize: BODY, color: C.text1, margin: 0, valign: "top" }, o)); }
function bullets(slide, items, o) {
  const runs = items.map((it, i) => {
    const parts = Array.isArray(it) ? it : [{ text: it }];
    return parts.map((p, j) => ({ text: p.text, options: Object.assign({}, p.options || {},
      j === 0 ? { bullet: { indent: 16 } } : {}, (j === parts.length - 1 && i < items.length - 1) ? { breakLine: true } : {}) }));
  }).flat();
  slide.addText(runs, Object.assign({ isTextBox: true, fontSize: BODY, color: C.text1, margin: 0, valign: "top", paraSpaceAfter: 8 }, o));
}
const b = (t) => ({ text: t, options: { bold: true } });
const n = (t) => ({ text: t });
function card(slide, x, y, w, h, name, fill) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill || C.background2 },
    line: { color: fill || C.background2 }, objectName: name });
}
// graph-node motif: a filled circle with a short label inside
function node(slide, x, y, d, label, fill, name, fontSize) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill || C.accent1 }, line: { color: fill || C.accent1 }, objectName: name });
  slide.addText(label, { isTextBox: true, x, y, w: d, h: d, align: "center", valign: "middle", margin: 0,
    fontSize: fontSize || 16, bold: true, color: C.background1, fontFace: THEME.headFontFace });
}
function stat(slide, x, y, w, big, small, color) {
  text(slide, big, { x, y, w, h: 0.8, fontSize: 44, bold: true, color: color || C.accent1, fontFace: THEME.headFontFace });
  text(slide, small, { x, y: y + 0.8, w, h: 0.6, fontSize: 13, color: C.accent4 });
}
const AX = { catAxisLabelColor: "4A5866", valAxisLabelColor: "4A5866", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", valGridLine: { color: "E3E8EA", size: 0.75 },
  catGridLine: { style: "none" }, dataLabelFontSize: 11, dataLabelFontFace: "+mn-lt", dataLabelColor: "1B2430",
  titleFontFace: "+mn-lt", titleFontSize: 13, titleColor: "1B2430", legendFontFace: "+mn-lt", legendFontSize: 12 };
function chartOpts(extra) { return Object.assign({}, AX, extra); }

// ================================================================ 1. title
let s = pres.addSlide({ masterName: "TITLE_DARK" });
s.addText("Does harness tuning on small graphs carry over to large graphs?", { placeholder: "title" });
s.addText("Harness Optimization for Graph Reasoning · CS 5624 progress presentation, Dec 1\nZarzees · Samin · Bikash", { placeholder: "body" });
// decorative graph motif (top right)
[[10.6, 0.6, 0.35], [11.5, 1.0, 0.5], [12.2, 0.45, 0.3], [11.0, 1.55, 0.28]].forEach(([x, y, d], i) =>
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: i === 1 ? C.accent2 : C.accent1 }, line: { color: C.accent1 }, objectName: "motif node " + i }));
[[10.78, 0.78, 11.75, 1.25], [11.75, 1.25, 12.35, 0.6], [11.75, 1.25, 11.14, 1.69]].forEach(([x1, y1, x2, y2], i) =>
  s.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1),
    flipV: (y2 < y1) !== (x2 < x1), line: { color: "5F8A93", width: 1.5 }, objectName: "motif edge " + i }));
s.addNotes("Our question: people tune LLM harnesses on small, cheap examples. Does that tuning still work when the inputs get big? We test it on graph problems where we can grow the graph size from 4 to 2,000 nodes and always know the exact answer.");

// ================================================================ 2. harness
s = pres.addSlide({ masterName: "CONTENT" });
s.addText("What is a harness?", { placeholder: "title" });
bullets(s, [
  [b("Harness"), n(" = everything around a frozen LLM: system prompt, rules, tools, step and time limits, answer reading")],
  [b("Tools"), n(": a Python sandbox with no internet, with or without the NetworkX graph library")],
  [b("Optimizer"), n(": a critic LLM reads failures and proposes harness edits. An edit is kept only if validation accuracy goes up")],
  [b("No training."), n(" The model weights never change")],
], { x: 0.6, y: 1.5, w: 4.6, h: 4.8 });
s.addImage({ path: FIG + "fig1_agent_loop.png", x: 5.5, y: 2.0, w: 7.2, h: 7.2 * 417 / 1148, altText: "Agent loop: problem, harness, LLM, sandbox, scorer" });
text(s, "One problem: the model sees the question and a short graph summary, writes code, runs it, and repeats up to 8 steps. An exact solver checks the answer.",
  { x: 5.5, y: 4.85, w: 7.2, h: 0.8, fontSize: 12, color: C.accent4, italic: true });
s.addNotes("A harness is everything around the model. We never train the model. Figure: the model gets a summary of the graph, not the full edge list, and solves the problem by writing Python in a sandbox. The scorer compares with the exact answer.");

// ================================================================ 3. data & models
s = pres.addSlide({ masterName: "CONTENT" });
s.addText("Data and models", { placeholder: "title" });
// size ladder: growing nodes
const sizes = [["small", "4–50", 0.55], ["medium", "100–300", 0.8], ["large", "500–1,000", 1.05], ["stress", "2,000", 1.35]];
let x = 0.7;
sizes.forEach(([nm, rng, d], i) => {
  const y = 2.9 - d / 2;
  node(s, x, y, d, "", i < 2 ? C.accent1 : (i === 2 ? C.accent5 : C.accent3), "size node " + nm);
  text(s, nm, { x: x - 0.3, y: 3.75, w: d + 0.6, h: 0.35, align: "center", bold: true, fontSize: 15 });
  text(s, rng + " nodes", { x: x - 0.3, y: 4.1, w: d + 0.6, h: 0.35, align: "center", fontSize: 13, color: C.accent4 });
  x += d + 0.75;
});
bullets(s, [
  [b("Random graphs"), n(" (3 standard families), exact answers")],
  [b("5 tasks:"), n(" shortest path, components, cycle, diameter, max clique")],
  [b("Optimizers see small graphs only;"), n(" tests go up to 2,000 nodes")],
  [b("+ 10 unseen tasks"), n(" for testing only, and public benchmarks")],
], { x: 0.6, y: 4.7, w: 6.8, h: 2.1, fontSize: 15, paraSpaceAfter: 6 });
card(s, 7.7, 1.55, 5.0, 5.2, "models card");
text(s, "Models (open-weight, run locally)", { x: 8.0, y: 1.8, w: 4.5, h: 0.4, bold: true, fontSize: 17, color: C.text2 });
const models = [["Qwen3-4B", "first study (critic Qwen2.5-7B)"], ["Qwen3-14B", "main study, actor and critic"], ["Qwen3-32B", "does a bigger model help?"],
  ["Gemma-4-12B", "does a harness transfer?"], ["gpt-oss-120b", "program writing only"]];
models.forEach(([m, r], i) => {
  const y = 2.4 + i * 0.8;
  node(s, 8.0, y + 0.05, 0.42, "", i === 1 ? C.accent2 : C.accent1, "model node " + i);
  text(s, m, { x: 8.6, y, w: 3.9, h: 0.32, bold: true, fontSize: 15 });
  text(s, r, { x: 8.6, y: y + 0.32, w: 3.9, h: 0.3, fontSize: 13, color: C.accent4 });
});
s.addNotes("We generate every graph ourselves so we control the size and always know the exact answer. Node ids are randomized so the model cannot cheat from the labels. Main model is Qwen3-14B; we also checked 4B, 32B, Gemma and gpt-oss. Temperature 0, all run locally with vLLM.");

// ================================================================ 4. harnesses & optimizers
s = pres.addSlide({ masterName: "CONTENT" });
s.addText("Four harnesses, five optimizers", { placeholder: "title" });
const harn = [["A", "Minimal", "One-sentence prompt, NetworkX available, no rules", C.accent4],
  ["B", "Expert rules", "A + 7 hand-written rules (exact routines, check answers, short output)", C.accent5],
  ["v2", "B v2", "B + 7 more task-specific rules", C.accent5],
  ["S", "Scale-aware", "Our fix for large graphs: answer file, size-aware rules, never-empty fallback, check helpers", C.accent2]];
harn.forEach(([k, nm, d, col], i) => {
  const cx = 0.6 + i * 3.08;
  card(s, cx, 1.5, 2.85, 2.6, "harness card " + nm);
  node(s, cx + 0.25, 1.75, 0.7, k, col, "harness node " + k, k.length > 1 ? 15 : 22);
  text(s, nm, { x: cx + 1.1, y: 1.9, w: 1.65, h: 0.45, bold: true, fontSize: 17, color: C.text2 });
  text(s, d, { x: cx + 0.25, y: 2.65, w: 2.4, h: 1.35, fontSize: 13 });
});
text(s, "Optimizers (critic proposes an edit, kept only if validation improves)", { x: 0.6, y: 4.4, w: 7.4, h: 0.4, bold: true, fontSize: 16, color: C.text2 });
s.addTable([
  [{ text: "SkillOpt", options: { bold: true } }, "prompt + rules"],
  [{ text: "GEPA", options: { bold: true } }, "system prompt only"],
  [{ text: "RRSI", options: { bold: true } }, "rules only, guarded against lucky edits"],
  [{ text: "Meta-Harness", options: { bold: true } }, "also sandbox helper code"],
  [{ text: "EvoSkill", options: { bold: true } }, "a growing skill library"],
], { x: 0.6, y: 4.85, w: 7.2, colW: [1.8, 5.4], rowH: 0.36, fontSize: 13, color: C.text1, fontFace: THEME.bodyFontFace,
  border: { type: "solid", pt: 0.5, color: "D5DDE0" }, fill: { color: C.background1 }, margin: 0.05 });
card(s, 8.3, 4.4, 4.4, 2.4, "validation card", "FDF1DE");
text(s, "Two settings, same optimizers", { x: 8.55, y: 4.6, w: 4.0, h: 0.4, bold: true, fontSize: 16, color: C.text2 });
bullets(s, [[b("small val:"), n(" 4–50 node graphs")], [b("medium val:"), n(" 100–300 node graphs")], [n("Neither ever sees a test graph")]],
  { x: 8.55, y: 5.1, w: 4.0, h: 1.6, fontSize: 15 });
s.addNotes("A, B and B v2 were written before we looked at large graphs. S was written after reading the large-graph failures. Optimizer names: an optimized harness is called optimizer(start harness, validation set). The key variable is the validation set: small or medium graphs.");

// ================================================================ 5. bigger model
s = pres.addSlide({ masterName: "CONTENT" });
s.addText("A bigger model is not the fix", { placeholder: "title" });
s.addChart(pres.charts.BAR, [
  { name: "Qwen3-4B", labels: ["small", "medium", "large", "stress"], values: [95.8, 90.7, 85.3, 73.3] },
  { name: "Qwen3-14B", labels: ["small", "medium", "large", "stress"], values: [99.8, 94.7, 96.0, 66.0] },
], chartOpts({ x: 0.6, y: 1.45, w: 6.0, h: 4.6, barDir: "col", barGapWidthPct: 60, chartColors: [H.accent4, H.accent1],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0", valAxisMinVal: 0, valAxisMaxVal: 100, valAxisLabelFormatCode: "0",
  showLegend: true, legendPos: "t", showTitle: true, title: "Harness B v2, accuracy (%) by graph size" }));
s.addChart(pres.charts.BAR, [
  { name: "Qwen3-14B", labels: ["A", "B", "B v2", "S*"], values: [77.6, 74.7, 76.7, 98.1] },
  { name: "Qwen3-32B", labels: ["A", "B", "B v2", "S*"], values: [75.6, 71.3, 83.6, 93.3] },
], chartOpts({ x: 6.9, y: 1.45, w: 5.8, h: 4.6, barDir: "col", barGapWidthPct: 60, chartColors: [H.accent1, H.accent5],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0", valAxisMinVal: 0, valAxisMaxVal: 100, valAxisLabelFormatCode: "0",
  showLegend: true, legendPos: "t", showTitle: true, title: "2,000-node graphs (stress30), accuracy (%)" }));
text(s, "Both models fall on 2,000-node graphs. 32B is within −3 to +7 points of 14B with hand-written harnesses: the harness matters more than model size.",
  { x: 0.6, y: 6.2, w: 12.1, h: 0.6, fontSize: 15 });
text(s, "*S without check helpers", { x: 10.7, y: 6.65, w: 2.0, h: 0.3, fontSize: 10, color: C.accent4, align: "right" });
s.addNotes("Left: 4B and 14B with the same harness. 14B is better on small graphs but not at 2,000 nodes. Left stress split has 10 problems per task. Right: 14B vs 32B on stress30. With the hand-written harnesses 32B barely changes anything. The harness column S is the big difference.");

// ================================================================ 6. the fix
s = pres.addSlide({ masterName: "CONTENT" });
s.addText("The failures come from the harness", { placeholder: "title" });
text(s, "Exact answers take < 1 s even at 2,000 nodes. Reading failed runs showed:", { x: 0.6, y: 1.45, w: 5.6, h: 0.6, fontSize: 15, color: C.accent4 });
const causes = [["Re-typing long answers", "200–500-node paths overflowed the reply limit"],
  ["A rule that backfired", "“use a heuristic on large graphs” gave tiny cliques"],
  ["Slow code", "all-pairs diameter code timed out"]];
causes.forEach(([t1, t2], i) => {
  const y = 2.2 + i * 1.05;
  node(s, 0.6, y, 0.6, String(i + 1), C.accent3, "cause node " + i, 18);
  text(s, t1, { x: 1.4, y: y - 0.02, w: 4.8, h: 0.35, bold: true, fontSize: 16 });
  text(s, t2, { x: 1.4, y: y + 0.33, w: 4.8, h: 0.35, fontSize: 14, color: C.accent4 });
});
card(s, 0.6, 5.4, 5.6, 1.4, "S card", "FDF1DE");
text(s, [{ text: "Harness S adds: ", options: { bold: true } }, { text: "answer file, size-aware rules (a fast recipe per task), “never return nothing”, check helpers. Same step and time budget." }],
  { x: 0.85, y: 5.55, w: 5.1, h: 1.15, fontSize: 14 });
s.addChart(pres.charts.BAR, [{ name: "stress30", labels: ["B v2 (best hand-written)", "S (all 4 parts)", "S − size-aware rules", "S − answer file", "S − check helpers", "S − never return nothing"],
  values: [76.7, 100.0, 68.2, 97.6, 98.1, 99.8] }],
  chartOpts({ x: 6.6, y: 1.45, w: 6.1, h: 4.4, barDir: "bar", barGapWidthPct: 45, catAxisOrientation: "maxMin",
    chartColors: [H.accent4, H.accent2, H.accent3, H.accent1, H.accent1, H.accent1], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 110, valAxisHidden: true, valGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "Qwen3-14B, 2,000-node graphs (stress30), accuracy (%)", catAxisLabelFontSize: 12 }));
text(s, [{ text: "Caveat: ", options: { bold: true } }, { text: "S's recipes call NetworkX. With NetworkX blocked it scores 56%, and on unseen tasks it is no better than the plain harness." }],
  { x: 6.6, y: 6.0, w: 6.1, h: 0.8, fontSize: 13, color: C.text1 });
s.addNotes("Most large-graph failures were not about hard computation. Harness S fixes them and reaches 100% on 2,000-node graphs. The ablation shows the size-aware rules do almost all the work: without them 68%. The other parts add 0 to 2 points each. The same ranking holds when we choose using dev data only. Honest caveat: the size-aware rules are basically the right algorithm for each of our 5 tasks, written by us.");

// ================================================================ 7. optimizers
s = pres.addSlide({ masterName: "CONTENT" });
s.addText("Optimizers must see bigger graphs", { placeholder: "title" });
card(s, 0.6, 1.5, 5.6, 5.3, "small val card", C.background2);
text(s, "Small validation: overfits", { x: 0.85, y: 1.7, w: 5.1, h: 0.4, bold: true, fontSize: 18, color: C.accent3 });
text(s, "Qwen3-4B, GEPA started from harness B", { x: 0.85, y: 2.15, w: 5.1, h: 0.35, fontSize: 13, color: C.accent4 });
s.addTable([
  [{ text: "", options: { bold: true } }, { text: "B", options: { bold: true, align: "center" } }, { text: "GEPA (B)", options: { bold: true, align: "center" } }],
  ["validation", { text: "96", options: { align: "center" } }, { text: "98 ▲", options: { align: "center", color: C.accent6, bold: true } }],
  ["test, large", { text: "90.7", options: { align: "center" } }, { text: "85.7 ▼", options: { align: "center", color: C.accent3, bold: true } }],
  ["test, 2,000 nodes", { text: "74.5", options: { align: "center" } }, { text: "68.7 ▼", options: { align: "center", color: C.accent3, bold: true } }],
], { x: 0.85, y: 2.6, w: 5.1, colW: [2.3, 1.3, 1.5], rowH: 0.42, fontSize: 15, color: C.text1, fontFace: THEME.bodyFontFace,
  border: { type: "solid", pt: 0.5, color: "D5DDE0" }, fill: { color: C.background1 }, margin: 0.06 });
bullets(s, ["On 14B, small validation is already 94–97%: only 0–2 edits accepted",
  "One SkillOpt run switched to the full edge list: better on small graphs, 0% at 2,000 nodes"],
  { x: 0.85, y: 4.55, w: 5.1, h: 2.1, fontSize: 14 });
s.addChart(pres.charts.BAR, [{ name: "stress30", labels: ["A (start)", "SkillOpt", "GEPA", "RRSI"], values: [77.6, 90.4, 88.0, 89.6] }],
  chartOpts({ x: 6.6, y: 1.45, w: 6.1, h: 4.2, barDir: "col", barGapWidthPct: 55, chartColors: [H.accent4, H.accent1, H.accent1, H.accent1],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 100, valAxisLabelFormatCode: "0",
    showLegend: false, showTitle: true, title: "Medium validation, Qwen3-14B, 2,000-node graphs (%)" }));
text(s, [{ text: "All three gain 10–13 points, ", options: { bold: true } }, { text: "mostly on max clique (29 → 92–94%). One optimizer run each; hand-written S (100%) is still best." }],
  { x: 6.6, y: 5.8, w: 6.1, h: 0.9, fontSize: 14 });
s.addNotes("Left: validating on small graphs makes the optimizer accept edits that look better on validation but are worse on the test, especially on large graphs. Right: the same optimizers, validated on medium graphs of 100 to 300 nodes, gain 10 to 13 points at 2,000 nodes. Still smaller than the test graphs.");

// ================================================================ 8. proxies
s = pres.addSlide({ masterName: "CONTENT" });
s.addText("Medium graphs are the best cheap test", { placeholder: "title" });
text(s, "Testing every candidate harness on large graphs costs ~500k tokens. Which cheap test ranks 170 candidates the same way? (1 = perfect, 0 = useless)",
  { x: 0.6, y: 1.4, w: 12.1, h: 0.6, fontSize: 15, color: C.accent4 });
s.addChart(pres.charts.BAR, [{ name: "rank correlation", labels: ["10 medium-graph problems", "static harness features", "optimizer's own validation",
  "LLM judge, learned rubric", "LLM judge, zero-shot", "10 small-graph problems"], values: [0.57, 0.45, 0.33, 0.29, 0.24, 0.18] }],
  chartOpts({ x: 0.6, y: 2.1, w: 7.6, h: 4.7, barDir: "bar", barGapWidthPct: 45, catAxisOrientation: "maxMin",
    chartColors: [H.accent1, H.accent4, H.accent4, H.accent4, H.accent4, H.accent3], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.00", valAxisMinVal: 0, valAxisMaxVal: 0.7, valAxisHidden: true, valGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "How well each cheap signal predicts large-graph accuracy", catAxisLabelFontSize: 13 }));
card(s, 8.6, 2.1, 4.1, 4.7, "proxy takeaway card");
stat(s, 8.9, 2.35, 3.6, "1/7", "the cost of a full large-graph test, for the best cheap signal");
bullets(s, ["Small-graph scores barely predict large-graph accuracy",
  "The LLM judge liked long, careful-sounding harnesses, which often did worse"],
  { x: 8.9, y: 4.0, w: 3.6, h: 2.6, fontSize: 14 });
s.addNotes("If you want to know which harness will work on big graphs, testing on small graphs tells you almost nothing (0.18). The optimizer's own validation score is weak too (0.33). Ten medium-graph problems are the best cheap signal (0.57) at one seventh of the cost. Same lesson as the previous slide: validate on medium graphs.");

// ================================================================ 9. routing
s = pres.addSlide({ masterName: "CONTENT" });
s.addText("One good harness beats routing", { placeholder: "title" });
s.addChart(pres.charts.BAR, [{ name: "stress30", labels: ["A", "router, small-val specialists", "router, medium-val specialists", "learned router", "S (one harness)"],
  values: [80.6, 25.4, 92.0, 97.6, 100.0] }],
  chartOpts({ x: 0.6, y: 1.45, w: 7.4, h: 5.3, barDir: "bar", barGapWidthPct: 45, catAxisOrientation: "maxMin",
    chartColors: [H.accent4, H.accent3, H.accent1, H.accent1, H.accent2], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 110, valAxisHidden: true, valGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "Qwen3-14B, 2,000-node graphs (stress30, 6 tasks), accuracy (%)", catAxisLabelFontSize: 13 }));
const rt = [["Specialist", "a harness optimized on one graph class (sparse, dense, max clique)"],
  ["Router", "picks one harness per problem from task and graph class"],
  ["Small-graph specialists break", "they switch to the full edge list: 0% at 2,000 nodes"],
  ["Decomposition", "solving each component separately: max clique 91 → 100%, but MIS / vertex cover stay ≈ 0%"]];
rt.forEach(([t1, t2], i) => {
  const y = 1.55 + i * 1.3;
  node(s, 8.4, y + 0.05, 0.42, "", i < 2 ? C.accent1 : (i === 2 ? C.accent3 : C.accent5), "routing node " + i);
  text(s, t1, { x: 9.0, y, w: 3.7, h: 0.35, bold: true, fontSize: 15 });
  text(s, t2, { x: 9.0, y: y + 0.36, w: 3.7, h: 0.85, fontSize: 13, color: C.accent4 });
});
s.addNotes("We also tried specialists and routers. Specialists tuned on small graphs collapse at scale. Tuned on medium graphs they work, and a learned router gets 97.6%. But the fixed harness S alone gets 100%, so for these tasks one good harness is enough. The router comparison used an older S; the rerun is not finished.");

// ================================================================ 10. library
s = pres.addSlide({ masterName: "CONTENT" });
s.addText("Is the graph library doing the work?", { placeholder: "title" });
s.addChart(pres.charts.BAR, [{ name: "small graphs", labels: ["no tools", "Python, no NetworkX", "NetworkX, solvers blocked", "full NetworkX"], values: [38, 77, 72, 93] }],
  chartOpts({ x: 0.6, y: 1.45, w: 5.4, h: 4.3, barDir: "col", barGapWidthPct: 50, chartColors: [H.accent3, H.accent1, H.accent1, H.accent5],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0", valAxisMinVal: 0, valAxisMaxVal: 100, valAxisLabelFormatCode: "0",
    showLegend: false, showTitle: true, title: "Tool ladder, Qwen3-14B, harness A, small graphs (%)", catAxisLabelFontSize: 11 }));
text(s, "Writing code is the big step (38 → 77). The library adds 10–15 points.", { x: 0.6, y: 5.9, w: 5.4, h: 0.8, fontSize: 14 });
text(s, "10 unseen tasks (never used in development)", { x: 6.5, y: 1.5, w: 6.2, h: 0.4, bold: true, fontSize: 16, color: C.text2 });
s.addTable([
  [{ text: "Harness (14B)", options: { bold: true } }, { text: "small", options: { bold: true, align: "center" } }, { text: "large", options: { bold: true, align: "center" } }, { text: "NP-hard", options: { bold: true, align: "center" } }],
  ["no library (plain start)", { text: "71", options: { align: "center" } }, { text: "82", options: { align: "center" } }, { text: "24", options: { align: "center" } }],
  ["hand-written recipes", { text: "77", options: { align: "center" } }, { text: "90", options: { align: "center" } }, { text: "21", options: { align: "center" } }],
  ["SkillOpt output", { text: "86", options: { align: "center", bold: true } }, { text: "86", options: { align: "center" } }, { text: "35", options: { align: "center" } }],
  ["full NetworkX + S", { text: "75", options: { align: "center" } }, { text: "81", options: { align: "center" } }, { text: "32", options: { align: "center" } }],
], { x: 6.5, y: 2.0, w: 6.2, colW: [2.9, 1.1, 1.1, 1.1], rowH: 0.4, fontSize: 14, color: C.text1, fontFace: THEME.bodyFontFace,
  border: { type: "solid", pt: 0.5, color: "D5DDE0" }, fill: { color: C.background1 }, margin: 0.06 });
text(s, "On new tasks the library does not help: the model writes the algorithms itself. NP-hard tasks stay hard for all.",
  { x: 6.5, y: 4.15, w: 6.2, h: 0.7, fontSize: 14 });
card(s, 6.5, 5.0, 6.2, 1.8, "python vs c card");
text(s, "Python vs the C language (no library, 14B)", { x: 6.75, y: 5.1, w: 5.8, h: 0.35, bold: true, fontSize: 14, color: C.text2 });
stat(s, 6.75, 5.45, 2.6, "80%", "Python, small graphs");
stat(s, 9.6, 5.45, 2.9, "13%", "C language: wrong node ids or empty answers", C.accent3);
s.addNotes("Does NetworkX make the tasks trivial? Partly: it adds 10 to 15 points on our 5 tasks. But on 10 tasks we never developed for, the plain no-library harness is as good as full NetworkX. When the model has to write C instead of Python it mostly fails.");

// ================================================================ 11. models & programs
s = pres.addSlide({ masterName: "CONTENT" });
s.addText("Harnesses don't transfer between models", { placeholder: "title" });
s.addChart(pres.charts.BAR, [
  { name: "Qwen3-14B (built on)", labels: ["no-library start", "hand-written recipes", "SkillOpt output", "full NetworkX + S"], values: [71, 99, 89, 100] },
  { name: "Gemma-4-12B (unchanged)", labels: ["no-library start", "hand-written recipes", "SkillOpt output", "full NetworkX + S"], values: [54, 61, 72, 65] },
], chartOpts({ x: 0.6, y: 1.45, w: 6.4, h: 4.4, barDir: "col", barGapWidthPct: 55, chartColors: [H.accent1, H.accent2],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0", valAxisMinVal: 0, valAxisMaxVal: 110, valAxisLabelFormatCode: "0",
  showLegend: true, legendPos: "t", showTitle: true, title: "Same harness, two models: 2,000-node graphs (%)", catAxisLabelFontSize: 11 }));
text(s, "Gemma is 17–38 points lower; hand-written recipes transfer worst. Optimizing on Gemma itself recovers small and medium graphs (96%, 94%), not 2,000 nodes.",
  { x: 0.6, y: 5.95, w: 6.4, h: 0.9, fontSize: 14 });
card(s, 7.4, 1.5, 5.3, 5.3, "program writing card");
text(s, "Writing programs instead (HDA)", { x: 7.65, y: 1.65, w: 4.8, h: 0.4, bold: true, fontSize: 17, color: C.text2 });
text(s, "The model writes one C++ program per task; it then runs on graphs up to 20,000 nodes with no LLM. 10 polynomial tasks:",
  { x: 7.65, y: 2.1, w: 4.8, h: 0.8, fontSize: 13, color: C.accent4 });
s.addChart(pres.charts.BAR, [
  { name: "task statement given", labels: ["Qwen3-4B", "Qwen3-14B", "gpt-oss-120b"], values: [96, 95, 99] },
  { name: "inferred from 5 examples", labels: ["Qwen3-4B", "Qwen3-14B", "gpt-oss-120b"], values: [57, 41, 99] },
], chartOpts({ x: 7.55, y: 2.95, w: 5.0, h: 3.1, barDir: "col", barGapWidthPct: 55, chartColors: [H.accent5, H.accent2],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0", valAxisMinVal: 0, valAxisMaxVal: 110, valAxisHidden: true,
  valGridLine: { style: "none" }, showLegend: true, legendPos: "t", legendFontSize: 11, catAxisLabelFontSize: 12 }));
text(s, "Correct programs scale. Guessing the task is the hard part; NP-hard tasks stay hard.", { x: 7.65, y: 6.1, w: 4.8, h: 0.6, fontSize: 13 });
s.addNotes("Harnesses built on Qwen lose a lot on Gemma, and our hand-written recipes transfer worst. Right: a different approach where the model writes a program once. If the program is right it works at any size, up to 20,000 nodes. Only the largest model can infer the task from examples.");

// ================================================================ 12. takeaways
s = pres.addSlide({ masterName: "CLOSING_DARK" });
s.addText("Takeaways", { placeholder: "title" });
const tk = [["Scale breaks agents", "4B, 14B and 32B all fall on 2,000-node graphs"],
  ["The harness is the fix", "size-aware harness S: 100% on 2,000 nodes"],
  ["Validate on medium graphs", "small validation overfits; 10 medium problems are the best cheap test"],
  ["Harnesses are model-specific", "17–38 points lost on Gemma"]];
tk.forEach(([t1, t2], i) => {
  const y = 1.75 + i * 0.95;
  node(s, 0.8, y, 0.55, String(i + 1), C.accent2, "takeaway node " + i, 18);
  text(s, t1, { x: 1.6, y: y - 0.05, w: 5.6, h: 0.38, bold: true, fontSize: 18, color: C.background1 });
  text(s, t2, { x: 1.6, y: y + 0.33, w: 5.6, h: 0.4, fontSize: 14, color: "CADCE0" });
});
text(s, "Limitations", { x: 7.8, y: 1.7, w: 4.9, h: 0.4, bold: true, fontSize: 18, color: C.accent2 });
bullets(s, ["Optimizer searches are single runs", "5 tasks; S's recipes are task-specific", "Some reruns (32B, router, C library) not finished"],
  { x: 7.8, y: 2.15, w: 4.9, h: 1.6, fontSize: 14, color: "CADCE0" });
text(s, "Next, by Dec 11", { x: 7.8, y: 3.95, w: 4.9, h: 0.4, bold: true, fontSize: 18, color: C.accent2 });
bullets(s, ["Add finished reruns", "More seeds for key optimizer runs", "Merge branches, write the final report"],
  { x: 7.8, y: 4.4, w: 4.9, h: 1.6, fontSize: 14, color: "CADCE0" });
s.addNotes("Four takeaways. Then be honest about limitations: single optimizer runs, only 5 tasks, and the scale-aware recipes are written for these tasks. Next steps to the final report.");

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
