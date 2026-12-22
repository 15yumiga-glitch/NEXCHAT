"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.join(__dirname, "..", "control-plane", "public");
const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
const script = fs.readFileSync(path.join(root, "drive.js"), "utf8");
const sql = fs.readFileSync(path.join(__dirname, "setup.sql"), "utf8");

test("NEXCLOUD dashboard loads the private drive module and Supabase SDK", () => {
  assert.match(html, /supabase-js@2\.120\.1/);
  assert.match(html, /src="drive\.js"/);
  assert.match(html, /id="drive"/);
  assert.match(html, /id="drive-file-input"/);
});

test("drive reuses the same-tab NEXCHAT session and publishable key only", () => {
  assert.match(script, /storage:\s*window\.sessionStorage/);
  assert.match(script, /sb_publishable_/);
  assert.doesNotMatch(script, /service_role|sb_secret_/i);
});

test("file paths are scoped to the authenticated user's UUID", () => {
  assert.match(script, /user\.id\s*\+\s*"\//);
  assert.match(sql, /storage\.foldername\(name\)\)\[1\]\s*=\s*\(select auth\.uid\(\)\)::text/);
});

test("bucket is private and enforces a 25 MiB object size limit", () => {
  assert.match(sql, /'nexcloud-files',\s*'nexcloud-files',\s*false,\s*26214400/);
  assert.doesNotMatch(sql, /public\s*=\s*true/i);
});

test("storage policies limit select, insert, and delete to authenticated own-folder paths", () => {
  assert.match(sql, /for select\s+to authenticated/i);
  assert.match(sql, /for insert\s+to authenticated/i);
  assert.match(sql, /for delete\s+to authenticated/i);
  assert.equal((sql.match(/bucket_id = 'nexcloud-files'/g) || []).length, 3);
});

test("client uses private bucket and does not overwrite existing objects", () => {
  assert.match(script, /from\("nexcloud-files"\)/);
  assert.match(script, /upsert:\s*false/);
  assert.match(script, /createSignedUrl/);
  assert.match(script, /\.remove\(/);
  assert.doesNotMatch(script, /getPublicUrl/);
});
