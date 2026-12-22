"use strict";

const http = require("node:http");

const PORT = Number(process.env.PORT || 8787);
const REGION = process.env.NEXCLOUD_REGION || "kr-seoul";
const SERVICE_NAME = "NEXCLOUD";
const STARTED_AT = new Date().toISOString();

function sendJson(res, status, body) {
  res.writeHead(status, {
    "content-type": "application/json; charset=utf-8",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff"
  });
  res.end(JSON.stringify(body));
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url || "/", "http://localhost");

  if (req.method === "GET" && url.pathname === "/health") {
    return sendJson(res, 200, {
      ok: true,
      service: SERVICE_NAME,
      region: REGION,
      status: "control-plane-online",
      startedAt: STARTED_AT
    });
  }

  if (req.method === "GET" && url.pathname === "/v1/region") {
    return sendJson(res, 200, {
      id: REGION,
      country: "KR",
      name: "South Korea",
      services: {
        controlPlane: "available",
        turnRelay: "not-provisioned",
        storage: "not-configured"
      },
      note: "A region label does not mean physical infrastructure has been provisioned."
    });
  }

  return sendJson(res, 404, {
    error: "NOT_FOUND",
    message: "NEXCLOUD endpoint not found."
  });
});

server.listen(PORT, "0.0.0.0", () => {
  console.log(`${SERVICE_NAME} control plane listening on :${PORT} (${REGION})`);
});

function shutdown() {
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 10000).unref();
}

process.on("SIGTERM", shutdown);
process.on("SIGINT", shutdown);
