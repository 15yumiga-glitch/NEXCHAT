async function checkHealth() {
  const target = document.getElementById("api-status");
  try {
    const response = await fetch("/api/health", { headers: { accept: "application/json" } });
    if (!response.ok) throw new Error("Health check failed");
    const data = await response.json();
    target.textContent = data.status === "online" ? "● Online" : "● Unknown";
    target.className = data.status === "online" ? "ok" : "pending";
  } catch {
    target.textContent = "○ Unavailable";
    target.className = "pending";
  }
}
checkHealth();
