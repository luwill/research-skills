// Give an offline deck and its fonts one loopback origin. Playwright fulfills
// every request from the package, without opening a port or using the network.
import fs from "node:fs/promises";
import path from "node:path";

const origin = "http://127.0.0.1";

export async function openLocalPage(page, htmlPath, markup) {
  const root = await fs.realpath(path.dirname(htmlPath));
  const entry = new URL("/" + encodeURIComponent(path.basename(htmlPath)), origin);
  await page.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (markup !== undefined && url.pathname === entry.pathname) {
      return route.fulfill({ body: markup, contentType: "text/html; charset=utf-8" });
    }
    try {
      const file = await fs.realpath(path.join(root, decodeURIComponent(url.pathname)));
      if (!file.startsWith(root + path.sep) || !(await fs.stat(file)).isFile()) {
        return route.abort();
      }
      return route.fulfill({ path: file });
    } catch {
      return route.fulfill({ status: 404, body: "Missing local asset" });
    }
  });
  await page.goto(entry.href, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
}
