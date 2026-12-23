const http = require("node:http");
const fs = require("node:fs");
const fsp = require("node:fs/promises");
const path = require("node:path");
const crypto = require("node:crypto");

const PORT = Number(process.env.PORT || 3000);
const ROOT = path.join(__dirname, "public");
const DATA_DIR = path.resolve(process.env.NEX_DATA_DIR || path.join(__dirname, "data"));
const FILES_DIR = path.join(DATA_DIR, "files");
const META_DIR = path.join(DATA_DIR, "metadata");
const MAX_FILE_BYTES = 25 * 1024 * 1024;
const MIME = {
  ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml"
};

const modules = [
  { id: "data", name: "NEX DATA", purpose: "Personal file storage", env: "NEX_DATA_URL" },
  { id: "server", name: "NEX SERVER", purpose: "Personal job execution", env: "NEX_SERVER_URL" },
  { id: "ai", name: "NEX AI", purpose: "Personal AI runtime", env: "NEX_AI_URL" },
  { id: "signal", name: "NEX SIGNAL", purpose: "NEXCHAT signaling", env: "NEX_SIGNAL_URL" },
  { id: "turn", name: "NEX TURN", purpose: "WebRTC media relay", env: "NEX_TURN_URL" }
];

function sendJson(res, status, payload) {
  res.writeHead(status, { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff" });
  res.end(JSON.stringify(payload));
}
function dataAuthorized(req) {
  const expected = process.env.NEX_DATA_TOKEN || "";
  const supplied = (req.headers.authorization || "").replace(/^Bearer\s+/i, "");
  if (!expected || !supplied) return false;
  const a = Buffer.from(expected), b = Buffer.from(supplied);
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}
function requireDataAuth(req, res) {
  if (!process.env.NEX_DATA_TOKEN) {
    sendJson(res, 503, { error: "NEX DATA is locked: configure NEX_DATA_TOKEN on the server." });
    return false;
  }
  if (!dataAuthorized(req)) {
    sendJson(res, 401, { error: "A valid NEX DATA access token is required." });
    return false;
  }
  return true;
}
function cleanName(value) {
  const base = path.basename(String(value || "upload.bin").replace(/[\\/\\0-\\x1f\\x7f]/g, "_")).trim();
  return (base || "upload.bin").slice(0, 180);
}
async function readBody(req) {
  const chunks = []; let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > MAX_FILE_BYTES) throw Object.assign(new Error("File exceeds 25 MB limit."), { status: 413 });
    chunks.push(chunk);
  }
  return Buffer.concat(chunks);
}
async function getMetadata(id) {
  if (!/^[a-f0-9-]{36}$/i.test(id)) return null;
  try { return JSON.parse(await fsp.readFile(path.join(META_DIR, id + ".json"), "utf8")); }
  catch { return null; }
}
async function handleData(req, res, url) {
  if (!requireDataAuth(req, res)) return;
  await fsp.mkdir(FILES_DIR, { recursive: true });
  await fsp.mkdir(META_DIR, { recursive: true });

  if (url.pathname === "/api/data/files" && req.method === "GET") {
    const names = await fsp.readdir(META_DIR);
    const files = [];
    for (const name of names.filter((item) => item.endsWith(".json"))) {
      try { files.push(JSON.parse(await fsp.readFile(path.join(META_DIR, name), "utf8"))); } catch {}
    }
    files.sort((a, b) => b.createdAt.localeCompare(a.createdAt));
    return sendJson(res, 200, { files, count: files.length, maxFileBytes: MAX_FILE_BYTES });
  }

  if (url.pathname === "/api/data/files" && req.method === "PUT") {
    let body;
    try { body = await readBody(req); }
    catch (error) { return sendJson(res, error.status || 400, { error: error.message }); }
    if (!body.length) return sendJson(res, 400, { error: "Empty files are not accepted." });
    const id = crypto.randomUUID();
    const fileName = cleanName(url.searchParams.get("name"));
    const meta = {
      id, name: fileName, size: body.length,
      contentType: String(req.headers["content-type"] || "application/octet-stream").slice(0, 120),
      createdAt: new Date().toISOString()
    };
    await fsp.writeFile(path.join(FILES_DIR, id + ".bin"), body, { flag: "wx" });
    await fsp.writeFile(path.join(META_DIR, id + ".json"), JSON.stringify(meta), { flag: "wx" });
    return sendJson(res, 201, { file: meta });
  }

  const match = url.pathname.match(/^\/api\/data\/files\/([a-f0-9-]{36})(\/download)?$/i);
  if (!match) return sendJson(res, 404, { error: "NEX DATA route not found." });
  const id = match[1], download = Boolean(match[2]);
  const meta = await getMetadata(id);
  if (!meta) return sendJson(res, 404, { error: "File not found." });
  const filePath = path.join(FILES_DIR, id + ".bin");

  if (req.method === "GET" && download) {
    let data;
    try { data = await fsp.readFile(filePath); } catch { return sendJson(res, 404, { error: "File data not found." }); }
    const safeName = meta.name.replace(/["\\r\\n]/g, "_");
    res.writeHead(200, {
      "content-type": meta.contentType || "application/octet-stream",
      "content-length": data.length,
      "content-disposition": `attachment; filename="${safeName}"`,
      "x-content-type-options": "nosniff",
      "cache-control": "no-store"
    });
    return res.end(data);
  }
  if (req.method === "DELETE" && !download) {
    await Promise.all([
      fsp.rm(filePath, { force: true }),
      fsp.rm(path.join(META_DIR, id + ".json"), { force: true })
    ]);
    return sendJson(res, 200, { deleted: true, id });
  }
  return sendJson(res, 405, { error: "Method not allowed." });
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://${req.headers.host || "localhost"}`);
  try {
    if (url.pathname === "/api/health" && req.method === "GET") {
      return sendJson(res, 200, { service: "NEXCLOUD", status: "online", version: "0.3.0", timestamp: new Date().toISOString() });
    }
    if (url.pathname === "/api/control/overview" && req.method === "GET") {
      const services = modules.map((module) => {
        const endpoint = process.env[module.env] || "";
        return { id: module.id, name: module.name, purpose: module.purpose, status: endpoint ? "configured" : "not_connected", endpointConfigured: Boolean(endpoint), configurationKey: module.env };
      });
      return sendJson(res, 200, { controller: "NEX CONTROL", status: "online", serviceCount: services.length, configuredCount: services.filter((item) => item.endpointConfigured).length, services });
    }
    if (url.pathname.startsWith("/api/data/")) return await handleData(req, res, url);
    if (req.method !== "GET" && req.method !== "HEAD") return sendJson(res, 405, { error: "Method not allowed." });

    let requested;
    try { requested = url.pathname === "/" ? "index.html" : decodeURIComponent(url.pathname).replace(/^\/+/, ""); }
    catch { res.writeHead(400); return res.end("Bad request"); }
    const file = path.resolve(ROOT, requested);
    if (!file.startsWith(ROOT + path.sep)) { res.writeHead(403); return res.end("Forbidden"); }
    fs.readFile(file, (error, data) => {
      if (error) { res.writeHead(404, { "content-type": "text/plain; charset=utf-8" }); return res.end("Not found"); }
      res.writeHead(200, { "content-type": MIME[path.extname(file)] || "application/octet-stream", "cache-control": "no-cache", "x-content-type-options": "nosniff" });
      res.end(req.method === "HEAD" ? undefined : data);
    });
  } catch (error) {
    console.error("NEXCLOUD request error:", error);
    if (!res.headersSent) sendJson(res, 500, { error: "Internal server error." });
    else res.end();
  }
});

server.listen(PORT, "0.0.0.0", () => console.log(`NEXCLOUD v0.3.0 listening on port ${PORT}`));
