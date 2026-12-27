// Exercise the public commands as installed, including non-ASCII paths with spaces.
import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { benchmarkGate } from "../scripts/run_benchmark.mjs";
import { buildDeck } from "../scripts/build_deck.mjs";
import { exportPptx } from "../scripts/export_pptx.mjs";

import { reviewInputs, checkScores } from "../scripts/lib/render_review.mjs";
import { paintedWidth } from "../scripts/lib/render_checks.mjs";
import { renderReviewFindings } from "../scripts/qa_report.mjs";
import { equationFrames, figureLayout, fitFigure, PPT_W } from "../scripts/lib/pptx_layout.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
function temp(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "论文 review #"));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  return dir;
}

test("the command entry points run when the skill path needs URL encoding", (t) => {
  const dir = temp(t);
  for (const child of ["scripts", "assets"]) {
    fs.cpSync(path.join(root, child), path.join(dir, child), { recursive: true });
  }
  fs.symlinkSync(path.join(root, "node_modules"), path.join(dir, "node_modules"), "junction");
  const cli = name => path.join(dir, "scripts", name + ".mjs");
  for (const name of ["build_deck", "export_pptx", "speaker_notes", "validate_deck", "render_deck", "verify_slides"]) {
    const result = spawnSync(process.execPath, [cli(name)], { encoding: "utf8" });
    assert.equal(result.status, 1, name);
    assert.match(result.stderr, /usage:/i, name);
  }
  const spec = path.join(dir, "deck.json");
  fs.copyFileSync(path.join(root, "out/emphasis_demo/deck.json"), spec);
  for (const name of ["build_deck", "speaker_notes", "export_pptx"]) {
    execFileSync(process.execPath, [cli(name), spec]);
  }
  for (const f of ["deck/deck.html", "deck/deck.pptx", "notes.md"]) {
    assert.ok(fs.statSync(path.join(dir, f)).size > 0);
  }
});

test("missing source crops fail before touching an existing HTML or PPTX", async (t) => {
  const dir = temp(t);
  const output = path.join(dir, "deck");
  const spec = path.join(dir, "deck.json");
  const pptx = path.join(output, "deck.pptx");
  const html = path.join(output, "deck.html");
  fs.mkdirSync(path.join(output, "figures"), { recursive: true });
  fs.writeFileSync(path.join(output, "figures", "plot.png"), "stale");
  for (const file of [pptx, html]) fs.writeFileSync(file, "last good result");
  for (const layout of ["assertion-evidence", "two-column"]) {
    const slide = { layout, action_title: "Source check", source_ref: "Fig. 1", figure: { src: "figures/plot.png" } };
    fs.writeFileSync(spec, JSON.stringify({ meta: {}, slides: [slide] }));
    const error = /slide 1: missing or empty figure figures\/plot\.png/;
    assert.throws(() => buildDeck(spec), error);
    await assert.rejects(exportPptx(spec), error);
  }
  for (const file of [pptx, html]) assert.equal(fs.readFileSync(file, "utf8"), "last good result");
});

test("a custom figures directory resolves the same file and bundles only cited images", async (t) => {
  const dir = temp(t);
  const spec = path.join(dir, "deck.json");
  const source = path.join(dir, "source crops");
  fs.mkdirSync(source);
  fs.writeFileSync(path.join(source, "private.md"), "unrelated working notes");
  fs.writeFileSync(path.join(source, "plot.svg"), '<svg xmlns="http://www.w3.org/2000/svg" width="80" height="60"><circle cx="30" cy="30" r="10"/></svg>');
  const slide = { layout: "two-column", action_title: "One figure", source_ref: "Fig. 1",
    figure: { src: "figures/plot.svg" } };
  fs.writeFileSync(spec, JSON.stringify({ meta: { figures_dir: "source crops" }, slides: [slide] }));
  const result = buildDeck(spec);
  assert.deepEqual(fs.readdirSync(path.join(result.deckDir, "figures")), ["plot.svg"]);
  const resultPptx = await exportPptx(spec);
  assert.equal(resultPptx.nFigures, 1);
  const slideXml = execFileSync("python3", ["-B", "-S", "-c",
    "import sys,zipfile; print(zipfile.ZipFile(sys.argv[1]).read('ppt/slides/slide1.xml').decode())",
    resultPptx.out], { encoding: "utf8" });
  assert.ok(slideXml.includes('descr="Fig. 1"'));
  assert.ok(!slideXml.includes("source crops"));
  assert.ok(!slideXml.includes(dir));
});

test("invalid image paths and broken crop headers stop both exporters", async (t) => {
  const dir = temp(t);
  const spec = path.join(dir, "deck.json");
  fs.mkdirSync(path.join(dir, "figures"));
  fs.writeFileSync(path.join(dir, "figures/broken.png"), "incomplete");
  for (const src of ["figures/broken.png", "figures//file.png", "../a.png", "./a.png", "notes.md"]) {
    const slide = { layout: "two-column", action_title: "Figure", source_ref: "Fig. 1", figure: { src } };
    fs.writeFileSync(spec, JSON.stringify({ meta: {}, slides: [slide] }));
    assert.throws(() => buildDeck(spec), /invalid PNG header|expected a local figure path/);
    await assert.rejects(exportPptx(spec), /invalid PNG header|expected a local figure path/);
  }
  assert.equal(fs.existsSync(path.join(dir, "deck")), false);
});

test("a formula that could not be rasterized produces a clearly flagged draft", (t) => {
  const dir = temp(t);
  const spec = path.join(dir, "deck.json");
  const slide = { layout: "equation", action_title: "Loss", equations: [{ latex: "x^2" }] };
  fs.writeFileSync(spec, JSON.stringify({ meta: {}, slides: [slide] }));
  const run = spawnSync(process.execPath, [path.join(root, "scripts/export_pptx.mjs"), spec], {
    env: { ...process.env, PLAYWRIGHT_BROWSERS_PATH: path.join(dir, "no-browser") },
    encoding: "utf8",
  });
  assert.equal(run.status, 1);
  assert.match(run.stderr, /DRAFT: 1 equation/);
  assert.ok(fs.statSync(path.join(dir, "deck/deck.pptx")).size > 0);
});

test("the benchmark gate never passes an absent or mismatched PPTX", () => {
  assert.equal(benchmarkGate({}, -1), "BLOCK");
  assert.equal(benchmarkGate({}, 2), "BLOCK");
  assert.equal(benchmarkGate({ P0: 1 }, 0), "BLOCK");
  assert.equal(benchmarkGate({ P1: 1 }, 0), "REVIEW");
  assert.equal(benchmarkGate({}, 0), "PASS");
});

test("border, padding and letterboxing cannot raise figure text above the legibility floor", () => {
  const box = { boxWidth: 1220, boxHeight: 560, insetX: 40, insetY: 20, natural: 1200, naturalH: 600 };
  assert.equal(paintedWidth({ ...box, fit: "contain" }), 1080);
  assert.equal(paintedWidth({ ...box, fit: "cover" }), 1180);
  assert.equal(paintedWidth({ ...box, fit: "scale-down", natural: 300, naturalH: 150 }), 300);
  assert.equal(paintedWidth({ ...box, fit: "contain", naturalH: 0 }), 1180);
  assert.equal(paintedWidth({ ...box, fit: "contain", boxHeight: 10 }), 0);
});

test("short hero headings release enough height for dense figures without losing caption space", () => {
  const s = { action_title: "Reasoning results", figure: { hero: true } };
  const { frame, caption, compact } = figureLayout(s);
  assert.equal(compact, true);
  const image = fitFigure({ w: 1274, h: 707 }, frame);
  assert.ok(3.6 * (image.w / PPT_W) * 1920 / 458 >= 12);
  assert.ok(image.y + image.h < caption.y && caption.y + caption.h < 7.05);
  for (const fields of [{ eyebrow: "Results" }, { action_title: "标题".repeat(14) },
    { action_title: "First\nSecond" }, { annotation: "Read the bars" }]) {
    const alt = figureLayout({ ...s, ...fields });
    assert.equal(alt.compact, false);
    assert.ok(alt.frame.y + alt.frame.h <= alt.caption.y);
  }
});

test("equation stacks share a scale and reserve a separate band for the note", () => {
  const equations = [
    { image: { w: 880, h: 150 } }, { image: { w: 540, h: 210 }, numbered: true },
    { image: { w: 600, h: 260 } },
  ];
  const frames = equationFrames(equations, true);
  frames.forEach((f, i) => {
    const { w, h } = equations[i].image;
    assert.ok(Math.abs(f.w / f.h - w / h) < 1e-8);
    assert.ok(Math.abs(f.h / h - frames[0].h / equations[0].image.h) < 1e-8);
    assert.ok(f.x > 0 && f.x + f.w < 13.333);
    assert.ok(f.y >= 1.97 && f.y + f.h <= 5.7501);
    if (i) assert.ok(frames[i - 1].y + frames[i - 1].h < f.y);
  });
  assert.deepEqual(equationFrames([], false), []);
  assert.ok(equationFrames([{}, {}, {}], true).every((f) => f.y + f.h < 5.76));
});

function oneReview() {
  const dims = { hierarchy: 4, typography: 3, space: 4, figures: null, color: 3, consistency: 4 };
  return { mean: 21.6, outOf: 24, slides: [{ slide: 1, dims, total: 18, outOf: 20 }], rework: [] };
}

test("review validation checks the denominator, the score range and complete page coverage", () => {
  const r = oneReview();
  assert.deepEqual(checkScores(r, 1), []);
  assert.throws(() => checkScores(r, 2), /missing slide/);
  assert.throws(() => checkScores({ ...r, slideCount: 2 }, 1), /missing slide/);
  assert.throws(() => checkScores({ ...r, mean: 23 }, 1), /mean/);
  r.slides[0].total++;
  assert.throws(() => checkScores(r, 1), /total/);
  r.slides[0].dims.color = 5;
  assert.throws(() => checkScores(r, 1), /score/);
});

test("a low score still needs review when the supplied rework list is empty", (t) => {
  const dir = temp(t);
  fs.writeFileSync(path.join(dir, "deck.html"), '<section data-layout="section"></section>');
  const r = { ...oneReview(), ...reviewInputs(dir) };
  r.slides[0].dims.color = 2;
  r.slides[0].total = 17;
  r.mean = 20.4;
  fs.writeFileSync(path.join(dir, "aesthetics_report.json"), JSON.stringify(r));
  assert.equal(renderReviewFindings(dir)[0].check, "aesthetics-rework-open");
});

test("a review is invalidated when the slide, style or displayed crop changes", (t) => {
  const dir = temp(t);
  const html = '<link href="theme.css"><section data-layout="bullets"><img src="plot.png"></section>';
  const report = path.join(dir, "aesthetics_report.json");
  for (const [file, text] of [["deck.html", html], ["theme.css", "@font-face{src:url(fonts/math.woff2)}"], ["plot.png", "crop"]]) {
    fs.writeFileSync(path.join(dir, file), text);
  }
  fs.mkdirSync(path.join(dir, "fonts"));
  fs.writeFileSync(path.join(dir, "fonts/math.woff2"), "font");
  fs.writeFileSync(report, JSON.stringify(oneReview()));
  assert.equal(renderReviewFindings(dir)[0].check, "aesthetics-review-unbound");
  fs.writeFileSync(report, JSON.stringify({ ...oneReview(), ...reviewInputs(dir) }));
  fs.writeFileSync(path.join(dir, "unused.png"), "unrelated");
  assert.deepEqual(renderReviewFindings(dir), []);
  for (const file of ["deck.html", "theme.css", "plot.png", "fonts/math.woff2"]) {
    const target = path.join(dir, file);
    const before = fs.readFileSync(target);
    fs.appendFileSync(target, "changed");
    assert.equal(renderReviewFindings(dir)[0].check, "aesthetics-review-stale");
    fs.writeFileSync(target, before);
  }
});

test("a stale review keeps open rework visible and malformed rework fails safely", (t) => {
  const dir = temp(t);
  fs.writeFileSync(path.join(dir, "deck.html"), '<section data-layout="section"></section>');
  const file = path.join(dir, "aesthetics_report.json");
  const stale = { ...oneReview(), render_sha256: "previous", rework: [{ slide: 1 }] };
  fs.writeFileSync(file, JSON.stringify(stale));
  assert.deepEqual(renderReviewFindings(dir).map((x) => x.severity), ["P2", "P3"]);
  for (const entry of [null, {}, { slide: -1 }]) {
    fs.writeFileSync(file, JSON.stringify({ ...stale, rework: [entry] }));
    assert.equal(renderReviewFindings(dir)[0].check, "aesthetics-report-invalid");
  }
});

test("Chinese text and table cells keep their language and simple inline math in native runs", async (t) => {
  const file = path.join(temp(t), "deck.json");
  const slides = [
    { layout: "bullets", points: ["注意力的复杂度为 $O(L^2)$。"] },
    { layout: "discussion-questions", questions: ["缩放因子 $1/\\sqrt{d_k}$ 有何作用？"] },
    { layout: "results-table", table: { columns: ["基准", "得分"], rows: [["评估（上下文）", "0.50"]] } },
  ];
  fs.writeFileSync(file, JSON.stringify({ meta: { language: "zh" }, slides }));
  const { out } = await exportPptx(file);
  const runs = JSON.parse(execFileSync("python3", ["-B", "-S", "-c", `
import json, sys, zipfile, xml.etree.ElementTree as ET
with zipfile.ZipFile(sys.argv[1]) as ppt:
    result = {}
    for i in (1, 2, 3):
        root = ET.fromstring(ppt.read(f'ppt/slides/slide{i}.xml'))
        for run in root.findall('.//{*}r'):
            text = run.findtext('{*}t')
            if text:
                result[text] = run.find('{*}rPr').get('lang')
    print(json.dumps(result))
`, out], { encoding: "utf8" }));
  for (const text of ["注意力的复杂度为 O(L²)。", "缩放因子 1/√(dₖ) 有何作用？", "基准", "评估（上下文）", "0.50"]) {
    assert.equal(runs[text], "zh-CN", text);
  }
});
