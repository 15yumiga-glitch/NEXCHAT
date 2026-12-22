"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.join(__dirname, "..", "control-plane", "public");
const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
const script = fs.readFileSync(path.join(root, "drive.js"), "utf8");
const sql = fs.readFileSync(path.join(__dirname, "setup.sql"), "utf8");

test("dashboard loads the private drive module and pinned Supabase SDK", () => {
  assert.match(html, /supabase-js@2\.120\.1/);
  assert.match(html, /src="drive\.js"/);
  assert.match(html, /id="drive"/);
  assert.match(html, /id="drive-file-input"/);
  assert.match(html, /id="drive-load-more"/);
});

test("standalone browser client owns its session and exposes only a publishable key", () => {
  assert.match(script, /storage:\s*window\.sessionStorage/);
  assert.match(script, /signInWithPassword/);
  assert.match(script, /auth\.signUp/);
  assert.match(script, /emailRedirectTo: window\.location\.origin/);
  assert.match(script, /sb_publishable_/);
  assert.doesNotMatch(script, /service_role|sb_secret_/i);
});

test("standalone page provides independent sign-in, sign-up, and sign-out controls", () => {
  for (const id of ["auth-form", "auth-email", "auth-password", "auth-submit", "auth-signup", "auth-signout", "auth-message"]) {
    assert.match(html, new RegExp('id="' + id + '"'));
  }
  assert.match(script, /signInWithPassword/);
  assert.match(script, /auth\.signOut/);
});

test("all client object paths are rooted in the authenticated user's UUID", () => {
  assert.match(script, /currentUser\.id\s*\+\s*"\//);
  assert.match(script, /storage\.from\(BUCKET\)\.list\(requestUser\.id/);
  assert.match(sql, /storage\.foldername\(name\)\)\[1\]\s*=\s*\(select auth\.uid\(\)\)::text/);
});

test("bucket is private and enforces a 25 MiB object size limit", () => {
  assert.match(sql, /'nexcloud-files',\s*'nexcloud-files',\s*false,\s*26214400/);
  assert.doesNotMatch(sql, /public\s*=\s*true/i);
});

test("RLS grants only authenticated own-folder select, insert, and delete", () => {
  for (const operation of ["select", "insert", "delete"]) {
    assert.match(sql, new RegExp("for " + operation + "\\s+to authenticated", "i"));
  }
  assert.equal((sql.match(/bucket_id = 'nexcloud-files'/g) || []).length, 3);
  assert.equal((sql.match(/storage\.foldername\(name\)\)\[1\]/g) || []).length, 3);
});

test("client uses private bucket, non-overwriting uploads, signed downloads, and deletion", () => {
  assert.match(script, /storage\.from\(BUCKET\)/);
  assert.match(script, /upsert:\s*false/);
  assert.match(script, /crypto\?\.randomUUID\?\.\(\)/);
  assert.match(script, /createSignedUrl/);
  assert.match(script, /storage\.from\(BUCKET\)\.remove/);
  assert.doesNotMatch(script, /getPublicUrl/);
});

test("file names are normalized and rendered as text, not injected HTML", () => {
  assert.match(script, /function safeFileName/);
  assert.match(script, /\.normalize\("NFKC"\)/);
  assert.match(script, /node\.textContent\s*=\s*String\(value\)/);
  assert.doesNotMatch(script, /innerHTML\s*=/);
});

test("drive responds to standalone account sign-out and account changes", () => {
  assert.match(script, /auth\.onAuthStateChange/);
  assert.match(script, /event === "SIGNED_OUT"/);
  assert.match(script, /updateAccount\(null\)/);
  assert.match(script, /session\?\.user/);
  assert.match(script, /currentUser\.id !== session\.user\.id/);
  assert.match(script, /auth\.signOut/);
  assert.match(script, /finally \{\s*authSignout\.disabled = false/);
  assert.match(script, /window\.setTimeout\(\(\) => \{ void listFiles\(\); \}, 0\)/);
});

test("in-flight file listings cannot leak stale account results after sign-out or account switching", () => {
  assert.match(script, /let accountEpoch = 0/);
  assert.match(script, /const requestUser = currentUser/);
  assert.match(script, /const requestEpoch = accountEpoch/);
  assert.match(script, /currentUser\?\.id !== requestUser\.id \|\| accountEpoch !== requestEpoch/);
  assert.match(script, /currentUser\.id !== requestUser\.id \|\| accountEpoch !== requestEpoch/);
  assert.match(script, /void listFiles\(\)/);
});

test("failed upload and delete operations keep their error feedback visible", () => {
  assert.match(script, /let uploaded = false/);
  assert.match(script, /if \(uploaded && currentUser\) await listFiles\(\)/);
  assert.match(script, /let deleted = false/);
  assert.match(script, /if \(deleted && currentUser\) await listFiles\(\)/);
  assert.match(script, /네트워크 연결을 확인/);
});

test("drive paginates private file listings instead of silently stopping at the first 100", () => {
  assert.match(script, /const PAGE_SIZE = 100/);
  assert.match(script, /offset: nextOffset/);
  assert.match(script, /nextOffset \+= page\.length/);
  assert.match(script, /loadMoreButton\.addEventListener/);
  assert.match(script, /displayedCount \+= files\.length/);
});
