"use strict";

const labels = {
  available: ["응답 중", "ok"],
  "not-configured": ["미설정", "wait"],
  "configured-not-verified": ["설정됨 · 미검증", "wait"]
};

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, ch => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[ch]));
}

let refreshInFlight = false;\n\nasync function refreshStatus() {\n  if (refreshInFlight) return;\n  refreshInFlight = true;
  const button = document.getElementById("refresh");
  button.disabled = true;
  button.textContent = "확인 중…";
  try {
    const response = await fetch("/v1/status", { cache: "no-store" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const data = await response.json();
    document.getElementById("region").textContent = data.region.name + " · " + data.region.id;
    document.getElementById("environment").textContent = "환경: " + data.environment;
    document.getElementById("updated").textContent = "확인: " + new Date(data.checkedAt).toLocaleTimeString("ko-KR");
    document.getElementById("services").innerHTML = data.services.map(service => {
      const [label, style] = labels[service.state] || ["알 수 없음", ""];
      return '<article class="card"><div class="cardtop"><h4>' + escapeHtml(service.name) +
        '</h4><span class="state ' + style + '">' + label +
        '</span></div><p>' + escapeHtml(service.detail) + '</p></article>';
    }).join("");
    const notice = document.getElementById("notice");
    notice.className = "footer";
    notice.textContent = "개발 상태 정보입니다. '응답 중'은 이 제어 서버에만 해당하며, 의존 서비스의 실제 연결 성공을 보증하지 않습니다.";
  } catch (error) {
    document.getElementById("services").innerHTML = '<article class="card"><h4>상태 확인 실패</h4><p class="error">' + escapeHtml(error.message) + '</p></article>';
    const notice = document.getElementById("notice");
    notice.textContent = "제어 서버에 연결할 수 없습니다. 배포 상태와 네트워크를 확인해 주세요.";
    notice.className = "footer error";
  } finally {
    button.disabled = false;
    button.textContent = "새로고침";
  }
}

document.getElementById("refresh").addEventListener("click", refreshStatus);
refreshStatus();


document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") refreshStatus();
});

setInterval(() => {
  if (document.visibilityState === "visible") refreshStatus();
}, 30000);
