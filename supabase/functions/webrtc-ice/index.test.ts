import { assertEquals, assert, assertRejects } from "jsr:@std/assert@1";
import {
  getAllowedOrigins,
  getCorsHeaders,
  readJsonBody,
  RequestBodyError,
  isValidTurnUrl,
} from "./index.ts";

Deno.test("default browser origins are restricted to NEXCHAT and local development", () => {
  const origins = getAllowedOrigins();
  assert(origins.has("https://nexchat-scfk.onrender.com"));
  assert(origins.has("http://localhost:3000"));
  assert(!origins.has("https://untrusted.example"));
});

Deno.test("configured origins are parsed as exact origins and invalid entries are ignored", () => {
  const origins = getAllowedOrigins(
    "https://chat.example, https://evil.example/path, javascript:alert(1), http://localhost:5173",
  );
  assertEquals([...origins], ["https://chat.example", "http://localhost:5173"]);
});

Deno.test("CORS headers echo only an allow-listed origin", () => {
  const origins = getAllowedOrigins("https://chat.example");
  const allowed = getCorsHeaders("https://chat.example", origins);
  assertEquals(allowed.get("Access-Control-Allow-Origin"), "https://chat.example");
  assertEquals(allowed.get("Access-Control-Allow-Methods"), "POST, OPTIONS");
  assertEquals(allowed.get("Vary"), "Origin");

  const blocked = getCorsHeaders("https://attacker.example", origins);
  assertEquals(blocked.get("Access-Control-Allow-Origin"), null);

  const native = getCorsHeaders(null, origins);
  assertEquals(native.get("Access-Control-Allow-Origin"), null);
});

Deno.test("bounded JSON reader accepts a valid small object", async () => {
  const req = new Request("https://edge.example", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ roomId: "room-1" }),
  });
  assertEquals(await readJsonBody(req), { roomId: "room-1" });
});

Deno.test("bounded JSON reader rejects declared oversized payloads", async () => {
  const req = new Request("https://edge.example", {
    method: "POST",
    headers: { "Content-Length": "5000" },
    body: "{}",
  });
  await assertRejects(
    () => readJsonBody(req),
    RequestBodyError,
    "요청 크기가 너무 큽니다.",
  );
});

Deno.test("bounded JSON reader rejects streamed oversized payloads", async () => {
  const req = new Request("https://edge.example", {
    method: "POST",
    body: "x".repeat(5000),
  });
  await assertRejects(
    () => readJsonBody(req),
    RequestBodyError,
    "요청 크기가 너무 큽니다.",
  );
});

Deno.test("bounded JSON reader rejects malformed JSON", async () => {
  const req = new Request("https://edge.example", {
    method: "POST",
    body: "{broken",
  });
  await assertRejects(
    () => readJsonBody(req),
    RequestBodyError,
    "JSON 요청 형식이 올바르지 않습니다.",
  );
});

Deno.test("TURN URL validation accepts public relay URLs and rejects local or malformed targets", () => {
  assert(isValidTurnUrl("turn:relay.example.net:3478?transport=udp"));
  assert(isValidTurnUrl("turns:relay.example.net:5349?transport=tcp"));
  assert(isValidTurnUrl("turn:203.0.113.10:3478"));
  assert(!isValidTurnUrl("turn:localhost:3478"));
  assert(!isValidTurnUrl("turn:192.168.1.10:3478"));
  assert(!isValidTurnUrl("turn:10.0.0.2:3478"));
  assert(!isValidTurnUrl("turn:relay.example.net:70000"));
  assert(!isValidTurnUrl("https://relay.example.net"));
});
