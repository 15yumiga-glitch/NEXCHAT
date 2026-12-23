"use strict";

const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const { createAiService } = require("./ai-service");
const { createJobService } = require("./job-service");

const PORT = Number(process.env.PORT || 8787);
const REGION = normalizeRegion(process.env.NEXCLOUD_REGION);
const SERVICE_NAME = "NEXCLOUD";
const STARTED_AT = new Date().toISOString();
const PUBLIC_DIR = path.join(__dirname, "public");
const CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "base-uri 'none'",
  "object-src 'none'",
  "frame-ancestors 'none'",
  "form-action 'self'",
  "style-src 'self'",
  "script-src 'self' https://cdn.jsdelivr.net",
  "connect-src 'self' https://cgjpyezbfvwwhazcewgt.supabase.co wss://cgjpyezbfvwwhazcewgt.supabase.co",
  "img-src 'self' data:"
].join("; ");
const ASSETS = {
  "/app.js": { file: "app.js", type: "text/javascript; charset=utf-8" },
  "/styles.css": { file: "styles.css", type: "text/css; charset=utf-8" },
  "/drive.js": { file: "drive.js", type: "text/javascript; charset=utf-8" },
  "/ai.js": { file: "ai.js", type: "text/javascript; charset=utf-8" }
};

function normalizeRegion(value) {
  const candidate = String(value || "kr-seoul").trim().toLowerCase();
  return /^kr-[a-z0-9-]{2,30}$/.test(candidate) ? candidate : "kr-seoul";
}

function applySecurityHeaders(res) {
  res.setHeader("content-security-policy", CONTENT_SECURITY_POLICY);
  res.setHeader("x-content-type-options", "nosniff");
  res.setHeader("x-frame-options", "DENY");
  res.setHeader("referrer-policy", "no-referrer");
  res.setHeader("permissions-policy", "camera=(), microphone=(), geolocation=()");
}

function sendJson(res, status, body) {
  res.writeHead(status, {
    "content-type": "application/json; charset=utf-8",
    "cache-control": "no-store"
  });
  res.end(JSON.stringify(body));
}

function serviceInventory(env = process.env, aiStatus = null, jobStatus = null) {
  const turnConfigured = Boolean(env.TURN_URLS && env.TURN_SHARED_SECRET);
  const storageConfigured = Boolean(env.SUPABASE_URL && env.SUPABASE_ANON_KEY);

  const services = [
    {
      id: "controlPlane",
      name: "NEX Control Plane",
      state: "available",
      detail: "This API process is responding."
    },
    {
      id: "turnRelay",
      name: "NEX TURN",
      state: turnConfigured ? "configured-not-verified" : "not-configured",
      detail: turnConfigured
        ? "TURN settings exist; relay connectivity has not been tested."
        : "A public UDP/TCP relay host and server-side credentials are not configured."
    },
    {
      id: "storage",
      name: "NEX DATA",
      state: storageConfigured ? "configured-not-verified" : "not-configured",
      detail: storageConfigured
        ? "Supabase connection settings exist; database connectivity has not been tested."
        : "Persistent cloud storage is not configured for this service."
    }
  ];
  if (jobStatus) services.push(jobStatus);
  if (aiStatus) services.push(aiStatus);
  return services;
}

function readJsonBody(req, limit = 80 * 1024) {
  return new Promise((resolve, reject) => {
    let size = 0;
    let failed = false;
    const chunks = [];
    req.on("data", chunk => {
      size += chunk.length;
      if (size > limit) {
        failed = true;
        chunks.length = 0;
        reject(Object.assign(new Error("요청 크기가 너무 큽니다."), { status: 413, code: "BODY_TOO_LARGE" }));
        req.resume();
        return;
      }
      chunks.push(chunk);
    });
    req.on("end", () => {
      if (failed) return;
      if (!chunks.length) return reject(Object.assign(new Error("요청 본문이 비어 있습니다."), { status: 400, code: "EMPTY_BODY" }));
      try { resolve(JSON.parse(Buffer.concat(chunks).toString("utf8"))); }
      catch { reject(Object.assign(new Error("JSON 형식이 올바르지 않습니다."), { status: 400, code: "INVALID_JSON" })); }
    });
    req.on("error", error => { if (!failed) reject(error); });
  });
}

function createServer(options = {}) {
  const region = normalizeRegion(options.region || REGION);
  const startedAt = options.startedAt || STARTED_AT;
  const env = options.env || process.env;
  const aiService = options.aiService || createAiService({ env, fetchImpl: options.fetchImpl });
  const jobService = options.jobService || createJobService({ env, fetchImpl: options.fetchImpl });

  return http.createServer((req, res) => {
    applySecurityHeaders(res);
    const url = new URL(req.url || "/", "http://localhost");

    if (req.method === "GET" && url.pathname === "/") {
      const file = path.join(PUBLIC_DIR, "index.html");
      if (!fs.existsSync(file)) return sendJson(res, 503, { error: "DASHBOARD_NOT_BUILT" });
      res.writeHead(200, {
        "content-type": "text/html; charset=utf-8",
        "cache-control": "no-store"
      });
      return fs.createReadStream(file).pipe(res);
    }

    if (req.method === "GET" && Object.hasOwn(ASSETS, url.pathname)) {
      const asset = ASSETS[url.pathname];
      const file = path.join(PUBLIC_DIR, asset.file);
      if (!fs.existsSync(file)) return sendJson(res, 404, { error: "ASSET_NOT_FOUND" });
      res.writeHead(200, {
        "content-type": asset.type,
        "cache-control": "public, max-age=300"
      });
      return fs.createReadStream(file).pipe(res);
    }

    if (req.method === "GET" && url.pathname === "/health") {
      return sendJson(res, 200, {
        ok: true,
        service: SERVICE_NAME,
        region,
        status: "control-plane-online",
        startedAt
      });
    }

    if (req.method === "GET" && url.pathname === "/ready") {
      return sendJson(res, 200, {
        ready: true,
        service: SERVICE_NAME,
        note: "The control-plane process is ready; this does not certify dependent services."
      });
    }

    if (req.method === "GET" && url.pathname === "/v1/region") {
      return sendJson(res, 200, {
        id: region,
        country: "KR",
        name: "South Korea",
        status: "development",
        note: "A region label does not mean physical infrastructure has been provisioned."
      });
    }

    if (req.method === "POST" && url.pathname === "/v1/jobs") {
      readJsonBody(req, 8 * 1024).then(body => jobService.enqueue({
        authorization: req.headers.authorization || "",
        kind: body?.kind,
        payload: body?.payload
      })).then(result => sendJson(res, 202, result)).catch(error => {
        if (!res.headersSent && !res.destroyed) sendJson(res, error.status || 502, {
          error: error.code || "JOB_ENQUEUE_FAILED",
          message: error.message || "NEX SERVER 작업을 등록하지 못했습니다."
        });
      });
      return;
    }

    if (req.method === "GET" && url.pathname === "/v1/ai/status") {
      return sendJson(res, 200, aiService.status());
    }

    if (req.method === "POST" && url.pathname === "/v1/ai/chat") {
      readJsonBody(req).then(body => aiService.chat({
        authorization: req.headers.authorization || "",
        mode: body?.mode,
        messages: body?.messages
      })).then(result => sendJson(res, 200, result)).catch(error => {
        if (!res.headersSent && !res.destroyed) sendJson(res, error.status || 502, {
          error: error.code || "AI_REQUEST_FAILED",
          message: error.message || "NEX AI 요청을 처리하지 못했습니다."
        });
      });
      return;
    }

    if (req.method === "GET" && url.pathname === "/v1/status") {
      return sendJson(res, 200, {
        service: SERVICE_NAME,
        environment: "development",
        region: {
          id: region,
          country: "KR",
          name: "South Korea"
        },
        services: serviceInventory(env, aiService.status(), jobService.status()),
        checkedAt: new Date().toISOString()
      });
    }

    if (req.method !== "GET") {
      res.setHeader("allow", "GET, POST");
      return sendJson(res, 405, {
        error: "METHOD_NOT_ALLOWED",
        message: "This endpoint only accepts GET requests."
      });
    }

    return sendJson(res, 404, {
      error: "NOT_FOUND",
      message: "NEXCLOUD endpoint not found."
    });
  });
}

if (require.main === module) {
  const server = createServer();
  server.listen(PORT, "0.0.0.0", () => {
    console.log(`${SERVICE_NAME} control plane listening on :${PORT} (${REGION})`);
  });

  function shutdown() {
    server.close(() => process.exit(0));
    setTimeout(() => process.exit(1), 10000).unref();
  }

  process.on("SIGTERM", shutdown);
  process.on("SIGINT", shutdown);
}

module.exports = { createServer, serviceInventory, normalizeRegion, applySecurityHeaders, readJsonBody };
