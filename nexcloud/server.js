const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");

const PORT = Number(process.env.PORT || 3000);
const ROOT = path.join(__dirname, "public");
const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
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
  res.writeHead(status, {
    "content-type": "application/json; charset=utf-8",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff"
  });
  res.end(JSON.stringify(payload, null, 2));
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, `http://${req.headers.host || "localhost"}`);

  if (req.method === "GET" && url.pathname === "/api/health") {
    return sendJson(res, 200, {
      service: "NEXCLOUD",
      status: "online",
      version: "0.2.0",
      timestamp: new Date().toISOString()
    });
  }

  if (req.method === "GET" && url.pathname === "/api/control/overview") {
    const services = modules.map((module) => {
      const endpoint = process.env[module.env] || "";
      return {
        id: module.id,
        name: module.name,
        purpose: module.purpose,
        status: endpoint ? "configured" : "not_connected",
        endpointConfigured: Boolean(endpoint),
        configurationKey: module.env
      };
    });
    return sendJson(res, 200, {
      controller: "NEX CONTROL",
      status: "online",
      serviceCount: services.length,
      configuredCount: services.filter((item) => item.endpointConfigured).length,
      services
    });
  }

  if (req.method !== "GET" && req.method !== "HEAD") {
    return sendJson(res, 405, { error: "Method not allowed" });
  }

  let requested;
  try {
    requested = url.pathname === "/" ? "index.html" : decodeURIComponent(url.pathname).replace(/^\/+/, "");
  } catch {
    res.writeHead(400); return res.end("Bad request");
  }

  const file = path.resolve(ROOT, requested);
  if (!file.startsWith(ROOT + path.sep)) {
    res.writeHead(403); return res.end("Forbidden");
  }

  fs.readFile(file, (error, data) => {
    if (error) {
      res.writeHead(404, { "content-type": "text/plain; charset=utf-8" });
      return res.end("Not found");
    }
    res.writeHead(200, {
      "content-type": MIME[path.extname(file)] || "application/octet-stream",
      "cache-control": "no-cache",
      "x-content-type-options": "nosniff"
    });
    res.end(req.method === "HEAD" ? undefined : data);
  });
});

server.listen(PORT, "0.0.0.0", () => {
  console.log(`NEXCLOUD v0.2.0 listening on port ${PORT}`);
});
