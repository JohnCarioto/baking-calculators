// A tiny Chrome DevTools Protocol client (no dependencies) for the end-to-end tests.
import { spawn, spawnSync } from "node:child_process";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

export function findChrome() {
  const candidates = [process.env.CHROME_BIN, "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"].filter(Boolean);
  return candidates.find((c) => spawnSync(c, ["--version"], { stdio: "ignore" }).status === 0);
}

export async function launchBrowser(chromePath) {
  const profile = await mkdtemp(path.join(tmpdir(), "bakecalc-chrome-"));
  const args = [
    "--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + profile, "--no-first-run", "--disable-gpu",
    "--no-default-browser-check", "--disable-extensions", "--window-size=1200,900",
    ...(process.env.CHROME_NO_SANDBOX ? ["--no-sandbox"] : []), "about:blank",
  ];
  const proc = spawn(chromePath, args, { stdio: ["ignore", "ignore", "pipe"] });
  const endpoint = await new Promise((resolve, reject) => {
    let buf = "";
    const timer = setTimeout(() => reject(new Error("Chrome did not start: " + buf.slice(-300))), 20000);
    proc.stderr.on("data", (d) => {
      buf += d;
      const m = buf.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) { clearTimeout(timer); resolve(m[1]); }
    });
    proc.on("exit", () => reject(new Error("Chrome exited early: " + buf.slice(-300))));
  });
  const port = new URL(endpoint).port;
  return {
    port,
    async close() {
      proc.kill("SIGKILL");
      await rm(profile, { recursive: true, force: true }).catch(() => {});
    },
  };
}

/** Open a new tab on url; returns helpers to evaluate code and read logged problems. */
export async function openPage(browser, url) {
  const res = await fetch("http://127.0.0.1:" + browser.port + "/json/new?about:blank", { method: "PUT" });
  const target = await res.json();
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let id = 0;
  const pending = new Map();
  const problems = [];
  let loaded;
  const loadedPromise = new Promise((r) => { loaded = r; });
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? reject(new Error(msg.error.message)) : resolve(msg.result);
    } else if (msg.method === "Runtime.exceptionThrown") {
      problems.push("exception: " + (msg.params.exceptionDetails.exception?.description || msg.params.exceptionDetails.text));
    } else if (msg.method === "Runtime.consoleAPICalled" && ["error", "assert"].includes(msg.params.type)) {
      problems.push("console." + msg.params.type + ": " + msg.params.args.map((a) => a.value ?? a.description).join(" "));
    } else if (msg.method === "Log.entryAdded" && ["error", "warning"].includes(msg.params.entry.level)
      && !/cannot be parsed, or is out of range/.test(msg.params.entry.text)) { // raised when a test types junk into a number input
      problems.push("log " + msg.params.entry.level + ": " + msg.params.entry.text + " " + (msg.params.entry.url || ""));
    } else if (msg.method === "Page.loadEventFired") loaded();
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const n = ++id;
    pending.set(n, { resolve, reject });
    ws.send(JSON.stringify({ id: n, method, params }));
  });
  await Promise.all([send("Page.enable"), send("Runtime.enable"), send("Log.enable")]);
  await send("Page.navigate", { url });
  await loadedPromise;
  await new Promise((r) => setTimeout(r, 150)); // let module scripts finish their first render
  return {
    problems,
    /** Evaluate an expression in the page and return its (JSON-able) value. */
    async eval(expression) {
      const r = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
      if (r.exceptionDetails) throw new Error("page eval failed: " + (r.exceptionDetails.exception?.description || r.exceptionDetails.text));
      return r.result.value;
    },
    async settle() { await new Promise((r) => setTimeout(r, 60)); },
    async close() { ws.close(); await fetch("http://127.0.0.1:" + browser.port + "/json/close/" + target.id).catch(() => {}); },
  };
}
