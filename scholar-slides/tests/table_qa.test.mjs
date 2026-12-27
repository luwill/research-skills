// Stage 3 table gate. Spec checks do not require a browser or a rendered deck.
import { test } from "node:test";
import { exportPptx } from "../scripts/export_pptx.mjs";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { buildHtml } from "../scripts/build_deck.mjs";
import { renderTable } from "../scripts/lib/table.mjs";
import { auditExport, runTableAudit, specFindings, summarize, tableRenderFindings, writeQAReport } from "../scripts/qa_report.mjs";

const deck = {
  meta: { deck_type: "conference" },
  slides: [{
    layout: "results-table",
    table: {
      columns: ["Model", "Dataset", "Split", "Version", { label: "Dice", unit: "%" }],
      rows: [["Alpha", "Circles", "test", "v1", { v: "91.3", bold: true }]],
    },
  }],
};
const converted = {
  slide: 1, table: 1, cell: "E2", field: "table[0][4]", actual: "91.3",
  status: "match", conversion: "fraction-to-percent",
};
const audit = { summary: { matched: 1, mismatched: 0, review: 0, swaps: 0 }, cells: [converted] };
const ungrounded = (findings) => findings.filter((f) => f.check === "ungrounded-number");

test("without a CSV the original grounding, metadata and summary stay intact", () => {
  const findings = specFindings(deck, "Dice 0.913");
  assert.equal(ungrounded(findings).length, 1);
  assert.equal(ungrounded(findings)[0].severity, "P1");
  assert.ok(!Object.hasOwn(findings, "_tableAudit"));
  assert.doesNotMatch(summarize(findings).text, /Table audit/);
});

const cover = { layout: "paper-title", title: "A synthetic study" };
const withCover = { slides: [cover, ...deck.slides] };

test("a stale table on slide 2 requires review even after fixing deck.json", () => {
  const previous = structuredClone(withCover);
  previous.slides[1].table.rows[0][4].v = "81.0";
  assert.deepEqual(tableRenderFindings(withCover, buildHtml(withCover)), []);
  const findings = tableRenderFindings(withCover, buildHtml(previous));
  assert.equal(findings.length, 1);
  assert.equal(findings[0].slide, 2);
  assert.equal(findings[0].severity, "P1");
  assert.match(findings[0].detail, /out of date.*rebuild deck\.html from deck\.json/);
  assert.match(summarize(findings).text, /Gate: REVIEW REQUIRED/);
});

test("tables moved across slides are reported as extra and missing at their actual locations", () => {
  const moved = { slides: [...deck.slides, cover] };
  const findings = tableRenderFindings(withCover, buildHtml(moved));
  assert.deepEqual(findings.map((f) => f.slide), [1, 2]);
  assert.match(findings[0].detail, /unexpected/);
  assert.match(findings[1].detail, /missing/);
  assert.equal(tableRenderFindings(withCover, buildHtml({ slides: [cover] }))[0].slide, 2);
  assert.equal(tableRenderFindings({ slides: [cover] }, buildHtml(withCover))[0].slide, 2);
});

test("an extra copy on the same slide cannot pass alongside a correct table", () => {
  const table = renderTable(deck.slides[0].table);
  const html = buildHtml(withCover).replace(table, table + table);
  const findings = tableRenderFindings(withCover, html);
  assert.deepEqual(findings.map((f) => [f.slide, f.table, f.severity]), [[2, 2, "P1"]]);
});

test("converted matches exempt only the verified token, field and slide", () => {
  const repeated = {
    slides: [
      { layout: "results-table", action_title: "91.3%", table: { rows: [["91.3", "91.3%"]] } },
      { layout: "results-table", table: { rows: [["A", "91.3%"]] } },
    ],
  };
  const cell = { ...converted, cell: "B2", field: "table[0][1]", actual: "91.3%" };
  const flags = (c) => ungrounded(specFindings(repeated, "Dice 0.913", { ...audit, cells: [c] }));
  const items = flags(cell);
  assert.deepEqual(items.map((f) => f.slide), [1, 1, 2]);
  assert.match(items[0].detail, /action_title/);
  assert.match(items[1].detail, /table\[0\]\[0\]/);
  assert.match(items[2].detail, /table\[0\]\[1\]/);
  for (const change of [{ actual: "91.4%" }, { conversion: null }, { status: "review" }, { status: "mismatch" }]) {
    assert.equal(flags({ ...cell, ...change }).length, 4);
  }
});

test("mismatches and ambiguous cells each require review, with evidence intact", (t) => {
  const example = structuredClone(deck);
  example.slides[0].table.rows.push(
    ["Beta", "Circles", "test", "v1", "81.0"], ["Gamma", "Circles", "test", "v1", "73.2"]);
  const { deckPath, source } = fixture(t, example);
  fs.writeFileSync(source, csvHeader +
    "Alpha,Circles,test,v1,Dice,fraction,0.810,Table 1\nBeta,Circles,test,v1,Dice,fraction,0.913,Table 1\n" +
    "Gamma,Circles,test,v1,Dice,fraction,0.732,Table 1\nGamma,Circles,test,v1,Dice,fraction,0.731,Table 2\n");
  const result = runTableAudit(deckPath, source);
  const findings = specFindings(example, "Dice 91.3 81.0 73.2", result);
  const review = findings.filter((f) => f.severity === "P1");
  assert.deepEqual(review.map((f) => f.check), ["table-mismatch", "table-mismatch", "table-review"]);
  assert.deepEqual(review.map((f) => f.detail), result.cells.map((c) => c.detail));
  assert.deepEqual(review.map((f) => f.cell), ["E2", "E3", "E4"]);
  assert.deepEqual(findings._tableAudit, result);
  const report = summarize(findings);
  assert.equal(report.p1, 3);
  assert.match(report.text, /Table audit \(deck\.json\)/);
  assert.match(report.text, /0 matched, 2 mismatched, 1 to review, 1 possible swap pair/);
  assert.match(report.text, /CSV line 2.*expected 81%.*swap with E3/);
  assert.match(report.text, /Gate: REVIEW REQUIRED/);
  assert.ok(specFindings(example, "", result).some((f) => f.check === "no-source"));
});

const csvHeader = "model,dataset,split,version,metric,unit,value,source\n";

function fixture(t, input = deck) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ss table qa-"));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const deckPath = path.join(dir, "deck.json");
  fs.writeFileSync(deckPath, JSON.stringify(input));
  return { dir, deckPath, source: path.join(dir, "source (v1) & table.csv") };
}

test("a late PowerPoint edit is audited against the CSV after JSON and HTML agree", async (t) => {
  const { dir, deckPath, source } = fixture(t);
  fs.writeFileSync(source, csvHeader + "Alpha,Circles,test,v1,Dice,fraction,0.913,Table A\n");
  const results = specFindings(deck, "0.913", runTableAudit(deckPath, source));
  auditExport(dir, source, results);
  assert.equal(results._pptxAudit, undefined);
  assert.match(summarize(results).text, /PowerPoint not checked/);
  const copy = structuredClone(deck);
  copy.slides[0].table.rows[0][4].v = "84.2";
  const edited = path.join(dir, "edited.json");
  fs.writeFileSync(edited, JSON.stringify(copy));
  await exportPptx(edited, path.join(dir, "deck.pptx"));
  auditExport(dir, source, results);
  assert.equal(results._tableAudit.summary.matched, 1);
  assert.equal(results._pptxAudit.summary.mismatched, 1);
  assert.doesNotMatch(summarize(results).text, /PowerPoint not checked/);
  assert.equal(summarize(results).p1, 1);
  assert.equal(results.find(f => f.check === "pptx-mismatch").cell, "E2");
  assert.match(summarize(results).text, /deck\.pptx.*0 matched, 1 mismatched/);
  writeQAReport(dir, results);
  const saved = JSON.parse(fs.readFileSync(path.join(dir, "qa_report.json"), "utf8"));
  assert.deepEqual(saved.pptxAudit, results._pptxAudit);
  const shared = specFindings(copy, "84.2", runTableAudit(edited, source));
  auditExport(dir, source, shared);
  assert.equal(summarize(shared).p1, 1);
});

test("a missing PowerPoint row cannot hide behind matching remaining scores", async (t) => {
  const input = structuredClone(deck);
  input.slides[0].table.rows.push(["Beta", "Circles", "test", "v1", "84.2"]);
  const { dir, deckPath, source } = fixture(t, input);
  fs.writeFileSync(source, csvHeader + "Alpha,Circles,test,v1,Dice,fraction,0.913,Table A\n" +
    "Beta,Circles,test,v1,Dice,fraction,0.842,Table B\n");
  const findings = specFindings(input, "0.913 0.842", runTableAudit(deckPath, source));
  const partial = path.join(dir, "partial.json");
  fs.writeFileSync(partial, JSON.stringify(deck));
  await exportPptx(partial, path.join(dir, "deck.pptx"));
  auditExport(dir, source, findings);
  assert.equal(summarize(findings).p1, 1);
  assert.equal(findings.find(f => f.check === "table-pptx-sync").cell, "E3");
});

test("the delivered PowerPoint and JSON return the same native cell traces", async (t) => {
  const input = structuredClone(withCover);
  input.slides[1].table.rows = [
    ["Alpha", "Circles", "test", "v1", "84.2"],
    ["Beta", "Circles", "test", "v1", { v: "91.3", bold: true }],
  ];
  const { dir, deckPath, source } = fixture(t, input);
  fs.writeFileSync(source, csvHeader + "Alpha,Circles,test,v1,Dice,fraction,0.913,Table A\n" +
    "Beta,Circles,test,v1,Dice,fraction,0.842,Table A\n");
  const { out } = await exportPptx(deckPath, path.join(dir, "demo.pptx"));
  const actual = runTableAudit(out, source);
  assert.deepEqual(actual.cells, runTableAudit(deckPath, source).cells);
  assert.equal(actual.summary.swaps, 1);
  assert.equal(actual.cells[0].slide, 2);
  assert.equal(actual.cells[0].swap_with, "E3");
});

test("writeQAReport saves inside deckDir and preserves the legacy JSON shape without a CSV", (t) => {
  const { dir } = fixture(t);
  const deckDir = path.join(dir, "built deck");
  fs.mkdirSync(deckDir);
  const read = () => JSON.parse(fs.readFileSync(path.join(deckDir, "qa_report.json"), "utf8"));
  const plain = specFindings(deck, "Dice 0.913");
  writeQAReport(deckDir, plain);
  assert.deepEqual(read(), { findings: Array.from(plain), timing: plain._timing, aesthetics: null });
  const checked = specFindings(deck, "Dice 0.913", audit);
  checked._aesthetics = { mean: 21 };
  writeQAReport(deckDir, checked);
  assert.deepEqual(read(), {
    findings: Array.from(checked), timing: checked._timing, aesthetics: { mean: 21 }, tableAudit: audit,
  });
  assert.ok(!fs.existsSync(path.join(dir, "qa_report.json")));
});

test("the Python checker receives literal paths and both valid exit statuses", (t) => {
  const { deckPath, source } = fixture(t);
  const writeSource = (value) => fs.writeFileSync(source, csvHeader + `Alpha,Circles,test,v1,Dice,fraction,${value},Table 1\n`);
  writeSource("0.913");
  const good = runTableAudit(deckPath, source);
  assert.equal(good.summary.matched, 1);
  assert.equal(summarize(specFindings(deck, "Dice 0.913", good)).p1, 0);
  writeSource("0.810");
  const bad = runTableAudit(deckPath, source);
  assert.equal(bad.summary.mismatched, 1);
  assert.equal(summarize(specFindings(deck, "Dice 91.3", bad)).p1, 1);
  assert.deepEqual(JSON.parse(fs.readFileSync(deckPath, "utf8")), deck);
});

test("verified percent-to-fraction conversion also avoids a duplicate grounding warning", (t) => {
  const fractional = structuredClone(deck);
  fractional.slides[0].table.columns[4].unit = "fraction";
  fractional.slides[0].table.rows[0][4].v = "0.913";
  const { deckPath, source } = fixture(t, fractional);
  fs.writeFileSync(source, csvHeader + "Alpha,Circles,test,v1,Dice,percent,91.3,Table 1\n");
  const result = runTableAudit(deckPath, source);
  assert.equal(result.cells[0].conversion, "percent-to-fraction");
  assert.equal(ungrounded(specFindings(fractional, "91.3%", result)).length, 0);
});

test("CLI surfaces missing CSV files with an implicit or explicit source directory", (t) => {
  const { dir, source } = fixture(t);
  const cli = fileURLToPath(new URL("../scripts/qa_report.mjs", import.meta.url));
  const run = (...args) => spawnSync(process.execPath, [cli, ...args], { encoding: "utf8" });
  for (const dirs of [[path.join(dir, "deck")], [path.join(dir, "output", "deck"), dir]]) {
    const error = run(...dirs, "--source-table", source);
    assert.equal(error.status, 3, error.stderr);
    assert.match(error.stderr, /check_tables\.py failed \(2\)/);
    assert.doesNotMatch(error.stdout, /Gate: PASS/);
  }
  const usage = run(dir, "--source-table");
  assert.equal(usage.status, 1);
  assert.match(usage.stderr, /usage: .*--source-table/);
});

test("a page map uses separate sources for identical keys in the spec and export", async (t) => {
  const input = structuredClone(deck);
  input.slides.push(structuredClone(input.slides[0]));
  input.slides[1].table.rows[0][4].v = "84.2";
  const { dir, deckPath } = fixture(t, input);
  for (const [name, score] of [["A", "0.913"], ["B", "0.842"]]) {
    fs.writeFileSync(path.join(dir, name + ".csv"), csvHeader +
      "Alpha,Circles,test,v1,Dice,fraction," + score + ",Table 1\n");
  }
  const sourceMap = path.join(dir, "sources #1.json");
  fs.writeFileSync(sourceMap, JSON.stringify({ 1: "A.csv", 2: "B.csv" }));
  const trace = runTableAudit(deckPath, { sourceMap });
  assert.equal(trace.summary.matched, 2);
  assert.deepEqual(trace.cells.map((c) => c.source_file), ["A.csv", "B.csv"]);
  await exportPptx(deckPath, path.join(dir, "deck.pptx"));
  const findings = specFindings(input, "Dice 91.3 84.2", trace);
  auditExport(dir, { sourceMap }, findings);
  assert.deepEqual(findings._pptxAudit.cells, trace.cells);
  fs.writeFileSync(sourceMap, JSON.stringify({ 1: "A.csv" }));
  const incomplete = runTableAudit(deckPath, { sourceMap });
  assert.equal(incomplete.summary.review, 1);
  assert.equal(summarize(specFindings(input, "Dice 91.3 84.2", incomplete)).p1, 1);
});

test("CLI forwards the map selector and rejects ambiguous flags", (t) => {
  const { dir, source } = fixture(t);
  const cli = fileURLToPath(new URL("../scripts/qa_report.mjs", import.meta.url));
  const run = (...args) => spawnSync(process.execPath, [cli, path.join(dir, "deck"), ...args], { encoding: "utf8" });
  const invalid = path.join(dir, "map.json");
  fs.writeFileSync(invalid, '{"0":"data.csv"}');
  const error = run("--source-map", invalid);
  assert.equal(error.status, 3);
  assert.match(error.stderr, /Invalid source map key/);
  assert.equal(run("--source-table", source, "--source-map", invalid).status, 1);
});
