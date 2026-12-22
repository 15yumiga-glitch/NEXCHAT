import { createClient } from "npm:@supabase/supabase-js@2";

const DEFAULT_ALLOWED_ORIGINS = [
  "https://nexchat-scfk.onrender.com",
  "http://localhost:3000",
  "http://127.0.0.1:3000",
];
const MAX_REQUEST_BYTES = 4096;

export class RequestBodyError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "RequestBodyError";
  }
}

/** Read an explicit origin allow-list; reject malformed entries rather than widening access. */
export function getAllowedOrigins(raw?: string): Set<string> {
  const entries = raw?.trim()
    ? raw.split(",").map((value) => value.trim()).filter(Boolean)
    : DEFAULT_ALLOWED_ORIGINS;
  const allowed = new Set<string>();
  for (const entry of entries) {
    try {
      const url = new URL(entry);
      if ((url.protocol === "https:" || url.protocol === "http:") &&
          url.origin === entry && !url.username && !url.password) {
        allowed.add(url.origin);
      }
    } catch {
      // Ignore invalid configuration entries; never convert them into wildcards.
    }
  }
  return allowed;
}

/** Return CORS headers only for a configured browser origin. */
export function getCorsHeaders(origin: string | null, allowedOrigins: Set<string>): Headers {
  const headers = new Headers({
    "Content-Type": "application/json",
    "Cache-Control": "no-store",
    "Vary": "Origin",
  });
  if (origin && allowedOrigins.has(origin)) {
    headers.set("Access-Control-Allow-Origin", origin);
    headers.set("Access-Control-Allow-Headers", "authorization, x-client-info, apikey, content-type");
    headers.set("Access-Control-Allow-Methods", "POST, OPTIONS");
    headers.set("Access-Control-Max-Age", "600");
  }
  return headers;
}

/** Read bounded JSON without trusting Content-Length alone. */
export async function readJsonBody(req: Request): Promise<unknown> {
  const declaredLength = Number(req.headers.get("Content-Length") || "0");
  if (Number.isFinite(declaredLength) && declaredLength > MAX_REQUEST_BYTES) {
    throw new RequestBodyError("요청 크기가 너무 큽니다.", 413);
  }
  if (!req.body) throw new RequestBodyError("요청 내용이 비어 있습니다.", 400);

  const reader = req.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > MAX_REQUEST_BYTES) {
        await reader.cancel().catch(() => {});
        throw new RequestBodyError("요청 크기가 너무 큽니다.", 413);
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }

  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  try {
    return JSON.parse(new TextDecoder().decode(bytes));
  } catch {
    throw new RequestBodyError("JSON 요청 형식이 올바르지 않습니다.", 400);
  }
}

function reply(body: Record<string, unknown>, status = 200, headers = new Headers()) {
  if (!headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (!headers.has("Cache-Control")) headers.set("Cache-Control", "no-store");
  return new Response(JSON.stringify(body), { status, headers });
}

function base64(bytes: Uint8Array) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary);
}

/** Accept only TURN URLs with a hostname/IP, optional port, and optional transport. */
export function isValidTurnUrl(value: string): boolean {
  const match = /^(turn|turns):((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.)*[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?|\\d{1,3}(?:\\.\\d{1,3}){3})(?::(\\d{1,5}))?(?:\\?transport=(udp|tcp))?$/i.exec(value);
  if (!match) return false;

  const hostname = match[2].toLowerCase();
  if (hostname === "localhost" || hostname.endsWith(".localhost") || hostname.endsWith(".local")) return false;

  if (/^\\d/.test(hostname)) {
    const octets = hostname.split(".").map(Number);
    if (octets.length !== 4 || octets.some((octet) => octet < 0 || octet > 255)) return false;
    if (octets[0] === 10 || octets[0] === 127 || octets[0] === 0 ||
        (octets[0] === 172 && octets[1] >= 16 && octets[1] <= 31) ||
        (octets[0] === 192 && octets[1] === 168) ||
        (octets[0] === 169 && octets[1] === 254)) return false;
  }

  const port = match[3] ? Number(match[3]) : undefined;
  return port === undefined || (Number.isInteger(port) && port >= 1 && port <= 65535);
}

export async function handleRequest(req: Request): Promise<Response> {
  const allowedOrigins = getAllowedOrigins(Deno.env.get("NEXCHAT_APP_ORIGINS"));
  const origin = req.headers.get("Origin");
  const headers = getCorsHeaders(origin, allowedOrigins);

  // Browser requests are restricted to the NEXCHAT site. Origin-less native clients
  // remain supported; browsers always send Origin on cross-origin requests.
  if (origin && !allowedOrigins.has(origin)) {
    return reply({ error: "허용되지 않은 사이트에서 요청했습니다." }, 403, headers);
  }
  if (req.method === "OPTIONS") {
    if (!origin) return reply({ error: "요청 출처를 확인할 수 없습니다." }, 403, headers);
    return new Response(null, { status: 204, headers });
  }
  if (req.method !== "POST") return reply({ error: "POST only" }, 405, headers);

  const contentType = (req.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase();
  if (contentType !== "application/json") {
    return reply({ error: "JSON 요청만 허용됩니다." }, 415, headers);
  }
  const declaredLength = Number(req.headers.get("Content-Length") || "0");
  if (Number.isFinite(declaredLength) && declaredLength > MAX_REQUEST_BYTES) {
    return reply({ error: "요청 크기가 너무 큽니다." }, 413, headers);
  }

  try {
    const authHeader = req.headers.get("Authorization") || "";
    if (!authHeader.startsWith("Bearer ")) {
      return reply({ error: "로그인이 필요합니다." }, 401, headers);
    }

    const token = authHeader.slice(7);
    const supabaseUrl = Deno.env.get("SUPABASE_URL") || "";
    let publishableKeys: Record<string, string> = {};
    try {
      publishableKeys = JSON.parse(Deno.env.get("SUPABASE_PUBLISHABLE_KEYS") || "{}");
    } catch {
      return reply({ error: "인증 서버 설정을 확인할 수 없습니다." }, 500, headers);
    }
    const publishableKey = publishableKeys.default || Deno.env.get("SUPABASE_ANON_KEY") || "";
    if (!supabaseUrl || !publishableKey) {
      return reply({ error: "인증 서버 설정을 확인할 수 없습니다." }, 500, headers);
    }

    const userClient = createClient(supabaseUrl, publishableKey, {
      global: { headers: { Authorization: authHeader } },
      auth: { persistSession: false, autoRefreshToken: false },
    });
    const { data: userData, error: userError } = await userClient.auth.getUser(token);
    const user = userData?.user;
    if (userError || !user) {
      return reply({ error: "로그인이 만료됐어요. 다시 로그인해 주세요." }, 401, headers);
    }

    let body: unknown;
    try {
      body = await readJsonBody(req);
    } catch (error) {
      if (error instanceof RequestBodyError) return reply({ error: error.message }, error.status, headers);
      return reply({ error: "요청 내용을 읽지 못했습니다." }, 400, headers);
    }
    if (!body || typeof body !== "object" || Array.isArray(body)) {
      return reply({ error: "요청 정보가 올바르지 않습니다." }, 400, headers);
    }
    const roomId = typeof (body as Record<string, unknown>).roomId === "string"
      ? (body as Record<string, string>).roomId : "";
    if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(roomId)) {
      return reply({ error: "서버 정보가 올바르지 않습니다." }, 400, headers);
    }

    const { data: membership, error: membershipError } = await userClient
      .from("room_members")
      .select("room_id")
      .eq("room_id", roomId)
      .eq("user_id", user.id)
      .maybeSingle();

    if (membershipError) {
      console.error("webrtc-ice membership lookup failed");
      return reply({ error: "서버 참가 권한을 확인하지 못했습니다." }, 503, headers);
    }

    if (!membership) {
      const { data: ownedRoom, error: ownerError } = await userClient
        .from("rooms")
        .select("id")
        .eq("id", roomId)
        .eq("owner_id", user.id)
        .maybeSingle();
      if (ownerError) {
        console.error("webrtc-ice owner lookup failed");
        return reply({ error: "서버 참가 권한을 확인하지 못했습니다." }, 503, headers);
      }
      if (!ownedRoom) return reply({ error: "이 서버의 통화에 참가할 권한이 없습니다." }, 403, headers);
    }

    const urls = (Deno.env.get("TURN_URLS") || "")
      .split(",")
      .map((value) => value.trim())
      .filter((value) => value && isValidTurnUrl(value));
    const sharedSecret = Deno.env.get("TURN_SHARED_SECRET") || "";
    const ttlRaw = Number(Deno.env.get("TURN_CREDENTIAL_TTL") || "3600");
    const ttl = Number.isFinite(ttlRaw) ? Math.max(300, Math.min(86400, Math.floor(ttlRaw))) : 3600;

    if (!urls.length || !sharedSecret) {
      return reply({
        error: "NEXCHAT 자체 통화 중계 서버가 아직 준비되지 않았습니다.",
        code: "NEXCHAT_TURN_NOT_CONFIGURED",
      }, 503, headers);
    }

    const username = `${Math.floor(Date.now() / 1000) + ttl}:${user.id}`;
    const key = await crypto.subtle.importKey(
      "raw",
      new TextEncoder().encode(sharedSecret),
      { name: "HMAC", hash: "SHA-1" },
      false,
      ["sign"],
    );
    const signature = new Uint8Array(
      await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(username)),
    );

    return reply({
      iceServers: [{ urls: [...new Set(urls)], username, credential: base64(signature) }],
      expiresIn: ttl,
      provider: "nexchat",
    }, 200, headers);
  } catch (error) {
    console.error("webrtc-ice unexpected failure", error instanceof Error ? error.name : "unknown");
    return reply({ error: "NEXCHAT 통화 연결 정보를 준비하지 못했습니다." }, 500, headers);
  }
}

if (import.meta.main) Deno.serve(handleRequest);
