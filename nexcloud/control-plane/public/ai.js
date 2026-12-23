"use strict";

(() => {
  const PROJECT_URL = "https://cgjpyezbfvwwhazcewgt.supabase.co";
  const PUBLISHABLE_KEY = "sb_publishable_bWMpo_xraFaeAyIMIN-QfwFZ7_H";
  const $ = id => document.getElementById(id);
  const panel = $("ai-panel");
  if (!panel || !window.supabase?.createClient) return;

  const client = window.supabase.createClient(PROJECT_URL, PUBLISHABLE_KEY, {
    auth: { storage: window.sessionStorage, persistSession: true, autoRefreshToken: true, detectSessionInUrl: true }
  });
  const form = $("ai-form");
  const input = $("ai-input");
  const send = $("ai-send");
  const messages = $("ai-messages");
  const status = $("ai-status");
  const mode = $("ai-mode");
  const clear = $("ai-clear");
  let busy = false;
  let history = [];

  function node(tag, className, value) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (value !== undefined) el.textContent = String(value);
    return el;
  }

  function setStatus(message, kind = "info") {
    status.textContent = message;
    status.dataset.kind = kind;
  }

  function renderMessage(role, content) {
    const article = node("article", "ai-message " + role);
    article.append(node("span", "ai-role", role === "assistant" ? "NEX AI" : "나"));
    article.append(node("p", "ai-message-content", content));
    messages.append(article);
    messages.scrollTop = messages.scrollHeight;
  }

  async function refreshAiStatus() {
    try {
      const response = await fetch("v1/ai/status", { cache: "no-store" });
      const data = await response.json();
      const ready = response.ok && data.available === true;
      $("ai-connection").textContent = ready ? "연결 설정됨 · 미검증" : "모델 연결 대기 중";
      $("ai-connection").dataset.kind = ready ? "wait" : "error";
      if (!ready) setStatus("NEX AI 화면은 준비됐지만 실제 모델 연결 설정은 아직 없습니다.", "wait");
    } catch {
      $("ai-connection").textContent = "연결 상태 확인 실패";
      setStatus("NEX AI 상태를 확인할 수 없습니다.", "error");
    }
  }

  async function submitMessage(event) {
    event.preventDefault();
    const content = input.value.trim();
    if (!content || busy) return;
    if (content.length > 6000) {
      setStatus("메시지는 6,000자 이하로 입력해 주세요.", "error");
      return;
    }
    busy = true;
    send.disabled = true;
    input.disabled = true;
    history.push({ role: "user", content });
    renderMessage("user", content);
    input.value = "";
    setStatus("NEX AI에 답변을 요청하는 중...");
    try {
      const { data: sessionData, error: sessionError } = await client.auth.getSession();
      if (sessionError) throw sessionError;
      const token = sessionData.session?.access_token;
      if (!token) throw new Error("NEXCLOUD에 로그인한 뒤 사용할 수 있습니다.");
      const response = await fetch("v1/ai/chat", {
        method: "POST",
        headers: { "content-type": "application/json", authorization: "Bearer " + token, accept: "application/json" },
        body: JSON.stringify({ mode: mode.value, messages: history.slice(-12) })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.message || "AI 요청에 실패했습니다.");
      if (typeof data.answer !== "string") throw new Error("AI 응답 형식이 올바르지 않습니다.");
      history.push({ role: "assistant", content: data.answer });
      history = history.slice(-12);
      renderMessage("assistant", data.answer);
      setStatus("답변을 받았습니다.", "success");
    } catch (error) {
      history.pop();
      setStatus(error.message || "AI 요청에 실패했습니다.", "error");
    } finally {
      busy = false;
      send.disabled = false;
      input.disabled = false;
      input.focus();
    }
  }

  form.addEventListener("submit", submitMessage);
  clear.addEventListener("click", () => {
    if (busy) return;
    history = [];
    messages.replaceChildren(node("div", "ai-empty", "새 대화를 시작해 보세요. 대화 내용은 이 브라우저 화면에서만 유지됩니다."));
    setStatus("새 대화를 시작할 준비가 되었습니다.");
  });

  client.auth.onAuthStateChange((event, session) => {
    if (event === "SIGNED_OUT" || !session) {
      history = [];
      messages.replaceChildren(node("div", "ai-empty", "NEX AI를 사용하려면 NEXCLOUD 계정으로 로그인하세요."));
      setStatus("로그인이 필요합니다.", "wait");
    }
  });

  client.auth.getSession().then(({ data }) => {
    if (!data.session) setStatus("NEX AI를 사용하려면 먼저 NEXCLOUD 계정으로 로그인하세요.", "wait");
  }).catch(() => setStatus("로그인 상태를 확인할 수 없습니다.", "error"));
  refreshAiStatus();
})();