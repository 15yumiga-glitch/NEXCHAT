"use strict";

const stateLabels = {
  available: ["응답 중", "ok"],
  "not-configured": ["미설정", "wait"],
  "configured-not-verified": ["설정됨 · 미검증", "wait"]
};
const serviceSymbols = { controlPlane: "⌘", turnRelay: "↗", storage: "▤", compute: "⚙" };
let refreshInFlight = false;

function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = String(text);
  return element;
}

function renderServices(services) {
  const container = document.getElementById("service-list");
  container.replaceChildren();
  for (const service of services) {
    const [label, style] = stateLabels[service.state] || ["알 수 없음", "error"];
    const card = makeElement("article", "service-card");
    const top = makeElement("div", "service-card-top");
    const title = makeElement("h3", "", service.name);
    const badge = makeElement("span", "state " + style, label);
    const symbol = makeElement("span", "service-symbol", serviceSymbols[service.id] || "◇");
    symbol.setAttribute("aria-hidden", "true");
    top.append(title, badge);
    const detail = makeElement("p", "", service.detail);
    card.append(top, detail);
    container.append(card);
  }
}

async function refreshStatus() {
  if (refreshInFlight) return;
  refreshInFlight = true;
  const button = document.getElementById("refresh");
  button.disabled = true;
  button.textContent = "확인 중…";
  try {
    const response = await fetch("v1/status", { cache: "no-store", headers: { accept: "application/json" } });
    if (!response.ok) throw new Error("상태 API 응답 오류 (" + response.status + ")");
    const data = await response.json();
    if (!data.region || !Array.isArray(data.services)) throw new Error("상태 데이터 형식이 올바르지 않습니다.");

    const regionLabel = data.region.name + " · " + data.region.id;
    document.getElementById("region").textContent = regionLabel;
    document.getElementById("environment").textContent = "환경: " + data.environment;
    document.getElementById("region-name").textContent = data.region.name === "South Korea" ? "대한민국" : data.region.name;
    document.getElementById("region-id").textContent = data.region.id;
    document.getElementById("region-short").textContent = data.region.country || "KR";
    document.getElementById("updated").textContent = "마지막 확인 " + new Date(data.checkedAt).toLocaleTimeString("ko-KR");
    const controller = data.services.find(item => item.id === "controlPlane");
    document.getElementById("control-state").textContent = controller && controller.state === "available" ? "정상 응답" : "확인 필요";
    document.getElementById("control-detail").textContent = controller ? controller.detail : "상태 정보 없음";
    const configured = data.services.filter(item => item.state === "available" || item.state === "configured-not-verified").length;
    document.getElementById("configured-count").textContent = configured + " / " + data.services.length;
    renderServices(data.services);
    document.getElementById("notice").textContent = "자동 새로고침 · 30초 간격 · 실제 연결 검증 전에는 서비스가 온라인으로 표시되지 않습니다.";
  } catch (error) {
    const container = document.getElementById("service-list");
    container.replaceChildren();
    const card = makeElement("article", "service-card");
    card.append(makeElement("h3", "", "상태 확인 실패"), makeElement("p", "", error.message));
    container.append(card);
    document.getElementById("control-state").textContent = "연결 실패";
    document.getElementById("configured-count").textContent = "- / -";
    document.getElementById("updated").textContent = "상태 정보를 가져오지 못했습니다.";
    document.getElementById("notice").textContent = "제어 서버 또는 네트워크 연결을 확인해 주세요.";
  } finally {
    refreshInFlight = false;
    button.disabled = false;
    button.textContent = "↻ 새로고침";
  }
}

document.getElementById("refresh").addEventListener("click", refreshStatus);
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") refreshStatus();
});
refreshStatus();
setInterval(() => {
  if (document.visibilityState === "visible") refreshStatus();
}, 30000);
