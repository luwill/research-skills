// Reused source figure: the real bbox-cropped image + caption + mandatory provenance cite.
// fit defaults to "contain" — a scientific figure is NEVER cropped/cover-fit.
import path from "node:path";
import fs from "node:fs";
import { escapeHtml } from "./escape.mjs";
import { probeImageSize } from "./img_size.mjs";

// A banner-shaped crop (aspect >= WIDE_AR) starved by the height-driven default gets
// width-driven sizing instead: the build probes the PNG and hands the ratio to CSS
// (--fig-ar), which sizes the image to the wide-figure width budget (--fig-wide-w).
const WIDE_AR = 2.2;

// Resolve the same source for HTML and PPTX. Never trust a stale crop from a
// previous build, or copy unrelated files from the author's figures directory.
export function sourceFigures(deck, base) {
  const images = new Map();
  const errors = [];
  for (const [index, s] of (deck.slides || []).entries()) {
    if (!s.figure) continue;
    const src = s.figure.src;
    const where = `slide ${index + 1}`;
    if (!["assertion-evidence", "two-column"].includes(s.layout)) {
      errors.push(`${where}: unsupported figure layout ${s.layout}`);
      continue;
    }
    if (typeof src !== "string" || /[\\?#:%\x00-\x1f]/.test(src) ||
        src.split("/").some(part => !part || part === "." || part === "..") ||
        !/\.(png|jpe?g|gif|svg)$/i.test(src)) {
      errors.push(`${where}: expected a local figure path such as figures/plot.png`);
      continue;
    }
    const file = src.startsWith("figures/")
      ? path.resolve(base, deck.meta?.figures_dir || "figures", src.slice("figures/".length))
      : path.resolve(base, src);
    const stat = fs.statSync(file, { throwIfNoEntry: false });
    if (!stat?.isFile() || !stat.size) errors.push(`${where}: missing or empty figure ${src}`);
    else if (/\.png$/i.test(src) && !probeImageSize(file)) errors.push(`${where}: invalid PNG header ${src}`);
    else images.set(src, file);
  }
  if (errors.length) {
    throw new Error("Check source figures before building:\n" + errors.join("\n") +
      "\nRestore the cited crops or run prepare_source.py on the matching paper edition.");
  }
  return images;
}

export function renderFigure(f, ctx) {
  if (!f || !f.src) throw new Error("renderFigure: figure needs a src");
  const cite = f.cite ? ` <span class="cite">[${escapeHtml(f.cite)}]</span>` : "";
  const caption = f.caption ? `<figcaption>${escapeHtml(f.caption)}${cite}</figcaption>` : "";
  const alt = escapeHtml(f.alt || f.caption || "figure");
  const fit = f.fit === "cover" ? "cover" : "contain";
  let wide = "", style = `object-fit:${fit}`;
  if (ctx?.baseDir) {
    const size = probeImageSize(path.resolve(ctx.baseDir, f.src));
    const ar = size ? size.w / size.h : 0;
    if (ar >= WIDE_AR) {
      wide = ' class="wide"';
      style += `;--fig-ar:${ar.toFixed(2)}`;
    }
  }
  return (
    `<figure class="s-figure">` +
    `<img src="${escapeHtml(f.src)}" alt="${alt}"${wide} style="${style}">` +
    `${caption}</figure>`
  );
}
