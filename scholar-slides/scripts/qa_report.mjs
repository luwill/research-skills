#!/usr/bin/env node
// Stage 3 QA self-review gate: integrity scan + static validation + render verification ->
// one consolidated P0-P3 report. This is what the model and the user review at Checkpoint 3.
// It does NOT certify truth (only a human can) — it surfaces every defect and every flag.
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { isMain } from "./lib/cli.mjs";
import { groundNumbers, numberTokens, collectFlags, layoutMix, emphasisAudit, figureCrowding, emojiAudit, deckTypeAudit } from "./lib/qa.mjs";
import { buildFigMeta } from "./lib/render_checks.mjs";
import { reviewInputs, checkScores } from "./lib/render_review.mjs";
import { timingReport } from "./lib/notes.mjs";
import { renderTable } from "./lib/table.mjs";
import { validateDeck } from "./validate_deck.mjs";
import { verifySlides } from "./verify_slides.mjs";

// render-review stage (aesthetics program M6a): the 6-dimension rubric loop
// (references/aesthetics-review.md) must RUN and spend its rework list down before CKPT-3.
// The loop itself is a model task; this gate makes skipping it, or leaving rework slides
// open, visible in the report instead of silent.
export function renderReviewFindings(deckDir) {
  const p = path.join(deckDir, "aesthetics_report.json");
  if (!fs.existsSync(p)) {
    return [{ stage: "render-review", check: "aesthetics-not-run", severity: "P3",
      detail: "no aesthetics_report.json — run the 6-dimension rubric on the rendered slides (references/aesthetics-review.md) and write the report next to deck.html" }];
  }
  let report;
  const findings = [];
  try {
    report = JSON.parse(fs.readFileSync(p, "utf-8"));
    if (typeof report !== "object" || report === null || !Array.isArray(report.rework)) throw new Error("missing rework list");
    if (report.rework.some((r) => !Number.isInteger(r?.slide) || r.slide < 1)) throw new Error("invalid rework slide");
    if (report.render_sha256 != null) {
      const current = reviewInputs(deckDir);
      if (current.render_sha256 !== report.render_sha256) {
        findings.push({ stage: "render-review", check: "aesthetics-review-stale", severity: "P3",
          detail: "rendered inputs changed since the visual review — inspect the new slides and refresh the report" });
      } else {
        const missing = checkScores(report, current.slideCount)
          .filter((n) => !report.rework.some((entry) => entry.slide === n));
        for (const slide of missing) report.rework.push({ slide });
      }
    } else if (!report.rework.length && fs.existsSync(path.join(deckDir, "deck.html"))) {
      return [{ stage: "render-review", check: "aesthetics-review-unbound", severity: "P3",
        detail: "no render_sha256 for this review — inspect the rendered slides and record the input hash" }];
    }
  } catch (e) {
    return [{ stage: "render-review", check: "aesthetics-report-invalid", severity: "P2",
      detail: `aesthetics_report.json unreadable (${e.message}) — regenerate it from the rubric loop` }];
  }
  if (report.rework.length) {
    const slides = report.rework.map((r) => r.slide).join(", ");
    findings.unshift({ stage: "render-review", check: "aesthetics-rework-open", severity: "P2",
      detail: `${report.rework.length} slide(s) below the rubric floor (dim <=2 or total <18): ${slides} — fix, re-render, re-score` });
  }
  return findings;
}

// Exit 1 means check_tables.py found issues, not that it failed to run.
export function runTableAudit(deckPath, sourceTable) {
  const checker = fileURLToPath(new URL("./check_tables.py", import.meta.url));
  const [flag, input] = typeof sourceTable === "string"
    ? ["--source", sourceTable]
    : ["--source-map", sourceTable.sourceMap];
  const result = spawnSync("python3", ["-B", checker, deckPath, flag, path.resolve(input), "--json"],
    { encoding: "utf8", maxBuffer: 32 * 1024 * 1024 });
  if (result.error) throw result.error;
  if (result.status !== 0 && result.status !== 1) {
    throw new Error(`check_tables.py failed (${result.status ?? result.signal}): ${result.stderr.trim() || result.stdout.trim()}`);
  }
  let audit;
  try {
    audit = JSON.parse(result.stdout);
  } catch {
    throw new Error(`check_tables.py returned invalid JSON: ${result.stderr.trim()}`);
  }
  const counts = { match: 0, mismatch: 0, review: 0 };
  if (!Array.isArray(audit?.cells) || !audit.cells.length) throw new Error("check_tables.py returned no cell results");
  for (const cell of audit.cells) {
    if (!Object.hasOwn(counts, cell?.status) || typeof cell.detail !== "string" || !cell.detail.trim()) {
      throw new Error("check_tables.py returned an invalid cell result");
    }
    counts[cell.status]++;
  }
  const s = audit.summary;
  const expectedStatus = counts.mismatch || counts.review ? 1 : 0;
  if (s?.matched !== counts.match || s.mismatched !== counts.mismatch || s.review !== counts.review ||
      !Number.isInteger(s.swaps) || s.swaps < 0 || result.status !== expectedStatus) {
    throw new Error("check_tables.py returned inconsistent counts or exit status");
  }
  return audit;
}

// Only compare the fixed markup emitted by renderSlide and renderTable. Count
// every section, including the cover, so a table on the wrong slide cannot pass.
export function tableRenderFindings(deck, html) {
  const slides = deck.slides || [];
  const pages = html.match(/<section data-layout="[^"]+">[\s\S]*?<\/section>/g) || [];
  const findings = [];
  for (let i = 0; i < Math.max(slides.length, pages.length); i++) {
    const slide = slides[i];
    const expected = slide?.layout === "results-table" || slide?.table != null;
    const tables = pages[i]?.match(/<table class="results(?: roomy)?">[\s\S]*?<\/table>/g) || [];
    const flag = (table, reason) => findings.push({
      stage: "validate", check: "table-html-sync", severity: "P1", slide: i + 1, table,
      detail: `deck.html table ${table} ${reason} — rebuild deck.html from deck.json and rerun QA`,
    });
    if (expected && !tables.length) {
      flag(1, "is missing");
    } else if (expected) {
      try {
        if (tables[0] !== renderTable(slide.table)) flag(1, "is out of date");
      } catch (error) {
        flag(1, `cannot be verified (${error.message})`);
      }
    }
    for (let j = expected ? 1 : 0; j < tables.length; j++) flag(j + 1, "is unexpected");
  }
  return findings;
}

// Findings that need only deck.json (+ source text / table audit): integrity, deck type, notes, aesthetics nudges.
// Split out so they are testable without a browser; qaReport adds validate/render/review stages.
export function specFindings(deck, sourceText = "", tableAudit) {
  const findings = [];
  const converted = new Set();
  if (tableAudit) {
    findings._tableAudit = tableAudit;
    for (const { status, slide, table, cell, detail, field, conversion, actual } of tableAudit.cells) {
      if (status !== "match") {
        findings.push({ stage: "integrity", check: `table-${status}`, severity: "P1", slide, table, cell, detail });
      } else if (conversion === "fraction-to-percent" || conversion === "percent-to-fraction") {
        // The paper may print 0.913 where a verified table shows 91.3%. Exempt only
        // that exact token, on that slide, in that cell. Other occurrences still need evidence.
        const tokens = numberTokens(actual);
        if (tokens.length === 1 && /^table\[\d+\]\[\d+\]$/.test(field)) {
          converted.add(`${slide}:${field}:${tokens[0]}`);
        }
      }
    }
  }
  if (sourceText) {
    for (const g of groundNumbers(deck, sourceText)) {
      if (converted.has(`${g.slide}:${g.field}:${g.value}`)) continue;
      findings.push({ stage: "integrity", check: "ungrounded-number", severity: g.severity, slide: g.slide,
        detail: `"${g.value}" (${g.layout} ${g.field}) not found in the source paper text` });
    }
  } else {
    findings.push({ stage: "integrity", check: "no-source", severity: "P2", detail: "no ingest.json — number grounding skipped" });
  }
  for (const fl of collectFlags(deck)) {
    findings.push({ stage: "integrity", check: "flag", severity: "P1", slide: fl.slide,
      detail: `${fl.flag} (${fl.field}) — must be acknowledged at CKPT-3` });
  }
  // Deck-type archetypes: what this kind of talk owes its audience (references/deck-types.md).
  for (const d of deckTypeAudit(deck)) findings.push({ stage: "deck-type", ...d });
  const timing = timingReport(deck);
  if (timing.withoutNotes.length) {
    findings.push({ stage: "notes", check: "missing-speaker-notes", severity: "P3",
      detail: `${timing.withoutNotes.length} slide(s) without speaker notes: ${timing.withoutNotes.join(", ")}` });
  }
  // Aesthetic nudge (figure-editor register): flag a bullet-heavy or monotonous layout mix.
  const mix = layoutMix(deck);
  if (mix.bulletRatio > 1 / 3) {
    findings.push({ stage: "aesthetics", check: "bullet-heavy", severity: "P3",
      detail: `${mix.bullets}/${mix.slides} slides are pure bullets (${Math.round(mix.bulletRatio * 100)}%) — prefer figures, tables, or redrawn charts` });
  }
  if (mix.maxRun >= 4) {   // 3 figure slides in a row is fine; 4+ reads monotonous
    findings.push({ stage: "aesthetics", check: "monotonous-layout", severity: "P3",
      detail: `${mix.maxRun} identical layouts in a row — vary the rhythm (a section divider or a different archetype)` });
  }
  // Figure-protagonist discipline: long caption+annotation squeezes the figure below legibility.
  for (const fc of figureCrowding(deck)) {
    findings.push({ stage: "aesthetics", check: "figure-crowded", severity: "P3", slide: fc.slide,
      detail: `caption+annotation = ${fc.chars} chars (> ${fc.maxChars}) — the figure loses protagonist space; move detail to speaker_notes` });
  }
  // Visual AI-slop tell: emoji decoration in slide text (icons belong to the type system,
  // meaning to the emphasis roles). Near-always wrong in this register — P2, not a block,
  // because a quoted source could legitimately contain one (acknowledge at CKPT-3).
  for (const em of emojiAudit(deck)) {
    findings.push({ stage: "aesthetics", check: "emoji-decoration", severity: "P2", slide: em.slide,
      detail: `${em.chars.join(" ")} in ${em.field} — emoji reads as AI-slop in the figure-editor register; use the emphasis roles or plain type` });
  }
  // Emphasis discipline (designed, not decorated): cap the added colored roles at <=2 per slide.
  const emph = emphasisAudit(deck);
  if (emph.over.length) {
    findings.push({ stage: "aesthetics", check: "over-highlighted", severity: "P3",
      detail: `slide(s) ${emph.over.join(", ")} use >${emph.maxAdded} added emphasis treatments — reads as over-marked; keep metric/positive/warn to <=2 per slide (key/accent is free)` });
  }
  findings._timing = timing;
  return findings;
}

// An edited PPTX can diverge from both the JSON and the HTML. Re-read it
// when present. Report a shared mismatch only once, but keep both cell traces.
export function auditExport(deckDir, sourceTable, findings) {
  const pptx = path.join(deckDir, "deck.pptx");
  if (!fs.existsSync(pptx)) return;
  const result = runTableAudit(pptx, sourceTable);
  findings._pptxAudit = result;
  const address = c => JSON.stringify([c.slide, c.table, c.cell]);
  const spec = new Map(findings._tableAudit.cells.map(c => [address(c), c]));
  const flag = (c, check, detail) => findings.push({
    stage: "validate", check, severity: "P1", slide: c.slide, table: c.table, cell: c.cell,
    detail: "deck.pptx " + detail,
  });
  const keys = ["model", "dataset", "split", "setting", "version", "metric", "unit", "actual", "status", "reason"];
  for (const c of result.cells) {
    const expected = spec.get(address(c));
    spec.delete(address(c));
    if (expected && keys.every(k => c[k] === expected[k])) continue;
    if (c.status !== "match") flag(c, "pptx-" + c.status, c.detail);
    else flag(c, "table-pptx-sync", c.detail + " differs from deck.json");
  }
  for (const c of spec.values()) {
    flag(c, "table-pptx-sync", `is missing table ${c.table} ${c.cell || ""} from deck.json`);
  }
}

export async function qaReport(deckDir, sourceDir, sourceTable) {
  sourceDir = sourceDir || path.resolve(deckDir, "..");
  const deckPath = path.resolve(sourceDir, "deck.json");
  const deck = JSON.parse(fs.readFileSync(deckPath, "utf-8"));
  const ingestPath = path.join(sourceDir, "ingest.json");
  const sourceText = fs.existsSync(ingestPath) ? JSON.parse(fs.readFileSync(ingestPath, "utf-8")).full_text || "" : "";

  const audit = sourceTable === undefined ? undefined : runTableAudit(deckPath, sourceTable);
  const findings = specFindings(deck, sourceText, audit);
  const timing = findings._timing;
  for (const v of validateDeck(deckDir)) findings.push({ stage: "validate", ...v });
  if (audit) {
    const html = fs.readFileSync(path.join(deckDir, "deck.html"), "utf8");
    findings.push(...tableRenderFindings(deck, html));
    auditExport(deckDir, sourceTable, findings);
  }
  // Exact figure-legibility projection needs the crop metadata detect_figures emitted.
  const figuresPath = path.join(sourceDir, "figures.json");
  const figMeta = fs.existsSync(figuresPath)
    ? buildFigMeta(JSON.parse(fs.readFileSync(figuresPath, "utf-8")))
    : new Map();
  for (const v of await verifySlides(path.join(deckDir, "deck.html"), { figMeta })) findings.push({ stage: "verify", ...v });
  const review = renderReviewFindings(deckDir);
  findings.push(...review);
  const aesPath = path.join(deckDir, "aesthetics_report.json");
  if (!review.length && fs.existsSync(aesPath)) {
    try { findings._aesthetics = { mean: JSON.parse(fs.readFileSync(aesPath, "utf-8")).mean }; } catch { /* reported above */ }
  }
  findings._timing = timing; // carried for the summary line (non-finding metadata)
  return findings;
}

export function summarize(findings) {
  const order = ["P0", "P1", "P2", "P3"];
  const by = Object.fromEntries(order.map((s) => [s, findings.filter((f) => f.severity === s)]));
  const lines = [];
  lines.push("=== scholar-slides QA report ===");
  for (const [name, audit] of [["deck.json", findings._tableAudit], ["deck.pptx", findings._pptxAudit]]) {
    if (!audit) continue;
    const { matched, mismatched, review, swaps } = audit.summary;
    lines.push(`Table audit (${name}): ${matched} matched, ${mismatched} mismatched, ${review} to review, ${swaps} possible swap pair${swaps === 1 ? "" : "s"}`);
  }
  if (findings._tableAudit && !findings._pptxAudit) {
    lines.push("PowerPoint not checked. Export deck.pptx next to deck.html and rerun, or check the delivered file directly.");
  }
  for (const sev of order) {
    if (!by[sev].length) continue;
    lines.push(`\n[${sev}] ${by[sev].length}`);
    for (const f of by[sev]) {
      const where = f.slide ? `slide ${f.slide}` : "deck";
      lines.push(`  • (${f.stage}/${f.check}) ${where}: ${f.detail}`);
    }
  }
  const realFindings = findings.filter(Boolean);
  if (!realFindings.length) lines.push("\n✓ no defects found.");
  const t = findings._timing;
  if (t) {
    const fmt = (m) => `${Math.floor(m)}:${String(Math.round((m % 1) * 60)).padStart(2, "0")}`;
    lines.push(`\nEstimated talk length: ${fmt(t.totalMinutes)} over ${t.slides.length} slides` +
      (t.withoutNotes.length ? ` (${t.withoutNotes.length} without notes)` : ""));
  }
  const p0 = by.P0.length, p1 = by.P1.length;
  lines.push(
    `\nGate: ${p0 ? "BLOCK (P0 defects)" : p1 ? "REVIEW REQUIRED (P1 — acknowledge at CKPT-3)" : "PASS (no P0/P1)"}`
  );
  return { text: lines.join("\n"), p0, p1 };
}

export function writeQAReport(deckDir, findings) {
  // JSON.stringify ignores non-index array properties. Keep the legacy three keys
  // and add tableAudit only when a CSV was supplied.
  const report = {
    findings: Array.from(findings),
    timing: findings._timing ?? null,
    aesthetics: findings._aesthetics ?? null,
    tableAudit: findings._tableAudit,
    pptxAudit: findings._pptxAudit,
  };
  fs.writeFileSync(path.join(deckDir, "qa_report.json"), JSON.stringify(report, null, 2));
}

if (isMain(import.meta)) {
  const args = process.argv.slice(2);
  const index = args.findIndex((arg) => arg === "--source-table" || arg === "--source-map");
  const dirs = index < 0 ? args : args.slice(0, index);
  const input = index < 0 ? undefined : args[index + 1];
  if (!dirs[0] || dirs.length > 2 || dirs.some((d) => d.startsWith("--")) ||
      (index >= 0 && (!input || input.startsWith("--") || index !== args.length - 2))) {
    console.error("usage: qa_report.mjs <deckDir> [sourceDir] [--source-table <csv> | --source-map <json>]");
    process.exit(1);
  }
  const [deckDir, sourceDir] = dirs;
  const sourceTable = args[index] === "--source-map" ? { sourceMap: input } : input;
  qaReport(deckDir, sourceDir, sourceTable).then((findings) => {
    writeQAReport(deckDir, findings);
    const { text, p0, p1 } = summarize(findings);
    console.log(text);
    process.exit(p0 ? 2 : p1 ? 1 : 0);
  }).catch((e) => { console.error(e); process.exit(3); });
}
