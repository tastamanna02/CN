(() => {
  const LIGHT_AVATAR_COLORS = ["#0F766E", "#6D28D9", "#B45309", "#1D4ED8", "#BE185D"];
  const DARK_SENDER_COLORS = ["#2DD4BF", "#A78BFA", "#FBBF24", "#60A5FA", "#F472B6"];

  // DOM References
  const authScreen = document.getElementById("auth-screen");
  const chatScreen = document.getElementById("chat-screen");
  const authDot = document.getElementById("auth-dot");
  const authStatusLine = document.getElementById("auth-status-line");
  const authStatusMeta = document.getElementById("auth-status-meta");
  const authStatusDetailBtn = document.getElementById("auth-status-detail-btn");
  const authStatusDetail = document.getElementById("auth-status-detail");
  const tabLogin = document.getElementById("tab-login");
  const tabRegister = document.getElementById("tab-register");
  const loginForm = document.getElementById("login-form");
  const loginUsername = document.getElementById("login-username");
  const loginPassword = document.getElementById("login-password");
  const loginTogglePw = document.getElementById("login-toggle-pw");
  const loginError = document.getElementById("login-error");
  const loginBtn = document.getElementById("login-btn");

  const registerForm = document.getElementById("register-form");
  const regUsername = document.getElementById("reg-username");
  const regUsernameStatus = document.getElementById("reg-username-status");
  const regDisplay = document.getElementById("reg-display");
  const regPassword = document.getElementById("reg-password");
  const regTogglePw = document.getElementById("reg-toggle-pw");
  const regError = document.getElementById("reg-error");
  const regBtn = document.getElementById("reg-btn");

  const offlineBanner = document.getElementById("offline-banner");
  const offlineText = document.getElementById("offline-text");
  const appShell = document.getElementById("app-shell");

  // Rail & List Pane
  const railChats = document.getElementById("rail-chats");
  const railContacts = document.getElementById("rail-contacts");
  const railNetwork = document.getElementById("rail-network");
  const railSettings = document.getElementById("rail-settings");
  const railChatsDot = document.getElementById("rail-chats-dot");
  const railContactsDot = document.getElementById("rail-contacts-dot");

  const listTitle = document.getElementById("list-title");
  const plusBtn = document.getElementById("plus-btn");
  const plusMenu = document.getElementById("plus-menu");
  const chatSearchInput = document.getElementById("chat-search-input");
  const chatListEl = document.getElementById("chat-list");
  const meFooterBtn = document.getElementById("me-footer-btn");
  const meAvatar = document.getElementById("me-avatar");
  const meDisplay = document.getElementById("me-display");
  const meUsername = document.getElementById("me-username");

  // Conversation Pane
  const convHeader = document.getElementById("conv-header");
  const mobileBackBtn = document.getElementById("mobile-back-btn");
  const convInfoBtn = document.getElementById("conv-info-btn");
  const convAvatar = document.getElementById("conv-avatar");
  const convTitle = document.getElementById("conv-title");
  const convSubtitle = document.getElementById("conv-subtitle");
  const networkBtn = document.getElementById("network-btn");

  const emptyState = document.getElementById("empty-state");
  const welcomeHeading = document.getElementById("welcome-heading");
  const messagesArea = document.getElementById("messages-area");
  const scrollBottomBtn = document.getElementById("scroll-bottom-btn");
  const composerBar = document.getElementById("composer-bar");
  const cmdPopup = document.getElementById("cmd-popup");
  const composerForm = document.getElementById("composer-form");
  const msgInput = document.getElementById("msg-input");
  const sendBtn = document.getElementById("send-btn");

  // Network Drawer
  const drawerBackdrop = document.getElementById("drawer-backdrop");
  const networkDrawer = document.getElementById("network-drawer");
  const drawerCloseBtn = document.getElementById("drawer-close-btn");
  const tabSockets = document.getElementById("tab-sockets");
  const tabProtocol = document.getElementById("tab-protocol");
  const tabLayers = document.getElementById("tab-layers");
  const panelSockets = document.getElementById("panel-sockets");
  const panelProtocol = document.getElementById("panel-protocol");
  const panelLayers = document.getElementById("panel-layers");
  const tileBacklog = document.getElementById("tile-backlog");
  const tileEncoding = document.getElementById("tile-encoding");
  const tileThreads = document.getElementById("tile-threads");
  const tilePort = document.getElementById("tile-port");
  const eventsList = document.getElementById("events-list");
  const protoList = document.getElementById("proto-list");

  // Dialogs
  const addContactModal = document.getElementById("add-contact-modal");
  const lookupForm = document.getElementById("lookup-form");
  const lookupUsername = document.getElementById("lookup-username");
  const lookupResult = document.getElementById("lookup-result");

  const inviteModal = document.getElementById("invite-modal");
  const inviteTitle = document.getElementById("invite-title");
  const qrContainer = document.getElementById("qr-container");
  const inviteLinkInput = document.getElementById("invite-link-input");
  const inviteCopyBtn = document.getElementById("invite-copy-btn");
  const inviteMeta = document.getElementById("invite-meta");
  const inviteResetBtn = document.getElementById("invite-reset-btn");
  const inviteScanOtherBtn = document.getElementById("invite-scan-other-btn");

  const scanModal = document.getElementById("scan-modal");
  const scanVideo = document.getElementById("scan-video");
  const scanCanvas = document.getElementById("scan-canvas");
  const startCameraBtn = document.getElementById("start-camera-btn");
  const pasteInviteForm = document.getElementById("paste-invite-form");
  const pasteInviteInput = document.getElementById("paste-invite-input");
  const scanError = document.getElementById("scan-error");

  const createGroupModal = document.getElementById("create-group-modal");
  const createGroupForm = document.getElementById("create-group-form");
  const groupNameInput = document.getElementById("group-name-input");
  const groupDescInput = document.getElementById("group-desc-input");
  const visPrivateBtn = document.getElementById("vis-private-btn");
  const visPublicBtn = document.getElementById("vis-public-btn");
  const createGroupError = document.getElementById("create-group-error");

  const requestsModal = document.getElementById("requests-modal");
  const requestsBody = document.getElementById("requests-body");

  const infoModal = document.getElementById("info-modal");
  const infoTitle = document.getElementById("info-title");
  const infoBody = document.getElementById("info-body");
  const infoActions = document.getElementById("info-actions");

  const settingsModal = document.getElementById("settings-modal");
  const settingsForm = document.getElementById("settings-form");
  const settingsDisplay = document.getElementById("settings-display");
  const settingsFindMode = document.getElementById("settings-find-mode");
  const settingsTheme = document.getElementById("settings-theme");
  const blockedList = document.getElementById("blocked-list");
  const settingsAdminLink = document.getElementById("settings-admin-link");
  const settingsLogoutBtn = document.getElementById("settings-logout-btn");

  const exploreModal = document.getElementById("explore-modal");
  const exploreList = document.getElementById("explore-list");

  const redeemModal = document.getElementById("redeem-modal");
  const redeemTitle = document.getElementById("redeem-title");
  const redeemDesc = document.getElementById("redeem-desc");
  const redeemError = document.getElementById("redeem-error");
  const redeemAccept = document.getElementById("redeem-accept");

  const confirmModal = document.getElementById("confirm-modal");
  const confirmTitle = document.getElementById("confirm-title");
  const confirmMsg = document.getElementById("confirm-msg");
  const confirmOk = document.getElementById("confirm-ok");

  // State
  let ws = null;
  let eventsWs = null;
  const typingSrStatus = document.getElementById("typing-sr-status");
  const replyBar = document.getElementById("reply-bar");
  const replyBarSender = document.getElementById("reply-bar-sender");
  const replyBarSnippet = document.getElementById("reply-bar-snippet");
  const replyBarClose = document.getElementById("reply-bar-close");
  const protoPauseBtn = document.getElementById("proto-pause-btn");
  const annBanner = document.getElementById("ann-banner");
  const annBannerText = document.getElementById("ann-banner-text");
  const annBannerClose = document.getElementById("ann-banner-close");
  const reportModal = document.getElementById("report-modal");
  const reportForm = document.getElementById("report-form");
  const reportReason = document.getElementById("report-reason");
  const reportNote = document.getElementById("report-note");
  const reportFeedback = document.getElementById("report-feedback");
  let pendingReportPayload = null;
  let activeAnnId = null;

  const settingsReadReceipts = document.getElementById("settings-read-receipts");
  const settingsTyping = document.getElementById("settings-typing");
  const settingsEncryption = document.getElementById("settings-encryption");
  const encStatusPill = document.getElementById("enc-status-pill");
  const attachBtn = document.getElementById("attach-btn");
  const fileInput = document.getElementById("file-input");
  const uploadBar = document.getElementById("upload-progress-bar");
  const uploadBarLabel = document.getElementById("upload-bar-label");
  const uploadFill = document.getElementById("upload-fill");
  const corruptChunkToggle = document.getElementById("corrupt-chunk-toggle");
  const layersContent = document.getElementById("layers-content");

  let myNick = "";
  let myDisplayName = "";
  let myFindMode = "anyone_with_username";
  let mySendReadReceipts = true;
  let mySendTyping = true;
  let encryptionEnabled = true;
  try {
    const savedEnc = localStorage.getItem("netchat_enc");
    if (savedEnc === "false") encryptionEnabled = false;
  } catch {}
  let aesKey = null;
  let serverPubkeyPem = null;
  let fileAckResolver = null;
  let selectedLayerMsg = null;
  let isAdmin = false;
  let railMode = "chats"; // "chats" | "contacts"
  let activeChat = null; // null | { kind: "room"|"dm", id: string, roomId?: number }
  let groupVisibility = "private";
  let manualDisconnect = false;
  let reconnectAttempts = 0;
  let reconnectTimer = null;
  let lastTypingSent = 0;
  let typingStopTimer = null;
  let lastSrTypingAt = 0;
  let replyTarget = null;
  let protoPaused = false;
  let openBubbleMenuEl = null;
  let cmdActiveIndex = 0;
  let pendingConfirm = null;
  let themeMode = "system";
  let cameraStream = null;
  let scanTimer = null;
  let pendingInviteToken = null;
  let openDialogEl = null;
  let lastOpenerEl = null;

  const contactsMap = new Map();
  const roomsMap = new Map();
  const roomMembersCache = new Map();
  const requestsState = { incoming: [], outgoing: [] };
  const displayNames = new Map();
  const chatStore = new Map();
  const typingTimers = new Map();
  const typingByChat = new Map(); // convKey -> Map(username -> timeoutId)
  const recentRawFrames = [];

  if (window.location.pathname.startsWith("/invite/")) {
    const tok = window.location.pathname.slice("/invite/".length).trim();
    if (tok) {
      pendingInviteToken = tok;
      try { sessionStorage.setItem("pending_invite", tok); } catch {}
    }
  } else {
    try {
      const savedTok = sessionStorage.getItem("pending_invite");
      if (savedTok) pendingInviteToken = savedTok;
    } catch {}
  }

  // --- Theme ---
  function isDarkResolved() {
    if (themeMode === "dark") return true;
    if (themeMode === "light") return false;
    return Boolean(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
  }

  function applyTheme() {
    document.documentElement.setAttribute("data-theme", isDarkResolved() ? "dark" : "light");
    settingsTheme.value = themeMode;
    if (activeChat) renderActiveMessages();
  }

  function loadThemePreference() {
    try {
      const saved = localStorage.getItem("netchat_theme");
      if (saved === "light" || saved === "dark" || saved === "system") themeMode = saved;
    } catch {}
    applyTheme();
  }

  if (window.matchMedia) {
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
      if (themeMode === "system") applyTheme();
    });
  }

  // --- Accessible Dialog Focus Trap & Return ---
  function getFocusable(container) {
    return Array.from(
      container.querySelectorAll('button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')
    ).filter((el) => !el.hidden && el.offsetParent !== null);
  }

  function openDialog(modalEl, focusTarget = null) {
    if (openDialogEl && openDialogEl !== modalEl) closeDialog(openDialogEl, false);
    lastOpenerEl = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    openDialogEl = modalEl;
    modalEl.hidden = false;
    const target = focusTarget || getFocusable(modalEl)[0];
    if (target) setTimeout(() => target.focus(), 10);
  }

  function closeDialog(modalEl, restoreFocus = true) {
    if (!modalEl) return;
    if (modalEl === scanModal) stopCamera();
    modalEl.hidden = true;
    if (openDialogEl === modalEl) openDialogEl = null;
    if (restoreFocus && lastOpenerEl && document.contains(lastOpenerEl)) {
      lastOpenerEl.focus();
      lastOpenerEl = null;
    }
  }

  document.addEventListener("keydown", (e) => {
    if (e.key === "Tab" && openDialogEl && !openDialogEl.hidden) {
      const items = getFocusable(openDialogEl);
      if (items.length === 0) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    } else if (e.key === "Escape") {
      if (openDialogEl) {
        closeDialog(openDialogEl);
      } else if (!networkDrawer.hidden) {
        closeNetworkDrawer();
      } else {
        plusMenu.hidden = true;
      }
    }
  });

  // --- Helpers ---
  function hashIdx(str) {
    let h = 0;
    const s = String(str || "");
    for (let i = 0; i < s.length; i++) h = ((h << 5) - h + s.charCodeAt(i)) | 0;
    return Math.abs(h) % LIGHT_AVATAR_COLORS.length;
  }

  function avatarColor(name) {
    return LIGHT_AVATAR_COLORS[hashIdx(name)];
  }

  function senderNameColor(name) {
    return isDarkResolved() ? DARK_SENDER_COLORS[hashIdx(name)] : LIGHT_AVATAR_COLORS[hashIdx(name)];
  }

  function styleAvatar(el, label, isRoom = false) {
    const ch = String(label || "?").trim().charAt(0).toUpperCase() || "?";
    el.textContent = ch;
    el.style.backgroundColor = avatarColor(isRoom ? `room:${label}` : label);
  }

  function formatTime(tsSeconds) {
    const d = tsSeconds ? new Date(tsSeconds * 1000) : new Date();
    return d.toTimeString().slice(0, 5);
  }

  function formatDateLabel(tsSeconds) {
    const d = tsSeconds ? new Date(tsSeconds * 1000) : new Date();
    const today = new Date();
    const yest = new Date(today);
    yest.setDate(today.getDate() - 1);
    if (d.toDateString() === today.toDateString()) return "Today";
    if (d.toDateString() === yest.toDateString()) return "Yesterday";
    return d.toLocaleDateString();
  }

  function formatLogTime(tsSeconds) {
    const d = tsSeconds ? new Date(tsSeconds * 1000) : new Date();
    return d.toTimeString().slice(0, 8);
  }

  function buildWsUrl(path = "/ws") {
    const scheme = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${scheme}//${window.location.host}${path}`;
  }

  function chatKey(kind, id) {
    return `${kind}:${String(id).toLowerCase()}`;
  }

  function ensureChat(kind, id, roomId = null) {
    const key = chatKey(kind, id);
    if (!chatStore.has(key)) {
      chatStore.set(key, { kind, id, roomId, messages: [], historyLoaded: false, unread: 0, preview: "", lastTs: 0 });
    } else if (roomId && !chatStore.get(key).roomId) {
      chatStore.get(key).roomId = roomId;
    }
    return chatStore.get(key);
  }

  function appendSafeTextWithLinks(container, text) {
    const str = String(text || "");
    const urlRegex = /(https?:\/\/[^\s<>"']+)/g;
    let lastIdx = 0;
    let match;
    while ((match = urlRegex.exec(str)) !== null) {
      if (match.index > lastIdx) container.appendChild(document.createTextNode(str.slice(lastIdx, match.index)));
      const a = document.createElement("a");
      a.href = match[1];
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = match[1];
      container.appendChild(a);
      lastIdx = urlRegex.lastIndex;
    }
    if (lastIdx < str.length) container.appendChild(document.createTextNode(str.slice(lastIdx)));
  }

  async function apiJson(url, opts = {}) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || "Request failed");
    return data;
  }

  // --- Auth Screen ---
  const AUTH_RETRY_BACKOFF_SEC = [2, 4, 8, 15];
  let authRetryAttempts = 0;
  let authRetryTimer = null;
  let authCountdownTimer = null;

  function clearAuthRetryTimers() {
    if (authRetryTimer) { clearTimeout(authRetryTimer); authRetryTimer = null; }
    if (authCountdownTimer) { clearInterval(authCountdownTimer); authCountdownTimer = null; }
  }

  authStatusDetailBtn.addEventListener("click", () => {
    authStatusDetail.hidden = !authStatusDetail.hidden;
  });

  async function refreshAuthStatus() {
    clearAuthRetryTimers();
    if (authScreen.hidden) return;

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 10000);
    let wakingUp = false;
    let errCode = "Network error";

    try {
      const resp = await fetch("/api/status", { signal: controller.signal, cache: "no-store" });
      clearTimeout(timeoutId);
      if (resp.ok) {
        authRetryAttempts = 0;
        authDot.className = "status-dot";
        authStatusLine.textContent = "Server online";
        authStatusMeta.hidden = true;
        authStatusDetail.hidden = true;
        authStatusDetail.textContent = "";
        return;
      }
      errCode = `HTTP ${resp.status}`;
      wakingUp = resp.status === 502 || resp.status === 503 || resp.status === 504;
    } catch (err) {
      clearTimeout(timeoutId);
      if (err && err.name === "AbortError") {
        wakingUp = true;
        errCode = "Timeout (10s)";
      } else {
        errCode = "Network error";
      }
    }

    authDot.className = "status-dot offline";
    const prefix = wakingUp
      ? "Server is waking up (this can take up to a minute on the free plan)."
      : "Can't reach the server.";
    const delaySec = AUTH_RETRY_BACKOFF_SEC[Math.min(authRetryAttempts, AUTH_RETRY_BACKOFF_SEC.length - 1)];
    authRetryAttempts++;
    authStatusDetail.textContent = errCode;
    authStatusMeta.hidden = false;

    let remaining = delaySec;
    authStatusLine.textContent = `${prefix} Retrying in ${remaining}s...`;
    authCountdownTimer = setInterval(() => {
      remaining -= 1;
      if (remaining > 0) {
        authStatusLine.textContent = `${prefix} Retrying in ${remaining}s...`;
      } else {
        clearInterval(authCountdownTimer);
        authCountdownTimer = null;
      }
    }, 1000);

    authRetryTimer = setTimeout(() => {
      authRetryTimer = null;
      refreshAuthStatus();
    }, delaySec * 1000);
  }

  function switchAuthTab(tab) {
    const isLogin = tab === "login";
    tabLogin.classList.toggle("active", isLogin);
    tabRegister.classList.toggle("active", !isLogin);
    tabLogin.setAttribute("aria-selected", String(isLogin));
    tabRegister.setAttribute("aria-selected", String(!isLogin));
    loginForm.hidden = !isLogin;
    registerForm.hidden = isLogin;
    loginError.hidden = true;
    regError.hidden = true;
  }

  function togglePw(inputEl, btnEl) {
    const show = inputEl.type === "password";
    inputEl.type = show ? "text" : "password";
    btnEl.textContent = show ? "Hide" : "Show";
  }

  // --- Rail & List Rendering ---
  function setRailMode(mode) {
    railMode = mode;
    railChats.classList.toggle("active", mode === "chats");
    railContacts.classList.toggle("active", mode === "contacts");
    listTitle.textContent = mode === "chats" ? "Chats" : "Contacts";
    renderListPane();
  }

  function updateRailDots() {
    let anyUnread = false;
    for (const c of chatStore.values()) {
      if (c.unread > 0) { anyUnread = true; break; }
    }
    railChatsDot.hidden = !anyUnread;
    railContactsDot.hidden = requestsState.incoming.length === 0;
  }

  function renderListPane() {
    const query = chatSearchInput.value.trim().toLowerCase();
    chatListEl.textContent = "";

    const totalReqs = requestsState.incoming.length + requestsState.outgoing.length;
    if (totalReqs > 0) {
      const reqBtn = document.createElement("button");
      reqBtn.type = "button";
      reqBtn.className = "requests-row";
      const left = document.createElement("span");
      left.className = "requests-row-left";
      left.textContent = "Contact requests";
      const badge = document.createElement("span");
      badge.className = "req-count-badge";
      badge.textContent = String(totalReqs);
      reqBtn.appendChild(left);
      reqBtn.appendChild(badge);
      reqBtn.addEventListener("click", openRequestsModal);
      chatListEl.appendChild(reqBtn);
    }

    for (const c of contactsMap.values()) ensureChat("dm", c.username);
    for (const r of roomsMap.values()) ensureChat("room", r.name, r.id);

    const items = Array.from(chatStore.values()).filter((c) => {
      if (c.kind === "dm" && !contactsMap.has(c.id.toLowerCase())) return false;
      if (c.kind === "room" && (railMode === "contacts" || !roomsMap.has(c.id.toLowerCase()))) return false;
      if (!query) return true;
      const label = c.kind === "dm" ? (displayNames.get(c.id) || c.id) : c.id;
      return label.toLowerCase().includes(query) || c.id.toLowerCase().includes(query);
    });

    items.sort((a, b) => (b.lastTs || 0) - (a.lastTs || 0) || a.id.localeCompare(b.id));

    if (items.length === 0 && totalReqs === 0) {
      const p = document.createElement("p");
      p.className = "list-empty-msg";
      p.textContent = query ? "No matching chats." : "No chats yet. Start with the cards on the right.";
      chatListEl.appendChild(p);
      updateRailDots();
      return;
    }

    for (const item of items) {
      const isSelected = activeChat && activeChat.kind === item.kind && activeChat.id.toLowerCase() === item.id.toLowerCase();
      const row = document.createElement("button");
      row.type = "button";
      row.className = isSelected ? "chat-row active" : "chat-row";
      row.setAttribute("role", "option");
      row.setAttribute("aria-selected", String(Boolean(isSelected)));

      const label = item.kind === "room" ? item.id : (displayNames.get(item.id) || item.id);
      const av = document.createElement("div");
      av.className = "avatar";
      styleAvatar(av, label, item.kind === "room");
      if (item.kind === "dm") {
        const cmeta = contactsMap.get(item.id.toLowerCase());
        if (cmeta && cmeta.online) {
          const dot = document.createElement("span");
          dot.className = "avatar-online-dot";
          av.appendChild(dot);
        }
      }
      row.appendChild(av);

      const main = document.createElement("div");
      main.className = "chat-row-main";
      const top = document.createElement("div");
      top.className = "chat-row-top";
      const nameEl = document.createElement("span");
      nameEl.className = "chat-row-name";
      nameEl.textContent = label;
      const timeEl = document.createElement("span");
      timeEl.className = "chat-row-time";
      timeEl.textContent = item.lastTs ? formatTime(item.lastTs) : "";
      top.appendChild(nameEl);
      top.appendChild(timeEl);

      const bottom = document.createElement("div");
      bottom.className = "chat-row-bottom";
      const prevEl = document.createElement("span");
      prevEl.className = "chat-row-preview";
      const convTypers = typingByChat.get(`${item.kind}:${item.id.toLowerCase()}`);
      if (convTypers && convTypers.size > 0) {
        prevEl.textContent = "typing...";
        prevEl.style.color = "var(--accent)";
        prevEl.style.fontWeight = "600";
      } else if (item.preview) {
        if (item.lastMine && item.lastStatus) {
          const tick = makeTickSvg(item.lastStatus);
          tick.style.marginRight = "4px";
          bottom.appendChild(tick);
        }
        prevEl.textContent = item.preview;
      } else if (item.kind === "room") {
        const rmeta = roomsMap.get(item.id.toLowerCase());
        prevEl.textContent = `${rmeta ? rmeta.member_count : 1} members \u00B7 ${rmeta ? rmeta.visibility : "private"}`;
      } else {
        const cmeta = contactsMap.get(item.id.toLowerCase());
        prevEl.textContent = cmeta && cmeta.online ? "online" : "offline";
      }
      bottom.appendChild(prevEl);

      if (item.unread > 0) {
        const pill = document.createElement("span");
        pill.className = "unread-pill";
        pill.textContent = String(item.unread);
        bottom.appendChild(pill);
      }

      main.appendChild(top);
      main.appendChild(bottom);
      row.appendChild(main);

      row.addEventListener("click", () => selectChat(item.kind, item.id));
      row.addEventListener("keydown", (e) => {
        if (e.key === "ArrowDown" && row.nextElementSibling) {
          e.preventDefault();
          row.nextElementSibling.focus();
        } else if (e.key === "ArrowUp" && row.previousElementSibling) {
          e.preventDefault();
          row.previousElementSibling.focus();
        }
      });
      chatListEl.appendChild(row);
    }
    updateRailDots();
  }

  // --- Conversation Pane ---
  function syncConversationVisibility() {
    if (!activeChat) {
      convHeader.hidden = true;
      emptyState.hidden = false;
      welcomeHeading.textContent = `Welcome, ${myDisplayName || myNick}`;
      messagesArea.hidden = true;
      composerBar.hidden = true;
      return;
    }
    convHeader.hidden = false;
    emptyState.hidden = true;
    updateEncPill();
    messagesArea.hidden = false;
    composerBar.hidden = false;
    updateConversationHeader();
  }

  function updateConversationHeader() {
    if (!activeChat) return;
    if (activeChat.kind === "room") {
      styleAvatar(convAvatar, activeChat.id, true);
      convTitle.textContent = activeChat.id;
    } else {
      const label = displayNames.get(activeChat.id) || activeChat.id;
      styleAvatar(convAvatar, label, false);
      convTitle.textContent = label;
    }
    updateConversationSubtitle();
  }

  function makeTickSvg(status) {
    const span = document.createElement("span");
    const isRead = status === "read";
    const isDeliv = status === "delivered";
    span.className = `tick-icon${isRead ? " read" : ""}`;
    const label = isRead ? "Read" : (isDeliv ? "Delivered" : "Sent");
    span.setAttribute("aria-label", label);
    span.title = label;
    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("width", isDeliv || isRead ? "16" : "13");
    svg.setAttribute("height", "12");
    svg.setAttribute("viewBox", isDeliv || isRead ? "0 0 20 14" : "0 0 14 14");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.9");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    const p1 = document.createElementNS(svgNS, "polyline");
    p1.setAttribute("points", "1.5 7.5 5 11 12.5 3");
    svg.appendChild(p1);
    if (isDeliv || isRead) {
      const p2 = document.createElementNS(svgNS, "polyline");
      p2.setAttribute("points", "7.5 7.5 11 11 18.5 3");
      svg.appendChild(p2);
    }
    span.appendChild(svg);
    return span;
  }

  function updateDocumentTitle() {
    let totalUnread = 0;
    for (const c of chatStore.values()) totalUnread += c.unread || 0;
    document.title = (document.hidden && totalUnread > 0) ? `(${totalUnread}) NetChat` : "NetChat";
  }

  function setReplyTarget(m) {
    if (!m || !m.id) return;
    const sName = displayNames.get(m.sender) || m.sender;
    replyTarget = {
      id: m.id,
      sender: m.sender,
      display_name: sName,
      snippet: String(m.text || "").slice(0, 80),
    };
    replyBarSender.textContent = sName;
    replyBarSender.style.color = senderNameColor(m.sender);
    replyBarSnippet.textContent = replyTarget.snippet;
    replyBar.hidden = false;
    msgInput.focus();
  }

  function clearReplyTarget() {
    replyTarget = null;
    replyBar.hidden = true;
    replyBarSender.textContent = "";
    replyBarSnippet.textContent = "";
  }

  function jumpToMessage(msgId) {
    const el = messagesArea.querySelector(`[data-msg-id="${msgId}"]`);
    if (!el) return;
    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollIntoView({ block: "center", behavior: reduced ? "auto" : "smooth" });
    el.classList.add("highlight-msg");
    setTimeout(() => el.classList.remove("highlight-msg"), 1500);
  }

  function sendReadIfVisible() {
    if (!activeChat || document.hidden || !mySendReadReceipts) return;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    const chat = ensureChat(activeChat.kind, activeChat.id, activeChat.roomId);
    let maxId = 0;
    for (const m of chat.messages) {
      if (m.id && m.sender !== myNick && m.id > maxId) maxId = m.id;
    }
    if (maxId > (chat.lastSentReadId || 0)) {
      chat.lastSentReadId = maxId;
      const pkt = activeChat.kind === "dm"
        ? { type: "read", to: activeChat.id, up_to_message_id: maxId }
        : { type: "read", room: activeChat.id, up_to_message_id: maxId };
      const raw = JSON.stringify(pkt);
      ws.send(raw);
      recordRawFrame("TX", raw);
    }
  }

  function updateConversationSubtitle() {
    if (!activeChat) return;
    const convKey = `${activeChat.kind}:${activeChat.id.toLowerCase()}`;
    const activeMap = typingByChat.get(convKey);
    const typingUsers = activeMap ? Array.from(activeMap.keys()) : [];
    if (typingUsers.length > 0) {
      convSubtitle.className = "conv-subtitle typing";
      if (activeChat.kind === "dm") {
        convSubtitle.textContent = "typing...";
      } else if (typingUsers.length === 1) {
        convSubtitle.textContent = `${displayNames.get(typingUsers[0]) || typingUsers[0]} is typing...`;
      } else if (typingUsers.length === 2) {
        const n1 = displayNames.get(typingUsers[0]) || typingUsers[0];
        const n2 = displayNames.get(typingUsers[1]) || typingUsers[1];
        convSubtitle.textContent = `${n1} and ${n2} are typing...`;
      } else {
        convSubtitle.textContent = `${typingUsers.length} people are typing...`;
      }
      return;
    }
    convSubtitle.className = "conv-subtitle";
    if (activeChat.kind === "room") {
      const rmeta = roomsMap.get(activeChat.id.toLowerCase());
      const cached = roomMembersCache.get(activeChat.roomId);
      if (cached && cached.length > 0) {
        const names = cached
          .map((m) => (m.username === myNick ? "you" : (m.display_name || m.username)))
          .slice(0, 3);
        convSubtitle.textContent = `${names.join(", ")} \u00B7 ${rmeta ? rmeta.visibility : "private"} group`;
      } else {
        convSubtitle.textContent = `${rmeta ? rmeta.member_count : 1} members \u00B7 ${rmeta ? rmeta.visibility : "private"} group`;
      }
    } else {
      const cmeta = contactsMap.get(activeChat.id.toLowerCase());
      convSubtitle.textContent = cmeta && cmeta.online ? "online" : "offline";
    }
  }

  async function selectChat(kind, id, skipHash = false) {
    const rmeta = kind === "room" ? roomsMap.get(id.toLowerCase()) : null;
    const chat = ensureChat(kind, id, rmeta ? rmeta.id : null);
    const prevUnreadCount = chat.unread || 0;
    chat.unread = 0;
    clearReplyTarget();
    activeChat = { kind, id: rmeta ? rmeta.name : id, roomId: chat.roomId };
    if (!skipHash) {
      const targetHash = `#/chat/${kind}/${encodeURIComponent(activeChat.id)}`;
      if (window.location.hash !== targetHash) {
        try { history.pushState({ chat: activeChat }, "", targetHash); } catch {}
      }
    }
    syncConversationVisibility();
    renderListPane();
    updateDocumentTitle();

    if (kind === "room" && chat.roomId && !roomMembersCache.has(chat.roomId)) {
      apiJson(`/api/rooms/${chat.roomId}/members`)
        .then((d) => {
          roomMembersCache.set(chat.roomId, d.members || []);
          updateConversationSubtitle();
        })
        .catch(() => {});
    }

    if (!chat.historyLoaded) {
      try {
        const url = kind === "room"
          ? `/api/rooms/${chat.roomId}/messages`
          : `/api/dm/${encodeURIComponent(id)}/messages`;
        const data = await apiJson(url);
        chat.messages = (data.messages || []).map((m) => ({
          id: m.id,
          kind: "msg",
          sender: m.sender,
          transport: "WS",
          text: m.text,
          ts: m.ts,
          reply_to_id: m.reply_to_id || null,
          reply_to: m.reply_to || null,
          status: m.status || "sent",
          read_by: m.read_by || [],
          client_msg_id: m.client_msg_id || null,
        }));
        chat.historyLoaded = true;
      } catch {}
    }

    renderActiveMessages(prevUnreadCount);
    if (prevUnreadCount === 0) chat.firstUnreadId = null;
    sendReadIfVisible();
    appShell.classList.add("mobile-chat-open");
    msgInput.focus();
  }

  function isNearBottom() {
    return messagesArea.scrollHeight - messagesArea.scrollTop - messagesArea.clientHeight < 64;
  }

  function closeBubbleMenu() {
    if (openBubbleMenuEl) {
      openBubbleMenuEl.remove();
      openBubbleMenuEl = null;
    }
  }

  function renderActiveMessages(unreadBannerCount = 0) {
    if (!activeChat) return;
    closeBubbleMenu();
    const chat = ensureChat(activeChat.kind, activeChat.id, activeChat.roomId);
    messagesArea.textContent = "";

    if (chat.messages.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-chat-msg";
      empty.textContent = "No messages yet. Say hi!";
      messagesArea.appendChild(empty);
      scrollBottomBtn.hidden = true;
      return;
    }

    let lastDate = null;
    let lastSender = null;
    let dividerEl = null;
    for (const m of chat.messages) {
      if (unreadBannerCount > 0 && chat.firstUnreadId && m.id === chat.firstUnreadId && !dividerEl) {
        dividerEl = document.createElement("div");
        dividerEl.className = "unread-divider";
        dividerEl.textContent = `${unreadBannerCount} unread message${unreadBannerCount === 1 ? "" : "s"}`;
        messagesArea.appendChild(dividerEl);
      }

      const dLabel = formatDateLabel(m.ts);
      if (dLabel !== lastDate) {
        lastDate = dLabel;
        lastSender = null;
        const sep = document.createElement("div");
        sep.className = "date-sep";
        sep.textContent = dLabel;
        messagesArea.appendChild(sep);
      }

      if (m.kind === "system") {
        lastSender = null;
        const pill = document.createElement("div");
        pill.className = "sys-pill";
        pill.textContent = m.text;
        messagesArea.appendChild(pill);
        continue;
      }

      if (m.kind === "announce") {
        lastSender = null;
        const box = document.createElement("div");
        box.className = "announce-pill";
        const lbl = document.createElement("div");
        lbl.className = "announce-label";
        lbl.textContent = `Announcement \u00B7 ${displayNames.get(m.sender) || m.sender}`;
        const body = document.createElement("div");
        body.setAttribute("dir", "auto");
        appendSafeTextWithLinks(body, m.text);
        box.appendChild(lbl);
        box.appendChild(body);
        messagesArea.appendChild(box);
        continue;
      }

      const isOut = m.sender === myNick;
      const isFirstInRun = lastSender !== m.sender;
      lastSender = m.sender;

      const group = document.createElement("div");
      group.className = `bubble-group ${isOut ? "out" : "in"}${isFirstInRun ? " first-run" : " tight"}`;

      if (!isOut && activeChat.kind === "room" && isFirstInRun) {
        const senderRow = document.createElement("div");
        senderRow.className = "bubble-sender";
        const nameSpan = document.createElement("span");
        nameSpan.style.color = senderNameColor(m.sender);
        nameSpan.textContent = displayNames.get(m.sender) || m.sender;
        senderRow.appendChild(nameSpan);
        if (m.transport === "TCP") {
          const tcp = document.createElement("span");
          tcp.className = "tcp-tag";
          tcp.textContent = "TCP";
          tcp.title = "Connected from a terminal TCP client";
          senderRow.appendChild(tcp);
        }
        group.appendChild(senderRow);
      }

      const rowWrap = document.createElement("div");
      rowWrap.className = "bubble-row-wrap";

      const bubble = document.createElement("div");
      bubble.className = "bubble";
      bubble.tabIndex = 0;
      if (m.id) bubble.dataset.msgId = String(m.id);

      if (m.reply_to) {
        const qBtn = document.createElement("button");
        qBtn.type = "button";
        qBtn.className = "reply-quote";
        const qSender = document.createElement("span");
        qSender.className = "reply-quote-sender";
        qSender.style.color = senderNameColor(m.reply_to.sender || "");
        qSender.textContent = m.reply_to.display_name || m.reply_to.sender || "Unknown";
        const qSnip = document.createElement("span");
        qSnip.className = "reply-quote-snippet";
        qSnip.textContent = m.reply_to.snippet || "";
        qBtn.appendChild(qSender);
        qBtn.appendChild(qSnip);
        qBtn.addEventListener("click", (ev) => {
          ev.stopPropagation();
          jumpToMessage(m.reply_to.id);
        });
        bubble.appendChild(qBtn);
      } else if (m.reply_to_id) {
        const qDead = document.createElement("div");
        qDead.className = "reply-quote";
        const qSnip = document.createElement("span");
        qSnip.className = "reply-quote-snippet";
        qSnip.textContent = "Original message unavailable";
        qDead.appendChild(qSnip);
        bubble.appendChild(qDead);
      }

      const textDiv = document.createElement("div");
      textDiv.setAttribute("dir", "auto");
      appendSafeTextWithLinks(textDiv, m.text);
      bubble.appendChild(textDiv);

      const meta = document.createElement("div");
      meta.className = "bubble-meta";
      const timeSpan = document.createElement("span");
      timeSpan.className = "bubble-time";
      timeSpan.textContent = formatTime(m.ts);
      meta.appendChild(timeSpan);
      if (isOut) {
        if (m.status === "failed") {
          const failBtn = document.createElement("button");
          failBtn.type = "button";
          failBtn.className = "send-failed-btn";
          failBtn.textContent = "! Tap to retry";
          failBtn.addEventListener("click", (ev) => {
            ev.stopPropagation();
            if (!ws || ws.readyState !== WebSocket.OPEN) return;
            m.status = "sending";
            const pkt = activeChat.kind === "dm"
              ? { type: "chat", to: activeChat.id, text: m.text, client_msg_id: m.client_msg_id, reply_to: m.reply_to ? m.reply_to.id : undefined }
              : { type: "chat", room: activeChat.id, text: m.text, client_msg_id: m.client_msg_id, reply_to: m.reply_to ? m.reply_to.id : undefined };
            ws.send(JSON.stringify(pkt));
            renderActiveMessages();
          });
          meta.appendChild(failBtn);
        } else {
          meta.appendChild(makeTickSvg(m.status || "sent"));
        }
      }
      bubble.appendChild(meta);

      // Mobile swipe-to-reply (50px threshold)
      let touchStartX = 0;
      let touchStartY = 0;
      bubble.addEventListener("touchstart", (ev) => {
        if (ev.touches.length !== 1) return;
        touchStartX = ev.touches[0].clientX;
        touchStartY = ev.touches[0].clientY;
      }, { passive: true });
      bubble.addEventListener("touchmove", (ev) => {
        if (!touchStartX || ev.touches.length !== 1) return;
        const dx = ev.touches[0].clientX - touchStartX;
        const dy = Math.abs(ev.touches[0].clientY - touchStartY);
        if (dx > 12 && dy < 30) {
          bubble.style.transform = `translateX(${Math.min(60, dx)}px)`;
        }
      }, { passive: true });
      bubble.addEventListener("touchend", (ev) => {
        const dx = ev.changedTouches[0].clientX - touchStartX;
        bubble.style.transform = "";
        touchStartX = 0;
        if (dx >= 50 && m.id) setReplyTarget(m);
      });

      const openMenu = (ev) => {
        ev.stopPropagation();
        closeBubbleMenu();
        const menu = document.createElement("div");
        menu.className = "bubble-menu";
        menu.setAttribute("role", "menu");

        if (m.id) {
          const rBtn = document.createElement("button");
          rBtn.type = "button";
          rBtn.className = "menu-item";
          rBtn.textContent = "Reply";
          rBtn.addEventListener("click", () => { closeBubbleMenu(); setReplyTarget(m); });
          menu.appendChild(rBtn);
        }
        const cBtn = document.createElement("button");
        cBtn.type = "button";
        cBtn.className = "menu-item";
        cBtn.textContent = "Copy";
        cBtn.addEventListener("click", () => {
          closeBubbleMenu();
          if (navigator.clipboard) navigator.clipboard.writeText(m.text || "").catch(() => {});
        });
        menu.appendChild(cBtn);

        if (!isOut && m.id) {
          const repBtn = document.createElement("button");
          repBtn.type = "button";
          repBtn.className = "menu-item";
          repBtn.textContent = "Report";
          repBtn.addEventListener("click", () => {
            closeBubbleMenu();
            openReportModal({ kind: "message", message_id: m.id });
          });
          menu.appendChild(repBtn);
        }

        if (isOut && activeChat.kind === "room" && Array.isArray(m.read_by) && m.read_by.length > 0) {
          const rbBtn = document.createElement("button");
          rbBtn.type = "button";
          rbBtn.className = "menu-item";
          rbBtn.textContent = `Read by (${m.read_by.length})`;
          rbBtn.addEventListener("click", () => {
            closeBubbleMenu();
            const names = m.read_by.map((r) => `${r.display_name || r.username} (@${r.username})`).join(", ");
            openConfirmModal("Read by", names, () => {});
          });
          menu.appendChild(rbBtn);
        }

        rowWrap.appendChild(menu);
        openBubbleMenuEl = menu;
      };

      bubble.addEventListener("keydown", (ev) => {
        if ((ev.key === "r" || ev.key === "R") && m.id) {
          ev.preventDefault();
          setReplyTarget(m);
        } else if (ev.key === "Enter") {
          ev.preventDefault();
          openMenu(ev);
        }
      });

      rowWrap.appendChild(bubble);
      bubble.addEventListener("click", () => {
        selectedLayerMsg = m;
        renderLayersTab(m);
      });

      if (m.id) {
        const actBtn = document.createElement("button");
        actBtn.type = "button";
        actBtn.className = "bubble-actions-btn";
        actBtn.setAttribute("aria-label", "Reply or message actions");
        actBtn.title = "Reply";
        const svgNS = "http://www.w3.org/2000/svg";
        const svg = document.createElementNS(svgNS, "svg");
        svg.setAttribute("width", "14");
        svg.setAttribute("height", "14");
        svg.setAttribute("viewBox", "0 0 24 24");
        svg.setAttribute("fill", "none");
        svg.setAttribute("stroke", "currentColor");
        svg.setAttribute("stroke-width", "2");
        const path = document.createElementNS(svgNS, "path");
        path.setAttribute("d", "M9 17l-5-5 5-5M4 12h11a4 4 0 0 1 4 4v1");
        svg.appendChild(path);
        actBtn.appendChild(svg);
        actBtn.addEventListener("click", openMenu);
        rowWrap.appendChild(actBtn);
      }

      group.appendChild(rowWrap);
      messagesArea.appendChild(group);
    }

    const convKey = `${activeChat.kind}:${activeChat.id.toLowerCase()}`;
    const activeTypers = typingByChat.get(convKey);
    if (activeTypers && activeTypers.size > 0) {
      const names = Array.from(activeTypers.keys()).map((u) => displayNames.get(u) || u);
      const tBubble = document.createElement("div");
      tBubble.className = "typing-bubble";
      tBubble.textContent = names.length === 1
        ? `${names[0]} is typing...`
        : `${names.slice(0, 2).join(", ")} ${names.length > 2 ? `and ${names.length - 2} more ` : ""}typing...`;
      messagesArea.appendChild(tBubble);
    }

    if (dividerEl) {
      dividerEl.scrollIntoView({ block: "center" });
    } else {
      messagesArea.scrollTop = messagesArea.scrollHeight;
    }
    scrollBottomBtn.hidden = true;
  }

  function pushMessageToChat(kind, id, entry) {
    const stick = isNearBottom();
    const chat = ensureChat(kind, id);
    if (entry.client_msg_id) {
      const idx = chat.messages.findIndex((m) => m.client_msg_id && m.client_msg_id === entry.client_msg_id);
      if (idx !== -1) {
        const existing = chat.messages[idx];
        existing.id = entry.id || existing.id;
        existing.ts = entry.ts || existing.ts;
        existing.reply_to = entry.reply_to || existing.reply_to;
        if (existing.status === "sending" || existing.status === "failed") {
          existing.status = entry.status || "sent";
        }
        chat.lastTs = existing.ts;
        chat.lastMine = existing.sender === myNick;
        chat.lastStatus = existing.status;
        renderListPane();
        if (activeChat && activeChat.kind === kind && activeChat.id.toLowerCase() === id.toLowerCase()) {
          renderActiveMessages();
        }
        return;
      }
    }

    chat.messages.push(entry);
    if (entry.text) {
      chat.preview = entry.sender && entry.kind === "msg"
        ? `${displayNames.get(entry.sender) || entry.sender}: ${entry.text}`
        : entry.text;
    }
    chat.lastTs = entry.ts || Date.now() / 1000;
    chat.lastMine = entry.sender === myNick && entry.kind === "msg";
    chat.lastStatus = entry.status || "sent";

    const isViewing = activeChat && activeChat.kind === kind && activeChat.id.toLowerCase() === id.toLowerCase() && !document.hidden;
    if (!isViewing && entry.kind === "msg" && entry.sender !== myNick) {
      if (chat.unread === 0 && entry.id) chat.firstUnreadId = entry.id;
      chat.unread += 1;
    }
    renderListPane();
    updateDocumentTitle();
    if (activeChat && activeChat.kind === kind && activeChat.id.toLowerCase() === id.toLowerCase()) {
      renderActiveMessages();
      if (!stick) scrollBottomBtn.hidden = false;
      sendReadIfVisible();
    }
  }

  // --- Composer & Slash Commands ---
  function getAvailableCommands() {
    const cmds = [{ cmd: "/msg", syntax: "/msg <username> <text>", help: "Message an accepted contact" }];
    if (activeChat && activeChat.kind === "room") {
      const rmeta = roomsMap.get(activeChat.id.toLowerCase());
      if (rmeta && (rmeta.my_role === "owner" || rmeta.my_role === "admin")) {
        cmds.push({ cmd: "/announce", syntax: "/announce <text>", help: "Announce to this group" });
      }
    }
    if (isAdmin) {
      cmds.push(
        { cmd: "/kick", syntax: "/kick <username>", help: "Kick user (admin)" },
        { cmd: "/ban", syntax: "/ban <username>", help: "Ban user (admin)" }
      );
    }
    return cmds;
  }

  function renderCmdPopup() {
    const val = msgInput.value;
    if (!val.startsWith("/") || val.includes(" ")) {
      cmdPopup.hidden = true;
      return;
    }
    const matches = getAvailableCommands().filter((c) => c.cmd.startsWith(val.toLowerCase()));
    if (matches.length === 0) {
      cmdPopup.hidden = true;
      return;
    }
    if (cmdActiveIndex >= matches.length) cmdActiveIndex = 0;
    cmdPopup.textContent = "";
    matches.forEach((item, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = idx === cmdActiveIndex ? "cmd-option active" : "cmd-option";
      const left = document.createElement("span");
      left.className = "cmd-syntax";
      left.textContent = item.syntax;
      const right = document.createElement("span");
      right.className = "cmd-help";
      right.textContent = item.help;
      btn.appendChild(left);
      btn.appendChild(right);
      btn.addEventListener("click", () => {
        msgInput.value = `${item.cmd} `;
        cmdPopup.hidden = true;
        msgInput.focus();
        autoGrowComposer();
      });
      cmdPopup.appendChild(btn);
    });
    cmdPopup.hidden = false;
  }

  function autoGrowComposer() {
    msgInput.style.height = "auto";
    msgInput.style.height = `${Math.min(112, msgInput.scrollHeight)}px`;
    sendBtn.disabled = msgInput.value.trim().length === 0;
  }

  function sendTypingSignal(state) {
    if (!mySendTyping || !activeChat || !ws || ws.readyState !== WebSocket.OPEN) return;
    const pkt = activeChat.kind === "dm"
      ? { type: "typing", to: activeChat.id, state }
      : { type: "typing", room: activeChat.id, state };
    const raw = JSON.stringify(pkt);
    ws.send(raw);
    recordRawFrame("TX", raw);
  }

  msgInput.addEventListener("input", () => {
    autoGrowComposer();
    renderCmdPopup();
    const now = Date.now();
    if (activeChat && ws && ws.readyState === WebSocket.OPEN && !msgInput.value.startsWith("/") && msgInput.value.trim()) {
      if (now - lastTypingSent > 2000) {
        lastTypingSent = now;
        sendTypingSignal("start");
      }
      if (typingStopTimer) clearTimeout(typingStopTimer);
      typingStopTimer = setTimeout(() => {
        typingStopTimer = null;
        lastTypingSent = 0;
        sendTypingSignal("stop");
      }, 4000);
    }
  });

  msgInput.addEventListener("keydown", (e) => {
    if (!cmdPopup.hidden) {
      const opts = cmdPopup.querySelectorAll(".cmd-option");
      if (e.key === "ArrowDown") { e.preventDefault(); cmdActiveIndex = (cmdActiveIndex + 1) % opts.length; renderCmdPopup(); return; }
      if (e.key === "ArrowUp") { e.preventDefault(); cmdActiveIndex = (cmdActiveIndex - 1 + opts.length) % opts.length; renderCmdPopup(); return; }
      if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); if (opts[cmdActiveIndex]) opts[cmdActiveIndex].click(); return; }
      if (e.key === "Escape") { e.preventDefault(); cmdPopup.hidden = true; return; }
    }
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      composerForm.requestSubmit();
    }
  });

  const CRC32_TABLE = (() => {
    const t = new Uint32Array(256);
    for (let i = 0; i < 256; i++) {
      let c = i;
      for (let j = 0; j < 8; j++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
      t[i] = c >>> 0;
    }
    return t;
  })();

  function crc32Bytes(u8) {
    let crc = 0xffffffff;
    for (let i = 0; i < u8.length; i++) crc = CRC32_TABLE[(crc ^ u8[i]) & 0xff] ^ (crc >>> 8);
    return (crc ^ 0xffffffff) >>> 0;
  }

  function crc32Text(str) {
    return crc32Bytes(new TextEncoder().encode(str));
  }

  function bytesToB64(u8) {
    let bin = "";
    for (let i = 0; i < u8.length; i++) bin += String.fromCharCode(u8[i]);
    return btoa(bin);
  }

  function b64ToBytes(b64) {
    const bin = atob(b64);
    const u8 = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
    return u8;
  }

  function updateEncPill() {
    if (!encStatusPill) return;
    if (!activeChat) { encStatusPill.hidden = true; return; }
    encStatusPill.hidden = false;
    if (encryptionEnabled && aesKey) {
      encStatusPill.textContent = "AES-256-GCM";
      encStatusPill.style.color = "var(--accent)";
    } else {
      encStatusPill.textContent = "Plaintext";
      encStatusPill.style.color = "var(--muted)";
    }
  }

  async function performKeyExchange(pem) {
    if (!pem || !window.crypto || !window.crypto.subtle) return;
    try {
      const b64 = pem.replace(/-----[^-]+-----/g, "").replace(/\s+/g, "");
      const der = b64ToBytes(b64);
      const rsaPub = await crypto.subtle.importKey(
        "spki",
        der.buffer,
        { name: "RSA-OAEP", hash: "SHA-256" },
        false,
        ["encrypt"]
      );
      const key = await crypto.subtle.generateKey({ name: "AES-GCM", length: 256 }, true, ["encrypt", "decrypt"]);
      const rawAes = new Uint8Array(await crypto.subtle.exportKey("raw", key));
      const encKey = new Uint8Array(await crypto.subtle.encrypt({ name: "RSA-OAEP" }, rsaPub, rawAes));
      aesKey = key;
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "key", enc_key: bytesToB64(encKey) }));
        if (!encryptionEnabled) {
          ws.send(JSON.stringify({ type: "enc_toggle", enabled: false }));
        }
      }
      updateEncPill();
    } catch {
      aesKey = null;
      updateEncPill();
    }
  }

  async function encryptChatText(plaintext) {
    const nonce = crypto.getRandomValues(new Uint8Array(12));
    const ctBuf = await crypto.subtle.encrypt(
      { name: "AES-GCM", iv: nonce },
      aesKey,
      new TextEncoder().encode(plaintext)
    );
    return { nonce: bytesToB64(nonce), ct: bytesToB64(new Uint8Array(ctBuf)) };
  }

  async function decryptChatText(nonceB64, ctB64) {
    const nonce = b64ToBytes(nonceB64);
    const ct = b64ToBytes(ctB64);
    const ptBuf = await crypto.subtle.decrypt({ name: "AES-GCM", iv: nonce }, aesKey, ct);
    return new TextDecoder().decode(ptBuf);
  }

  function renderLayersTab(m) {
    if (!layersContent) return;
    layersContent.textContent = "";
    if (!m) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "Click any message bubble in a chat to inspect its OSI/TCP-IP layers.";
      layersContent.appendChild(p);
      return;
    }
    const payloadBytes = new TextEncoder().encode(m.text || "").length;
    const crcHex = `0x${((m.crc !== undefined ? m.crc : crc32Text(m.text || "")) >>> 0).toString(16).padStart(8, "0")}`;
    const isTcp = m.transport === "TCP";
    const port = isTcp ? "55555" : (window.location.port || (window.location.protocol === "https:" ? "443" : "80"));
    const cards = [
      ["Layer 7 \u00B7 Application", `JSON (UTF-8) \u00B7 CRC32: ${crcHex} \u00B7 ${m.enc ? "AES-256-GCM (RSA-2048 OAEP key)" : "Plaintext"} \u00B7 Sender: @${m.sender} \u00B7 Payload: ${payloadBytes} bytes`],
      ["Layer 4 \u00B7 Transport", `${isTcp ? "Raw TCP Socket (SOCK_STREAM)" : "WebSocket (RFC 6455) over TCP"} \u00B7 Framing: \\n-delimited \u00B7 Port: ${port}`],
      ["Layer 3 \u00B7 Network", `IPv4 (AF_INET) \u00B7 Host: ${window.location.hostname || "localhost"}`],
      ["Layer 2 \u00B7 Link", "Ethernet / Loopback (IEEE 802.3) \u00B7 Frame MTU: 1500 bytes"],
    ];
    for (const [title, detail] of cards) {
      const c = document.createElement("div");
      c.className = "layer-card";
      const t = document.createElement("div");
      t.className = "layer-title";
      t.textContent = title;
      const d = document.createElement("div");
      d.className = "layer-detail";
      d.textContent = detail;
      c.appendChild(t);
      c.appendChild(d);
      layersContent.appendChild(c);
    }
  }

  function waitForFileAck(expectedSeq, timeoutMs = 2000) {
    return new Promise((resolve) => {
      const timer = setTimeout(() => { fileAckResolver = null; resolve(null); }, timeoutMs);
      fileAckResolver = (ack) => {
        if (ack.seq === expectedSeq) {
          clearTimeout(timer);
          fileAckResolver = null;
          resolve(ack);
        }
      };
    });
  }

  async function sendFileStopAndWait(file) {
    if (!file || !ws || ws.readyState !== WebSocket.OPEN || !activeChat) return;
    const buf = new Uint8Array(await file.arrayBuffer());
    const hashBuf = await crypto.subtle.digest("SHA-256", buf);
    const sha256 = Array.from(new Uint8Array(hashBuf)).map((b) => b.toString(16).padStart(2, "0")).join("");
    const CHUNK = 1024;
    const total = Math.max(1, Math.ceil(buf.length / CHUNK));
    const fileId = `f_${Date.now().toString(36)}`;

    uploadBar.hidden = false;
    uploadFill.style.width = "0%";
    uploadBarLabel.textContent = `Starting ${file.name} (${total} chunks)...`;

    ws.send(JSON.stringify({ type: "file_start", file_id: fileId, filename: file.name, size: buf.length }));
    const startAck = await waitForFileAck(-1, 3000);
    if (!startAck || !startAck.ok) {
      uploadBarLabel.textContent = "Upload rejected (check size limit).";
      setTimeout(() => { uploadBar.hidden = true; }, 2500);
      return;
    }

    for (let seq = 0; seq < total; seq++) {
      const rawChunk = buf.slice(seq * CHUNK, (seq + 1) * CHUNK);
      const crc = crc32Bytes(rawChunk);
      let ack = null;
      for (let attempt = 1; attempt <= 5; attempt++) {
        let toSend = rawChunk;
        if (corruptChunkToggle.checked) {
          toSend = new Uint8Array(rawChunk);
          toSend[0] ^= 0xff;
          corruptChunkToggle.checked = false;
        }
        ws.send(JSON.stringify({ type: "file_chunk", file_id: fileId, seq, data: bytesToB64(toSend), crc }));
        ack = await waitForFileAck(seq, 2000);
        if (ack && ack.ok) {
          uploadFill.style.width = `${Math.round(((seq + 1) / total) * 100)}%`;
          uploadBarLabel.textContent = `${file.name}: Chunk ${seq + 1}/${total} ACK (CRC ok)`;
          break;
        }
        uploadBarLabel.textContent = `${file.name}: Chunk ${seq + 1}/${total} ${ack ? `NACK (${ack.reason})` : "timeout"} — retrying (${attempt}/5)...`;
      }
      if (!ack || !ack.ok) {
        uploadBarLabel.textContent = `Upload failed at chunk ${seq + 1}.`;
        setTimeout(() => { uploadBar.hidden = true; }, 2500);
        return;
      }
    }

    ws.send(JSON.stringify({ type: "file_end", file_id: fileId, sha256 }));
    const endAck = await waitForFileAck(-2, 3000);
    if (endAck && endAck.ok) {
      uploadBarLabel.textContent = `Uploaded ${endAck.saved} (SHA-256 verified)`;
      const link = `${window.location.origin}/uploads/${encodeURIComponent(endAck.saved)}`;
      const msgText = `Shared file: ${endAck.saved} (${buf.length} bytes) ${link}`;
      const payload = activeChat.kind === "dm"
        ? { type: "chat", to: activeChat.id, text: msgText, crc: crc32Text(msgText) }
        : { type: "chat", room: activeChat.id, text: msgText, crc: crc32Text(msgText) };
      ws.send(JSON.stringify(payload));
    } else {
      uploadBarLabel.textContent = "SHA-256 verification failed.";
    }
    setTimeout(() => { uploadBar.hidden = true; }, 2000);
  }

  composerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = msgInput.value.trim();
    if (!text || !activeChat) return;
    const isCommand = text.startsWith("/");
    const clientMsgId = isCommand ? null : `c_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
    const curReply = replyTarget ? { ...replyTarget } : null;

    if (!isCommand) {
      pushMessageToChat(activeChat.kind, activeChat.id, {
        kind: "msg",
        sender: myNick,
        transport: "WS",
        text,
        ts: Date.now() / 1000,
        client_msg_id: clientMsgId,
        reply_to: curReply,
        status: (ws && ws.readyState === WebSocket.OPEN) ? "sending" : "failed",
      });
    }

    if (ws && ws.readyState === WebSocket.OPEN) {
      const crc = crc32Text(text);
      let payload;
      if (!isCommand && encryptionEnabled && aesKey) {
        const enc = await encryptChatText(text);
        payload = activeChat.kind === "dm"
          ? { type: "chat", to: activeChat.id, enc: true, nonce: enc.nonce, ct: enc.ct, crc }
          : { type: "chat", room: activeChat.id, enc: true, nonce: enc.nonce, ct: enc.ct, crc };
      } else {
        payload = activeChat.kind === "dm"
          ? { type: "chat", to: activeChat.id, text, crc }
          : { type: "chat", room: activeChat.id, text, crc };
      }
      if (clientMsgId) payload.client_msg_id = clientMsgId;
      if (curReply && curReply.id) payload.reply_to = curReply.id;
      const raw = JSON.stringify(payload);
      ws.send(raw);
      recordRawFrame("TX", raw);
    }

    if (typingStopTimer) { clearTimeout(typingStopTimer); typingStopTimer = null; }
    lastTypingSent = 0;
    if (!isCommand) sendTypingSignal("stop");
    clearReplyTarget();
    msgInput.value = "";
    cmdPopup.hidden = true;
    autoGrowComposer();
  });

  // --- Data Sync ---
  async function reloadState() {
    try {
      const [cData, rData, gData] = await Promise.all([
        apiJson("/api/contacts"),
        apiJson("/api/requests"),
        apiJson("/api/rooms"),
      ]);
      contactsMap.clear();
      for (const c of cData.contacts || []) {
        contactsMap.set(c.username.toLowerCase(), c);
        displayNames.set(c.username, c.display_name || c.username);
      }
      roomsMap.clear();
      for (const r of gData.rooms || []) {
        roomsMap.set(r.name.toLowerCase(), r);
      }
      requestsState.incoming = rData.incoming || [];
      requestsState.outgoing = rData.outgoing || [];
      renderListPane();
      updateConversationSubtitle();
    } catch {}
  }

  // --- Dialogs ---
  function openAddContactDialog() {
    lookupUsername.value = "";
    lookupResult.hidden = true;
    lookupResult.textContent = "";
    openDialog(addContactModal, lookupUsername);
  }

  lookupForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const uname = lookupUsername.value.trim();
    if (!uname) return;
    lookupResult.textContent = "";
    lookupResult.hidden = false;
    try {
      const u = await apiJson(`/api/users/lookup?username=${encodeURIComponent(uname)}`);
      const card = document.createElement("div");
      card.className = "result-card";
      const left = document.createElement("div");
      left.className = "result-left";
      const av = document.createElement("div");
      av.className = "avatar";
      styleAvatar(av, u.display_name || u.username, false);
      const txt = document.createElement("div");
      const st = document.createElement("strong");
      st.textContent = u.display_name || u.username;
      const sub = document.createElement("div");
      sub.className = "field-hint";
      sub.textContent = `@${u.username}`;
      txt.appendChild(st);
      txt.appendChild(sub);
      left.appendChild(av);
      left.appendChild(txt);

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-primary";
      const incomingMatch = requestsState.incoming.find((r) => r.username.toLowerCase() === u.username.toLowerCase());
      const outgoingMatch = requestsState.outgoing.find((r) => r.username.toLowerCase() === u.username.toLowerCase());

      if (contactsMap.has(u.username.toLowerCase())) {
        btn.textContent = "Already contacts";
        btn.disabled = true;
      } else if (incomingMatch) {
        btn.textContent = "Accept";
        btn.addEventListener("click", async () => {
          await apiJson(`/api/requests/${incomingMatch.id}/accept`, { method: "POST" });
          btn.textContent = "Already contacts";
          btn.disabled = true;
          await reloadState();
        });
      } else if (outgoingMatch) {
        btn.textContent = "Request sent";
        btn.disabled = true;
      } else {
        btn.textContent = "Send request";
        btn.addEventListener("click", async () => {
          btn.disabled = true;
          try {
            const res = await apiJson("/api/requests", {
              method: "POST",
              body: JSON.stringify({ username: u.username }),
            });
            btn.textContent = res.outcome === "auto_accepted" ? "Already contacts" : "Request sent";
            await reloadState();
          } catch (err) {
            btn.textContent = err.message;
          }
        });
      }
      card.appendChild(left);
      card.appendChild(btn);
      lookupResult.appendChild(card);
    } catch {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No user found. They may be invite only. Ask them for their invite link or QR.";
      lookupResult.appendChild(p);
    }
  });

  function renderQrSvg(urlText) {
    qrContainer.textContent = "";
    if (typeof window.qrcode === "function") {
      const qr = window.qrcode(0, "M");
      qr.addData(urlText);
      qr.make();
      const tmp = document.createElement("div");
      tmp.innerHTML = qr.createSvgTag(4, 2);
      const svg = tmp.querySelector("svg");
      if (svg) {
        svg.setAttribute("role", "img");
        svg.setAttribute("aria-label", `QR code for ${urlText}`);
        svg.style.width = "100%";
        svg.style.height = "100%";
        qrContainer.appendChild(svg);
        return;
      }
    }
    qrContainer.textContent = urlText;
  }

  async function openInviteDialog(kind = "user", roomId = null, titleText = "My invite and QR") {
    inviteTitle.textContent = titleText;
    inviteResetBtn.hidden = kind !== "user";
    inviteScanOtherBtn.hidden = kind !== "user";
    const endpoint = kind === "user" ? "/api/invites/user" : `/api/rooms/${roomId}/invites`;
    const data = await apiJson(endpoint, { method: "POST" });
    const fullUrl = `${window.location.origin}${data.link}`;
    inviteLinkInput.value = fullUrl;
    inviteMeta.textContent = "Expires in 24 hours \u00B7 up to 20 people";
    renderQrSvg(fullUrl);
    openDialog(inviteModal, inviteCopyBtn);
  }

  inviteCopyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(inviteLinkInput.value);
    } catch {
      inviteLinkInput.select();
      document.execCommand("copy");
    }
    inviteCopyBtn.textContent = "Copied";
    setTimeout(() => { inviteCopyBtn.textContent = "Copy"; }, 2000);
  });

  inviteResetBtn.addEventListener("click", () => {
    openConfirmModal(
      "Reset invite link?",
      "This will revoke your current invite link and QR code.",
      () => openInviteDialog("user", null, "My invite and QR")
    );
  });

  inviteScanOtherBtn.addEventListener("click", () => {
    closeDialog(inviteModal, false);
    openScanDialog();
  });

  function stopCamera() {
    if (scanTimer) { clearInterval(scanTimer); scanTimer = null; }
    if (cameraStream) { cameraStream.getTracks().forEach((t) => t.stop()); cameraStream = null; }
    scanVideo.hidden = true;
  }

  function openScanDialog() {
    pasteInviteInput.value = "";
    scanError.hidden = true;
    openDialog(scanModal, pasteInviteInput);
  }

  startCameraBtn.addEventListener("click", async () => {
    scanError.hidden = true;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      scanError.textContent = "Camera requires https or localhost. Paste the invite link below.";
      scanError.hidden = false;
      return;
    }
    try {
      cameraStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
      scanVideo.srcObject = cameraStream;
      scanVideo.hidden = false;
      const detector = "BarcodeDetector" in window ? new window.BarcodeDetector({ formats: ["qr_code"] }) : null;
      const ctx = scanCanvas.getContext("2d");

      scanTimer = setInterval(async () => {
        if (scanVideo.readyState < 2) return;
        let foundText = null;
        if (detector) {
          const codes = await detector.detect(scanVideo).catch(() => []);
          if (codes.length > 0) foundText = codes[0].rawValue;
        } else if (typeof window.jsQR === "function") {
          scanCanvas.width = scanVideo.videoWidth;
          scanCanvas.height = scanVideo.videoHeight;
          ctx.drawImage(scanVideo, 0, 0, scanCanvas.width, scanCanvas.height);
          const img = ctx.getImageData(0, 0, scanCanvas.width, scanCanvas.height);
          const qr = window.jsQR(img.data, img.width, img.height);
          if (qr) foundText = qr.data;
        }
        if (foundText) {
          closeDialog(scanModal, false);
          openRedeemPreview(foundText);
        }
      }, 300);
    } catch {
      scanError.textContent = "Camera permission denied. Paste the invite link or code below.";
      scanError.hidden = false;
    }
  });

  pasteInviteForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = pasteInviteInput.value.trim();
    if (!raw) return;
    closeDialog(scanModal, false);
    await openRedeemPreview(raw);
  });

  async function openRedeemPreview(rawTokenOrLink) {
    redeemError.hidden = true;
    redeemAccept.hidden = false;
    try {
      const prev = await apiJson(`/api/invites/preview?token=${encodeURIComponent(rawTokenOrLink)}`);
      redeemTitle.textContent = prev.kind === "user" ? "Add contact?" : "Join group?";
      redeemDesc.textContent = prev.kind === "user"
        ? `Add ${prev.display_name || prev.username} as a contact?`
        : `Join ${prev.name}?`;
      redeemAccept.onclick = async () => {
        try {
          const res = await apiJson("/api/invites/redeem", {
            method: "POST",
            body: JSON.stringify({ token: rawTokenOrLink }),
          });
          closeDialog(redeemModal, false);
          pendingInviteToken = null;
          try { sessionStorage.removeItem("pending_invite"); } catch {}
          if (window.location.pathname.startsWith("/invite/")) history.replaceState(null, "", "/");
          await reloadState();
          if (res.kind === "user") selectChat("dm", res.username);
          else if (res.room) selectChat("room", res.room.name);
        } catch (err) {
          redeemError.textContent = err.message;
          redeemError.hidden = false;
        }
      };
      openDialog(redeemModal, redeemAccept);
    } catch (err) {
      redeemTitle.textContent = "Invalid invite";
      redeemDesc.textContent = err.message;
      redeemAccept.hidden = true;
      openDialog(redeemModal);
    }
  }

  function openRequestsModal() {
    requestsBody.textContent = "";
    const inc = requestsState.incoming;
    const out = requestsState.outgoing;

    if (inc.length === 0 && out.length === 0) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No pending requests";
      requestsBody.appendChild(p);
      openDialog(requestsModal);
      return;
    }

    for (const r of inc) {
      const card = document.createElement("div");
      card.className = "result-card";
      const sp = document.createElement("span");
      sp.textContent = `${r.display_name || r.username} (@${r.username}) wants to connect`;
      const acts = document.createElement("div");
      acts.style.display = "flex";
      acts.style.gap = "6px";
      const acc = document.createElement("button");
      acc.type = "button";
      acc.className = "btn-primary";
      acc.textContent = "Accept";
      acc.addEventListener("click", async () => {
        await apiJson(`/api/requests/${r.id}/accept`, { method: "POST" });
        await reloadState();
        openRequestsModal();
      });
      const dec = document.createElement("button");
      dec.type = "button";
      dec.className = "btn-secondary";
      dec.textContent = "Decline";
      dec.addEventListener("click", async () => {
        await apiJson(`/api/requests/${r.id}/decline`, { method: "POST" });
        await reloadState();
        openRequestsModal();
      });
      acts.appendChild(acc);
      acts.appendChild(dec);
      card.appendChild(sp);
      card.appendChild(acts);
      requestsBody.appendChild(card);
    }

    for (const r of out) {
      const card = document.createElement("div");
      card.className = "result-card";
      const sp = document.createElement("span");
      sp.textContent = `Sent to ${r.display_name || r.username} (@${r.username})`;
      const can = document.createElement("button");
      can.type = "button";
      can.className = "btn-secondary";
      can.textContent = "Cancel";
      can.addEventListener("click", async () => {
        await apiJson(`/api/requests/${r.id}/cancel`, { method: "POST" });
        await reloadState();
        openRequestsModal();
      });
      card.appendChild(sp);
      card.appendChild(can);
      requestsBody.appendChild(card);
    }
    openDialog(requestsModal);
  }

  visPrivateBtn.addEventListener("click", () => {
    groupVisibility = "private";
    visPrivateBtn.classList.add("active");
    visPublicBtn.classList.remove("active");
  });

  visPublicBtn.addEventListener("click", () => {
    groupVisibility = "public";
    visPublicBtn.classList.add("active");
    visPrivateBtn.classList.remove("active");
  });

  createGroupForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    createGroupError.hidden = true;
    try {
      const res = await apiJson("/api/rooms", {
        method: "POST",
        body: JSON.stringify({
          name: groupNameInput.value.trim(),
          description: groupDescInput.value.trim(),
          visibility: groupVisibility,
        }),
      });
      closeDialog(createGroupModal, false);
      groupNameInput.value = "";
      groupDescInput.value = "";
      await reloadState();
      await selectChat("room", res.room.name);
      await openInviteDialog("room", res.room.id, `Invite to ${res.room.name}`);
    } catch (err) {
      createGroupError.textContent = err.message;
      createGroupError.hidden = false;
    }
  });

  async function openExploreDialog() {
    exploreList.textContent = "";
    openDialog(exploreModal);
    const data = await apiJson("/api/rooms/explore");
    const rooms = data.rooms || [];
    if (rooms.length === 0) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No public groups available.";
      exploreList.appendChild(p);
      return;
    }
    for (const r of rooms) {
      const card = document.createElement("div");
      card.className = "result-card";
      const txt = document.createElement("div");
      const st = document.createElement("strong");
      st.textContent = r.name;
      const sub = document.createElement("div");
      sub.className = "field-hint";
      sub.textContent = `${r.member_count} members${r.description ? ` \u00B7 ${r.description}` : ""}`;
      txt.appendChild(st);
      txt.appendChild(sub);

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-primary";
      if (roomsMap.has(r.name.toLowerCase())) {
        btn.textContent = "Open";
        btn.addEventListener("click", () => {
          closeDialog(exploreModal, false);
          selectChat("room", r.name);
        });
      } else {
        btn.textContent = "Join";
        btn.addEventListener("click", async () => {
          await apiJson(`/api/rooms/${r.id}/join`, { method: "POST" });
          await reloadState();
          closeDialog(exploreModal, false);
          selectChat("room", r.name);
        });
      }
      card.appendChild(txt);
      card.appendChild(btn);
      exploreList.appendChild(card);
    }
  }

  async function openInfoDialog() {
    if (!activeChat) return;
    infoBody.textContent = "";
    infoActions.textContent = "";

    if (activeChat.kind === "dm") {
      const uname = activeChat.id;
      infoTitle.textContent = displayNames.get(uname) || uname;
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = `@${uname}`;
      infoBody.appendChild(p);

      const remBtn = document.createElement("button");
      remBtn.type = "button";
      remBtn.className = "btn-secondary";
      remBtn.textContent = "Remove contact";
      remBtn.addEventListener("click", () => {
        closeDialog(infoModal, false);
        openConfirmModal("Remove contact?", `Remove ${uname} from your contacts?`, async () => {
          await apiJson(`/api/contacts/${encodeURIComponent(uname)}`, { method: "DELETE" });
          activeChat = null;
          await reloadState();
          syncConversationVisibility();
        });
      });

      const blkBtn = document.createElement("button");
      blkBtn.type = "button";
      blkBtn.className = "btn-danger";
      blkBtn.textContent = "Block";
      blkBtn.addEventListener("click", () => {
        closeDialog(infoModal, false);
        openConfirmModal("Block user?", `Block ${uname}? Blocked users cannot message you.`, async () => {
          await apiJson("/api/blocks", { method: "POST", body: JSON.stringify({ username: uname }) });
          await apiJson(`/api/contacts/${encodeURIComponent(uname)}`, { method: "DELETE" });
          activeChat = null;
          await reloadState();
          syncConversationVisibility();
        });
      });

      infoActions.appendChild(remBtn);
      infoActions.appendChild(blkBtn);
      openDialog(infoModal);
      return;
    }

    const rmeta = roomsMap.get(activeChat.id.toLowerCase());
    if (!rmeta) return;
    infoTitle.textContent = `${rmeta.name} (${rmeta.visibility})`;
    const data = await apiJson(`/api/rooms/${rmeta.id}/members`);
    roomMembersCache.set(rmeta.id, data.members || []);
    const canManage = rmeta.my_role === "owner" || rmeta.my_role === "admin";

    for (const m of data.members || []) {
      const card = document.createElement("div");
      card.className = "result-card";
      const sp = document.createElement("span");
      sp.textContent = `${m.display_name || m.username} (@${m.username}) \u00B7 ${m.role}`;
      card.appendChild(sp);
      if (canManage && m.username.toLowerCase() !== myNick.toLowerCase()) {
        const rb = document.createElement("button");
        rb.type = "button";
        rb.className = "btn-danger";
        rb.textContent = "Remove";
        rb.addEventListener("click", async () => {
          await apiJson(`/api/rooms/${rmeta.id}/members/${encodeURIComponent(m.username)}/remove`, { method: "POST" });
          openInfoDialog();
        });
        card.appendChild(rb);
      }
      infoBody.appendChild(card);
    }

    if (canManage) {
      const invBtn = document.createElement("button");
      invBtn.type = "button";
      invBtn.className = "btn-primary";
      invBtn.textContent = "Invite people";
      invBtn.addEventListener("click", () => {
        closeDialog(infoModal, false);
        openInviteDialog("room", rmeta.id, `Invite to ${rmeta.name}`);
      });
      infoActions.appendChild(invBtn);
    }

    const leaveBtn = document.createElement("button");
    leaveBtn.type = "button";
    leaveBtn.className = "btn-danger";
    leaveBtn.textContent = "Leave group";
    leaveBtn.addEventListener("click", () => {
      closeDialog(infoModal, false);
      openConfirmModal("Leave group?", `Leave ${rmeta.name}? You will lose access unless invited again.`, async () => {
        await apiJson(`/api/rooms/${rmeta.id}/leave`, { method: "POST" });
        activeChat = null;
        await reloadState();
        syncConversationVisibility();
      });
    });
    infoActions.appendChild(leaveBtn);
    openDialog(infoModal);
  }

  function openReportModal(payload) {
    pendingReportPayload = payload;
    reportReason.value = "spam";
    reportNote.value = "";
    reportFeedback.hidden = true;
    openDialog(reportModal, reportReason);
  }

  function showAnnouncementBanner(ann) {
    if (!ann) { annBanner.hidden = true; return; }
    try {
      const dismissed = JSON.parse(localStorage.getItem("dismissed_anns") || "[]");
      if (dismissed.includes(ann.id)) return;
    } catch {}
    activeAnnId = ann.id;
    const prefix = ann.level === "maintenance" ? "[Maintenance] " : (ann.level === "warning" ? "[Notice] " : "");
    annBanner.style.background = ann.level === "info" ? "var(--accent-soft)" : "#FEF3C7";
    annBanner.style.color = ann.level === "info" ? "var(--text)" : "#78350F";
    annBannerText.textContent = `${prefix}${ann.text}`;
    annBanner.hidden = false;
  }

  async function loadActiveAnnouncements() {
    try {
      const data = await apiJson("/api/announcements/active");
      const list = data.announcements || [];
      if (list.length > 0) showAnnouncementBanner(list[0]);
    } catch {}
  }

  async function openSettingsDialog() {
    settingsDisplay.value = myDisplayName || myNick;
    settingsFindMode.value = myFindMode || "anyone_with_username";
    settingsTheme.value = themeMode;
    settingsReadReceipts.checked = mySendReadReceipts;
    settingsTyping.checked = mySendTyping;
    settingsEncryption.checked = encryptionEnabled;
    settingsAdminLink.hidden = !isAdmin;
    blockedList.textContent = "";
    try {
      const data = await apiJson("/api/blocks");
      const blocked = data.blocked || [];
      if (blocked.length === 0) {
        const p = document.createElement("p");
        p.className = "field-hint";
        p.textContent = "No blocked users.";
        blockedList.appendChild(p);
      } else {
        for (const b of blocked) {
          const card = document.createElement("div");
          card.className = "result-card";
          const sp = document.createElement("span");
          sp.textContent = `${b.display_name || b.username} (@${b.username})`;
          const ub = document.createElement("button");
          ub.type = "button";
          ub.className = "btn-secondary";
          ub.textContent = "Unblock";
          ub.addEventListener("click", async () => {
            await apiJson(`/api/blocks/${encodeURIComponent(b.username)}`, { method: "DELETE" });
            openSettingsDialog();
          });
          card.appendChild(sp);
          card.appendChild(ub);
          blockedList.appendChild(card);
        }
      }
    } catch {}
    openDialog(settingsModal, settingsDisplay);
  }

  settingsForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    themeMode = settingsTheme.value;
    try { localStorage.setItem("netchat_theme", themeMode); } catch {}
    applyTheme();
    encryptionEnabled = settingsEncryption.checked;
    try { localStorage.setItem("netchat_enc", String(encryptionEnabled)); } catch {}
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "enc_toggle", enabled: encryptionEnabled }));
    }
    updateEncPill();
    const updated = await apiJson("/api/me/settings", {
      method: "PATCH",
      body: JSON.stringify({
        display_name: settingsDisplay.value.trim(),
        find_mode: settingsFindMode.value,
        send_read_receipts: settingsReadReceipts.checked,
        send_typing: settingsTyping.checked,
        theme_pref: themeMode,
      }),
    });
    myDisplayName = updated.display_name;
    myFindMode = updated.find_mode;
    mySendReadReceipts = updated.send_read_receipts !== false;
    mySendTyping = updated.send_typing !== false;
    meDisplay.textContent = myDisplayName;
    styleAvatar(meAvatar, myDisplayName, false);
    closeDialog(settingsModal);
  });

  function openConfirmModal(title, message, onConfirm) {
    confirmTitle.textContent = title;
    confirmMsg.textContent = message;
    pendingConfirm = onConfirm;
    openDialog(confirmModal, confirmOk);
  }

  // --- Network Drawer ---
  function openNetworkDrawer() {
    drawerBackdrop.hidden = false;
    networkDrawer.hidden = false;
    railNetwork.classList.add("active");
    drawerCloseBtn.focus();
  }

  function closeNetworkDrawer() {
    drawerBackdrop.hidden = true;
    networkDrawer.hidden = true;
    railNetwork.classList.remove("active");
  }

  function switchDrawerTab(tab) {
    const tabs = [
      [tabSockets, panelSockets, "sockets"],
      [tabProtocol, panelProtocol, "protocol"],
      [tabLayers, panelLayers, "layers"],
    ];
    for (const [btn, panel, key] of tabs) {
      const active = key === tab;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
      panel.hidden = !active;
    }
  }

  function recordRawFrame(dir, rawJson) {
    if (protoPaused) return;
    recentRawFrames.push(`${dir} ${rawJson}`);
    if (recentRawFrames.length > 50) recentRawFrames.shift();
    protoList.textContent = "";
    for (const line of recentRawFrames) {
      const row = document.createElement("div");
      row.className = "ev-row";
      row.textContent = line;
      protoList.appendChild(row);
    }
    protoList.scrollTop = protoList.scrollHeight;
  }

  function appendSocketEvent(ev) {
    const row = document.createElement("div");
    row.className = ev.step === "close" ? "ev-row ev-close" : "ev-row";
    const head = document.createElement("div");
    head.className = "ev-head";
    const num = document.createElement("span");
    num.className = "muted";
    num.textContent = ev.num || "00";
    const step = document.createElement("span");
    step.className = "ev-step";
    step.textContent = `${ev.step}()`;
    const ts = document.createElement("span");
    ts.className = "muted";
    ts.style.marginLeft = "auto";
    ts.textContent = formatLogTime(ev.ts);
    head.appendChild(num);
    head.appendChild(step);
    head.appendChild(ts);
    const detail = document.createElement("div");
    detail.className = "ev-detail";
    detail.textContent = ev.detail || "";
    row.appendChild(head);
    row.appendChild(detail);
    eventsList.appendChild(row);
    while (eventsList.children.length > 50) eventsList.removeChild(eventsList.firstChild);
    eventsList.scrollTop = eventsList.scrollHeight;
  }

  function connectEventsSocket() {
    if (eventsWs) { eventsWs.close(); eventsWs = null; }
    const sock = new WebSocket(buildWsUrl("/ws/events"));
    eventsWs = sock;
    sock.addEventListener("message", (event) => {
      let data;
      try { data = JSON.parse(event.data); } catch { return; }
      if (data.meta) {
        tileBacklog.textContent = String(data.meta.backlog ?? "-");
        tileEncoding.textContent = String(data.meta.encoding ?? "UTF-8");
        tileThreads.textContent = String(data.meta.threads ?? "-");
        tilePort.textContent = String(data.meta.port ?? "-");
      }
      if (data.type === "init" && Array.isArray(data.events)) {
        eventsList.textContent = "";
        for (const ev of data.events.slice(-50)) appendSocketEvent(ev);
      } else if (data.type === "event" && data.event) {
        appendSocketEvent(data.event);
      }
    });
  }

  // --- WebSocket Session ---
  function enterChatScreen() {
    authScreen.hidden = true;
    chatScreen.hidden = false;
    styleAvatar(meAvatar, myDisplayName || myNick, false);
    meDisplay.textContent = myDisplayName || myNick;
    meUsername.textContent = `@${myNick}`;
    offlineBanner.hidden = true;
    syncConversationVisibility();
    renderListPane();
    connectEventsSocket();
    if (pendingInviteToken) openRedeemPreview(pendingInviteToken);
  }

  function exitToAuthScreen(reason) {
    if (reconnectTimer) { clearTimeout(reconnectTimer); reconnectTimer = null; }
    if (eventsWs) { eventsWs.close(); eventsWs = null; }
    chatScreen.hidden = true;
    authScreen.hidden = false;
    appShell.classList.remove("mobile-chat-open");
    activeChat = null;
    contactsMap.clear();
    roomsMap.clear();
    chatStore.clear();
    refreshAuthStatus();
    if (reason) { loginError.textContent = reason; loginError.hidden = false; }
  }

  function scheduleReconnect() {
    if (manualDisconnect || !myNick) return;
    const delayMs = Math.min(16000, 1000 * Math.pow(2, reconnectAttempts));
    reconnectAttempts++;
    offlineText.textContent = `You are offline. Reconnecting in ${Math.round(delayMs / 1000)}s...`;
    offlineBanner.hidden = false;
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      connectWebSocket(true);
    }, delayMs);
  }

  function connectWebSocket(isReconnect = false) {
    if (!isReconnect) { manualDisconnect = false; reconnectAttempts = 0; }
    const socket = new WebSocket(buildWsUrl("/ws"));
    ws = socket;
    let joined = isReconnect;
    let authRejected = false;

    socket.addEventListener("open", () => { reconnectAttempts = 0; });

    socket.addEventListener("message", async (event) => {
      recordRawFrame("RX", event.data);
      let msg;
      try { msg = JSON.parse(event.data); } catch { return; }

      if (msg.type === "ping") { socket.send(JSON.stringify({ type: "pong", ts: msg.ts })); return; }

      if (msg.type === "ban" || msg.type === "kicked" || msg.type === "signed_out_elsewhere") {
        authRejected = true;
        manualDisconnect = true;
        if (reconnectTimer) { clearTimeout(reconnectTimer); reconnectTimer = null; }
        socket.close();
        exitToAuthScreen(msg.text || "Disconnected by server.");
      } else if (msg.type === "hello") {
        contactsMap.clear();
        for (const c of msg.contacts || []) {
          contactsMap.set(c.username.toLowerCase(), c);
          displayNames.set(c.username, c.display_name || c.username);
        }
        roomsMap.clear();
        for (const r of msg.rooms || []) roomsMap.set(r.name.toLowerCase(), r);
        if (msg.requests) {
          requestsState.incoming = msg.requests.incoming || [];
          requestsState.outgoing = msg.requests.outgoing || [];
        }
        if (msg.pubkey) {
          serverPubkeyPem = msg.pubkey;
          performKeyExchange(msg.pubkey);
        }
        updateEncPill();
        if (!joined || chatScreen.hidden) {
          joined = true;
          enterChatScreen();
        } else {
          offlineBanner.hidden = true;
          renderListPane();
          updateConversationHeader();
        }
      } else if (msg.type === "presence") {
        const c = contactsMap.get(String(msg.username || "").toLowerCase());
        if (c) {
          c.online = Boolean(msg.online);
          renderListPane();
          updateConversationSubtitle();
        }
      } else if (["contact_request", "contact_added", "contact_removed", "room_added", "room_removed", "member_joined", "member_left"].includes(msg.type)) {
        await reloadState();
        if (msg.type === "room_removed" && activeChat && activeChat.kind === "room" && activeChat.id.toLowerCase() === String(msg.room || "").toLowerCase()) {
          activeChat = null;
          syncConversationVisibility();
        }
      } else if (msg.type === "ack") {
        if (msg.client_msg_id) {
          for (const chat of chatStore.values()) {
            const target = chat.messages.find((m) => m.client_msg_id === msg.client_msg_id);
            if (target) {
              target.id = msg.id || target.id;
              if (target.status === "sending" || target.status === "failed") target.status = "sent";
              chat.lastMine = true;
              chat.lastStatus = target.status;
            }
          }
          renderListPane();
          if (activeChat) renderActiveMessages();
        }
      } else if (msg.type === "delivered") {
        const mid = msg.message_id;
        if (mid) {
          for (const chat of chatStore.values()) {
            const target = chat.messages.find((m) => m.id === mid);
            if (target && target.status !== "read") {
              target.status = "delivered";
              chat.lastStatus = "delivered";
            }
          }
          renderListPane();
          if (activeChat) renderActiveMessages();
        }
      } else if (msg.type === "read") {
        const ids = Array.isArray(msg.message_ids) ? msg.message_ids : (msg.message_id ? [msg.message_id] : []);
        const isGroupEvent = Boolean(msg.room);
        for (const chat of chatStore.values()) {
          for (const m of chat.messages) {
            if (m.sender === myNick && (ids.includes(m.id) || (msg.up_to && m.id && m.id <= msg.up_to && !isGroupEvent))) {
              if (isGroupEvent) {
                if (Array.isArray(msg.read_by)) m.read_by = msg.read_by;
                if (msg.all_read) { m.status = "read"; chat.lastStatus = "read"; }
              } else {
                m.status = "read";
                chat.lastStatus = "read";
              }
            }
          }
        }
        renderListPane();
        if (activeChat) renderActiveMessages();
      } else if (msg.type === "typing") {
        const who = msg.user || msg.sender || msg.from;
        if (who && who !== myNick) {
          const convKey = msg.room ? `room:${msg.room.toLowerCase()}` : `dm:${who.toLowerCase()}`;
          if (!typingByChat.has(convKey)) typingByChat.set(convKey, new Map());
          const map = typingByChat.get(convKey);
          if (map.has(who)) { clearTimeout(map.get(who)); map.delete(who); }
          if (msg.state !== "stop") {
            if (msg.display_name) displayNames.set(who, msg.display_name);
            const tid = setTimeout(() => {
              map.delete(who);
              renderListPane();
              if (activeChat && `${activeChat.kind}:${activeChat.id.toLowerCase()}` === convKey) {
                updateConversationSubtitle();
                renderActiveMessages();
              }
            }, 5200);
            map.set(who, tid);
            const now = Date.now();
            if (now - lastSrTypingAt > 5000) {
              lastSrTypingAt = now;
              typingSrStatus.textContent = `${msg.display_name || who} is typing`;
            }
          }
          renderListPane();
          if (activeChat && `${activeChat.kind}:${activeChat.id.toLowerCase()}` === convKey) {
            updateConversationSubtitle();
            renderActiveMessages();
          }
        }
      } else if (msg.type === "file_ack") {
        if (fileAckResolver) fileAckResolver(msg);
      } else if (msg.type === "key_ack") {
        updateEncPill();
      } else if (msg.type === "chat") {
        let txt = msg.text || "";
        if (msg.enc && aesKey && msg.nonce && msg.ct) {
          try { txt = await decryptChatText(msg.nonce, msg.ct); } catch { txt = "<decryption error>"; }
        }
        pushMessageToChat("room", msg.room || "", {
          id: msg.id,
          kind: "msg",
          sender: msg.sender || "unknown",
          transport: msg.kind || "WS",
          text: txt,
          enc: Boolean(msg.enc),
          crc: msg.crc,
          ts: msg.ts || Date.now() / 1000,
          reply_to: msg.reply_to || null,
          client_msg_id: msg.client_msg_id || null,
          status: msg.sender === myNick ? "sent" : undefined,
        });
      } else if (msg.type === "pm") {
        const peer = msg.sender === myNick ? msg.to : msg.sender;
        if (peer) {
          let txt = msg.text || "";
          if (msg.enc && aesKey && msg.nonce && msg.ct) {
            try { txt = await decryptChatText(msg.nonce, msg.ct); } catch { txt = "<decryption error>"; }
          }
          pushMessageToChat("dm", peer, {
            id: msg.id,
            kind: "msg",
            sender: msg.sender || "unknown",
            transport: msg.kind || "WS",
            text: txt,
            enc: Boolean(msg.enc),
            crc: msg.crc,
            ts: msg.ts || Date.now() / 1000,
            reply_to: msg.reply_to || null,
            client_msg_id: msg.client_msg_id || null,
            status: msg.sender === myNick ? "sent" : undefined,
          });
        }
      } else if (msg.type === "announcement") {
        showAnnouncementBanner(msg);
      } else if (msg.type === "warning") {
        openConfirmModal("Moderator warning", msg.text || "A moderator warned you.", () => {});
      } else if (msg.type === "announce") {
        pushMessageToChat("room", msg.room || "", {
          kind: "announce",
          sender: msg.sender || "admin",
          text: msg.text || "",
          ts: msg.ts || Date.now() / 1000,
        });
      } else if (msg.type === "error") {
        const errText = msg.text || msg.message || "Something went wrong.";
        if (msg.pubkey) {
          serverPubkeyPem = msg.pubkey;
          performKeyExchange(msg.pubkey);
        }
        updateEncPill();
        if (!joined || chatScreen.hidden) {
          authRejected = true;
          manualDisconnect = true;
          exitToAuthScreen(errText);
        } else if (activeChat) {
          pushMessageToChat(activeChat.kind, activeChat.id, { kind: "system", text: errText, ts: Date.now() / 1000 });
        }
      }
    });

    socket.addEventListener("close", () => {
      if (authRejected || manualDisconnect) return;
      if (!joined) { exitToAuthScreen("Can't reach the server. Retrying..."); return; }
      scheduleReconnect();
    });
  }

  function startSession(user) {
    myNick = user.username;
    myDisplayName = user.display_name || user.username;
    myFindMode = user.find_mode || "anyone_with_username";
    mySendReadReceipts = user.send_read_receipts !== false;
    mySendTyping = user.send_typing !== false;
    if (user.theme_pref === "light" || user.theme_pref === "dark" || user.theme_pref === "system") {
      themeMode = user.theme_pref;
      try { localStorage.setItem("netchat_theme", themeMode); } catch {}
      applyTheme();
    }
    isAdmin = ["moderator", "admin", "owner"].includes(user.role);
    displayNames.set(myNick, myDisplayName);
    loadActiveAnnouncements();
    connectWebSocket(false);
  }

  async function checkAutoLogin() {
    try {
      const resp = await fetch("/api/me");
      if (resp.ok) { startSession(await resp.json()); return; }
    } catch {}
    refreshAuthStatus();
  }

  // --- Wiring ---
  tabLogin.addEventListener("click", () => switchAuthTab("login"));
  tabRegister.addEventListener("click", () => switchAuthTab("register"));
  loginTogglePw.addEventListener("click", () => togglePw(loginPassword, loginTogglePw));
  regTogglePw.addEventListener("click", () => togglePw(regPassword, regTogglePw));

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    loginError.hidden = true;
    loginBtn.disabled = true;
    loginBtn.textContent = "Logging in...";
    try {
      const user = await apiJson("/api/login", {
        method: "POST",
        body: JSON.stringify({ username: loginUsername.value.trim(), password: loginPassword.value }),
      });
      startSession(user);
    } catch (err) {
      loginError.textContent = err.message;
      loginError.hidden = false;
    } finally {
      loginBtn.disabled = false;
      loginBtn.textContent = "Log in";
    }
  });

  let regAvailTimer = null;
  regUsername.addEventListener("input", () => {
    if (regAvailTimer) { clearTimeout(regAvailTimer); regAvailTimer = null; }
    const raw = regUsername.value;
    if (!raw.trim()) {
      regUsernameStatus.hidden = true;
      regUsernameStatus.textContent = "";
      return;
    }
    regUsernameStatus.hidden = false;
    regUsernameStatus.style.color = "var(--muted)";
    regUsernameStatus.textContent = "Checking...";
    regAvailTimer = setTimeout(async () => {
      try {
        const resp = await fetch(`/api/username-available?u=${encodeURIComponent(raw)}`);
        if (regUsername.value !== raw) return;
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok) {
          regUsernameStatus.style.color = "var(--danger)";
          regUsernameStatus.textContent = data.detail || "Unable to check availability.";
          return;
        }
        if (data.available) {
          regUsernameStatus.style.color = "var(--online)";
          regUsernameStatus.textContent = "Available";
        } else {
          regUsernameStatus.style.color = "var(--danger)";
          regUsernameStatus.textContent = data.reason || "Not available";
        }
      } catch {
        if (regUsername.value === raw) regUsernameStatus.hidden = true;
      }
    }, 400);
  });

  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    regError.hidden = true;
    regBtn.disabled = true;
    regBtn.textContent = "Creating account...";
    try {
      const user = await apiJson("/api/register", {
        method: "POST",
        body: JSON.stringify({
          username: regUsername.value.trim(),
          display_name: regDisplay.value.trim() || null,
          password: regPassword.value,
        }),
      });
      startSession(user);
    } catch (err) {
      regError.textContent = err.message;
      regError.hidden = false;
    } finally {
      regBtn.disabled = false;
      regBtn.textContent = "Create account";
    }
  });

  railChats.addEventListener("click", () => setRailMode("chats"));
  railContacts.addEventListener("click", () => setRailMode("contacts"));
  railNetwork.addEventListener("click", openNetworkDrawer);
  railSettings.addEventListener("click", openSettingsDialog);
  meFooterBtn.addEventListener("click", openSettingsDialog);

  plusBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    const open = plusMenu.hidden;
    plusMenu.hidden = !open;
    plusBtn.setAttribute("aria-expanded", String(open));
  });

  document.getElementById("pm-add-contact").addEventListener("click", () => { plusMenu.hidden = true; openAddContactDialog(); });
  document.getElementById("pm-my-invite").addEventListener("click", () => { plusMenu.hidden = true; openInviteDialog("user"); });
  document.getElementById("pm-scan-invite").addEventListener("click", () => { plusMenu.hidden = true; openScanDialog(); });
  document.getElementById("pm-create-group").addEventListener("click", () => { plusMenu.hidden = true; createGroupError.hidden = true; openDialog(createGroupModal, groupNameInput); });
  document.getElementById("pm-explore").addEventListener("click", () => { plusMenu.hidden = true; openExploreDialog(); });

  document.getElementById("card-add-contact").addEventListener("click", openAddContactDialog);
  document.getElementById("card-my-invite").addEventListener("click", () => openInviteDialog("user"));
  document.getElementById("card-scan-invite").addEventListener("click", openScanDialog);
  document.getElementById("card-create-group").addEventListener("click", () => { createGroupError.hidden = true; openDialog(createGroupModal, groupNameInput); });
  document.getElementById("link-explore").addEventListener("click", openExploreDialog);

  chatSearchInput.addEventListener("input", renderListPane);
  attachBtn.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", () => {
    const f = fileInput.files && fileInput.files[0];
    fileInput.value = "";
    if (f) sendFileStopAndWait(f);
  });
  replyBarClose.addEventListener("click", clearReplyTarget);
  protoPauseBtn.addEventListener("click", () => {
    protoPaused = !protoPaused;
    protoPauseBtn.textContent = protoPaused ? "Resume" : "Pause";
  });
  mobileBackBtn.addEventListener("click", () => {
    appShell.classList.remove("mobile-chat-open");
    activeChat = null;
    syncConversationVisibility();
    renderListPane();
    if (window.location.hash.startsWith("#/chat/")) {
      try { history.pushState(null, "", "#/chats"); } catch {}
    }
  });
  window.addEventListener("popstate", () => {
    const h = window.location.hash;
    if (!h || h === "#/chats") {
      appShell.classList.remove("mobile-chat-open");
      activeChat = null;
      syncConversationVisibility();
      renderListPane();
    } else if (h === "#/contacts") {
      setRailMode("contacts");
    } else if (h === "#/network") {
      openNetworkDrawer();
    } else if (h === "#/settings") {
      openSettingsDialog();
    } else if (h.startsWith("#/chat/")) {
      const parts = h.slice("#/chat/".length).split("/");
      if (parts.length >= 2) selectChat(parts[0], decodeURIComponent(parts.slice(1).join("/")), true);
    }
  });
  document.addEventListener("visibilitychange", () => {
    updateDocumentTitle();
    if (!document.hidden) sendReadIfVisible();
  });
  if (window.visualViewport) {
    window.visualViewport.addEventListener("resize", () => {
      appShell.style.height = `${window.visualViewport.height}px`;
    });
  }
  convInfoBtn.addEventListener("click", openInfoDialog);
  networkBtn.addEventListener("click", openNetworkDrawer);
  drawerCloseBtn.addEventListener("click", closeNetworkDrawer);
  drawerBackdrop.addEventListener("click", closeNetworkDrawer);
  tabSockets.addEventListener("click", () => switchDrawerTab("sockets"));
  tabProtocol.addEventListener("click", () => switchDrawerTab("protocol"));
  tabLayers.addEventListener("click", () => switchDrawerTab("layers"));

  messagesArea.addEventListener("scroll", () => { if (isNearBottom()) scrollBottomBtn.hidden = true; });
  scrollBottomBtn.addEventListener("click", () => { messagesArea.scrollTop = messagesArea.scrollHeight; scrollBottomBtn.hidden = true; });

  settingsLogoutBtn.addEventListener("click", async () => {
    closeDialog(settingsModal, false);
    manualDisconnect = true;
    try { await fetch("/api/logout", { method: "POST" }); } catch {}
    if (ws) { ws.close(); ws = null; }
    exitToAuthScreen("");
  });

  // Modal Close Buttons
  document.getElementById("add-contact-close").addEventListener("click", () => closeDialog(addContactModal));
  document.getElementById("invite-close").addEventListener("click", () => closeDialog(inviteModal));
  document.getElementById("scan-close").addEventListener("click", () => closeDialog(scanModal));
  document.getElementById("create-group-close").addEventListener("click", () => closeDialog(createGroupModal));
  document.getElementById("requests-close").addEventListener("click", () => closeDialog(requestsModal));
  document.getElementById("info-close").addEventListener("click", () => closeDialog(infoModal));
  document.getElementById("settings-close").addEventListener("click", () => closeDialog(settingsModal));
  document.getElementById("explore-close").addEventListener("click", () => closeDialog(exploreModal));
  document.getElementById("redeem-close").addEventListener("click", () => closeDialog(redeemModal));
  document.getElementById("redeem-cancel").addEventListener("click", () => {
    closeDialog(redeemModal);
    pendingInviteToken = null;
    try { sessionStorage.removeItem("pending_invite"); } catch {}
    if (window.location.pathname.startsWith("/invite/")) history.replaceState(null, "", "/");
  });
  document.getElementById("report-close").addEventListener("click", () => closeDialog(reportModal));
  document.getElementById("report-cancel").addEventListener("click", () => closeDialog(reportModal));
  reportForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!pendingReportPayload) return;
    try {
      const res = await apiJson("/api/reports", {
        method: "POST",
        body: JSON.stringify({ ...pendingReportPayload, reason: reportReason.value, note: reportNote.value.trim() }),
      });
      reportFeedback.style.color = "var(--accent)";
      reportFeedback.textContent = res.message || "Thanks. A moderator will review it.";
      reportFeedback.hidden = false;
      setTimeout(() => closeDialog(reportModal), 1200);
    } catch (err) {
      reportFeedback.style.color = "var(--danger)";
      reportFeedback.textContent = err.message;
      reportFeedback.hidden = false;
    }
  });
  annBannerClose.addEventListener("click", () => {
    annBanner.hidden = true;
    if (activeAnnId) {
      try {
        const dismissed = JSON.parse(localStorage.getItem("dismissed_anns") || "[]");
        if (!dismissed.includes(activeAnnId)) dismissed.push(activeAnnId);
        localStorage.setItem("dismissed_anns", JSON.stringify(dismissed));
      } catch {}
    }
  });
  document.getElementById("confirm-close").addEventListener("click", () => { pendingConfirm = null; closeDialog(confirmModal); });
  document.getElementById("confirm-cancel").addEventListener("click", () => { pendingConfirm = null; closeDialog(confirmModal); });
  confirmOk.addEventListener("click", () => {
    const fn = pendingConfirm;
    pendingConfirm = null;
    closeDialog(confirmModal);
    if (fn) fn();
  });

  document.addEventListener("click", () => {
    plusMenu.hidden = true;
    plusBtn.setAttribute("aria-expanded", "false");
    closeBubbleMenu();
  });

  window.addEventListener("offline", () => {
    offlineText.textContent = "You are offline. Reconnecting...";
    offlineBanner.hidden = false;
  });

  window.addEventListener("online", () => {
    if (!manualDisconnect && !chatScreen.hidden && (!ws || ws.readyState !== WebSocket.OPEN)) {
      reconnectAttempts = 0;
      scheduleReconnect();
    }
  });

  loadThemePreference();
  checkAutoLogin();
})();
