// Serves a fixture as if it were the Reporter app, so the browser tests can
// run without the real app. A broken fixture holds only the files it changes;
// every other file comes from fixtures/good.
//
//   node fixtures/serve.mjs fixtures/broken-a11y 4173
//   REPORTER_URL=http://localhost:4173 pnpm test
import { createServer } from "node:http";
import { existsSync, readFileSync, statSync } from "node:fs";
import { extname, join, resolve } from "node:path";

const [dir = "fixtures/good", port = "4173"] = process.argv.slice(2);
const roots = [resolve(dir), resolve(import.meta.dirname, "good")];
const types = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript",
  ".json": "application/json",
  ".webmanifest": "application/manifest+json",
};

createServer((req, res) => {
  const path = new URL(req.url, "http://localhost").pathname;
  // Fake report API: answers like the backend would, never stores anything.
  if (path.startsWith("/v1/api/")) {
    res.writeHead(req.method === "POST" ? 202 : 200, { "Content-Type": "application/json" });
    return res.end(req.method === "POST" ? '{"status":"queued"}' : '{"items":[]}');
  }
  const name = path === "/" || path === "/report" ? "report.html" : path.slice(1);
  const file = name.includes("..")
    ? undefined
    : roots.map((root) => join(root, name)).find((f) => existsSync(f) && statSync(f).isFile());
  if (!file) {
    res.writeHead(404, { "Content-Type": "text/plain" });
    return res.end("not found");
  }
  res.writeHead(200, { "Content-Type": types[extname(file)] ?? "application/octet-stream" });
  res.end(readFileSync(file));
}).listen(Number(port), () => console.log(`serving ${dir} on http://localhost:${port}`));
