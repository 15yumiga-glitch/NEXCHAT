import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const compose = readFileSync(new URL("./docker-compose.yml", import.meta.url), "utf8");
const envExample = readFileSync(new URL("./.env.example", import.meta.url), "utf8");
const readme = readFileSync(new URL("./README.md", import.meta.url), "utf8");
const edgeFunction = readFileSync(new URL("../supabase/functions/webrtc-ice/index.ts", import.meta.url), "utf8");

test("Coturn uses host networking and the expected signaling port", () => {
  assert.match(compose, /image:\s*coturn\/coturn:/);
  assert.match(compose, /network_mode:\s*host/);
  assert.match(compose, /--listening-port=3478/);
  assert.match(compose, /--min-port=49160/);
  assert.match(compose, /--max-port=49200/);
});

test("Coturn requires a shared secret and REST authentication", () => {
  assert.match(compose, /--use-auth-secret/);
  assert.match(compose, /--static-auth-secret=\$\{TURN_SHARED_SECRET:\?/);
  assert.match(compose, /--no-cli/);
  assert.match(envExample, /TURN_SHARED_SECRET=REPLACE_WITH_A_LONG_RANDOM_SECRET/);
  assert.doesNotMatch(envExample, /TURN_SHARED_SECRET=(?!REPLACE_WITH_)[^\s#]{24,}/);
});

test("Coturn container has basic filesystem and privilege hardening", () => {
  assert.match(compose, /read_only:\s*true/);
  assert.match(compose, /no-new-privileges:true/);
  assert.match(compose, /cap_drop:[\s\S]*- ALL/);
});

test("TURN instructions distinguish configuration from a live relay", () => {
  assert.match(readme, /No TURN host is provisioned or running yet/);
  assert.match(readme, /does not prove that a public relay is reachable/);
});

test("Edge Function keeps auth, room authorization, and temporary REST credentials", () => {
  assert.match(edgeFunction, /auth\.getUser\(token\)/);
  assert.match(edgeFunction, /room_members/);
  assert.match(edgeFunction, /owner_id/);
  assert.match(edgeFunction, /HMAC/);
  assert.match(edgeFunction, /TURN_SHARED_SECRET/);
  assert.match(edgeFunction, /Cache-Control/);
  assert.match(edgeFunction, /isValidTurnUrl/);
});
