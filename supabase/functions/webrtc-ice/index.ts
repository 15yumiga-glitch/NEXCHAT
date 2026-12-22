import { createClient } from "npm:@supabase/supabase-js@2";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Content-Type": "application/json",
  "Cache-Control": "no-store",
};

function reply(body: Record<string, unknown>, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: corsHeaders });
}

function base64(bytes: Uint8Array) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary);
}

/** Accept only TURN URLs with a hostname/IP, optional port, and optional transport. */
export function isValidTurnUrl(value: string): boolean {
  const match = /^(turn|turns):((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)*[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?|\d{1,3}(?:\.\d{1,3}){3})(?::(\d{1,5}))?(?:\?transport=(udp|tcp))?$/i.exec(value);
  if (!match) return false;

  const hostname = match[2].toLowerCase();
  if (hostname === "localhost" || hostname.endsWith(".localhost") || hostname.endsWith(".local")) return false;

  if (/^\d/.test(hostname)) {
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
  if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (req.method !== "POST") return reply({ error: "POST only" }, 405);

  try {
    const authHeader = req.headers.get("Authorization") || "";
    if (!authHeader.startsWith("Bearer ")) {
      return reply({ error: "로그인이 필요합니다." }, 401);
    }

    const token = authHeader.slice(7);
    const supabaseUrl = Deno.env.get("SUPABASE_URL") || "";
    let publishableKeys: Record<string, string> = {};
    try {
      publishableKeys = JSON.parse(Deno.env.get("SUPABASE_PUBLISHABLE_KEYS") || "{}");
    } catch {
      return reply({ error: "인증 서버 설정을 확인할 수 없습니다." }, 500);
    }
    const publishableKey = publishableKeys.default || Deno.env.get("SUPABASE_ANON_KEY") || "";
    if (!supabaseUrl || !publishableKey) {
      return reply({ error: "인증 서버 설정을 확인할 수 없습니다." }, 500);
    }

    const userClient = createClient(supabaseUrl, publishableKey, {
      global: { headers: { Authorization: authHeader } },
      auth: { persistSession: false, autoRefreshToken: false },
    });
    const { data: userData, error: userError } = await userClient.auth.getUser(token);
    const user = userData?.user;
    if (userError || !user) {
      return reply({ error: "로그인이 만료됐어요. 다시 로그인해 주세요." }, 401);
    }

    const body = await req.json().catch(() => ({}));
    const roomId = typeof body?.roomId === "string" ? body.roomId : "";
    if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(roomId)) {
      return reply({ error: "서버 정보가 올바르지 않습니다." }, 400);
    }

    const { data: membership, error: membershipError } = await userClient
      .from("room_members")
      .select("room_id")
      .eq("room_id", roomId)
      .eq("user_id", user.id)
      .maybeSingle();

    if (membershipError) {
      console.error("webrtc-ice membership lookup failed");
      return reply({ error: "서버 참가 권한을 확인하지 못했습니다." }, 503);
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
        return reply({ error: "서버 참가 권한을 확인하지 못했습니다." }, 503);
      }
      if (!ownedRoom) return reply({ error: "이 서버의 통화에 참가할 권한이 없습니다." }, 403);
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
      }, 503);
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
    });
  } catch (error) {
    console.error("webrtc-ice unexpected failure", error instanceof Error ? error.name : "unknown");
    return reply({ error: "NEXCHAT 통화 연결 정보를 준비하지 못했습니다." }, 500);
  }
}

Deno.serve(handleRequest);
