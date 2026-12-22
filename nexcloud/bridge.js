"use strict";

const { isIP } = require("node:net");

const DEFAULT_REGION = {
  id: "kr-seoul",
  country: "KR",
  name: "South Korea"
};

function parseControlPlaneUrl(value) {
  if (!value) return null;

  let url;
  try {
    url = new URL(value);
  } catch {
    throw new Error("NEXCLOUD_CONTROL_PLANE_URL must be a valid URL.");
  }

  const hostname = url.hostname.replace(/^\[|\]$/g, "");
  const localHttp = url.protocol === "http:" &&
    ["localhost", "127.0.0.1", "::1"].includes(hostname);

  if (url.protocol !== "https:" && !localHttp) {
    throw new Error("NEXCLOUD control plane must use HTTPS.");
  }
  if (url.username || url.password || url.search || url.hash ||
      !["", "/", "/nexcloud"].includes(url.pathname)) {
    throw new Error("NEXCLOUD URL must be an origin without credentials, path, query, or fragment.");
  }
  if (!localHttp && (hostname.endsWith(".localhost") ||
      hostname.endsWith(".local") || hostname.endsWith(".internal") || isIP(hostname))) {
    throw new Error("NEXCLOUD URL must use a public HTTPS hostname.");
  }
    throw new Error("NEXCLOUD URL must use a public HTTPS hostname.");
  }

  return url.origin + (url.pathname === "/nexcloud" ? "/nexcloud" : "");
}

async function readJson(fetchImpl, url, timeoutMs) {
  const response = await fetchImpl(url, {
    method: "GET",
    headers: { accept: "application/json" },
    redirect: "error",
    signal: AbortSignal.timeout(timeoutMs)
  });
  if (!response.ok) throw new Error("NEXCLOUD endpoint returned an unsuccessful response.");
  const data = await response.json();
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    throw new Error("NEXCLOUD endpoint returned an invalid response.");
  }
  return data;
}

async function getNexcloudStatus(options = {}) {
  const configuredUrl = options.baseUrl ?? process.env.NEXCLOUD_CONTROL_PLANE_URL ??
    `http://127.0.0.1:${process.env.PORT || 3000}/nexcloud`;
  if (!configuredUrl) {
    return {
      configured: false,
      connected: false,
      region: DEFAULT_REGION,
      environment: "development",
      services: [],
      message: "NEXCLOUD 주소가 아직 설정되지 않았습니다. 기존 NEXCHAT 기능은 그대로 사용할 수 있습니다."
    };
  }

  let origin;
  try {
    origin = parseControlPlaneUrl(configuredUrl);
  } catch {
    return {
      configured: true,
      connected: false,
      region: DEFAULT_REGION,
      environment: "development",
      services: [],
      message: "NEXCLOUD 주소 설정을 확인해 주세요."
    };
  }

  const fetchImpl = options.fetchImpl || globalThis.fetch;
  const timeoutMs = Math.min(Math.max(Number(options.timeoutMs) || 2500, 500), 5000);

  try {
    const [health, status, region] = await Promise.all([
      readJson(fetchImpl, origin + "/health", timeoutMs),
      readJson(fetchImpl, origin + "/v1/status", timeoutMs),
      readJson(fetchImpl, origin + "/v1/region", timeoutMs)
    ]);

    if (health.ok !== true || health.service !== "NEXCLOUD" ||
        status.service !== "NEXCLOUD" || !Array.isArray(status.services) ||
        region.country !== "KR" || typeof region.id !== "string" ||
        !/^kr-[a-z0-9-]{2,30}$/.test(region.id)) {
      throw new Error("NEXCLOUD response did not match the expected contract.");
    }

    const services = status.services.slice(0, 12).map(item => ({
      id: String(item.id || "unknown").slice(0, 50),
      name: String(item.name || "Unknown service").slice(0, 80),
      state: ["available", "not-configured", "configured-not-verified"].includes(item.state)
        ? item.state : "not-configured",
      detail: String(item.detail || "").slice(0, 240)
    }));

    return {
      configured: true,
      connected: true,
      region: { id: region.id, country: "KR", name: "South Korea" },
      environment: String(status.environment || "development").slice(0, 40),
      services,
      message: "NEXCLOUD 제어 서버에 연결되었습니다. 실제 서버 위치와 서비스 가동 여부는 별도 검증이 필요합니다."
    };
  } catch {
    return {
      configured: true,
      connected: false,
      region: DEFAULT_REGION,
      environment: "development",
      services: [],
      message: "NEXCLOUD 제어 서버에 연결할 수 없습니다. 주소와 배포 상태를 확인해 주세요."
    };
  }
}

module.exports = { getNexcloudStatus, parseControlPlaneUrl };
