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

  if (!status || !list || !uploadButton || !fileInput || !refreshButton || !loadMoreButton) return;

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

  function showSignedOut() {
    currentUser = null;
    list.replaceChildren();
    const message = element("p", "drive-empty", "NEXCHAT에 로그인한 뒤 같은 탭에서 /nexcloud/를 다시 열어 주세요.");
    const link = element("a", "drive-login-link", "NEXCHAT 로그인으로 이동");
    link.href = "https://nexchat-scfk.onrender.com/";
    message.append(document.createTextNode(" 로그인 후 같은 탭에서 NEXCHAT의 /nexcloud/로 다시 들어오세요. "));
    message.append(link);
    list.append(message);
    uploadButton.disabled = true;
    refreshButton.disabled = true;
    loadMoreButton.hidden = true;
    setStatus("로그인이 필요합니다.", "wait");
  }

  function showSetupNeeded(message) {
    list.replaceChildren(element("p", "drive-empty", message));
    uploadButton.disabled = true;
    refreshButton.disabled = true;
    loadMoreButton.hidden = true;
    setStatus("저장소 설정 대기", "wait");
  }

  function showError(error) {
    const message = String(error?.message || "");
    if (/bucket not found|not found|does not exist/i.test(message)) {
      showSetupNeeded("NEX DATA 버킷이 아직 생성되지 않았습니다. 저장소 설정 SQL이 적용되면 파일 관리가 활성화됩니다.");
    } else if (/too large|payload.*large|file.*size/i.test(message)) {
      setStatus("파일이 저장소의 25MB 제한을 초과했습니다.", "error");
    } else if (/row.level security|permission denied|unauthorized|forbidden/i.test(message)) {
      setStatus("내 계정의 파일 권한을 확인하지 못했습니다. 다시 로그인한 뒤 시도해 주세요.", "error");
    } else if (/already exists|duplicate/i.test(message)) {
      setStatus("같은 파일 이름이 이미 있습니다. 다시 업로드해 주세요.", "error");
    } else if (/fetch|network|timeout|offline/i.test(message)) {
      setStatus("네트워크 연결을 확인한 뒤 다시 시도해 주세요.", "error");
    } else {
      setStatus("요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.", "error");
    }
  }

  async function listFiles(append = false) {
    if (!supabase || !currentUser || busy) return;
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
      const { data, error } = await supabase.storage.from(BUCKET).list(currentUser.id, {
        limit: PAGE_SIZE,
        offset: nextOffset,
        sortBy: { column: "created_at", order: "desc" }
      });
      if (error) throw error;
      const page = data || [];
      nextOffset += page.length;
      hasMore = page.length === PAGE_SIZE;
      const files = page.filter(item => item.id && item.name);
      if (!append && !files.length && !hasMore) {
        list.append(element("p", "drive-empty", "아직 저장된 파일이 없습니다. 파일을 올려 보세요."));
      }
      for (const file of files) {
        const path = currentUser.id + "/" + file.name;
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
      showError(error);
    } finally {
      busy = false;
      if (currentUser) {
        refreshButton.disabled = false;
        loadMoreButton.disabled = !hasMore;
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

  async function initialize() {
    if (!supabase) {
      showSetupNeeded("저장소 라이브러리를 불러오지 못했습니다.");
      return;
    }
    const { data, error } = await supabase.auth.getSession();
    if (error || !data.session?.user) {
      showSignedOut();
      return;
    }
    currentUser = data.session.user;
    uploadButton.disabled = false;
    refreshButton.disabled = false;
    await listFiles();
  }

  uploadButton.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", () => {
    const file = fileInput.files?.[0];
    if (file) uploadFile(file);
  });
  refreshButton.addEventListener("click", () => listFiles());
  loadMoreButton.addEventListener("click", () => listFiles(true));

  // Keep the drive locked immediately when the user signs out of NEXCHAT.
  // Do not await Supabase calls inside this auth callback.
  supabase?.auth.onAuthStateChange((event, session) => {
    if (event === "SIGNED_OUT") {
      showSignedOut();
      return;
    }
    if (event === "SIGNED_IN" && session?.user &&
        (!currentUser || currentUser.id !== session.user.id)) {
      currentUser = session.user;
      void listFiles();
    }
  });

  initialize();
})();
