"use strict";

const ALLOWED_KINDS = new Set(["health_check", "ai_training_cycle"]);

function createJobService(options = {}) {
  const env = options.env || process.env;
  const fetchImpl = options.fetchImpl || fetch;
  const adminIds = new Set(String(env.NEXCLOUD_ADMIN_USER_IDS || "").split(",").map(x => x.trim()).filter(Boolean));

  function status() {
    let validSupabaseUrl = false;
    try { validSupabaseUrl = new URL(env.SUPABASE_URL || "").protocol === "https:"; } catch {}
    const ready = Boolean(validSupabaseUrl && env.SUPABASE_ANON_KEY &&
      env.SUPABASE_SERVICE_ROLE_KEY && adminIds.size);
    return {
      id: "compute",
      name: "NEX SERVER",
      state: ready ? "configured-not-verified" : "not-configured",
      detail: ready
        ? "Queue credentials and an administrator allow-list are configured; worker execution has not yet been verified."
        : "The job queue, server-side service key, administrator allow-list, and background worker must be configured."
    };
  }

  async function enqueue(input = {}) {
    if (!status().state || status().state === "not-configured") {
      throw Object.assign(new Error("NEX SERVER 설정이 아직 완료되지 않았습니다."), { status: 503, code: "NEX_SERVER_NOT_CONFIGURED" });
    }
    const token = String(input.authorization || "").replace(/^Bearer\s+/i, "").trim();
    if (!token || token.length > 8192) {
      throw Object.assign(new Error("로그인이 필요합니다."), { status: 401, code: "AUTH_REQUIRED" });
    }
    const authUrl = new URL("/auth/v1/user", env.SUPABASE_URL);
    let authResponse;
    try {
      authResponse = await fetchImpl(authUrl, {
        method: "GET",
        headers: { apikey: env.SUPABASE_ANON_KEY, authorization: "Bearer " + token, accept: "application/json" },
        signal: AbortSignal.timeout(10000)
      });
    } catch {
      throw Object.assign(new Error("로그인 확인 서버에 연결할 수 없습니다."), { status: 502, code: "AUTH_SERVICE_UNAVAILABLE" });
    }
    if (!authResponse.ok) throw Object.assign(new Error("로그인 세션이 만료되었습니다."), { status: 401, code: "INVALID_SESSION" });
    let user;
    try { user = await authResponse.json(); } catch {
      throw Object.assign(new Error("로그인 정보를 확인할 수 없습니다."), { status: 502, code: "INVALID_AUTH_RESPONSE" });
    }
    if (!user?.id || !adminIds.has(user.id)) {
      throw Object.assign(new Error("NEX SERVER 작업을 등록할 관리자 권한이 없습니다."), { status: 403, code: "ADMIN_REQUIRED" });
    }

    const kind = input.kind;
    if (!ALLOWED_KINDS.has(kind)) {
      throw Object.assign(new Error("지원하지 않는 작업 종류입니다."), { status: 400, code: "INVALID_JOB_KIND" });
    }
    let payload = {};
    if (kind === "ai_training_cycle") {
      const steps = input.payload?.steps_per_cycle ?? 25;
      if (!Number.isInteger(steps) || steps < 1 || steps > 100) {
        throw Object.assign(new Error("학습 단계는 1~100 사이여야 합니다."), { status: 400, code: "INVALID_JOB_PAYLOAD" });
      }
      payload = { steps_per_cycle: steps };
    }
    const rpcUrl = new URL("/rest/v1/rpc/nexcloud_enqueue_job", env.SUPABASE_URL);
    let response;
    try {
      response = await fetchImpl(rpcUrl, {
        method: "POST",
        headers: {
          apikey: env.SUPABASE_SERVICE_ROLE_KEY,
          authorization: "Bearer " + env.SUPABASE_SERVICE_ROLE_KEY,
          "content-type": "application/json",
          accept: "application/json"
        },
        body: JSON.stringify({ p_kind: kind, p_payload: payload }),
        signal: AbortSignal.timeout(15000)
      });
    } catch {
      throw Object.assign(new Error("작업 대기열에 연결할 수 없습니다."), { status: 502, code: "QUEUE_UNAVAILABLE" });
    }
    if (!response.ok) {
      throw Object.assign(new Error("작업을 대기열에 등록하지 못했습니다."), { status: 502, code: "QUEUE_REJECTED" });
    }
    let jobId;
    try { jobId = await response.json(); } catch {
      throw Object.assign(new Error("작업 대기열 응답이 올바르지 않습니다."), { status: 502, code: "QUEUE_INVALID_RESPONSE" });
    }
    if (typeof jobId !== "string" || !/^[0-9a-f-]{36}$/i.test(jobId)) {
      throw Object.assign(new Error("작업 ID를 확인할 수 없습니다."), { status: 502, code: "QUEUE_INVALID_RESPONSE" });
    }
    return { id: jobId, kind, status: "queued" };
  }

  return { status, enqueue };
}

module.exports = { createJobService, ALLOWED_KINDS };
