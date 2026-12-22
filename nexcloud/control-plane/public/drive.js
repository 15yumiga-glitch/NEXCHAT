"use strict";

(() => {
  const PROJECT_URL = "https://cgjpyezbfvwwhazcewgt.supabase.co";
  const PUBLISHABLE_KEY = "sb_publishable_bWMpo_xraFaeAyIMIN-QfwFZ7_H";
  const BUCKET = "nexcloud-files";
  const MAX_FILE_SIZE = 25 * 1024 * 1024;
  const $ = id => document.getElementById(id);
  const status = $("drive-status");
  const list = $("drive-file-list");
  const uploadButton = $("drive-upload-button");
  const fileInput = $("drive-file-input");
  const refreshButton = $("drive-refresh-button");
  const loadMoreButton = $("drive-load-more");
  const authForm = $("auth-form");
  const authEmail = $("auth-email");
  const authPassword = $("auth-password");
  const authSignup = $("auth-signup");
  const authSignout = $("auth-signout");
  const authSubmit = $("auth-submit");
  const authMessage = $("auth-message");
  const authAccount = $("auth-account");

  if (!status || !list || !uploadButton || !fileInput || !refreshButton ||
      !loadMoreButton || !authForm || !authEmail || !authPassword ||
      !authSignup || !authSignout || !authSubmit || !authMessage || !authAccount) return;

  // This origin owns its own session. It does not depend on NEXCHAT's tab storage.
  const supabase = window.supabase?.createClient
    ? window.supabase.createClient(PROJECT_URL, PUBLISHABLE_KEY, {
        auth: {
          storage: window.sessionStorage,
          persistSession: true,
          autoRefreshToken: true,
          detectSessionInUrl: true
        }
      })
    : null;

  let currentUser = null;
  let busy = false;
  let authBusy = false;
  let accountEpoch = 0;
  const PAGE_SIZE = 100;
  let nextOffset = 0;
  let displayedCount = 0;
  let hasMore = false;

  function element(tag, className, value) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (value !== undefined) node.textContent = String(value);
    return node;
  }

  function setStatus(message, kind = "info") {
    status.textContent = message;
    status.dataset.kind = kind;
  }

  function setAuthMessage(message, kind = "info") {
    authMessage.textContent = message;
    authMessage.dataset.kind = kind;
  }

  function safeFileName(value) {
    const normalized = String(value || "file")
      .normalize("NFKC")
      .replace(/[\\/\u0000-\u001f]/g, "_")
      .replace(/\.\./g, "_")
      .replace(/[^\p{L}\p{N}._ -]/gu, "_")
      .trim()
      .replace(/\s+/g, "_")
      .slice(0, 120);
    return normalized || "file";
  }

  function formatSize(bytes) {
    const size = Number(bytes || 0);
    if (size < 1024) return size + " B";
    if (size < 1024 * 1024) return (size / 1024).toFixed(1) + " KB";
    return (size / (1024 * 1024)).toFixed(1) + " MB";
  }

  function updateAccount(session) {
    const nextUser = session?.user || null;
    if ((currentUser?.id || null) !== (nextUser?.id || null)) {
      accountEpoch += 1;
      nextOffset = 0;
      displayedCount = 0;
      hasMore = false;
    }
    currentUser = nextUser;
    const signedIn = Boolean(currentUser);
    authForm.hidden = signedIn;
    authSignout.hidden = !signedIn;
    authAccount.hidden = !signedIn;
    authAccount.textContent = signedIn ? "로그인: " + currentUser.email : "";
    uploadButton.disabled = !signedIn;
    refreshButton.disabled = !signedIn;
    if (!signedIn) {
      list.replaceChildren(element("p", "drive-empty", "NEXCLOUD 계정으로 로그인하면 내 비공개 파일을 볼 수 있습니다."));
      loadMoreButton.hidden = true;
      setStatus("로그인이 필요합니다.", "wait");
    } else {
      setAuthMessage("독립 NEXCLOUD 계정으로 연결되었습니다.", "success");
    }
  }

  function showSetupNeeded(message) {
    list.replaceChildren(element("p", "drive-empty", message));
    uploadButton.disabled = true;
    refreshButton.disabled = true;
    loadMoreButton.hidden = true;
    setStatus("저장소 설정 확인 필요", "wait");
  }

  function showError(error) {
    const message = String(error?.message || "");
    if (/bucket not found|not found|does not exist/i.test(message)) {
      showSetupNeeded("NEX DATA 저장소를 찾지 못했습니다. 관리자 설정을 확인해 주세요.");
    } else if (/too large|payload.*large|file.*size/i.test(message)) {
      setStatus("파일이 저장소의 25MB 제한을 초과했습니다.", "error");
    } else if (/row.level security|permission denied|unauthorized|forbidden/i.test(message)) {
      setStatus("파일 접근 권한을 확인하지 못했습니다. 다시 로그인한 뒤 시도해 주세요.", "error");
    } else if (/already exists|duplicate/i.test(message)) {
      setStatus("파일 저장 이름이 겹쳤습니다. 다시 업로드해 주세요.", "error");
    } else if (/fetch|network|timeout|offline/i.test(message)) {
      setStatus("네트워크 연결을 확인한 뒤 다시 시도해 주세요.", "error");
    } else {
      setStatus("요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.", "error");
    }
  }

  async function listFiles(append = false) {
    if (!supabase || !currentUser || busy) return;
    const requestUser = currentUser;
    const requestEpoch = accountEpoch;
    if (!append) {
      nextOffset = 0;
      displayedCount = 0;
      list.replaceChildren();
    }
    busy = true;
    refreshButton.disabled = true;
    loadMoreButton.disabled = true;
    setStatus(append ? "이전 파일 다음 목록을 불러오는 중..." : "파일 목록을 불러오는 중...");
    try {
      const { data, error } = await supabase.storage.from(BUCKET).list(requestUser.id, {
        limit: PAGE_SIZE,
        offset: nextOffset,
        sortBy: { column: "created_at", order: "desc" }
      });
      if (error) throw error;
      if (currentUser?.id !== requestUser.id || accountEpoch !== requestEpoch) return;
      const page = data || [];
      nextOffset += page.length;
      hasMore = page.length === PAGE_SIZE;
      const files = page.filter(item => item.id && item.name);
      if (!append && !files.length && !hasMore) {
        list.append(element("p", "drive-empty", "아직 저장된 파일이 없습니다. 파일을 올려 보세요."));
      }
      for (const file of files) {
        const path = requestUser.id + "/" + file.name;
        const row = element("article", "drive-file");
        const meta = element("div", "drive-file-meta");
        const name = element("strong", "drive-file-name", file.name);
        const detail = element("small", "", formatSize(file.metadata?.size) + " · " + (file.created_at ? new Date(file.created_at).toLocaleString("ko-KR") : "날짜 정보 없음"));
        meta.append(name, detail);
        const actions = element("div", "drive-file-actions");
        const download = element("button", "drive-action", "다운로드");
        download.type = "button";
        download.addEventListener("click", () => downloadFile(path));
        const remove = element("button", "drive-action danger", "삭제");
        remove.type = "button";
        remove.addEventListener("click", () => deleteFile(path, file.name));
        actions.append(download, remove);
        row.append(meta, actions);
        list.append(row);
      }
      displayedCount += files.length;
      loadMoreButton.hidden = !hasMore;
      loadMoreButton.disabled = !hasMore;
      setStatus(displayedCount + "개 파일 표시 · 내 계정의 비공개 파일" + (hasMore ? " · 더 많은 파일이 있습니다." : ""));
      uploadButton.disabled = false;
      refreshButton.disabled = false;
    } catch (error) {
      if (currentUser?.id === requestUser.id && accountEpoch === requestEpoch) {
        showError(error);
      }
    } finally {
      busy = false;
      if (currentUser) {
        refreshButton.disabled = false;
        loadMoreButton.disabled = !hasMore;
        if (currentUser.id !== requestUser.id || accountEpoch !== requestEpoch) {
          void listFiles();
        }
      }
    }
  }

  async function uploadFile(file) {
    if (!currentUser || !file || busy) return;
    if (file.size > MAX_FILE_SIZE) {
      setStatus("파일은 25MB 이하만 올릴 수 있습니다.", "error");
      return;
    }
    busy = true;
    uploadButton.disabled = true;
    refreshButton.disabled = true;
    setStatus("파일을 안전하게 업로드하는 중...");
    const uploadId = window.crypto?.randomUUID?.() || String(Math.random()).slice(2);
    const path = currentUser.id + "/" + Date.now() + "-" + uploadId + "-" + safeFileName(file.name);
    let uploaded = false;
    try {
      const { error } = await supabase.storage.from(BUCKET).upload(path, file, {
        cacheControl: "3600",
        contentType: file.type || "application/octet-stream",
        upsert: false
      });
      if (error) throw error;
      uploaded = true;
      setStatus("업로드가 완료되었습니다.", "success");
    } catch (error) {
      showError(error);
    } finally {
      busy = false;
      uploadButton.disabled = !currentUser;
      refreshButton.disabled = !currentUser;
      fileInput.value = "";
      if (uploaded && currentUser) await listFiles();
    }
  }

  async function downloadFile(path) {
    if (!currentUser || busy) return;
    try {
      const { data, error } = await supabase.storage.from(BUCKET).createSignedUrl(path, 60);
      if (error) throw error;
      const link = element("a", "", "");
      link.href = data.signedUrl;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      document.body.append(link);
      link.click();
      link.remove();
    } catch (error) {
      showError(error);
    }
  }

  async function deleteFile(path, name) {
    if (!currentUser || busy) return;
    if (!window.confirm("'" + name + "' 파일을 삭제할까요?")) return;
    busy = true;
    uploadButton.disabled = true;
    refreshButton.disabled = true;
    let deleted = false;
    try {
      const { error } = await supabase.storage.from(BUCKET).remove([path]);
      if (error) throw error;
      deleted = true;
      setStatus("파일을 삭제했습니다.", "success");
    } catch (error) {
      showError(error);
    } finally {
      busy = false;
      uploadButton.disabled = !currentUser;
      refreshButton.disabled = !currentUser;
      if (deleted && currentUser) await listFiles();
    }
  }

  async function submitAuth(mode) {
    if (!supabase || authBusy) return;
    const email = authEmail.value.trim();
    const password = authPassword.value;
    if (!email || !password) {
      setAuthMessage("이메일과 비밀번호를 입력해 주세요.", "error");
      return;
    }
    if (password.length < 8) {
      setAuthMessage("비밀번호는 8자 이상 입력해 주세요.", "error");
      return;
    }
    authBusy = true;
    authSubmit.disabled = true;
    authSignup.disabled = true;
    setAuthMessage(mode === "signup" ? "계정을 만드는 중..." : "로그인하는 중...");
    try {
      if (mode === "signup") {
        const { data, error } = await supabase.auth.signUp({
          email,
          password,
          options: { emailRedirectTo: window.location.origin + "/" }
        });
        if (error) throw error;
        if (data.session) {
          updateAccount(data.session);
          await listFiles();
        } else {
          setAuthMessage("가입 요청이 접수되었습니다. 이메일 인증을 완료한 뒤 이 사이트에서 로그인해 주세요. 인증 링크가 이 사이트로 돌아오도록 Supabase의 Redirect URLs 설정이 필요할 수 있습니다.", "success");
        }
      } else {
        const { data, error } = await supabase.auth.signInWithPassword({ email, password });
        if (error) throw error;
        updateAccount(data.session);
        await listFiles();
      }
    } catch (error) {
      setAuthMessage(error?.message || "계정 요청을 처리하지 못했습니다.", "error");
    } finally {
      authBusy = false;
      authSubmit.disabled = false;
      authSignup.disabled = false;
      authPassword.value = "";
    }
  }

  async function initialize() {
    if (!supabase) {
      showSetupNeeded("Supabase 인증 라이브러리를 불러오지 못했습니다.");
      setAuthMessage("로그인 서비스를 불러오지 못했습니다.", "error");
      return;
    }
    try {
      const { data, error } = await supabase.auth.getSession();
      if (error) throw error;
      updateAccount(data.session);
      if (currentUser) await listFiles();
    } catch (error) {
      updateAccount(null);
      setAuthMessage("로그인 상태를 확인하지 못했습니다. 페이지를 새로고침해 주세요.", "error");
    }
  }

  authForm.addEventListener("submit", event => {
    event.preventDefault();
    void submitAuth("signin");
  });
  authSignup.addEventListener("click", () => void submitAuth("signup"));
  authSignout.addEventListener("click", async () => {
    if (!supabase) return;
    authSignout.disabled = true;
    try {
      const { error } = await supabase.auth.signOut();
      if (error) throw error;
      setAuthMessage("로그아웃했습니다.", "success");
    } catch {
      setAuthMessage("로그아웃에 실패했습니다. 네트워크를 확인한 뒤 다시 시도해 주세요.", "error");
    } finally {
      authSignout.disabled = false;
    }
  });
  uploadButton.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", () => {
    const file = fileInput.files?.[0];
    if (file) uploadFile(file);
  });
  refreshButton.addEventListener("click", () => listFiles());
  loadMoreButton.addEventListener("click", () => listFiles(true));

  supabase?.auth.onAuthStateChange((event, session) => {
    if (event === "SIGNED_OUT") {
      updateAccount(null);
      return;
    }
    if (session?.user && (!currentUser || currentUser.id !== session.user.id)) {
      updateAccount(session);
      // Defer network work until Supabase has finished its auth-state callback.
      window.setTimeout(() => { void listFiles(); }, 0);
    }
  });

  initialize();
})();
