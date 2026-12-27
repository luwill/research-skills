// Bind a visual review to the deck that was inspected. Never generate scores.
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { isMain } from "./cli.mjs";
import { extractDataLayouts } from "./qa.mjs";

const dimensions = ["hierarchy", "typography", "space", "figures", "color", "consistency"];

export function reviewInputs(deckDir) {
  const root = fs.realpathSync(deckDir);
  const load = (name) => {
    const file = fs.realpathSync(path.join(root, name));
    if (!file.startsWith(root + path.sep) || !fs.statSync(file).isFile()) {
      throw new Error("expected a local render asset");
    }
    return fs.readFileSync(file);
  };
  const html = load("deck.html").toString("utf8");
  const names = new Set(["deck.html"]);
  // The builder emits double-quoted, local references. Exclude links to papers,
  // prior QA output and leftover crops not used by the rendered deck.
  for (const [, ref] of html.matchAll(/<(?:img|script|link)\b[^>]*?\b(?:src|href)="([^"]+)"/g)) {
    const name = ref.replaceAll("&amp;", "&").replaceAll("&#39;", "'").replaceAll("&quot;", '"');
    if (path.isAbsolute(name) || name.includes("\\") || name.split("/").includes("..") ||
        /^[a-z][\w+.-]*:/i.test(name)) throw new Error("expected a local render asset");
    names.add(name);
  }
  // Include bundled webfonts referenced by the generated CSS. Inline data URLs
  // are part of the stylesheet itself. System fonts are environment-dependent.
  for (const name of names) {
    if (!name.endsWith(".css")) continue;
    const css = load(name).toString("utf8");
    for (const [, font] of css.matchAll(/url\(["']?(fonts\/[\w.-]+\.(?:woff2?|ttf))["']?\)/g)) {
      names.add(path.posix.join(path.posix.dirname(name), font));
    }
  }
  const hash = createHash("sha256");
  for (const name of [...names].sort()) {
    const sha = createHash("sha256").update(load(name)).digest("hex");
    hash.update(JSON.stringify([name, sha]));
  }
  return { render_sha256: hash.digest("hex"), slideCount: extractDataLayouts(html).length };
}

// The five-dimension score on a text-only slide is normalized to 24 points.
export function checkScores(report, count) {
  if (!count || (report.slideCount != null && report.slideCount !== count) ||
      !Array.isArray(report.slides) || report.slides.length !== count) {
    throw new Error("missing slide scores");
  }
  const rework = [];
  let sum = 0;
  report.slides.forEach(({ slide, dims, total, outOf }, i) => {
    if (slide !== i + 1 || !dims) throw new Error("expected one score row per slide in order");
    const scores = dimensions.filter((k) => k !== "figures" || dims.figures !== null).map((k) => dims[k]);
    if (scores.some((v) => !Number.isInteger(v) || v < 0 || v > 4) ||
        outOf !== scores.length * 4 || total !== scores.reduce((a, b) => a + b, 0)) {
      throw new Error("invalid score or total on slide " + slide);
    }
    const normalized = 24 * total / outOf;
    if (normalized < 18 || Math.min(...scores) <= 2) rework.push(slide);
    sum += normalized;
  });
  if (report.outOf !== 24 || !Number.isFinite(report.mean) ||
      Math.abs(report.mean - sum / count) > 0.050001) throw new Error("inconsistent review mean");
  return rework;
}

if (isMain(import.meta)) {
  if (process.argv.length !== 3) {
    console.error("usage: node scripts/lib/render_review.mjs <deckDir>");
    process.exitCode = 1;
  } else {
    console.log(JSON.stringify(reviewInputs(process.argv[2]), null, 2));
  }
}
