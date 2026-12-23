"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { createServer, serviceInventory, normalizeRegion } = require("./server");

async function withServer(run, options = {}) {
  const server = createServer({
    region: "kr-test",
    startedAt: "2026-01-01T00:00:00.000Z",
    env: options.env || {},
    jobService: options.jobService
  });
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  const address = server.address();
  try {
    await run(`http://127.0.0.1:${address.port}`);
  } finally {
    await new Promise((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
  }
}

test("health endpoint reports control-plane status", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/health`);
    const body = await response.json();
    assert.equal(response.status, 200);
    assert.equal(body.ok, true);
    assert.equal(body.service, "NEXCLOUD");
    assert.equal(body.region, "kr-test");
    assert.equal(body.status, "control-plane-online");
  });
});

test("ready endpoint describes process readiness only", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/ready`);
    const body = await response.json();
    assert.equal(response.status, 200);
    assert.equal(body.ready, true);
    assert.match(body.note, /does not certify dependent services/);
  });
});

test("region endpoint identifies the intended country and development status", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/v1/region`);
    const body = await response.json();
    assert.equal(response.status, 200);
    assert.equal(body.country, "KR");
    assert.equal(body.status, "development");
  });
});

test("status endpoint lists unconfigured dependencies honestly", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/v1/status`);
    const body = await response.json();
    assert.equal(response.status, 200);
    assert.equal(body.environment, "development");
    assert.equal(body.region.id, "kr-test");
    assert.equal(body.services.find(item => item.id === "controlPlane").state, "available");
    assert.equal(body.services.find(item => item.id === "turnRelay").state, "not-configured");
    assert.equal(body.services.find(item => item.id === "storage").state, "not-configured");
    assert.equal(body.services.find(item => item.id === "compute").state, "not-configured");
  });
});

test("configured dependencies are never reported as verified", () => {
  const services = serviceInventory({
    TURN_URLS: "turn:example.invalid:3478",
    TURN_SHARED_SECRET: "test-only",
    SUPABASE_URL: "https://example.supabase.co",
    SUPABASE_ANON_KEY: "test-only"
  });
  assert.equal(services.find(item => item.id === "turnRelay").state, "configured-not-verified");
  assert.equal(services.find(item => item.id === "storage").state, "configured-not-verified");
});

test("status response never includes secret values", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/v1/status`);
    const raw = await response.text();
    assert.equal(raw.includes("test-secret"), false);
  }, { env: { TURN_URLS: "turn:example.invalid", TURN_SHARED_SECRET: "test-secret" } });
});

test("unknown routes return a JSON 404", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/missing`);
    const body = await response.json();
    assert.equal(response.status, 404);
    assert.equal(body.error, "NOT_FOUND");
  });
});

test("non-GET methods are rejected", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/v1/status`, { method: "POST" });
    const body = await response.json();
    assert.equal(response.status, 405);
    assert.equal(response.headers.get("allow"), "GET, POST");
    assert.equal(body.error, "METHOD_NOT_ALLOWED");
  });
});

test("dashboard serves HTML with a restrictive content security policy", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/`);
    const html = await response.text();
    assert.equal(response.status, 200);
    assert.match(response.headers.get("content-type"), /text\/html/);
    const csp = response.headers.get("content-security-policy");
    assert.match(csp, /frame-ancestors 'none'/);
    assert.match(csp, /base-uri 'none'/);
    assert.match(csp, /object-src 'none'/);
    assert.match(csp, /form-action 'self'/);
    assert.ok(csp.includes("script-src 'self' https://cdn.jsdelivr.net"));
    assert.ok(csp.includes("connect-src 'self' https://cgjpyezbfvwwhazcewgt.supabase.co wss://cgjpyezbfvwwhazcewgt.supabase.co"));
    assert.equal(csp.includes("connect-src *"), false);
    assert.match(html, /NEXCLOUD Console/);
    assert.match(html, /src="app.js"/);
    assert.match(html, /src="drive.js"/);
    assert.match(html, /src="ai.js"/);
    assert.match(html, /NEX AI/);
    assert.match(html, /AI CODER/);
    assert.match(html, /supabase-js@2.120.1/);
    assert.match(html, /href="styles.css"/);
    assert.match(html, /시스템 요약/);
    assert.match(html, /서비스 상태/);
    assert.match(html, /리전 정보/);
  });
});

test("security headers are present on API, static assets, and error responses", async () => {
  await withServer(async base => {
    for (const route of ["/health", "/app.js", "/missing"]) {
      const response = await fetch(`${base}${route}`);
      assert.match(response.headers.get("content-security-policy"), /default-src 'self'/);
      assert.equal(response.headers.get("x-content-type-options"), "nosniff");
      assert.equal(response.headers.get("x-frame-options"), "DENY");
      assert.equal(response.headers.get("referrer-policy"), "no-referrer");
      assert.equal(response.headers.get("permissions-policy"), "camera=(), microphone=(), geolocation=()");
    }
  });
});

test("dashboard assets are served only from the explicit allowlist", async () => {
  await withServer(async base => {
    const script = await fetch(`${base}/app.js`);
    const style = await fetch(`${base}/styles.css`);
    const drive = await fetch(`${base}/drive.js`);
    const ai = await fetch(`${base}/ai.js`);
    const traversal = await fetch(`${base}/../server.js`);
    assert.equal(script.status, 200);
    assert.match(script.headers.get("content-type"), /javascript/);
    assert.equal(style.status, 200);
    assert.equal(drive.status, 200);
    assert.equal(ai.status, 200);
    assert.match(ai.headers.get("content-type"), /javascript/);
    assert.match(drive.headers.get("content-type"), /javascript/);
    assert.match(style.headers.get("content-type"), /text\/css/);
    assert.equal(traversal.status, 404);
  });
});

test("region identifiers are restricted to the Korea namespace", () => {
  assert.equal(normalizeRegion("kr-seoul"), "kr-seoul");
  assert.equal(normalizeRegion("KR-BUSAN"), "kr-busan");
  assert.equal(normalizeRegion("us-west"), "kr-seoul");
  assert.equal(normalizeRegion("../private"), "kr-seoul");
});

test("dashboard refreshes status periodically only while visible", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/app.js`);
    const script = await response.text();
    assert.equal(response.status, 200);
    assert.match(script, /setInterval/);
    assert.match(script, /30000/);
    assert.match(script, /document\.visibilityState === "visible"/);
    assert.match(script, /replaceChildren/);
  });
});


test("NEX AI status endpoint exposes readiness without secrets", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/v1/ai/status`);
    const body = await response.json();
    assert.equal(response.status, 200);
    assert.equal(body.id, "nexAi");
    assert.equal(body.available, false);
    assert.equal(body.state, "not-configured");
    assert.equal(JSON.stringify(body).includes("server-secret"), false);
  }, { env: { NEXAI_API_KEY: "server-secret" } });
});

test("NEX AI chat route rejects unconfigured requests without contacting a provider", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/v1/ai/chat`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ messages: [{ role: "user", content: "Hello" }] })
    });
    const body = await response.json();
    assert.equal(response.status, 503);
    assert.equal(body.error, "NEXAI_NOT_CONFIGURED");
    assert.equal(body.message.includes("secret"), false);
  });
});


test("NEX SERVER job endpoint delegates authenticated enqueue and returns 202", async () => {
  const jobService = {
    status: () => ({ id: "compute", name: "NEX SERVER", state: "configured-not-verified", detail: "test" }),
    enqueue: async input => {
      assert.equal(input.authorization, "Bearer test-token");
      assert.equal(input.kind, "health_check");
      return { id: "12345678-1234-4234-8234-123456789abc", kind: "health_check", status: "queued" };
    }
  };
  await withServer(async base => {
    const response = await fetch(base + "/v1/jobs", {
      method: "POST",
      headers: { "content-type": "application/json", authorization: "Bearer test-token" },
      body: JSON.stringify({ kind: "health_check" })
    });
    const body = await response.json();
    assert.equal(response.status, 202);
    assert.equal(body.status, "queued");
  }, { jobService });
});
