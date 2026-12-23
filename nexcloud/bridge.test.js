"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { getNexcloudStatus, parseControlPlaneUrl } = require("./bridge");

function response(body, ok = true) {
  return { ok, json: async () => body };
}

function fakeFetch(routes) {
  const calls = [];
  const fetchImpl = async (url, options) => {
    calls.push({ url, options });
    if (!Object.hasOwn(routes, url)) throw new Error("Unexpected URL");
    return routes[url];
  };
  fetchImpl.calls = calls;
  return fetchImpl;
}

const origin = "https://nexcloud-example.onrender.com";
const health = { ok: true, service: "NEXCLOUD", region: "kr-seoul" };
const status = {
  service: "NEXCLOUD",
  environment: "development",
  services: [
    { id: "controlPlane", name: "NEX Control Plane", state: "available", detail: "Responding." },
    { id: "turnRelay", name: "NEX TURN", state: "not-configured", detail: "Not configured." }
  ]
};
const region = { id: "kr-seoul", country: "KR", name: "South Korea" };

test("unconfigured bridge stays disabled without making network requests", async () => {
  const result = await getNexcloudStatus({ baseUrl: "", fetchImpl: async () => { throw new Error("must not fetch"); } });
  assert.equal(result.configured, false);
  assert.equal(result.connected, false);
  assert.equal(result.region.id, "kr-seoul");
});

test("accepts public HTTPS and local development URLs only", () => {
  assert.equal(parseControlPlaneUrl(origin + "/"), origin);
  assert.equal(parseControlPlaneUrl("http://localhost:8787"), "http://localhost:8787");
  for (const value of [
    "http://example.com",
    "https://user:pass@example.com",
    "https://example.com/path",
    "https://example.com/?token=x",
    "https://127.0.0.1",
    "https://[::1]",
    "https://[fd00::1]",
    "https://169.254.169.254",
    "https://service.internal"
  ]) {
    assert.throws(() => parseControlPlaneUrl(value));
  }
});

test("connects to the three fixed read-only endpoints and sanitizes the result", async () => {
  const fetchImpl = fakeFetch({
    [origin + "/health"]: response(health),
    [origin + "/v1/status"]: response(status),
    [origin + "/v1/region"]: response(region)
  });
  const result = await getNexcloudStatus({ baseUrl: origin, fetchImpl });
  assert.equal(result.configured, true);
  assert.equal(result.connected, true);
  assert.equal(result.region.id, "kr-seoul");
  assert.equal(result.services.length, 2);
  assert.equal(fetchImpl.calls.length, 3);
  assert.ok(fetchImpl.calls.every(call => call.options.method === "GET"));
  assert.ok(fetchImpl.calls.every(call => call.options.redirect === "error"));
});

test("does not report connected when the control plane is unavailable", async () => {
  const fetchImpl = async () => response({ error: "unavailable" }, false);
  const result = await getNexcloudStatus({ baseUrl: origin, fetchImpl });
  assert.equal(result.configured, true);
  assert.equal(result.connected, false);
  assert.match(result.message, /연결할 수 없습니다/);
});

test("rejects unexpected service identity or malformed region metadata", async () => {
  const wrongServiceFetch = fakeFetch({
    [origin + "/health"]: response({ ok: true, service: "OTHER" }),
    [origin + "/v1/status"]: response(status),
    [origin + "/v1/region"]: response(region)
  });
  const wrongService = await getNexcloudStatus({ baseUrl: origin, fetchImpl: wrongServiceFetch });
  assert.equal(wrongService.connected, false);

  const wrongRegionFetch = fakeFetch({
    [origin + "/health"]: response(health),
    [origin + "/v1/status"]: response(status),
    [origin + "/v1/region"]: response({ id: "us-east", country: "US", name: "Elsewhere" })
  });
  const wrongRegion = await getNexcloudStatus({ baseUrl: origin, fetchImpl: wrongRegionFetch });
  assert.equal(wrongRegion.connected, false);
});

test("never returns upstream exception details", async () => {
  const result = await getNexcloudStatus({
    baseUrl: origin,
    fetchImpl: async () => { throw new Error("private host response with secret"); }
  });
  assert.equal(result.connected, false);
  assert.equal(JSON.stringify(result).includes("secret"), false);
});

test("NEXCHAT settings inline script remains valid JavaScript", async () => {
  const fs = require("node:fs");
  const path = require("node:path");
  const vm = require("node:vm");
  const html = fs.readFileSync(path.join(__dirname, "../public/index.html"), "utf8");
  const scripts = [...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)];
  const appScript = scripts.find(match => match[1].includes("openNexcloudStatus"));
  assert.ok(appScript, "NEXCLOUD settings script should exist");
  assert.doesNotThrow(() => new vm.Script(appScript[1]));
});

test("mounted NEXCLOUD control plane works through the NEXCHAT same-origin prefix", async () => {
  const http = require("node:http");
  const { createServer } = require("./control-plane/server");
  const controlPlane = createServer({ region: "kr-seoul", env: {} });
  const host = http.createServer((req, res) => {
    if (!req.url.startsWith("/nexcloud")) {
      res.writeHead(404).end();
      return;
    }
    req.url = req.url.slice("/nexcloud".length) || "/";
    controlPlane.emit("request", req, res);
  });
  await new Promise((resolve, reject) => {
    host.once("error", reject);
    host.listen(0, "127.0.0.1", resolve);
  });
  try {
    const address = host.address();
    const result = await getNexcloudStatus({
      baseUrl: `http://127.0.0.1:${address.port}/nexcloud`
    });
    assert.equal(result.configured, true);
    assert.equal(result.connected, true);
    assert.equal(result.region.id, "kr-seoul");
    assert.equal(result.services.find(item => item.id === "turnRelay").state, "not-configured");
  } finally {
    await new Promise(resolve => host.close(resolve));
  }
});
