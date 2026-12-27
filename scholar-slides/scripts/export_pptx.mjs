#!/usr/bin/env node
// Editable PPTX export: deck.json -> native PowerPoint via pptxgenjs.
// Editable: titles, bullets, tables (real OOXML), and speaker notes are native shapes/text.
// Rasterized (the honest degradation, flagged): figures are images (they already are), and
// equations are rendered to transparent PNGs (KaTeX). No factual content is fabricated.
import fs from "node:fs";
import path from "node:path";
import { openLocalPage } from "./lib/local_page.mjs";
import { fileURLToPath } from "node:url";
import { isMain } from "./lib/cli.mjs";
import pptxgen from "pptxgenjs";
import katex from "katex";
import { sourceFigures } from "./lib/figure.mjs";
import { probeImageSize } from "./lib/img_size.mjs";
import { fitFigure, figureLayout, equationFrames, textLanguage, stripInlineMath, tableRows, collectEquations } from "./lib/pptx_layout.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const KATEX_DIR = path.join(ROOT, "node_modules/katex/dist");

const ACCENT = "15497A", INK = "1A1D21", INK_SOFT = "515860", RULE = "D7DBE0";
const SERIF = "Georgia", SANS = "Arial";

async function renderEquationPNGs(equations, outDir) {
  const map = new Map();
  if (!equations.length) return map;
  fs.mkdirSync(outDir, { recursive: true });
  // Equations need Chromium to rasterize KaTeX. If it (or its browser binary) is unavailable,
  // degrade THIS content only — every other slide still exports natively and a PPTX is still
  // produced, with a clear warning — rather than aborting the whole export.
  let browser;
  try {
    const { chromium } = await import("playwright");
    browser = await chromium.launch();
  } catch (e) {
    console.warn(`WARN: equation rendering skipped (no Chromium: ${e.message}). ` +
      `${equations.length} equation(s) will be marked as LaTeX drafts — ` +
      `run \`npx playwright install chromium\` and re-export for full fidelity.`);
    return map;
  }
  try {
    const page = await browser.newPage({ deviceScaleFactor: 3 });
    const html = `<!doctype html><html><head><meta charset="utf-8">
      <link rel="stylesheet" href="katex.min.css">
      <style>html,body{margin:0;background:transparent}#eq{display:inline-block;padding:8px 12px;font-size:34px;color:#1a1d21}#eq .katex-display{margin:0}</style>
      </head><body><div id="eq"></div></body></html>`;
    await openLocalPage(page, path.join(KATEX_DIR, "equation.html"), html);
    const el = page.locator("#eq");
    for (const e of equations) {
      const inner = katex.renderToString(String(e.latex ?? ""), { displayMode: true, throwOnError: false, output: "html" });
      await el.evaluate(async (box, markup) => {
        box.innerHTML = markup;
        box.getBoundingClientRect(); // trigger font selection before waiting
        await document.fonts.ready;
      }, inner);
      const box = await el.boundingBox();
      if (!box) {
        // 静默 continue 会让「渲染失败的公式」在汇总里仍被计为已渲染
        console.warn(`WARN: equation ${e.slide}-${e.eq} failed to lay out and was skipped — ` +
          `the slide will contain a LaTeX draft.`);
        continue;
      }
      const out = path.join(outDir, `eq-${e.slide}-${e.eq}.png`);
      await el.screenshot({ path: out, omitBackground: true });
      map.set(`${e.slide}-${e.eq}`, { path: out, w: box.width, h: box.height });
    }
  } finally {
    await browser.close();
  }
  return map;
}

// pptxgenjs uses the local path as the image description when alt text is empty.
function figureAlt(s) {
  return s.figure.alt?.trim() || s.figure.caption?.trim() || s.source_ref?.trim() || "Source figure";
}

function titleBar(slide, s, compact) {
  let y = compact ? 0.10 : 0.5;
  if (s.eyebrow) {
    slide.addText(String(s.eyebrow).toUpperCase(), { x: 0.67, y: 0.42, w: 12, h: 0.3, fontSize: 11, bold: true, color: ACCENT, charSpacing: 2, fontFace: SANS });
    y = 0.78;
  }
  slide.addText(stripInlineMath(s.action_title || s.title || ""), { x: 0.67, y, w: 12, h: compact ? 0.48 : 1.0, fontSize: 24, bold: true, color: INK, fontFace: SERIF, valign: "top", ...(compact ? { margin: 0, fit: "shrink" } : {}) });
  slide.addShape("rect", { x: 0.67, y: compact ? 0.60 : 1.78, w: 12, h: 0.028, fill: { color: ACCENT } });
}

function sourceLine(slide, s) {
  if (s.source_ref) slide.addText(String(s.source_ref), { x: 0.67, y: 7.05, w: 12, h: 0.3, fontSize: 10, italic: true, color: INK_SOFT, fontFace: SANS });
}

function bulletText(points) {
  return (points || []).map((p) => ({ text: stripInlineMath(p), options: { bullet: { indent: 18 }, paraSpaceAfter: 10, breakLine: true } }));
}

function buildSlide(pptx, slide, s, ctx) {
  slide.background = { color: "FFFFFF" };
  const L = s.layout;
  const { lang } = ctx;

  if (L === "paper-title") {
    slide.addText(stripInlineMath(s.title || ""), { x: 0.67, y: 1.9, w: 12, h: 2.2, fontSize: 34, bold: true, color: INK, fontFace: SERIF, valign: "top" });
    const meta = [];
    if (s.authors) meta.push({ text: Array.isArray(s.authors) ? s.authors.join(", ") : s.authors, options: { fontSize: 16, color: INK, breakLine: true, paraSpaceAfter: 6 } });
    if (s.affiliation) meta.push({ text: s.affiliation, options: { fontSize: 13, color: INK_SOFT, breakLine: true } });
    if (s.venue) meta.push({ text: s.venue, options: { fontSize: 13, color: ACCENT, bold: true, breakLine: true, paraSpaceBefore: 8 } });
    if (s.presenter) meta.push({ text: s.presenter, options: { fontSize: 12, color: INK_SOFT, breakLine: true, paraSpaceBefore: 10 } });
    if (meta.length) slide.addText(meta, { x: 0.67, y: 4.3, w: 12, h: 2.4, fontFace: SANS, valign: "top" });
    return;
  }
  if (L === "section") {
    if (s.num) slide.addText(String(s.num), { x: 0.67, y: 2.6, w: 12, h: 0.7, fontSize: 22, color: ACCENT, fontFace: SERIF });
    slide.addText(stripInlineMath(s.title || ""), { x: 0.67, y: 3.2, w: 12, h: 1.6, fontSize: 40, bold: true, color: INK, fontFace: SERIF });
    return;
  }

  const figure = L === "assertion-evidence" ? figureLayout(s) : null;
  titleBar(slide, s, figure?.compact);

  if (L === "bullets") {
    slide.addText(bulletText(s.points), { lang, x: 1.1, y: 2.0, w: 11.1, h: 4.7, fontSize: 17, color: INK, fontFace: SANS, valign: "middle" });
    sourceLine(slide, s);
  } else if (L === "outline-agenda") {
    const items = (s.items || []).map((it, i) => ({ text: `${String(i + 1).padStart(2, "0")}   ${stripInlineMath(it)}`, options: { color: i === s.current ? ACCENT : INK, fontSize: 20, breakLine: true, paraSpaceAfter: 12 } }));
    // Keep the source order when reading across the two agenda columns.
    if (items.length >= 4 && items.length <= 8) {
      const step = 4.8 / Math.ceil(items.length / 2);
      items.forEach((it, i) => {
        const x = 0.72 + 6.12 * (i % 2), y = 2.08 + Math.floor(i / 2) * step;
        slide.addText(it.text, { x, y, w: 5.76, h: step - 0.10, margin: 0.04, fontSize: 17,
          color: it.options.color, fontFace: SANS, valign: "middle" });
        slide.addShape("rect", { x, y: y + step - 0.08, w: 5.76, h: 0.01, fill: { color: RULE }, line: { transparency: 100 } });
      });
    } else {
      slide.addText(items, { x: 0.9, y: 2.1, w: 11.5, h: 4.6, fontFace: SANS, valign: "middle" });
    }
  } else if (L === "assertion-evidence") {
    if (s.figure) {
      const p = ctx.figures.get(s.figure.src);
      slide.addImage({ path: p, altText: figureAlt(s), ...fitFigure(probeImageSize(p), figure.frame) });
      const cap = (s.figure.caption || "") + (s.figure.cite ? ` [${s.figure.cite}]` : "");
      if (cap.trim()) slide.addText(cap, { ...figure.caption, fontSize: 11, margin: 0, color: INK_SOFT, align: "center", fontFace: SANS });
    }
    if (s.annotation) slide.addText(stripInlineMath(s.annotation), { x: 0.9, y: 6.45, w: 11.5, h: 0.5, fontSize: 13, color: INK, fontFace: SANS, fill: { color: "EEF2F7" }, valign: "middle" });
    sourceLine(slide, s);
  } else if (L === "equation") {
    const equations = (s.equations || []).map((eq, j) => ({
      ...eq, image: ctx.eqMap.get(`${ctx.index}-${j}`),
    }));
    const frames = equationFrames(equations, !!s.note);
    equations.forEach((e, j) => {
      const { y, h } = frames[j];
      if (e.image) {
        slide.addImage({ path: e.image.path, altText: e.latex || "Display equation", ...frames[j] });
        if (e.numbered) slide.addText(`(${e.num || j + 1})`, { x: 11.35, y: y + h / 2 - 0.15, w: 1.25, h: 0.3, fontSize: 12, color: INK_SOFT, fontFace: SANS });
      } else {
        slide.addText("LaTeX draft: " + String(e.latex ?? ""), {
          x: 1.0, y, w: 11.3, h, fontSize: 16, color: "903D12", fontFace: SANS, align: "center",
        });
      }
    });
    if (s.note) {
      const note = stripInlineMath(s.note);
      // A standard 11.5" line holds roughly 118 half-em characters at 14 pt.
      // Give longer explanations the full column without shrinking the text.
      const frame = note.length > 118 ? { x: 0.7, w: 11.93 } : { x: 0.9, w: 11.5 };
      slide.addText(note, { ...frame, lang, y: 5.87, h: 1.10, margin: 0.03, fontSize: 14,
        color: INK_SOFT, align: "center", fontFace: SANS });
    }
    sourceLine(slide, s);
  } else if (L === "results-table") {
    const { rows } = tableRows(s.table);
    // PptxGenJS 3.x does not inherit the table language in cell runs.
    if (lang) for (const row of rows) for (const cell of row) cell.options.lang = lang;
    if (s.table.caption) slide.addText(String(s.table.caption), { x: 0.9, y: 1.95, w: 11.5, h: 0.35, fontSize: 12, color: INK_SOFT, fontFace: SANS });
    slide.addTable(rows, { lang, x: 1.4, y: 2.45, w: 10.5, fontSize: 13, fontFace: SANS, color: INK, valign: "middle", border: { type: "solid", pt: 0.5, color: RULE }, align: "right" });
    if (s.table.footnote) slide.addText(String(s.table.footnote), { x: 0.9, y: 6.6, w: 11.5, h: 0.3, fontSize: 10, italic: true, color: INK_SOFT, fontFace: SANS });
    sourceLine(slide, s);
  } else if (L === "two-column") {
    if (s.points) slide.addText(bulletText(s.points), { lang, x: 0.9, y: 2.05, w: 5.6, h: 4.5, fontSize: 16, color: INK, fontFace: SANS, valign: "top" });
    else if (s.text) slide.addText(stripInlineMath(s.text), { lang, x: 0.9, y: 2.05, w: 5.6, h: 4.5, fontSize: 16, color: INK, fontFace: SANS, valign: "top" });
    if (s.figure) {
      const p = ctx.figures.get(s.figure.src);
      slide.addImage({ path: p, altText: figureAlt(s), ...fitFigure(probeImageSize(p), { x: 6.9, y: 2.05, w: 5.5, h: 4.4 }) });
    } else if (s.points2) slide.addText(bulletText(s.points2), { lang, x: 6.9, y: 2.05, w: 5.6, h: 4.5, fontSize: 16, color: INK, fontFace: SANS, valign: "top" });
    sourceLine(slide, s);
  } else if (L === "critique-concerns") {
    const runs = [];
    (s.points || []).forEach((p) => {
      runs.push({ text: stripInlineMath(p.head) + "  ", options: { bold: true, color: ACCENT, fontSize: 16, breakLine: false } });
      runs.push({ text: stripInlineMath(p.body), options: { color: INK, fontSize: 13, breakLine: true, paraSpaceAfter: 10 } });
    });
    slide.addText(runs, { lang, x: 0.9, y: 2.0, w: 11.5, h: 4.9, fontFace: SANS, valign: "middle" });
    sourceLine(slide, s);
  } else if (L === "discussion-questions") {
    const qs = (s.questions || []).map((q) => ({ text: stripInlineMath(q), options: { bullet: { characterCode: "003F" }, fontSize: 19, color: INK, breakLine: true, paraSpaceAfter: 16, indent: 22 } }));
    slide.addText(qs, { lang, x: 1.0, y: 2.1, w: 11.3, h: 4.9, fontFace: SANS, valign: "middle" });
  } else if (L === "references") {
    const short = (s.entries || []).length < 4;
    const refs = (s.entries || []).map((e) => ({ text: stripInlineMath(e), options: { fontSize: short ? 16 : 12, color: INK, breakLine: true, paraSpaceAfter: 8 } }));
    slide.addText(refs, { x: 0.9, y: 2.05, w: 11.5, h: 4.6, fontFace: SANS, valign: short ? "middle" : "top" });
  }
}

export async function exportPptx(deckJsonPath, outPath) {
  const deckJsonDir = path.dirname(deckJsonPath);
  const deck = JSON.parse(fs.readFileSync(deckJsonPath, "utf-8"));
  const figures = sourceFigures(deck, deckJsonDir);
  const equations = collectEquations(deck);
  const eqMap = await renderEquationPNGs(equations, path.join(deckJsonDir, "pptx_assets"));

  const pptx = new pptxgen();
  pptx.defineLayout({ name: "S16x9", width: 13.333, height: 7.5 });
  pptx.layout = "S16x9";
  pptx.author = "scholar-slides";
  pptx.title = deck.meta?.title || "scholar-slides";

  (deck.slides || []).forEach((s, i) => {
    const slide = pptx.addSlide();
    buildSlide(pptx, slide, s, { figures, eqMap, index: i, lang: textLanguage(deck.meta?.language) });
    if (s.speaker_notes) slide.addNotes(String(s.speaker_notes));
  });

  // 默认写 <dir>/deck/deck.pptx：与 run_benchmark 的 parity 探测路径和其余
  // 构建产物（html/pdf）同目录。此前默认落在 <dir>/deck.pptx，按官方重建
  // 命令（不带输出参数）导出后基准行显示 no-pptx、parity 门静默跳过。
  const out = outPath || path.join(deckJsonDir, "deck", "deck.pptx");
  fs.mkdirSync(path.dirname(out), { recursive: true });
  await pptx.writeFile({ fileName: out });

  const nFig = (deck.slides || []).filter((s) => s.figure).length;
  // 数实际渲染出的位图（eqMap.size），不是收集到的公式数——无 Chromium 或
  // 逐条失败时两者不同，汇总行必须如实
  return { out, nSlides: (deck.slides || []).length, nEquationsRasterized: eqMap.size, nEquationsMissing: equations.length - eqMap.size, nFigures: nFig };
}

if (isMain(import.meta)) {
  const deckJson = process.argv[2];
  const outPath = process.argv[3];
  if (!deckJson) { console.error("usage: export_pptx.mjs <deck.json> [out.pptx]"); process.exit(1); }
  exportPptx(deckJson, outPath).then((r) => {
    console.log(`PPTX -> ${r.out}  (${r.nSlides} slides)`);
    if (r.nEquationsMissing) {
      console.error("DRAFT: " + r.nEquationsMissing + " equation(s) need rendering before delivery.");
      process.exitCode = 1;
    }
    console.log("Editable: titles, bullets, tables, and speaker notes are native PowerPoint text/shapes.");
    console.log(`Rasterized (fidelity note): ${r.nFigures} figure image(s)` + (r.nEquationsRasterized ? `, ${r.nEquationsRasterized} equation(s) rendered to image` : "") + " — edit the deck.json + reveal/PDF version for those.");
  }).catch((e) => { console.error(e.message); process.exit(1); });
}
