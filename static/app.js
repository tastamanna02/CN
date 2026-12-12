(() => {
  const AVATAR_PALETTE = [
    "#0D9488", "#2563EB", "#7C3AED", "#DB2777",
    "#D97706", "#059669", "#4F46E5", "#E11D48",
  ];

  // Auth & Shell DOM
  const authScreen = document.getElementById("auth-screen");
  const chatScreen = document.getElementById("chat-screen");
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
  const regDisplay = document.getElementById("reg-display");
  const regPassword = document.getElementById("reg-password");
  const regTogglePw = document.getElementById("reg-toggle-pw");
  const regError = document.getElementById("reg-error");
  const regBtn = document.getElementById("reg-btn");

  const joinStatusLine = document.getElementById("join-status-line");
  const joinDot = document.getElementById("join-dot");
  const offlineBanner = document.getElementById("offline-banner");
  const offlineText = document.getElementById("offline-text");
  const appShell = document.getElementById("app-shell");

  // Left Pane
  const meAvatar = document.getElementById("me-avatar");
  const meName = document.getElementById("me-name");
  const meDot = document.getElementById("me-dot");
  const meStatusText = document.getElementById("me-status-text");
  const newChatBtn = document.getElementById("new-chat-btn");
  const newChatMenu = document.getElementById("new-chat-menu");
  const leftMenuBtn = document.getElementById("left-menu-btn");
  const leftMenu = document.getElementById("left-menu");
  const menuNetworkBtn = document.getElementById("menu-network-btn");
  const menuSettingsBtn = document.getElementById("menu-settings-btn");
  const menuAdminLink = document.getElementById("menu-admin-link");
  const menuThemeBtn = document.getElementById("menu-theme-btn");
  const menuLogoutBtn = document.getElementById("menu-logout-btn");
  const chatSearchInput = document.getElementById("chat-search-input");
  const onlineStrip = document.getElementById("online-strip");
  const chatListEl = document.getElementById("chat-list");

  // Right Pane
  const mobileBackBtn = document.getElementById("mobile-back-btn");
  const convHeaderClick = document.getElementById("conv-header-click");
  const convAvatar = document.getElementById("conv-avatar");
  const convTitle = document.getElementById("conv-title");
  const convSubtitle = document.getElementById("conv-subtitle");
  const convInfoBtn = document.getElementById("conv-info-btn");
  const networkBtn = document.getElementById("network-btn");
  const emptyWelcome = document.getElementById("empty-welcome");
  const welcomeHeading = document.getElementById("welcome-heading");
  const messagesArea = document.getElementById("messages-area");
  const scrollBottomBtn = document.getElementById("scroll-bottom-btn");
  const composerArea = document.querySelector(".composer-area");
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

  // Modals
  const addContactModal = document.getElementById("add-contact-modal");
  const lookupForm = document.getElementById("lookup-form");
  const lookupUsername = document.getElementById("lookup-username");
  const lookupResult = document.getElementById("lookup-result");

  const requestsModal = document.getElementById("requests-modal");
  const incomingRequestsList = document.getElementById("incoming-requests-list");
  const outgoingRequestsList = document.getElementById("outgoing-requests-list");

  const inviteModal = document.getElementById("invite-modal");
  const inviteModalTitle = document.getElementById("invite-modal-title");
  const qrContainer = document.getElementById("qr-container");
  const inviteLinkInput = document.getElementById("invite-link-input");
  const inviteCopyBtn = document.getElementById("invite-copy-btn");
  const inviteExpiry = document.getElementById("invite-expiry");
  const inviteResetBtn = document.getElementById("invite-reset-btn");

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
  const groupVisSelect = document.getElementById("group-vis-select");
  const createGroupError = document.getElementById("create-group-error");

  const exploreModal = document.getElementById("explore-modal");
  const exploreList = document.getElementById("explore-list");

  const infoModal = document.getElementById("info-modal");
  const infoTitle = document.getElementById("info-title");
  const infoBody = document.getElementById("info-body");
  const infoActions = document.getElementById("info-actions");

  const settingsModal = document.getElementById("settings-modal");
  const settingsForm = document.getElementById("settings-form");
  const settingsDisplay = document.getElementById("settings-display");
  const settingsFindMode = document.getElementById("settings-find-mode");
  const blockedList = document.getElementById("blocked-list");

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
  let myNick = "";
  let myDisplayName = "";
  let myFindMode = "anyone_with_username";
  let isAdmin = false;
  let activeChat = null; // null | { kind: "room"|"dm", id: string, roomId?: number }
  let manualDisconnect = false;
  let reconnectAttempts = 0;
  let reconnectTimer = null;
  let lastTypingSent = 0;
  let cmdActiveIndex = 0;
  let pendingConfirm = null;
  let themeMode = "system";
  let cameraStream = null;
  let scanTimer = null;
  let pendingInviteToken = null;

  const contactsMap = new Map(); // username.lower() -> { username, display_name, online }
  const roomsMap = new Map(); // room.name.lower() -> { id, name, visibility, description, my_role, member_count }
  const requestsState = { incoming: [], outgoing: [] };
  const displayNames = new Map();
  const chatStore = new Map(); // key ("room:<name>" | "dm:<username>") -> { kind, id, roomId?, messages:[], historyLoaded:false, unread:0, preview:"", lastTs:0 }
  const typingTimers = new Map();
  const recentRawFrames = [];

  // Capture /invite/<token> from URL if present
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
  function loadThemePreference() {
    try {
      const saved = localStorage.getItem("netchat_theme");
      if (saved === "light" || saved === "dark" || saved === "system") themeMode = saved;
    } catch {}
    applyTheme();
  }

  function applyTheme() {
    let resolved = themeMode;
    if (themeMode === "system") {
      resolved = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
    }
    document.documentElement.setAttribute("data-theme", resolved);
    menuThemeBtn.textContent = `Theme: ${themeMode.charAt(0).toUpperCase() + themeMode.slice(1)}`;
  }

  function cycleTheme() {
    const order = ["system", "dark", "light"];
    themeMode = order[(order.indexOf(themeMode) + 1) % order.length];
    try { localStorage.setItem("netchat_theme", themeMode); } catch {}
    applyTheme();
  }

  // --- Helpers ---
  function hashColor(name) {
    let h = 0;
    const s = String(name || "");
    for (let i = 0; i < s.length; i++) h = ((h << 5) - h + s.charCodeAt(i)) | 0;
    return AVATAR_PALETTE[Math.abs(h) % AVATAR_PALETTE.length];
  }

  function styleAvatar(el, label, isRoom = false) {
    el.textContent = isRoom ? "#" : (String(label || "?").charAt(0).toUpperCase() || "?");
    el.style.backgroundColor = isRoom ? "#0F766E" : hashColor(label);
  }

  function formatTime(tsSeconds) {
    const d = tsSeconds ? new Date(tsSeconds * 1000) : new Date();
    return d.toTimeString().slice(0, 5);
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
      chatStore.set(key, {
        kind,
        id,
        roomId,
        messages: [],
        historyLoaded: false,
        unread: 0,
        preview: "",
        lastTs: 0,
      });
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

  // --- Auth & Status ---
  async function refreshJoinStatus() {
    try {
      const resp = await fetch("/api/status");
      if (!resp.ok) throw new Error("unreachable");
      joinDot.className = "status-dot";
      joinStatusLine.textContent = "Server online \u00B7 Private end-to-end contact routing";
    } catch {
      joinDot.className = "status-dot offline";
      joinStatusLine.textContent = "Server unreachable. Retrying...";
    }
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

  function togglePasswordVisibility(inputEl, btnEl) {
    const show = inputEl.type === "password";
    inputEl.type = show ? "text" : "password";
    btnEl.textContent = show ? "Hide" : "Show";
  }

  function setConnStatus(state, label) {
    if (state === "connected") {
      meDot.className = "status-dot";
      meStatusText.textContent = "online";
      offlineBanner.hidden = true;
    } else {
      meDot.className = state === "reconnecting" ? "status-dot reconnecting" : "status-dot offline";
      meStatusText.textContent = state;
      offlineText.textContent = label || "You are offline. Reconnecting...";
      offlineBanner.hidden = false;
    }
  }

  // --- Rendering Left Pane & Empty State ---
  function renderOnlineStrip() {
    onlineStrip.textContent = "";
    const onlineContacts = Array.from(contactsMap.values()).filter((c) => c.online);
    if (onlineContacts.length === 0) {
      const hint = document.createElement("span");
      hint.className = "field-hint";
      hint.textContent = "No contacts online";
      onlineStrip.appendChild(hint);
      return;
    }
    for (const c of onlineContacts) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "strip-user";
      btn.title = `Message ${c.display_name || c.username}`;
      const av = document.createElement("div");
      av.className = "avatar sm";
      styleAvatar(av, c.display_name || c.username, false);
      const dot = document.createElement("span");
      dot.className = "avatar-dot";
      av.appendChild(dot);
      const nm = document.createElement("span");
      nm.className = "strip-name";
      nm.textContent = c.display_name || c.username;
      btn.appendChild(av);
      btn.appendChild(nm);
      btn.addEventListener("click", () => selectChat("dm", c.username));
      onlineStrip.appendChild(btn);
    }
  }

  function renderChatList() {
    const query = chatSearchInput.value.trim().toLowerCase();
    chatListEl.textContent = "";

    const totalReqs = requestsState.incoming.length + requestsState.outgoing.length;
    if (totalReqs > 0) {
      const reqRow = document.createElement("div");
      reqRow.className = "chat-row";
      reqRow.tabIndex = 0;
      const av = document.createElement("div");
      av.className = "avatar";
      av.style.backgroundColor = "#D97706";
      av.textContent = "!";
      const main = document.createElement("div");
      main.className = "chat-row-main";
      const top = document.createElement("div");
      top.className = "chat-row-top";
      const nm = document.createElement("span");
      nm.className = "chat-row-name";
      nm.textContent = "Contact requests";
      top.appendChild(nm);
      const badge = document.createElement("span");
      badge.className = "unread-badge";
      badge.textContent = String(totalReqs);
      top.appendChild(badge);
      const prev = document.createElement("span");
      prev.className = "chat-row-preview";
      prev.textContent = `${requestsState.incoming.length} incoming \u00B7 ${requestsState.outgoing.length} outgoing`;
      main.appendChild(top);
      main.appendChild(prev);
      reqRow.appendChild(av);
      reqRow.appendChild(main);
      reqRow.addEventListener("click", openRequestsModal);
      chatListEl.appendChild(reqRow);
    }

    for (const c of contactsMap.values()) ensureChat("dm", c.username);
    for (const r of roomsMap.values()) ensureChat("room", r.name, r.id);

    const items = Array.from(chatStore.values()).filter((c) => {
      if (c.kind === "dm" && !contactsMap.has(c.id.toLowerCase())) return false;
      if (c.kind === "room" && !roomsMap.has(c.id.toLowerCase())) return false;
      if (!query) return true;
      const label = c.kind === "dm" ? (displayNames.get(c.id) || c.id) : c.id;
      return label.toLowerCase().includes(query) || c.id.toLowerCase().includes(query);
    });

    items.sort((a, b) => (b.lastTs || 0) - (a.lastTs || 0) || a.id.localeCompare(b.id));

    if (items.length === 0 && totalReqs === 0) {
      const empty = document.createElement("p");
      empty.className = "field-hint";
      empty.style.padding = "16px";
      empty.textContent = query ? "No matching chats." : "No contacts or groups yet.";
      chatListEl.appendChild(empty);
      return;
    }

    for (const item of items) {
      const isSelected = activeChat && activeChat.kind === item.kind && activeChat.id.toLowerCase() === item.id.toLowerCase();
      const row = document.createElement("div");
      row.className = isSelected ? "chat-row active" : "chat-row";
      row.setAttribute("role", "option");
      row.tabIndex = 0;

      const label = item.kind === "room" ? `#${item.id}` : (displayNames.get(item.id) || item.id);
      const av = document.createElement("div");
      av.className = "avatar";
      styleAvatar(av, label, item.kind === "room");
      row.appendChild(av);

      const main = document.createElement("div");
      main.className = "chat-row-main";
      const top = document.createElement("div");
      top.className = "chat-row-top";
      const nameEl = document.createElement("span");
      nameEl.className = "chat-row-name";
      nameEl.textContent = label;
      top.appendChild(nameEl);
      const timeEl = document.createElement("span");
      timeEl.className = "chat-row-time";
      timeEl.textContent = item.lastTs ? formatTime(item.lastTs) : "";
      top.appendChild(timeEl);

      const bottom = document.createElement("div");
      bottom.className = "chat-row-bottom";
      const prevEl = document.createElement("span");
      prevEl.className = "chat-row-preview";
      if (item.preview) {
        prevEl.textContent = item.preview;
      } else if (item.kind === "room") {
        const rmeta = roomsMap.get(item.id.toLowerCase());
        prevEl.textContent = `${rmeta ? rmeta.member_count : 1} members`;
      } else {
        const cmeta = contactsMap.get(item.id.toLowerCase());
        prevEl.textContent = cmeta && cmeta.online ? "online" : "offline";
      }
      bottom.appendChild(prevEl);

      if (item.unread > 0) {
        const badge = document.createElement("span");
        badge.className = "unread-badge";
        badge.textContent = String(item.unread);
        bottom.appendChild(badge);
      }
      main.appendChild(top);
      main.appendChild(bottom);
      row.appendChild(main);

      row.addEventListener("click", () => selectChat(item.kind, item.id));
      row.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          selectChat(item.kind, item.id);
        }
      });
      chatListEl.appendChild(row);
    }
  }

  function syncConversationVisibility() {
    if (!activeChat) {
      emptyWelcome.hidden = false;
      welcomeHeading.textContent = `Welcome, ${myDisplayName || myNick}`;
      messagesArea.hidden = true;
      composerArea.hidden = true;
      convInfoBtn.hidden = true;
      styleAvatar(convAvatar, myDisplayName || myNick, false);
      convTitle.textContent = "NetChat";
      convSubtitle.textContent = "Select or add a chat";
      return;
    }
    emptyWelcome.hidden = true;
    messagesArea.hidden = false;
    composerArea.hidden = false;
    convInfoBtn.hidden = false;
    updateConversationHeader();
  }

  function updateConversationHeader() {
    if (!activeChat) return;
    if (activeChat.kind === "room") {
      styleAvatar(convAvatar, activeChat.id, true);
      convTitle.textContent = `#${activeChat.id}`;
    } else {
      const label = displayNames.get(activeChat.id) || activeChat.id;
      styleAvatar(convAvatar, label, false);
      convTitle.textContent = label;
    }
    updateConversationSubtitle();
  }

  function updateConversationSubtitle() {
    if (!activeChat) return;
    const typingUsers = Array.from(typingTimers.keys());
    if (typingUsers.length > 0) {
      convSubtitle.className = "conv-subtitle typing";
      convSubtitle.textContent = `${displayNames.get(typingUsers[0]) || typingUsers[0]} is typing...`;
      return;
    }
    convSubtitle.className = "conv-subtitle";
    if (activeChat.kind === "room") {
      const rmeta = roomsMap.get(activeChat.id.toLowerCase());
      convSubtitle.textContent = `${rmeta ? rmeta.member_count : 1} members \u00B7 ${rmeta ? rmeta.visibility : "private"}`;
    } else {
      const cmeta = contactsMap.get(activeChat.id.toLowerCase());
      convSubtitle.textContent = cmeta && cmeta.online ? "online" : "offline";
    }
  }

  async function selectChat(kind, id) {
    const rmeta = kind === "room" ? roomsMap.get(id.toLowerCase()) : null;
    const chat = ensureChat(kind, id, rmeta ? rmeta.id : null);
    chat.unread = 0;
    activeChat = { kind, id: rmeta ? rmeta.name : id, roomId: chat.roomId };
    syncConversationVisibility();
    renderChatList();

    if (!chat.historyLoaded) {
      try {
        const url = kind === "room"
          ? `/api/rooms/${chat.roomId}/messages`
          : `/api/dm/${encodeURIComponent(id)}/messages`;
        const data = await apiJson(url);
        chat.messages = (data.messages || []).map((m) => ({
          kind: "msg",
          sender: m.sender,
          transport: "WS",
          text: m.text,
          ts: m.ts,
        }));
        chat.historyLoaded = true;
      } catch {
        // ignore if unavailable
      }
    }

    renderActiveMessages();
    appShell.classList.add("mobile-chat-open");
    msgInput.focus();
  }

  function isNearBottom() {
    return messagesArea.scrollHeight - messagesArea.scrollTop - messagesArea.clientHeight < 64;
  }

  function renderActiveMessages() {
    if (!activeChat) return;
    const chat = ensureChat(activeChat.kind, activeChat.id, activeChat.roomId);
    messagesArea.textContent = "";

    if (chat.messages.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-chat";
      empty.textContent = "No messages yet. Say hi!";
      messagesArea.appendChild(empty);
      scrollBottomBtn.hidden = true;
      return;
    }

    const sep = document.createElement("div");
    sep.className = "date-sep";
    sep.textContent = "Today";
    messagesArea.appendChild(sep);

    let lastSender = null;
    for (const m of chat.messages) {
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
        const head = document.createElement("div");
        head.className = "announce-head";
        head.textContent = `Announcement \u00B7 ${displayNames.get(m.sender) || m.sender}`;
        const body = document.createElement("div");
        appendSafeTextWithLinks(body, m.text);
        box.appendChild(head);
        box.appendChild(body);
        messagesArea.appendChild(box);
        continue;
      }

      const isOwn = m.sender === myNick;
      const isTight = lastSender === m.sender;
      lastSender = m.sender;

      const group = document.createElement("div");
      group.className = `bubble-group ${isOwn ? "own" : "other"}${isTight ? " tight" : ""}`;

      if (!isOwn && activeChat.kind === "room" && !isTight) {
        const senderRow = document.createElement("div");
        senderRow.className = "bubble-sender";
        const nameSpan = document.createElement("span");
        nameSpan.style.color = hashColor(m.sender);
        nameSpan.textContent = displayNames.get(m.sender) || m.sender;
        senderRow.appendChild(nameSpan);
        if (m.transport === "TCP") {
          const tcp = document.createElement("span");
          tcp.className = "tcp-badge";
          tcp.textContent = "TCP";
          tcp.title = "Connected from a terminal TCP client";
          senderRow.appendChild(tcp);
        }
        group.appendChild(senderRow);
      }

      const bubble = document.createElement("div");
      bubble.className = "bubble";
      const textDiv = document.createElement("div");
      appendSafeTextWithLinks(textDiv, m.text);
      const timeSpan = document.createElement("span");
      timeSpan.className = "bubble-time";
      timeSpan.textContent = formatTime(m.ts);
      bubble.appendChild(textDiv);
      bubble.appendChild(timeSpan);
      group.appendChild(bubble);
      messagesArea.appendChild(group);
    }

    messagesArea.scrollTop = messagesArea.scrollHeight;
    scrollBottomBtn.hidden = true;
  }

  function pushMessageToChat(kind, id, entry) {
    const stick = isNearBottom();
    const chat = ensureChat(kind, id);
    chat.messages.push(entry);
    if (entry.text) {
      chat.preview = entry.sender && entry.kind === "msg"
        ? `${displayNames.get(entry.sender) || entry.sender}: ${entry.text}`
        : entry.text;
    }
    chat.lastTs = entry.ts || Date.now() / 1000;

    const isViewing = activeChat && activeChat.kind === kind && activeChat.id.toLowerCase() === id.toLowerCase();
    if (!isViewing && entry.kind === "msg" && entry.sender !== myNick) {
      chat.unread += 1;
    }
    renderChatList();
    if (isViewing) {
      renderActiveMessages();
      if (!stick) scrollBottomBtn.hidden = false;
    }
  }

  // --- Composer & Slash Commands ---
  function getAvailableCommands() {
    const cmds = [
      { cmd: "/msg", syntax: "/msg <username> <text>", help: "Message an accepted contact" },
    ];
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
    const q = val.toLowerCase();
    const matches = getAvailableCommands().filter((c) => c.cmd.startsWith(q));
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
      left.className = "cmd-name";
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

  msgInput.addEventListener("input", () => {
    autoGrowComposer();
    renderCmdPopup();
    const now = Date.now();
    if (activeChat && ws && ws.readyState === WebSocket.OPEN && !msgInput.value.startsWith("/") && now - lastTypingSent > 1500) {
      lastTypingSent = now;
      const pkt = activeChat.kind === "dm"
        ? { type: "typing", to: activeChat.id }
        : { type: "typing", room: activeChat.id };
      ws.send(JSON.stringify(pkt));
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

  composerForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = msgInput.value.trim();
    if (!text || !ws || ws.readyState !== WebSocket.OPEN || !activeChat) return;
    const payload = activeChat.kind === "dm"
      ? { type: "chat", to: activeChat.id, text }
      : { type: "chat", room: activeChat.id, text };
    const raw = JSON.stringify(payload);
    ws.send(raw);
    recordRawFrame("TX", raw);
    msgInput.value = "";
    cmdPopup.hidden = true;
    autoGrowComposer();
  });

  // --- Dialogs: Add Contact, Requests, My Invite + QR, Scan QR, Group Create, Explore, Info, Settings, Redeem ---
  function openAddContactModal() {
    lookupUsername.value = "";
    lookupResult.hidden = true;
    lookupResult.textContent = "";
    addContactModal.hidden = false;
    lookupUsername.focus();
  }

  lookupForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const uname = lookupUsername.value.trim();
    if (!uname) return;
    lookupResult.textContent = "";
    lookupResult.hidden = false;
    try {
      const u = await apiJson(`/api/users/lookup?username=${encodeURIComponent(uname)}`);
      const info = document.createElement("div");
      info.innerHTML = "";
      const nameStrong = document.createElement("strong");
      nameStrong.textContent = u.display_name || u.username;
      const sub = document.createElement("div");
      sub.className = "field-hint";
      sub.textContent = `@${u.username}`;
      info.appendChild(nameStrong);
      info.appendChild(sub);

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-primary";
      if (contactsMap.has(u.username.toLowerCase())) {
        btn.textContent = "Already contacts";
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
            btn.textContent = res.outcome === "auto_accepted" ? "Added!" : "Request sent";
            await reloadRequestsAndContacts();
          } catch (err) {
            btn.textContent = err.message;
          }
        });
      }
      lookupResult.appendChild(info);
      lookupResult.appendChild(btn);
    } catch {
      const msg = document.createElement("span");
      msg.className = "field-hint";
      msg.textContent = "No user found. They may be invite only. Ask them for their invite link or QR.";
      lookupResult.appendChild(msg);
    }
  });

  async function reloadRequestsAndContacts() {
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
      renderOnlineStrip();
      renderChatList();
    } catch {}
  }

  function openRequestsModal() {
    incomingRequestsList.textContent = "";
    outgoingRequestsList.textContent = "";

    if (requestsState.incoming.length === 0) {
      const p = document.createElement("p");
      p.className = "field-hint";
      p.textContent = "No incoming requests.";
      incomingRequestsList.appendChild(p);
    } else {
      for (const req of requestsState.incoming) {
        const row = document.createElement("div");
        row.className = "lookup-result";
        const span = document.createElement("span");
        span.textContent = `${req.display_name || req.username} (@${req.username})`;
        const acts = document.createElement("div");
        acts.style.display = "flex";
        acts.style.gap = "6px";
        const acc = document.createElement("button");
        acc.type = "button";
        acc.className = "btn-primary";
        acc.textContent = "Accept";
        acc.addEventListener("click", async () => {
          await apiJson(`/api/requests/${req.id}/accept`, { method: "POST" });
          await reloadRequestsAndContacts();
          openRequestsModal();
        });
        const dec = document.createElement("button");
        dec.type = "button";
        dec.className = "btn-secondary";
        dec.textContent = "Decline";
        dec.addEventListener("click", async () => {
          await apiJson(`/api/requests/${req.id}/decline`, { method: "POST" });
          await reloadRequestsAndContacts();
          openRequestsModal();
        });
        acts.appendChild(acc);
        acts.appendChild(dec);
        row.appendChild(span);
        row.appendChild(acts);
        incomingRequestsList.appendChild(row);
      }
    }

    if (requestsState.outgoing.length === 0) {
      const p = document.createElement("p");
      p.className = "field-hint";
      p.textContent = "No outgoing requests.";
      outgoingRequestsList.appendChild(p);
    } else {
      for (const req of requestsState.outgoing) {
        const row = document.createElement("div");
        row.className = "lookup-result";
        const span = document.createElement("span");
        span.textContent = `${req.display_name || req.username} (@${req.username})`;
        const can = document.createElement("button");
        can.type = "button";
        can.className = "btn-secondary";
        can.textContent = "Cancel";
        can.addEventListener("click", async () => {
          await apiJson(`/api/requests/${req.id}/cancel`, { method: "POST" });
          await reloadRequestsAndContacts();
          openRequestsModal();
        });
        row.appendChild(span);
        row.appendChild(can);
        outgoingRequestsList.appendChild(row);
      }
    }
    requestsModal.hidden = false;
  }

  function renderQrSvg(urlText) {
    qrContainer.textContent = "";
    if (typeof window.qrcode === "function") {
      const qr = window.qrcode(0, "M");
      qr.addData(urlText);
      qr.make();
      const tmp = document.createElement("div");
      tmp.innerHTML = qr.createSvgTag(4, 2);
      const svg = tmp.querySelector("svg");
      if (svg) qrContainer.appendChild(svg);
    } else {
      qrContainer.textContent = urlText;
    }
  }

  let currentInviteMode = { kind: "user", roomId: null };

  async function openInviteModal(kind = "user", roomId = null, titleText = "My invite link and QR") {
    currentInviteMode = { kind, roomId };
    inviteModalTitle.textContent = titleText;
    inviteResetBtn.hidden = kind !== "user";
    const endpoint = kind === "user" ? "/api/invites/user" : `/api/rooms/${roomId}/invites`;
    const data = await apiJson(endpoint, { method: "POST" });
    const fullUrl = `${window.location.origin}${data.link}`;
    inviteLinkInput.value = fullUrl;
    inviteExpiry.textContent = `Expires in 24 hours (${new Date(data.expires_at * 1000).toLocaleString()})`;
    renderQrSvg(fullUrl);
    inviteModal.hidden = false;
  }

  inviteCopyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(inviteLinkInput.value);
      inviteCopyBtn.textContent = "Copied!";
      setTimeout(() => { inviteCopyBtn.textContent = "Copy"; }, 1500);
    } catch {
      inviteLinkInput.select();
    }
  });

  inviteResetBtn.addEventListener("click", () => openInviteModal("user", null, "My invite link and QR"));

  // --- Scan QR / Paste Invite ---
  function stopCamera() {
    if (scanTimer) { clearInterval(scanTimer); scanTimer = null; }
    if (cameraStream) {
      cameraStream.getTracks().forEach((t) => t.stop());
      cameraStream = null;
    }
    scanVideo.hidden = true;
  }

  function openScanModal() {
    pasteInviteInput.value = "";
    scanError.hidden = true;
    scanModal.hidden = false;
  }

  startCameraBtn.addEventListener("click", async () => {
    scanError.hidden = true;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      scanError.textContent = "Camera unavailable (requires https or localhost). Paste the invite link below.";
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
          stopCamera();
          scanModal.hidden = true;
          openRedeemPreview(foundText);
        }
      }, 300);
    } catch {
      scanError.textContent = "Camera permission denied or unavailable. Paste the invite link below.";
      scanError.hidden = false;
    }
  });

  pasteInviteForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = pasteInviteInput.value.trim();
    if (!raw) return;
    stopCamera();
    scanModal.hidden = true;
    await openRedeemPreview(raw);
  });

  async function openRedeemPreview(rawTokenOrLink) {
    redeemError.hidden = true;
    try {
      const prev = await apiJson(`/api/invites/preview?token=${encodeURIComponent(rawTokenOrLink)}`);
      redeemTitle.textContent = prev.kind === "user" ? "Add contact?" : "Join group?";
      redeemDesc.textContent = prev.kind === "user"
        ? `Add ${prev.display_name || prev.username} (@${prev.username}) as a contact?`
        : `Join group #${prev.name}?`;
      redeemAccept.onclick = async () => {
        try {
          const res = await apiJson("/api/invites/redeem", {
            method: "POST",
            body: JSON.stringify({ token: rawTokenOrLink }),
          });
          redeemModal.hidden = true;
          pendingInviteToken = null;
          try { sessionStorage.removeItem("pending_invite"); } catch {}
          if (window.location.pathname.startsWith("/invite/")) history.replaceState(null, "", "/");
          await reloadRequestsAndContacts();
          if (res.kind === "user") selectChat("dm", res.username);
          else if (res.room) selectChat("room", res.room.name);
        } catch (err) {
          redeemError.textContent = err.message;
          redeemError.hidden = false;
        }
      };
      redeemModal.hidden = false;
    } catch (err) {
      redeemTitle.textContent = "Invalid invite";
      redeemDesc.textContent = err.message;
      redeemAccept.hidden = true;
      redeemModal.hidden = false;
    }
  }

  // --- Group Creation, Explore, & Info Panel ---
  createGroupForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    createGroupError.hidden = true;
    try {
      const res = await apiJson("/api/rooms", {
        method: "POST",
        body: JSON.stringify({
          name: groupNameInput.value.trim(),
          description: groupDescInput.value.trim(),
          visibility: groupVisSelect.value,
        }),
      });
      createGroupModal.hidden = true;
      groupNameInput.value = "";
      groupDescInput.value = "";
      await reloadRequestsAndContacts();
      await selectChat("room", res.room.name);
      await openInviteModal("room", res.room.id, `Invite to #${res.room.name}`);
    } catch (err) {
      createGroupError.textContent = err.message;
      createGroupError.hidden = false;
    }
  });

  async function openExploreModal() {
    exploreList.textContent = "";
    exploreModal.hidden = false;
    const data = await apiJson("/api/rooms/explore");
    const rooms = data.rooms || [];
    if (rooms.length === 0) {
      const p = document.createElement("p");
      p.className = "field-hint";
      p.textContent = "No public groups available.";
      exploreList.appendChild(p);
      return;
    }
    for (const r of rooms) {
      const row = document.createElement("div");
      row.className = "lookup-result";
      const left = document.createElement("div");
      const st = document.createElement("strong");
      st.textContent = `#${r.name}`;
      const sub = document.createElement("div");
      sub.className = "field-hint";
      sub.textContent = `${r.member_count} members${r.description ? ` \u00B7 ${r.description}` : ""}`;
      left.appendChild(st);
      left.appendChild(sub);

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-primary";
      if (roomsMap.has(r.name.toLowerCase())) {
        btn.textContent = "Open";
        btn.addEventListener("click", () => {
          exploreModal.hidden = true;
          selectChat("room", r.name);
        });
      } else {
        btn.textContent = "Join";
        btn.addEventListener("click", async () => {
          await apiJson(`/api/rooms/${r.id}/join`, { method: "POST" });
          await reloadRequestsAndContacts();
          exploreModal.hidden = true;
          selectChat("room", r.name);
        });
      }
      row.appendChild(left);
      row.appendChild(btn);
      exploreList.appendChild(row);
    }
  }

  async function openInfoModal() {
    if (!activeChat) return;
    infoBody.textContent = "";
    infoActions.textContent = "";

    if (activeChat.kind === "dm") {
      const uname = activeChat.id;
      infoTitle.textContent = displayNames.get(uname) || uname;
      const p = document.createElement("p");
      p.className = "field-hint";
      p.textContent = `Username: @${uname}`;
      infoBody.appendChild(p);

      const remBtn = document.createElement("button");
      remBtn.type = "button";
      remBtn.className = "btn-secondary";
      remBtn.textContent = "Remove contact";
      remBtn.addEventListener("click", () => {
        infoModal.hidden = true;
        openConfirmModal("Remove contact?", `Remove ${uname} from your contacts?`, async () => {
          await apiJson(`/api/contacts/${encodeURIComponent(uname)}`, { method: "DELETE" });
          activeChat = null;
          await reloadRequestsAndContacts();
          syncConversationVisibility();
        });
      });

      const blkBtn = document.createElement("button");
      blkBtn.type = "button";
      blkBtn.className = "btn-danger";
      blkBtn.textContent = "Block user";
      blkBtn.addEventListener("click", () => {
        infoModal.hidden = true;
        openConfirmModal("Block user?", `Block ${uname}? Neither of you will be able to message.`, async () => {
          await apiJson("/api/blocks", { method: "POST", body: JSON.stringify({ username: uname }) });
          await apiJson(`/api/contacts/${encodeURIComponent(uname)}`, { method: "DELETE" });
          activeChat = null;
          await reloadRequestsAndContacts();
          syncConversationVisibility();
        });
      });

      infoActions.appendChild(remBtn);
      infoActions.appendChild(blkBtn);
      infoModal.hidden = false;
      return;
    }

    const rmeta = roomsMap.get(activeChat.id.toLowerCase());
    if (!rmeta) return;
    infoTitle.textContent = `#${rmeta.name} (${rmeta.visibility})`;
    const data = await apiJson(`/api/rooms/${rmeta.id}/members`);
    const canManage = rmeta.my_role === "owner" || rmeta.my_role === "admin";

    for (const m of data.members || []) {
      const row = document.createElement("div");
      row.className = "lookup-result";
      const sp = document.createElement("span");
      sp.textContent = `${m.display_name || m.username} (@${m.username}) \u00B7 ${m.role}`;
      row.appendChild(sp);
      if (canManage && m.username.toLowerCase() !== myNick.toLowerCase()) {
        const rb = document.createElement("button");
        rb.type = "button";
        rb.className = "btn-danger";
        rb.textContent = "Remove";
        rb.addEventListener("click", async () => {
          await apiJson(`/api/rooms/${rmeta.id}/members/${encodeURIComponent(m.username)}/remove`, { method: "POST" });
          openInfoModal();
        });
        row.appendChild(rb);
      }
      infoBody.appendChild(row);
    }

    if (canManage) {
      const invBtn = document.createElement("button");
      invBtn.type = "button";
      invBtn.className = "btn-primary";
      invBtn.textContent = "Invite people";
      invBtn.addEventListener("click", () => {
        infoModal.hidden = true;
        openInviteModal("room", rmeta.id, `Invite to #${rmeta.name}`);
      });
      infoActions.appendChild(invBtn);
    }

    const leaveBtn = document.createElement("button");
    leaveBtn.type = "button";
    leaveBtn.className = "btn-danger";
    leaveBtn.textContent = "Leave group";
    leaveBtn.addEventListener("click", async () => {
      await apiJson(`/api/rooms/${rmeta.id}/leave`, { method: "POST" });
      infoModal.hidden = true;
      activeChat = null;
      await reloadRequestsAndContacts();
      syncConversationVisibility();
    });
    infoActions.appendChild(leaveBtn);
    infoModal.hidden = false;
  }

  async function openSettingsModal() {
    settingsDisplay.value = myDisplayName || myNick;
    settingsFindMode.value = myFindMode || "anyone_with_username";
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
          const row = document.createElement("div");
          row.className = "lookup-result";
          const sp = document.createElement("span");
          sp.textContent = `${b.display_name || b.username} (@${b.username})`;
          const ub = document.createElement("button");
          ub.type = "button";
          ub.className = "btn-secondary";
          ub.textContent = "Unblock";
          ub.addEventListener("click", async () => {
            await apiJson(`/api/blocks/${encodeURIComponent(b.username)}`, { method: "DELETE" });
            openSettingsModal();
          });
          row.appendChild(sp);
          row.appendChild(ub);
          blockedList.appendChild(row);
        }
      }
    } catch {}
    settingsModal.hidden = false;
  }

  settingsForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const updated = await apiJson("/api/me/settings", {
      method: "PATCH",
      body: JSON.stringify({
        display_name: settingsDisplay.value.trim(),
        find_mode: settingsFindMode.value,
      }),
    });
    myDisplayName = updated.display_name;
    myFindMode = updated.find_mode;
    meName.textContent = myDisplayName;
    settingsModal.hidden = true;
  });

  function openConfirmModal(title, message, onConfirm) {
    confirmTitle.textContent = title;
    confirmMsg.textContent = message;
    pendingConfirm = onConfirm;
    confirmModal.hidden = false;
  }

  // --- Network Slide-Over Drawer ---
  function openNetworkDrawer() {
    drawerBackdrop.hidden = false;
    networkDrawer.hidden = false;
    drawerCloseBtn.focus();
  }

  function closeNetworkDrawer() {
    drawerBackdrop.hidden = true;
    networkDrawer.hidden = true;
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
    num.className = "ev-num";
    num.textContent = ev.num || "00";
    const step = document.createElement("span");
    step.className = "ev-step";
    step.textContent = `${ev.step}()`;
    const ts = document.createElement("span");
    ts.className = "ev-num";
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

  // --- WebSocket Connection ---
  function enterChatScreen() {
    authScreen.hidden = true;
    chatScreen.hidden = false;
    styleAvatar(meAvatar, myDisplayName || myNick, false);
    meName.textContent = myDisplayName || myNick;
    menuAdminLink.hidden = !isAdmin;
    setConnStatus("connected");
    syncConversationVisibility();
    renderOnlineStrip();
    renderChatList();
    connectEventsSocket();
    if (pendingInviteToken) {
      redeemAccept.hidden = false;
      openRedeemPreview(pendingInviteToken);
    }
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
    refreshJoinStatus();
    if (reason) { loginError.textContent = reason; loginError.hidden = false; }
  }

  function scheduleReconnect() {
    if (manualDisconnect || !myNick) return;
    const delayMs = Math.min(16000, 1000 * Math.pow(2, reconnectAttempts));
    reconnectAttempts++;
    setConnStatus("reconnecting", `You are offline. Reconnecting in ${Math.round(delayMs / 1000)}s...`);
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

      if (msg.type === "ban" || msg.type === "kicked") {
        authRejected = true;
        manualDisconnect = true;
        socket.close();
        exitToAuthScreen(msg.text || "Disconnected by server.");
      } else if (msg.type === "hello") {
        contactsMap.clear();
        for (const c of msg.contacts || []) {
          contactsMap.set(c.username.toLowerCase(), c);
          displayNames.set(c.username, c.display_name || c.username);
        }
        roomsMap.clear();
        for (const r of msg.rooms || []) {
          roomsMap.set(r.name.toLowerCase(), r);
        }
        if (msg.requests) {
          requestsState.incoming = msg.requests.incoming || [];
          requestsState.outgoing = msg.requests.outgoing || [];
        }
        if (!joined || chatScreen.hidden) {
          joined = true;
          enterChatScreen();
        } else {
          setConnStatus("connected");
          renderOnlineStrip();
          renderChatList();
          updateConversationHeader();
        }
      } else if (msg.type === "presence") {
        const c = contactsMap.get(String(msg.username || "").toLowerCase());
        if (c) {
          c.online = Boolean(msg.online);
          renderOnlineStrip();
          renderChatList();
          updateConversationSubtitle();
        }
      } else if (msg.type === "contact_request") {
        await reloadRequestsAndContacts();
      } else if (msg.type === "contact_added" || msg.type === "contact_removed" || msg.type === "room_added" || msg.type === "room_removed" || msg.type === "member_joined" || msg.type === "member_left") {
        await reloadRequestsAndContacts();
        if (msg.type === "room_removed" && activeChat && activeChat.kind === "room" && activeChat.id.toLowerCase() === String(msg.room || "").toLowerCase()) {
          activeChat = null;
          syncConversationVisibility();
        }
      } else if (msg.type === "typing") {
        if (msg.sender && msg.sender !== myNick) {
          if (typingTimers.has(msg.sender)) clearTimeout(typingTimers.get(msg.sender));
          typingTimers.set(msg.sender, setTimeout(() => { typingTimers.delete(msg.sender); updateConversationSubtitle(); }, 2500));
          updateConversationSubtitle();
        }
      } else if (msg.type === "chat") {
        pushMessageToChat("room", msg.room || "", {
          kind: "msg",
          sender: msg.sender || "unknown",
          transport: msg.kind || "WS",
          text: msg.text || "",
          ts: msg.ts || Date.now() / 1000,
        });
      } else if (msg.type === "pm") {
        const peer = msg.sender === myNick ? msg.to : msg.sender;
        if (peer) {
          pushMessageToChat("dm", peer, {
            kind: "msg",
            sender: msg.sender || "unknown",
            transport: msg.kind || "WS",
            text: msg.text || "",
            ts: msg.ts || Date.now() / 1000,
          });
        }
      } else if (msg.type === "announce") {
        pushMessageToChat("room", msg.room || "", {
          kind: "announce",
          sender: msg.sender || "admin",
          text: msg.text || "",
          ts: msg.ts || Date.now() / 1000,
        });
      } else if (msg.type === "error") {
        const errText = msg.text || msg.message || "Something went wrong.";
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
    isAdmin = user.role === "admin";
    displayNames.set(myNick, myDisplayName);
    connectWebSocket(false);
  }

  async function checkAutoLogin() {
    try {
      const resp = await fetch("/api/me");
      if (resp.ok) {
        startSession(await resp.json());
        return;
      }
    } catch {}
    refreshJoinStatus();
  }

  // --- Event Listeners ---
  tabLogin.addEventListener("click", () => switchAuthTab("login"));
  tabRegister.addEventListener("click", () => switchAuthTab("register"));
  loginTogglePw.addEventListener("click", () => togglePasswordVisibility(loginPassword, loginTogglePw));
  regTogglePw.addEventListener("click", () => togglePasswordVisibility(regPassword, regTogglePw));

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

  newChatBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    leftMenu.hidden = true;
    newChatMenu.hidden = !newChatMenu.hidden;
  });

  leftMenuBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    newChatMenu.hidden = true;
    leftMenu.hidden = !leftMenu.hidden;
  });

  document.getElementById("nc-add-contact").addEventListener("click", () => { newChatMenu.hidden = true; openAddContactModal(); });
  document.getElementById("nc-new-group").addEventListener("click", () => { newChatMenu.hidden = true; createGroupError.hidden = true; createGroupModal.hidden = false; });
  document.getElementById("nc-join-invite").addEventListener("click", () => { newChatMenu.hidden = true; openScanModal(); });
  document.getElementById("nc-scan-qr").addEventListener("click", () => { newChatMenu.hidden = true; openScanModal(); });
  document.getElementById("nc-explore").addEventListener("click", () => { newChatMenu.hidden = true; openExploreModal(); });

  document.getElementById("card-add-contact").addEventListener("click", openAddContactModal);
  document.getElementById("card-my-invite").addEventListener("click", () => openInviteModal("user"));
  document.getElementById("card-scan-invite").addEventListener("click", openScanModal);
  document.getElementById("card-create-group").addEventListener("click", () => { createGroupError.hidden = true; createGroupModal.hidden = false; });
  document.getElementById("link-explore-public").addEventListener("click", openExploreModal);

  menuNetworkBtn.addEventListener("click", () => { leftMenu.hidden = true; openNetworkDrawer(); });
  menuSettingsBtn.addEventListener("click", () => { leftMenu.hidden = true; openSettingsModal(); });
  menuThemeBtn.addEventListener("click", cycleTheme);
  menuLogoutBtn.addEventListener("click", async () => {
    leftMenu.hidden = true;
    manualDisconnect = true;
    try { await fetch("/api/logout", { method: "POST" }); } catch {}
    if (ws) { ws.close(); ws = null; }
    exitToAuthScreen("");
  });

  chatSearchInput.addEventListener("input", renderChatList);
  mobileBackBtn.addEventListener("click", (e) => { e.stopPropagation(); appShell.classList.remove("mobile-chat-open"); });
  convInfoBtn.addEventListener("click", openInfoModal);
  convHeaderClick.addEventListener("click", () => { if (activeChat) openInfoModal(); });

  networkBtn.addEventListener("click", openNetworkDrawer);
  drawerCloseBtn.addEventListener("click", closeNetworkDrawer);
  drawerBackdrop.addEventListener("click", closeNetworkDrawer);
  tabSockets.addEventListener("click", () => switchDrawerTab("sockets"));
  tabProtocol.addEventListener("click", () => switchDrawerTab("protocol"));
  tabLayers.addEventListener("click", () => switchDrawerTab("layers"));

  messagesArea.addEventListener("scroll", () => { if (isNearBottom()) scrollBottomBtn.hidden = true; });
  scrollBottomBtn.addEventListener("click", () => { messagesArea.scrollTop = messagesArea.scrollHeight; scrollBottomBtn.hidden = true; });

  document.getElementById("add-contact-close").addEventListener("click", () => { addContactModal.hidden = true; });
  document.getElementById("requests-close").addEventListener("click", () => { requestsModal.hidden = true; });
  document.getElementById("invite-close").addEventListener("click", () => { inviteModal.hidden = true; });
  document.getElementById("scan-close").addEventListener("click", () => { stopCamera(); scanModal.hidden = true; });
  document.getElementById("create-group-close").addEventListener("click", () => { createGroupModal.hidden = true; });
  document.getElementById("explore-close").addEventListener("click", () => { exploreModal.hidden = true; });
  document.getElementById("info-close").addEventListener("click", () => { infoModal.hidden = true; });
  document.getElementById("settings-close").addEventListener("click", () => { settingsModal.hidden = true; });
  document.getElementById("redeem-cancel").addEventListener("click", () => {
    redeemModal.hidden = true;
    redeemAccept.hidden = false;
    pendingInviteToken = null;
    try { sessionStorage.removeItem("pending_invite"); } catch {}
    if (window.location.pathname.startsWith("/invite/")) history.replaceState(null, "", "/");
  });
  document.getElementById("confirm-cancel").addEventListener("click", () => { confirmModal.hidden = true; pendingConfirm = null; });
  confirmOk.addEventListener("click", () => {
    const fn = pendingConfirm;
    confirmModal.hidden = true;
    pendingConfirm = null;
    if (fn) fn();
  });

  document.addEventListener("click", () => { leftMenu.hidden = true; newChatMenu.hidden = true; });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!networkDrawer.hidden) closeNetworkDrawer();
      stopCamera();
      addContactModal.hidden = true;
      requestsModal.hidden = true;
      inviteModal.hidden = true;
      scanModal.hidden = true;
      createGroupModal.hidden = true;
      exploreModal.hidden = true;
      infoModal.hidden = true;
      settingsModal.hidden = true;
      redeemModal.hidden = true;
      confirmModal.hidden = true;
      leftMenu.hidden = true;
      newChatMenu.hidden = true;
    }
  });

  window.addEventListener("offline", () => setConnStatus("offline", "You are offline. Reconnecting..."));
  window.addEventListener("online", () => {
    if (!manualDisconnect && !chatScreen.hidden && (!ws || ws.readyState !== WebSocket.OPEN)) {
      reconnectAttempts = 0;
      scheduleReconnect();
    }
  });

  loadThemePreference();
  checkAutoLogin();
})();
