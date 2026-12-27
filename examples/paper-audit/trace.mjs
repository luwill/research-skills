// Compare text-only grounding with visually verified labels. No network or OCR.
import { readFileSync } from "node:fs";
import { groundNumbers } from "../../scholar-slides/scripts/lib/qa.mjs";

const read = name => readFileSync(new URL(name, import.meta.url), "utf8");
const [lora, med] = process.argv.slice(2);
if (!lora || !med) {
  console.error("Usage: node trace.mjs loraplus-ingest.json medsam-ingest.json");
  process.exit(2);
}
for (const [paper, ingest] of [["loraplus", lora], ["medsam", med]]) {
  const text = JSON.parse(readFileSync(ingest, "utf8")).full_text;
  if (!text?.trim()) throw new Error(`Missing PDF text in ${ingest}`);
  const supplement = paper === "medsam" ? read("medsam/figure-labels.txt") : "";
  for (const name of ["clean", "swapped"]) {
    const deck = JSON.parse(read(`${paper}/${name}.json`));
    // The same score may appear in a headline. Count only the score column on slide 2.
    const table = deck.slides[1].table;
    const n = table.rows.length;
    const misses = source => groundNumbers(deck, source)
      .filter(f => f.slide === 2 && f.field.startsWith("table[") &&
        f.field.endsWith(`][${table.columns.length - 1}]`)).map(f => f.value);
    const raw = misses(text);
    const reviewed = misses(text + "\n" + supplement);
    console.log(`${paper}/${name}  PDF text ${n - raw.length}/${n}  with reviewed evidence ${n - reviewed.length}/${n}`);
    if (raw.length) console.log("  Missing from PDF text:", raw.join(", "));
    if (reviewed.length) process.exitCode = 1;
  }
}
