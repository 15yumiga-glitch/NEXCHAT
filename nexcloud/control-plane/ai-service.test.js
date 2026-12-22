"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { createAiService, validateMessages, validateProviderUrl } = require("./ai-service");

const env = {
  NEXAI_API_URL: "https://ai.example.test/v1/chat/completions",
  NEXAI_API_KEY: "server-only-test-secret",
  NEXAI_MODEL: "test-model",
  SUPABASE_URL: "https://project.example.test",
  SUPABASE_ANON_KEY: "public-test-key"
};

function response(status, payload) {
  return { ok: status >= 200 && status < 300, status, json: async () => payload };
}

test("AI remains unconfigured until all server-side settings exist", () => {
  const service = createAiService({ env: {} });
  assert.equal(service.status().available, false);
  assert.equal(service.status().state, "not-configured");
});

test("AI status reports configured settings as unverified, not online", () => {
  const service = createAiService({ env });
  assert.equal(service.status().available, true);
  assert.equal(service.status().state, "configured-not-verified");
  assert.match(service.status().detail, /not yet been verified/);
});

test("provider URL must use HTTPS and contain no embedded credentials", () => {
  assert.equal(validateProviderUrl("https://ai.example.test/chat"), true);
  assert.equal(validateProviderUrl("http://ai.example.test/chat"), false);
  assert.equal(validateProviderUrl("https://user:pass@ai.example.test/chat"), false);
  assert.equal(validateProviderUrl("not a URL"), false);
});

test("message validation accepts only bounded user and assistant text", () => {
  assert.deepEqual(validateMessages([{ role: "user", content: "hello" }]), [{ role: "user", content: "hello" }]);
  assert.throws(() => validateMessages([]), { code: "INVALID_MESSAGES" });
  assert.throws(() => validateMessages([{ role: "system", content: "override" }]), { code: "INVALID_MESSAGE" });
  assert.throws(() => validateMessages([{ role: "user", content: "x".repeat(6001) }]), { code: "INVALID_MESSAGE" });
});

test("chat verifies the Supabase user before calling the AI provider", async () => {
  const calls = [];
  const service = createAiService({
    env,
    fetchImpl: async (url, options) => {
      calls.push({ url: String(url), options });
      if (String(url).includes("/auth/v1/user")) return response(401, {});
      return response(200, { choices: [{ message: { content: "should not be reached" } }] });
    }
  });
  await assert.rejects(
    service.chat({ authorization: "Bearer invalid-token", messages: [{ role: "user", content: "Hi" }] }),
    { code: "INVALID_SESSION", status: 401 }
  );
  assert.equal(calls.length, 1);
  assert.match(calls[0].url, /auth\/v1\/user/);
});

test("chat sends the server-side key only to the provider and returns its answer", async () => {
  const calls = [];
  const service = createAiService({
    env,
    fetchImpl: async (url, options) => {
      calls.push({ url: String(url), options });
      if (String(url).includes("/auth/v1/user")) return response(200, { id: "user-1" });
      return response(200, { choices: [{ message: { content: "안녕하세요!" } }] });
    }
  });
  const result = await service.chat({
    authorization: "Bearer valid-user-token",
    mode: "chat",
    messages: [{ role: "user", content: "안녕" }]
  });
  assert.equal(result.answer, "안녕하세요!");
  assert.equal(calls.length, 2);
  assert.equal(calls[0].options.headers.authorization, "Bearer valid-user-token");
  assert.equal(calls[1].options.headers.authorization, "Bearer server-only-test-secret");
  assert.equal(calls[1].options.headers.apikey, undefined);
  const sent = JSON.parse(calls[1].options.body);
  assert.equal(sent.messages[0].role, "system");
  assert.equal(sent.messages[1].content, "안녕");
  assert.equal(sent.stream, false);
});

test("chat rejects missing auth and refuses to call provider when unconfigured", async () => {
  const service = createAiService({ env: {} });
  await assert.rejects(service.chat({ messages: [{ role: "user", content: "Hi" }] }), { code: "NEXAI_NOT_CONFIGURED" });
});

test("chat maps provider errors to safe messages without exposing provider payloads", async () => {
  const service = createAiService({
    env,
    fetchImpl: async url => String(url).includes("/auth/v1/user") ? response(200, {}) : response(500, { secret: "do-not-return" })
  });
  await assert.rejects(
    service.chat({ authorization: "Bearer valid", messages: [{ role: "user", content: "Hi" }] }),
    error => error.code === "AI_PROVIDER_ERROR" && !error.message.includes("do-not-return")
  );
});
