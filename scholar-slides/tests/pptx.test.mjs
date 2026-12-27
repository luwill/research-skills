// Stage 5 PPTX-layout pure-logic tests (node --test tests/pptx.test.mjs)
import { test } from "node:test";
import assert from "node:assert/strict";
import { fitFigure, inX, inY, textLanguage, stripInlineMath, tableRows, collectEquations, PPT_W, PPT_H } from "../scripts/lib/pptx_layout.mjs";

test("figure crops retain their aspect ratio and are centered inside the slot", () => {
  const box = { x: 1, y: 2, w: 12, h: 4 };
  assert.deepEqual(fitFigure({ w: 2400, h: 600 }, box), { x: 1, y: 2.5, w: 12, h: 3 });
  assert.deepEqual(fitFigure({ w: 600, h: 1200 }, box), { x: 6, y: 2, w: 2, h: 4 });
  assert.deepEqual(fitFigure(null, box), { ...box, sizing: { type: "contain", w: 12, h: 4 } });
});

test("px->inch mapping spans the 16:9 stage", () => {
  assert.equal(inX(0), 0);
  assert.equal(inX(1920), PPT_W);
  assert.equal(inY(1080), PPT_H);
  assert.ok(Math.abs(inX(960) - PPT_W / 2) < 0.01);
});

test("simple inline math stays editable without raw commands or script markers", () => {
  assert.equal(stripInlineMath("scaled by $1/\\sqrt{d_k}$ here"), "scaled by 1/√(dₖ) here");
  assert.equal(stripInlineMath("$n_t$ $m_t$ $v_t$ $k_t$ $h_{t-1}$"), "nₜ mₜ vₜ kₜ hₜ₋₁");
  assert.equal(stripInlineMath("==k|$O(n^2)$== 和 $O(L^2)$"), "O(n²) 和 O(L²)");
  assert.equal(stripInlineMath("$x_{12}$ and $y^{-3}$"), "x₁₂ and y⁻³");
});

test("unsupported math stays whole and identifiers outside math stay literal", () => {
  assert.equal(stripInlineMath("$\\frac{x_t}{y}$ / $x_{tz}^2$"), "\\frac{x_t}{y} / x_{tz}^2");
  assert.equal(stripInlineMath("model_id, x^2 and $$x^2$$"), "model_id, x^2 and x^2");
  assert.equal(stripInlineMath(null), "");
});

test("map native Chinese text languages without passing arbitrary input into OOXML", () => {
  for (const lang of ["zh", "zh-CN", "zh-Hans", "zh-Hans-CN"]) assert.equal(textLanguage(lang), "zh-CN");
  assert.equal(textLanguage("zh-Hant"), "zh-TW");
  assert.equal(textLanguage("zh-HK"), "zh-HK");
  for (const lang of ["en", "zh-unknown", 'zh-CN" />', undefined]) assert.equal(textLanguage(lang), undefined);
});

test("tableRows builds native rows: header bold+units, best bold, row-header left", () => {
  const { rows, colCount } = tableRows({
    columns: [{ label: "Model" }, { label: "BLEU", unit: "EN-DE" }],
    row_header: true,
    rows: [["Transformer", { v: "28.4", bold: true }]],
  });
  assert.equal(colCount, 2);
  assert.equal(rows[0][1].text, "BLEU (EN-DE)"); // unit folded into header
  assert.equal(rows[0][1].options.bold, true);
  assert.equal(rows[1][0].options.align, "left"); // row header
  assert.equal(rows[1][1].text, "28.4");
  assert.equal(rows[1][1].options.bold, true); // best bolded
  assert.equal(rows[1][1].options.align, "right");
});

test("tableRows rejects malformed input", () => {
  assert.throws(() => tableRows({ columns: [] }), /needs/);
});

test("collectEquations finds every equation with its slide index", () => {
  const eqs = collectEquations({
    slides: [{ layout: "bullets" }, { layout: "equation", equations: [{ latex: "a=b", numbered: true, num: "1" }] }],
  });
  assert.equal(eqs.length, 1);
  assert.equal(eqs[0].slide, 1);
  assert.equal(eqs[0].latex, "a=b");
});
