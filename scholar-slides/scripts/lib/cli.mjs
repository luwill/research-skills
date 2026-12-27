import fs from "node:fs";
import { pathToFileURL } from "node:url";

// Node resolves the entry module through symlinks (/var -> /private/var on
// macOS) and percent-encodes the URL. argv[1] can retain the original path.
export function isMain(meta) {
  if (typeof meta.main === "boolean") return meta.main;
  const entry = process.argv[1];
  if (!entry || !fs.existsSync(entry)) return false;
  return meta.url === pathToFileURL(entry).href || meta.url === pathToFileURL(fs.realpathSync(entry)).href;
}
