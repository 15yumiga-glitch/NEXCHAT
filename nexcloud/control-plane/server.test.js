"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { createServer } = require("./server");

async function withServer(run) {
  const server = createServer({ region: "kr-test", startedAt: "2026-01-01T00:00:00.000Z" });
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

test("region endpoint does not claim unprovisioned services are online", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/v1/region`);
    const body = await response.json();
    assert.equal(response.status, 200);
    assert.equal(body.country, "KR");
    assert.equal(body.services.controlPlane, "available");
    assert.equal(body.services.turnRelay, "not-provisioned");
    assert.equal(body.services.storage, "not-configured");
  });
});

test("unknown routes return a JSON 404", async () => {
  await withServer(async base => {
    const response = await fetch(`${base}/missing`);
    const body = await response.json();
    assert.equal(response.status, 404);
    assert.equal(body.error, "NOT_FOUND");
  });
});
