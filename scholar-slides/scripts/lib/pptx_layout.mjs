// Pure helpers for spec -> PowerPoint mapping. The deck.json spec drives native pptxgenjs
// shapes (editable text + real OOXML tables + images + speaker notes); equations are the only
// rasterized element (rendered to image), which the exporter flags as a fidelity degradation.

export const PPT_W = 13.333; // inches, 16:9
export const PPT_H = 7.5;

// PptxGenJS uses the supplied w/h as the source aspect ratio, even for "contain".
// Resolve the final rectangle from the real PNG dimensions before passing it on.
export function fitFigure(size, box) {
  if (!size) return { ...box, sizing: { type: "contain", w: box.w, h: box.h } };
  const scale = Math.min(box.w / size.w, box.h / size.h);
  const w = size.w * scale, h = size.h * scale;
  return { x: box.x + (box.w - w) / 2, y: box.y + (box.h - h) / 2, w, h };
}

// Reclaim the annotation row on hero slides. A short heading without an
// eyebrow also frees the second title line. Reserve two cells per wide glyph.
export function figureLayout(slide) {
  const hero = slide.figure?.hero && !slide.annotation;
  const title = stripInlineMath(slide.action_title || slide.title || "");
  const compact = Boolean(hero && !slide.eyebrow && !/[\r\n]/.test(title) &&
    title.replace(/[^\x00-\x7F]/g, "xx").length <= 48);
  const frame = { x: 0.67, w: 12, y: 1.90, h: hero ? 4.75 : 4.05 };
  const caption = { x: 0.67, w: 12, y: hero ? 6.68 : 6.05, h: hero ? 0.35 : 0.4 };
  if (compact) {
    Object.assign(frame, { y: 0.70, h: 6.02 });
    Object.assign(caption, { y: 6.74, h: 0.29 });
  }
  return { compact, frame, caption };
}

// The footer starts at 7.05". Reserve the note first and fit the complete
// equation stack with a common scale so equal glyphs stay equal in size.
export function equationFrames(equations, hasNote) {
  if (!equations.length) return [];
  const top = 1.98, bottom = hasNote ? 5.75 : 6.90;
  const gap = Math.min(0.24, (bottom - top) / (4 * equations.length));
  const available = bottom - top - (equations.length - 1) * gap;
  const images = equations.map(({ image }) => image || { w: 860, h: 76 });
  const scale = Math.min(
    available / images.reduce((sum, img) => sum + img.h, 0),
    ...images.map((img, i) => Math.min((equations[i].numbered ? 8.9 : 11.5) / img.w, 1.8 / img.h))
  );
  let y = top + (available - images.reduce((sum, img) => sum + img.h * scale, 0)) / 2;
  return images.map((img) => {
    const w = img.w * scale, h = img.h * scale;
    const box = { x: (PPT_W - w) / 2, y, w, h };
    y += h + gap;
    return box;
  });
}

export const inX = (px) => +((px / 1920) * PPT_W).toFixed(3);
export const inY = (px) => +((px / 1080) * PPT_H).toFixed(3);

import { stripEmphasis } from "./emphasis.mjs";

const MATH_RE = /\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$/g;

// Use editable glyphs for simple inline math. Keep unsupported expressions
// intact instead of translating part of a command, exponent or index.
// verify_pptx_parity.py checks the same spelling and older literal exports.
const SUB = "0123456789+-aehijklmnoprstuvx";
const SUB_GLYPHS = "₀₁₂₃₄₅₆₇₈₉₊₋ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ";
const SUP_GLYPHS = "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻";

function inlineGlyphs(source) {
  const root = source.replace(/\\sqrt\{([a-zA-Z](?:_[a-z0-9])?)\}/g, "√($1)");
  if (root.includes("\\")) return source;
  const text = root.replace(/([a-zA-Z])([_^])(?:\{([a-z0-9+-]+)\}|([a-z0-9]))/g,
    (token, base, op, group, single) => {
      const glyphs = op === "_" ? SUB_GLYPHS : SUP_GLYPHS;
      const chars = [...(group ?? single)].map(ch => glyphs[SUB.indexOf(ch)]);
      return chars.every(Boolean) ? base + chars.join("") : token;
    });
  return /[{}_^]/.test(text) ? source : text;
}

export function stripInlineMath(text) {
  if (text == null) return "";
  return stripEmphasis(String(text).replace(MATH_RE, (_m, display, inline) => display ?? inlineGlyphs(inline)));
}

// Give PowerPoint a native line-breaking language instead of treating
// Chinese punctuation as English text. Only emit known OOXML language tags.
export function textLanguage(language) {
  if (/^zh(?:-Hans)?(?:-CN)?$/i.test(language ?? "")) return "zh-CN";
  if (/^zh(?:-Hant)?-HK$/i.test(language ?? "")) return "zh-HK";
  if (/^zh(?:-Hant(?:-TW)?|-TW)$/i.test(language ?? "")) return "zh-TW";
  return undefined;
}

// Convert a table spec to pptxgenjs rows (native, editable OOXML table). Units go in the header;
// best-per-column cells stay bold + accent; the row-header column is left-aligned.
export function tableRows(t) {
  if (!t || !Array.isArray(t.columns) || !Array.isArray(t.rows)) {
    throw new Error("tableRows: needs {columns, rows}");
  }
  const header = t.columns.map((c) => ({
    text: (c.label ?? c) + (c.unit ? ` (${c.unit})` : ""),
    options: { bold: true, align: "center", fill: { color: "EEF2F7" } },
  }));
  const body = (t.rows || []).map((r) =>
    r.map((cell, ci) => {
      const v = cell && typeof cell === "object" ? cell.v : cell;
      const bold = cell && typeof cell === "object" ? !!cell.bold : false;
      const options = { align: t.row_header && ci === 0 ? "left" : "right" };
      if (bold) { options.bold = true; options.color = "15497A"; }
      return { text: String(v ?? ""), options };
    })
  );
  return { rows: [header, ...body], colCount: t.columns.length };
}

export function collectEquations(deck) {
  const out = [];
  (deck.slides || []).forEach((s, i) => {
    (s.equations || []).forEach((e, j) => out.push({ slide: i, eq: j, latex: e.latex, num: e.num, numbered: e.numbered }));
  });
  return out;
}
