async function loadControlOverview() {
  const target = document.getElementById("api-status");
  const count = document.getElementById("service-count");
  const list = document.getElementById("service-status-list");
  try {
    const [healthResponse, overviewResponse] = await Promise.all([
      fetch("/api/health", { headers: { accept: "application/json" } }),
      fetch("/api/control/overview", { headers: { accept: "application/json" } })
    ]);
    if (!healthResponse.ok || !overviewResponse.ok) throw new Error("API request failed");
    const health = await healthResponse.json();
    const overview = await overviewResponse.json();
    target.textContent = health.status === "online" ? "● Online" : "● Unknown";
    target.className = health.status === "online" ? "ok" : "pending";
    count.textContent = `${overview.configuredCount} / ${overview.serviceCount} configured`;
    list.replaceChildren();
    for (const service of overview.services) {
      const row = document.createElement("div"); row.className = "status-row";
      const name = document.createElement("span"); name.textContent = service.name;
      const status = document.createElement("strong");
      status.className = service.endpointConfigured ? "ok" : "pending";
      status.textContent = service.endpointConfigured ? "● Configured" : "○ Not connected";
      row.append(name, status); list.append(row);
    }
  } catch {
    target.textContent = "○ Unavailable"; target.className = "pending"; count.textContent = "Unavailable";
  }
}

const tokenInput = document.getElementById("data-token");
const filePicker = document.getElementById("file-picker");
const fileList = document.getElementById("file-list");
const dataMessage = document.getElementById("data-message");
let dataToken = "";
const formatSize = (bytes) => bytes < 1024 ? `${bytes} B` : bytes < 1048576 ? `${(bytes / 1024).toFixed(1)} KB` : `${(bytes / 1048576).toFixed(2)} MB`;
function showDataMessage(message, error = false) {
  dataMessage.textContent = message;
  dataMessage.className = error ? "data-message error" : "data-message";
}
async function dataRequest(url, options = {}) {
  const response = await fetch(url, { ...options, headers: { ...(options.headers || {}), authorization: `Bearer ${dataToken}` } });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try { message = (await response.json()).error || message; } catch {}
    throw new Error(message);
  }
  return response;
}
async function refreshFiles() {
  if (!dataToken) return showDataMessage("먼저 접근 토큰을 입력하고 연결하세요.", true);
  try {
    const response = await dataRequest("/api/data/files");
    const result = await response.json();
    fileList.replaceChildren();
    if (!result.files.length) {
      const empty = document.createElement("p"); empty.className = "muted"; empty.textContent = "저장된 파일이 없습니다."; fileList.append(empty);
    }
    for (const file of result.files) {
      const row = document.createElement("div"); row.className = "file-row";
      const details = document.createElement("div"); details.className = "file-details";
      const name = document.createElement("strong"); name.textContent = file.name;
      const meta = document.createElement("small"); meta.textContent = `${formatSize(file.size)} · ${new Date(file.createdAt).toLocaleString()}`;
      details.append(name, meta);
      const actions = document.createElement("div"); actions.className = "file-actions";
      const download = document.createElement("button"); download.className = "secondary-btn"; download.textContent = "다운로드";
      download.addEventListener("click", async () => {
        try {
          const res = await dataRequest(`/api/data/files/${encodeURIComponent(file.id)}/download`);
          const blob = await res.blob(); const link = document.createElement("a");
          const objectUrl = URL.createObjectURL(blob); link.href = objectUrl; link.download = file.name;
          document.body.append(link); link.click(); link.remove(); URL.revokeObjectURL(objectUrl);
        } catch (error) { showDataMessage(error.message, true); }
      });
      const remove = document.createElement("button"); remove.className = "danger-btn"; remove.textContent = "삭제";
      remove.addEventListener("click", async () => {
        if (!confirm(`"${file.name}" 파일을 삭제할까요?`)) return;
        try { await dataRequest(`/api/data/files/${encodeURIComponent(file.id)}`, { method: "DELETE" }); showDataMessage("파일을 삭제했습니다."); await refreshFiles(); }
        catch (error) { showDataMessage(error.message, true); }
      });
      actions.append(download, remove); row.append(details, actions); fileList.append(row);
    }
    showDataMessage(`파일 ${result.count}개를 불러왔습니다.`);
  } catch (error) { showDataMessage(error.message, true); }
}
document.getElementById("connect-data").addEventListener("click", async () => {
  dataToken = tokenInput.value.trim();
  if (!dataToken) return showDataMessage("접근 토큰을 입력하세요.", true);
  await refreshFiles();
});
document.getElementById("refresh-files").addEventListener("click", refreshFiles);
document.getElementById("upload-file").addEventListener("click", async () => {
  if (!dataToken) return showDataMessage("먼저 접근 토큰으로 연결하세요.", true);
  const file = filePicker.files[0];
  if (!file) return showDataMessage("업로드할 파일을 선택하세요.", true);
  if (file.size > 25 * 1024 * 1024) return showDataMessage("파일은 25 MB 이하여야 합니다.", true);
  try {
    showDataMessage("업로드 중…");
    await dataRequest(`/api/data/files?name=${encodeURIComponent(file.name)}`, { method: "PUT", headers: { "content-type": file.type || "application/octet-stream" }, body: file });
    filePicker.value = ""; showDataMessage("업로드가 완료되었습니다."); await refreshFiles();
  } catch (error) { showDataMessage(error.message, true); }
});
loadControlOverview();
