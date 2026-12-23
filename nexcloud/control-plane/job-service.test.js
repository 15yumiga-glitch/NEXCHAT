"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { createJobService } = require("./job-service");

function response(ok, body) { return { ok, json: async () => body }; }

test("NEX SERVER requires configured secrets and admin allow-list", () => {
  const service = createJobService({ env: {} });
  assert.equal(service.status().state, "not-configured");
});

test("NEX SERVER rejects a non-admin user", async () => {
  const service = createJobService({
    env: { SUPABASE_URL:"https://example.supabase.co", SUPABASE_ANON_KEY:"public",
      SUPABASE_SERVICE_ROLE_KEY:"secret", NEXCLOUD_ADMIN_USER_IDS:"admin-id" },
    fetchImpl: async () => response(true, { id:"ordinary-user" })
  });
  await assert.rejects(() => service.enqueue({ authorization:"Bearer token", kind:"health_check" }),
    error => error.status === 403);
});

test("NEX SERVER enqueues only bounded supported jobs", async () => {
  let calls = 0;
  const service = createJobService({
    env: { SUPABASE_URL:"https://example.supabase.co", SUPABASE_ANON_KEY:"public",
      SUPABASE_SERVICE_ROLE_KEY:"secret", NEXCLOUD_ADMIN_USER_IDS:"admin-id" },
    fetchImpl: async (url, init) => {
      if (String(url).endsWith("/auth/v1/user")) return response(true, { id:"admin-id" });
      calls++;
      assert.equal(JSON.parse(init.body).p_kind, "ai_training_cycle");
      assert.equal(JSON.parse(init.body).p_payload.steps_per_cycle, 20);
      return response(true, "12345678-1234-4234-8234-123456789abc");
    }
  });
  const result = await service.enqueue({ authorization:"Bearer token", kind:"ai_training_cycle",
    payload:{steps_per_cycle:20} });
  assert.equal(result.status, "queued");
  assert.equal(calls, 1);
  await assert.rejects(() => service.enqueue({ authorization:"Bearer token", kind:"shell" }),
    error => error.status === 400);
});
