// Minimal static file server for local use and tests: node scripts/serve.mjs [port]
// Applies the same headers as public/_headers so the Content-Security-Policy is exercised locally.
import http from "node:http";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "public");
const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml", ".json": "application/json", ".txt": "text/plain; charset=utf-8",
};

async function loadHeaders() {
  const text = await readFile(path.join(root, "_headers"), "utf8");
  const headers = {};
  for (const line of text.split("\n").slice(1)) {
    const m = line.match(/^\s+([A-Za-z-]+):\s*(.+)$/);
    if (m) headers[m[1]] = m[2];
  }
  return headers;
}

/** Start the server; resolves with { server, port, url }. Pass port 0 for a random free port. */
export async function startServer(port = 0) {
  const extra = await loadHeaders();
  const server = http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url, "http://localhost");
      let rel = decodeURIComponent(url.pathname);
      if (rel.endsWith("/")) rel += "index.html";
      const file = path.resolve(root, "." + rel);
      if (file !== root && !file.startsWith(root + path.sep)) throw Object.assign(new Error("forbidden"), { code: "EACCES" });
      if (path.basename(file) === "_headers") throw Object.assign(new Error("hidden"), { code: "ENOENT" });
      const body = await readFile(file);
      res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] || "application/octet-stream", ...extra });
      res.end(body);
    } catch (err) {
      res.writeHead(err.code === "EACCES" ? 403 : 404, { "Content-Type": "text/plain" });
      res.end(err.code === "EACCES" ? "Forbidden" : "Not found");
    }
  });
  await new Promise((resolve) => server.listen(port, "127.0.0.1", resolve));
  const actual = server.address().port;
  return { server, port: actual, url: "http://127.0.0.1:" + actual };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const { url } = await startServer(Number(process.argv[2]) || 8080);
  console.log("Serving " + root + " at " + url);
}
