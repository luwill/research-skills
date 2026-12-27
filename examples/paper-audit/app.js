"use strict";

// The CLI output in audit.js is verified against both PPTX and JSON in tests.
// Positions on the paper are in CSV order. x and y locate one printed
// annotation in the bundled crop, in original pixels from its top left.
const cases = {
  loraplus: {
    name: "LoRA+", figure: "3", page: 8, width: 2180, height: 565,
    crop: 104,
    citation: "Soufiane Hayou, Nikhil Ghosh & Bin Yu · ICML 2024",
    title: "LoRA+: Efficient Low Rank Adaptation of Large Models",
    url: "https://proceedings.mlr.press/v235/hayou24a.html",
    points: [
      [463, 257],
      [311, 89],
      [972, 257],
      [921, 89],
      [1530, 201],
      [1480, 145],
      [1989, 257],
      [1939, 89],
    ],
  },
  medsam: {
    name: "MedSAM", figure: "4c", page: 4, width: 2353, height: 635,
    crop: 154,
    citation: "Jun Ma, Yuting He, Feifei Li, Lin Han, Chenyu You & Bo Wang · Nature Communications 15, 654 (2024)",
    title: "Segment anything in medical images",
    url: "https://doi.org/10.1038/s41467-024-44824-z",
    points: [
      [109, 23],
      [395, 23],
      [681, 23],
      [967, 23],
      [1262, 23],
      [1548, 23],
      [1833, 23],
      [2119, 23],
    ],
  },
};

const el = id => document.getElementById(id);
const put = (id, text) => { el(id).textContent = text; };
const press = (button, state) => button.setAttribute("aria-pressed", String(state));
const t = (en, cn) => zh ? cn : en;
let zh = location.hash === "#zh";
let paper = "loraplus";
let swapped = true;
let selected = 0;

function report() {
  return audits[paper][swapped ? "swapped" : "clean"];
}

function score(cell, key) {
  return cell[key] + (cell.unit === "percent" ? "%" : "");
}

function labels(cell) {
  const setting = cell.setting || cell.model;
  const task = cell.dataset;
  const names = {
    "Near-equal": "近等学习率", "Full grid": "完整网格",
    "Lymph node CT": "淋巴结 CT", "Cervical MR": "宫颈 MR",
  };
  return [task, setting].map(s => zh && names[s] ? names[s] : s);
}

function select(i) {
  selected = i;
  const d = cases[paper];
  const cell = report().cells[i];
  const [x, y] = d.points[cell.source_line - 2];
  const w = d.crop, h = w * 0.4;
  const left = x - w / 2, top = Math.max(y - h / 2, 0);
  const percent = (a, b) => (a * 100 / b) + "%";
  Object.assign(el("marker").style, {
    left: percent(left, d.width), top: percent(top, d.height),
    width: percent(w, d.width), height: percent(h, d.height),
  });
  // Zoom the same figure pixels, without redrawing the numeric label.
  const crop = `<span class="zoom"><img alt="" src="${el("chart").getAttribute("src")}"
    style="width:${percent(d.width, w)};left:${percent(-left, w)};top:${percent(-top, h)}"></span>`;
  const line = t(`CSV line ${cell.source_line}`, `CSV 第 ${cell.source_line} 行`);
  const trace = `${crop}<div><small>${labels(cell).join(" · ")}</small>
    <strong>${score(cell, "source_value")}</strong> ${line} → ${cell.cell}</div>`;
  el("detail").innerHTML = el("mobile-detail").innerHTML = trace;
  for (const [k, row] of [...el("cells").rows].entries()) {
    row.classList.toggle("selected", k === i);
    press(row.querySelector("button"), k === i);
  }
}

function renderTable() {
  const { cells, summary } = report();
  const pair = cells.filter(c => c.swap_with).map(c => c.cell).join(" ↔ ");
  const { matched, mismatched, swaps } = summary;
  put("swapped", t("Swapped", "错位版"));
  put("clean", t("Clean", "正确版"));
  press(el("swapped"), swapped);
  press(el("clean"), !swapped);
  el("verdict").classList.toggle("warning", swapped);
  put("verdict", swapped
    ? t(`${matched} of ${cells.length} match  ·  ${mismatched} mismatches  ·  ${swaps} swap  ${pair}`, `${matched} 项一致 · ${mismatched} 项错位 · ${swaps} 对互换  ${pair}`)
    : t(`${matched} of ${cells.length} match  ·  No mismatches or swaps`, `${matched} 项全部一致 · 无错位或互换`));
  put("hint", t("Select a row to magnify its source label.", "点选任一行，放大查看论文原图中的数值。"));
  const columns = [t("Cell", "单元格"), paper === "loraplus" ? t("Task / rates", "任务 / 学习率") : t("Image / model", "图像 / 模型"),
    t("CSV", "CSV"), t("Slide", "幻灯片"), t("Check", "核对")];
  el("columns").innerHTML = columns.map(s => `<th scope="col">${s}</th>`).join("");
  el("cells").innerHTML = cells.map(cell => {
    const [task, setting] = labels(cell);
    const status = !cell.swap_with ? t("Match", "一致") : t("Swapped with", "互换自") + " " + cell.swap_with;
    return `<tr class="${!cell.swap_with ? "" : "wrong"}">
      <th scope="row"><button type="button" aria-label="${cell.cell} · ${task} · ${setting}">${cell.cell}</button></th>
      <td>${task}<small>${setting}</small></td>
      <td>${score(cell, "source_value")}<small>L${cell.source_line}</small></td>
      <td>${score(cell, "actual")}</td>
      <td><span aria-hidden="true">${!cell.swap_with ? "✓" : "↔ " + cell.swap_with}</span><span class="sr">${status}</span></td>
    </tr>`;
  }).join("");
  select(selected);
}

function render() {
  const d = cases[paper], lora = paper === "loraplus";
  document.documentElement.lang = t("en", "zh-CN");
  document.title = t("Tracing PowerPoint numbers", "幻灯片数值溯源") + " · Scholar Slides";
  for (const lang of ["zh", "en"]) el(lang).setAttribute("aria-current", String(lang === t("en", "zh")));
  el("title").innerHTML = t("How two scores <em>trade places</em>", "两个数值，<em>填反了</em>");
  put("lede", t("Each PowerPoint table uses eight numbers from a paper. We deliberately swapped two of them in one copy. Trace the scores back to the figure to see which belongs where.",
    "每张 PowerPoint 表格都取自论文原图。我们在副本里有意对调了八个数值中的两个。沿着表格回到原图，看看它们各自属于哪一行。"));
  el("papers").setAttribute("aria-label", t("Paper", "选择论文"));
  for (const b of el("papers").querySelectorAll("button")) {
    press(b, b.dataset.paper === paper);
    b.querySelector("small").textContent = b.dataset.paper === "loraplus" ? t("Test accuracy", "测试准确率") : t("Image Dice", "单图 Dice");
  }
  put("source-title", t(`Figure ${d.figure} · PDF p. ${d.page}`, `图 ${d.figure} · PDF 第 ${d.page} 页`));
  put("audit-title", t("Slide 2 · Native table", "第 2 页 · 原生表格"));
  put("full", t("Full size ↗", "查看原图 ↗"));
  const src = `${paper}/figures/fig${d.figure}.png`;
  el("original").href = el("full").href = src;
  el("chart").width = d.width;
  el("chart").height = d.height;
  el("chart").src = src;
  el("chart").alt = lora
    ? t("RoBERTa-base test accuracy heatmaps for four tasks. Open full figure.", "四项任务的 RoBERTa-base 测试准确率热力图，点击查看原图。")
    : t("Four segmentation examples with Dice scores printed in yellow. Open full figure.", "四组分割示例，黄色标注为 Dice 分数，点击查看原图。");
  put("caption", lora
    ? t("Each grid point shows RoBERTa-base test accuracy averaged over three seeds. Compare the maximum for near-equal learning rates (ηB/ηA from 1 to 1.25) with the maximum across the full grid.",
      "每个网格点表示 RoBERTa-base 在三个随机种子下的平均测试准确率。分别取学习率接近时（ηB/ηA 为 1 至 1.25）和整个网格中的最大值。")
    : t("The yellow labels give Dice scores for individual images. We manually transcribed the top two examples from the external validation set, lymph node CT and cervical MR.",
      "黄色标注是单张图像的 Dice 分数。这里手工抄录了外部验证集上排的两个示例，分别为淋巴结 CT 和宫颈 MR。"));
  put("scope", lora
    ? t("For tied maxima, the magnifier shows one location. The CSV lists all tied coordinates.", "若最大值并列，放大图只展示其中一处。CSV 列出了所有并列位置。")
    : t("The scores are printed directly in the image. Each describes one example and cannot establish a dataset average.", "分数直接印在图像上，每个数值只描述一张示例图，不能据此推算数据集平均表现。"));
  renderTable();
  put("files", d.name + t(" files", " 文件"));
  put("credits", t("Source & license", "论文与许可"));
  el("downloads").innerHTML = ["swapped", "clean"].map(v =>
    `<div><strong>${el(v).textContent}</strong>
      <a href="${paper}/${v}.pptx" download>PPTX ↓</a>
      <a href="${paper}/${v}.html">${t("HTML report", "HTML 报告")}</a>
      <a href="${paper}/${v}.json" download>JSON ↓</a></div>`
  ).join("") + `<div><a href="${paper}/source.csv" download>source.csv ↓</a>
    <a href="README.md">${t("Methods & credits", "复现步骤与出处")} · README</a></div>`;
  el("attribution").innerHTML = `<a href="${d.url}">${d.title} ↗</a><p>${d.citation}</p>
    ${t("Figure cropped and resized. Values transcribed for this example.", "原图经过裁剪与缩放，表中数值由图中转录。")}
    <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>`;
}

el("papers").addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button || button.dataset.paper === paper) return;
  paper = button.dataset.paper;
  selected = audits[paper].swapped.cells.findIndex(c => c.swap_with);
  render();
});
for (const variant of ["clean", "swapped"]) {
  el(variant).addEventListener("click", () => {
    swapped = variant === "swapped";
    renderTable();
  });
}
el("cells").addEventListener("click", event => {
  const row = event.target.closest("tr");
  if (row) select(row.sectionRowIndex);
});
window.addEventListener("hashchange", () => {
  zh = location.hash === "#zh";
  render();
});
render();
