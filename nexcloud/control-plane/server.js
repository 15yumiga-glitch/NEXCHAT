"use strict";

const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");

const PORT = Number(process.env.PORT || 8787);
const REGION = process.env.NEXCLOUD_REGION || "kr-seoul";
const SERVICE_NAME = "NEXCLOUD";
const STARTED_AT = new Date().toISOString();
const DASHBOARD_PATH = path.join(__dirname, "public", "index.html");

function sendJson(res, status, body) {
  res.writeHead(status, {
    "content-type": "application/json; charset=utf-8",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer"
  });
  res.end(JSON.stringify(body));
}

function serviceInventory(env = process.env) {
  const turnConfigured = Boolean(env.TURN_URLS && env.TURN_SHARED_SECRET);
  const storageConfigured = Boolean(env.SUPABASE_URL && env.SUPABASE_ANON_KEY);

  return [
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
}

function createServer(options = {}) {
  const region = options.region || REGION;
  const startedAt = options.startedAt || STARTED_AT;
  const env = options.env || process.env;
  const inventory = () => serviceInventory(env);

  return http.createServer((req, res) => {
    const url = new URL(req.url || "/", "http://localhost");

    if (req.method === "GET" && url.pathname === "/") {
      if (!fs.existsSync(DASHBOARD_PATH)) {
        return sendJson(res, 503, { error: "DASHBOARD_NOT_BUILT" });
      }
      res.writeHead(200, {
        "content-type": "text/html; charset=utf-8",
        "cache-control": "no-store",
        "x-content-type-options": "nosniff",
        "referrer-policy": "no-referrer",
        "content-security-policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'"
      });
      return fs.createReadStream(DASHBOARD_PATH).pipe(res);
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

    if (req.method === "GET" && url.pathname === "/v1/status") {
      return sendJson(res, 200, {
        service: SERVICE_NAME,
        environment: "development",
        region: {
          id: region,
          country: "KR",
          name: "South Korea"
        },
        services: inventory(),
        checkedAt: new Date().toISOString()
      });
    }

    if (req.method !== "GET") {
      res.setHeader("allow", "GET");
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

module.exports = { createServer, serviceInventory };
