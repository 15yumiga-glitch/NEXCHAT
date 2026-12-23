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
      const row = document.createElement("div");
      row.className = "status-row";
      const name = document.createElement("span");
      name.textContent = service.name;
      const status = document.createElement("strong");
      status.className = service.endpointConfigured ? "ok" : "pending";
      status.textContent = service.endpointConfigured ? "● Configured" : "○ Not connected";
      row.append(name, status);
      list.append(row);
    }
  } catch {
    target.textContent = "○ Unavailable";
    target.className = "pending";
    count.textContent = "Unavailable";
  }
}
loadControlOverview();
