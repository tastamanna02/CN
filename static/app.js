(() => {
  const AVATAR_PALETTE = [
    "#0D9488", "#2563EB", "#7C3AED", "#DB2777",
    "#D97706", "#059669", "#4F46E5", "#E11D48",
  ];

  // DOM refs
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

  const meAvatar = document.getElementById("me-avatar");
  const meName = document.getElementById("me-name");
  const meDot = document.getElementById("me-dot");
  const meStatusText = document.getElementById("me-status-text");
  const newChatBtn = document.getElementById("new-chat-btn");
  const leftMenuBtn = document.getElementById("left-menu-btn");
  const leftMenu = document.getElementById("left-menu");
  const menuNetworkBtn = document.getElementById("menu-network-btn");
  const menuAdminLink = document.getElementById("menu-admin-link");
  const menuThemeBtn = document.getElementById("menu-theme-btn");
  const menuLogoutBtn = document.getElementById("menu-logout-btn");
  const chatSearchInput = document.getElementById("chat-search-input");
  const onlineStrip = document.getElementById("online-strip");
  const chatListEl = document.getElementById("chat-list");

  const mobileBackBtn = document.getElementById("mobile-back-btn");
  const convAvatar = document.getElementById("conv-avatar");
  const convTitle = document.getElementById("conv-title");
  const convSubtitle = document.getElementById("conv-subtitle");
  const networkBtn = document.getElementById("network-btn");
  const messagesArea = document.getElementById("messages-area");
  const scrollBottomBtn = document.getElementById("scroll-bottom-btn");

  const cmdPopup = document.getElementById("cmd-popup");
  const composerForm = document.getElementById("composer-form");
  const msgInput = document.getElementById("msg-input");
  const sendBtn = document.getElementById("send-btn");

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

  const newChatModal = document.getElementById("new-chat-modal");
  const newChatClose = document.getElementById("new-chat-close");
  const newChatSearch = document.getElementById("new-chat-search");
  const newChatList = document.getElementById("new-chat-list");
  const joinRoomForm = document.getElementById("join-room-form");
  const newRoomInput = document.getElementById("new-room-input");

  const confirmModal = document.getElementById("confirm-modal");
  const confirmTitle = document.getElementById("confirm-title");
  const confirmMsg = document.getElementById("confirm-msg");
  const confirmCancel = document.getElementById("confirm-cancel");
  const confirmOk = document.getElementById("confirm-ok");

  // State
  let ws = null;
  let eventsWs = null;
  let myNick = "";
  let myDisplayName = "";
  let isAdmin = false;
  let currentRoom = "general";
  let activeChat = { kind: "room", id: "general" }; // { kind: "room"|"dm", id: string }
  let manualDisconnect = false;
  let reconnectAttempts = 0;
  let reconnectTimer = null;
  let lastTypingSent = 0;
  let cmdActiveIndex = 0;
  let pendingConfirm = null;
  let themeMode = "system";

  const roomCounts = new Map([["general", 0], ["networking", 0], ["lab", 0]]);
  const roomOnlineUsers = [];
  const displayNames = new Map();
  const chatStore = new Map(); // key ("room:general" | "dm:alice") -> { kind, id, messages:[], unread:0, preview:"", lastTs:0 }
  const typingTimers = new Map();
  const recentRawFrames = [];

  // --- Theme ---
  function loadThemePreference() {
    try {
      const saved = localStorage.getItem("netchat_theme");
      if (saved === "light" || saved === "dark" || saved === "system") {
        themeMode = saved;
      }
    } catch {
      themeMode = "system";
    }
    applyTheme();
  }

  function applyTheme() {
    let resolved = themeMode;
    if (themeMode === "system") {
      resolved = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches
        ? "light"
        : "dark";
    }
    document.documentElement.setAttribute("data-theme", resolved);
    const label = themeMode.charAt(0).toUpperCase() + themeMode.slice(1);
    menuThemeBtn.textContent = `Theme: ${label}`;
  }

  function cycleTheme() {
    const order = ["system", "dark", "light"];
    themeMode = order[(order.indexOf(themeMode) + 1) % order.length];
    try {
      localStorage.setItem("netchat_theme", themeMode);
    } catch {
      // ignore storage errors
    }
    applyTheme();
  }

  if (window.matchMedia) {
    window.matchMedia("(prefers-color-scheme: light)").addEventListener("change", () => {
      if (themeMode === "system") applyTheme();
    });
  }

  // --- Helpers ---
  function hashColor(name) {
    let h = 0;
    const s = String(name || "");
    for (let i = 0; i < s.length; i++) {
      h = ((h << 5) - h + s.charCodeAt(i)) | 0;
    }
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
    return `${kind}:${id}`;
  }

  function ensureChat(kind, id) {
    const key = chatKey(kind, id);
    if (!chatStore.has(key)) {
      chatStore.set(key, {
        kind,
        id,
        messages: [],
        unread: 0,
        preview: "",
        lastTs: 0,
      });
    }
    return chatStore.get(key);
  }

  // Safely escape user text and linkify only http:// or https:// URLs.
  function appendSafeTextWithLinks(container, text) {
    const str = String(text || "");
    const urlRegex = /(https?:\/\/[^\s<>"']+)/g;
    let lastIdx = 0;
    let match;
    while ((match = urlRegex.exec(str)) !== null) {
      if (match.index > lastIdx) {
        container.appendChild(document.createTextNode(str.slice(lastIdx, match.index)));
      }
      const url = match[1];
      const a = document.createElement("a");
      a.href = url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = url;
      container.appendChild(a);
      lastIdx = urlRegex.lastIndex;
    }
    if (lastIdx < str.length) {
      container.appendChild(document.createTextNode(str.slice(lastIdx)));
    }
  }

  // --- Auth Screen ---
  async function refreshJoinStatus() {
    try {
      const resp = await fetch("/api/status");
      if (!resp.ok) throw new Error("unreachable");
      const data = await resp.json();
      joinDot.className = "status-dot";
      joinStatusLine.textContent = `Server online \u00B7 ${data.connected} people chatting`;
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
    btnEl.setAttribute("aria-label", show ? "Hide password" : "Show password");
  }

  function showAuthError(el, msg) {
    el.textContent = msg;
    el.hidden = false;
  }

  // --- Connection Status ---
  function setConnStatus(state, label) {
    if (state === "connected") {
      meDot.className = "status-dot";
      meStatusText.textContent = "online";
      offlineBanner.hidden = true;
    } else if (state === "reconnecting") {
      meDot.className = "status-dot reconnecting";
      meStatusText.textContent = "reconnecting";
      offlineText.textContent = label || "You are offline. Reconnecting...";
      offlineBanner.hidden = false;
    } else {
      meDot.className = "status-dot offline";
      meStatusText.textContent = "offline";
      offlineText.textContent = label || "You are offline. Reconnecting...";
      offlineBanner.hidden = false;
    }
  }

  // --- Left Pane Rendering ---
  function renderOnlineStrip() {
    onlineStrip.textContent = "";
    for (const u of roomOnlineUsers) {
      if (u.nickname === myNick) continue;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "strip-user";
      btn.title = `Message ${u.nickname}`;
      btn.setAttribute("aria-label", `Start private chat with ${u.nickname}`);

      const av = document.createElement("div");
      av.className = "avatar sm";
      styleAvatar(av, u.nickname, false);
      const dot = document.createElement("span");
      dot.className = "avatar-dot";
      av.appendChild(dot);

      const nm = document.createElement("span");
      nm.className = "strip-name";
      nm.textContent = u.display_name || u.nickname;

      btn.appendChild(av);
      btn.appendChild(nm);
      btn.addEventListener("click", () => openPrivateChat(u.nickname));
      onlineStrip.appendChild(btn);
    }
  }

  function renderChatList() {
    const query = chatSearchInput.value.trim().toLowerCase();
    chatListEl.textContent = "";

    // Ensure all known rooms exist in chatStore
    for (const r of roomCounts.keys()) {
      ensureChat("room", r);
    }

    const items = Array.from(chatStore.values()).filter((c) => {
      if (!query) return true;
      return c.id.toLowerCase().includes(query);
    });

    items.sort((a, b) => {
      if (a.kind !== b.kind) return a.kind === "room" ? -1 : 1;
      if (a.kind === "room" && a.id === "general") return -1;
      if (b.kind === "room" && b.id === "general") return 1;
      return (b.lastTs || 0) - (a.lastTs || 0) || a.id.localeCompare(b.id);
    });

    if (items.length === 0) {
      const empty = document.createElement("p");
      empty.className = "empty-hint";
      empty.style.padding = "16px";
      empty.textContent = "No matching chats.";
      chatListEl.appendChild(empty);
      return;
    }

    for (const item of items) {
      const isSelected = activeChat.kind === item.kind && activeChat.id === item.id;
      const row = document.createElement("div");
      row.className = isSelected ? "chat-row active" : "chat-row";
      row.setAttribute("role", "option");
      row.setAttribute("aria-selected", String(isSelected));
      row.tabIndex = 0;

      const av = document.createElement("div");
      av.className = "avatar";
      styleAvatar(av, item.id, item.kind === "room");
      row.appendChild(av);

      const main = document.createElement("div");
      main.className = "chat-row-main";

      const top = document.createElement("div");
      top.className = "chat-row-top";

      const nameEl = document.createElement("span");
      nameEl.className = "chat-row-name";
      nameEl.textContent = item.kind === "room" ? `#${item.id}` : (displayNames.get(item.id) || item.id);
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
        prevEl.textContent = `${roomCounts.get(item.id) || 0} online`;
      } else {
        prevEl.textContent = "Private conversation";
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

      // Admin-only "..." Kick / Ban menu on DM rows
      if (isAdmin && item.kind === "dm" && item.id.toLowerCase() !== "admin") {
        const moreBtn = document.createElement("button");
        moreBtn.type = "button";
        moreBtn.className = "row-more-btn";
        moreBtn.setAttribute("aria-label", `Actions for ${item.id}`);
        moreBtn.textContent = "\u22EF";
        moreBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          showUserActionMenu(moreBtn, item.id);
        });
        row.appendChild(moreBtn);
      }

      const activate = () => selectChat(item.kind, item.id);
      row.addEventListener("click", activate);
      row.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          activate();
        } else if (e.key === "ArrowDown" && row.nextElementSibling) {
          e.preventDefault();
          row.nextElementSibling.focus();
        } else if (e.key === "ArrowUp" && row.previousElementSibling) {
          e.preventDefault();
          row.previousElementSibling.focus();
        }
      });

      chatListEl.appendChild(row);
    }
  }

  let activeRowMenu = null;
  function closeRowMenu() {
    if (activeRowMenu) {
      activeRowMenu.remove();
      activeRowMenu = null;
    }
  }

  function showUserActionMenu(anchorBtn, targetName) {
    closeRowMenu();
    const menu = document.createElement("div");
    menu.className = "dropdown-menu";
    menu.style.top = "44px";
    menu.style.right = "12px";

    const kickBtn = document.createElement("button");
    kickBtn.type = "button";
    kickBtn.className = "menu-item";
    kickBtn.textContent = `Kick ${targetName}`;
    kickBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      closeRowMenu();
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "chat", text: `/kick ${targetName}` }));
      }
    });

    const banBtn = document.createElement("button");
    banBtn.type = "button";
    banBtn.className = "menu-item danger";
    banBtn.textContent = `Ban ${targetName}`;
    banBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      closeRowMenu();
      openConfirmModal(
        `Ban ${targetName}?`,
        `Ban ${targetName}? They will not be able to rejoin.`,
        () => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: "chat", text: `/ban ${targetName}` }));
          }
        }
      );
    });

    menu.appendChild(kickBtn);
    menu.appendChild(banBtn);
    anchorBtn.parentElement.appendChild(menu);
    activeRowMenu = menu;
  }

  // --- Conversation Pane ---
  function updateConversationHeader() {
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
    const typingUsers = Array.from(typingTimers.keys());
    if (activeChat.kind === "room" && typingUsers.length > 0) {
      convSubtitle.className = "conv-subtitle typing";
      convSubtitle.textContent =
        typingUsers.length === 1
          ? `${typingUsers[0]} is typing...`
          : `${typingUsers.join(", ")} are typing...`;
      return;
    }
    convSubtitle.className = "conv-subtitle";
    if (activeChat.kind === "room") {
      const count = roomCounts.get(activeChat.id) ?? roomOnlineUsers.length;
      convSubtitle.textContent = `${count} online`;
    } else {
      const isOnline = roomOnlineUsers.some(
        (u) => u.nickname.toLowerCase() === activeChat.id.toLowerCase()
      );
      convSubtitle.textContent = isOnline ? "online" : "last seen recently";
    }
  }

  function selectChat(kind, id) {
    activeChat = { kind, id };
    const chat = ensureChat(kind, id);
    chat.unread = 0;

    if (kind === "room" && id !== currentRoom && ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "join", room: id }));
    }

    updateConversationHeader();
    renderChatList();
    renderActiveMessages();
    appShell.classList.add("mobile-chat-open");
    msgInput.focus();
  }

  function openPrivateChat(nickname) {
    ensureChat("dm", nickname);
    selectChat("dm", nickname);
  }

  function isNearBottom() {
    return messagesArea.scrollHeight - messagesArea.scrollTop - messagesArea.clientHeight < 64;
  }

  function renderActiveMessages() {
    const chat = ensureChat(activeChat.kind, activeChat.id);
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
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        svg.setAttribute("width", "14");
        svg.setAttribute("height", "14");
        svg.setAttribute("viewBox", "0 0 24 24");
        svg.setAttribute("fill", "none");
        svg.setAttribute("stroke", "currentColor");
        svg.setAttribute("stroke-width", "2");
        svg.setAttribute("aria-hidden", "true");
        const p1 = document.createElementNS("http://www.w3.org/2000/svg", "path");
        p1.setAttribute("d", "M3 11l18-5v12L3 14v-3z");
        svg.appendChild(p1);
        head.appendChild(svg);
        head.appendChild(document.createTextNode(`Announcement \u00B7 ${m.sender || "admin"}`));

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
        ? `${entry.sender}: ${entry.text}`
        : entry.text;
    }
    chat.lastTs = entry.ts || Date.now() / 1000;

    const isViewing = activeChat.kind === kind && activeChat.id === id;
    if (!isViewing && entry.kind === "msg" && entry.sender !== myNick) {
      chat.unread += 1;
    }

    renderChatList();
    if (isViewing) {
      renderActiveMessages();
      if (!stick) {
        scrollBottomBtn.hidden = false;
      }
    }
  }

  messagesArea.addEventListener("scroll", () => {
    if (isNearBottom()) scrollBottomBtn.hidden = true;
  });

  scrollBottomBtn.addEventListener("click", () => {
    messagesArea.scrollTop = messagesArea.scrollHeight;
    scrollBottomBtn.hidden = true;
  });

  // --- Composer & Slash Command Popup ---
  function getAvailableCommands() {
    const cmds = [
      { cmd: "/msg", syntax: "/msg <name> <text>", help: "Send a private message" },
      { cmd: "/join", syntax: "/join <room>", help: "Switch to or create a room" },
    ];
    if (isAdmin) {
      cmds.push(
        { cmd: "/kick", syntax: "/kick <name>", help: "Kick a user (admin)" },
        { cmd: "/ban", syntax: "/ban <name>", help: "Ban a user permanently (admin)" },
        { cmd: "/announce", syntax: "/announce <text>", help: "Broadcast to all rooms (admin)" }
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
      btn.setAttribute("role", "option");

      const left = document.createElement("span");
      left.className = "cmd-name";
      left.textContent = item.syntax;

      const right = document.createElement("span");
      right.className = "cmd-help";
      right.textContent = item.help;

      btn.appendChild(left);
      btn.appendChild(right);
      btn.addEventListener("click", () => selectCmdOption(item.cmd));
      cmdPopup.appendChild(btn);
    });
    cmdPopup.hidden = false;
  }

  function selectCmdOption(cmd) {
    msgInput.value = `${cmd} `;
    cmdPopup.hidden = true;
    msgInput.focus();
    autoGrowComposer();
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
    if (
      ws &&
      ws.readyState === WebSocket.OPEN &&
      activeChat.kind === "room" &&
      !msgInput.value.startsWith("/") &&
      now - lastTypingSent > 1500
    ) {
      lastTypingSent = now;
      ws.send(JSON.stringify({ type: "typing" }));
    }
  });

  msgInput.addEventListener("keydown", (e) => {
    if (!cmdPopup.hidden) {
      const opts = cmdPopup.querySelectorAll(".cmd-option");
      if (e.key === "ArrowDown") {
        e.preventDefault();
        cmdActiveIndex = (cmdActiveIndex + 1) % opts.length;
        renderCmdPopup();
        return;
      }
      if (e.key === "ArrowUp") {
        e.preventDefault();
        cmdActiveIndex = (cmdActiveIndex - 1 + opts.length) % opts.length;
        renderCmdPopup();
        return;
      }
      if (e.key === "Enter" || e.key === "Tab") {
        e.preventDefault();
        const activeBtn = opts[cmdActiveIndex];
        if (activeBtn) activeBtn.click();
        return;
      }
      if (e.key === "Escape") {
        e.preventDefault();
        cmdPopup.hidden = true;
        return;
      }
    }

    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      composerForm.requestSubmit();
    }
  });

  composerForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = msgInput.value.trim();
    if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;

    // Handle /join locally to sync activeChat cleanly
    if (text.toLowerCase().startsWith("/join ")) {
      const targetRoom = text.slice(6).trim();
      if (targetRoom) {
        selectChat("room", targetRoom);
      }
    } else {
      const payload = activeChat.kind === "dm" && !text.startsWith("/")
        ? { type: "chat", to: activeChat.id, text }
        : { type: "chat", text };
      const raw = JSON.stringify(payload);
      ws.send(raw);
      recordRawFrame("TX", raw);
    }

    msgInput.value = "";
    cmdPopup.hidden = true;
    autoGrowComposer();
  });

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
    while (eventsList.children.length > 50) {
      eventsList.removeChild(eventsList.firstChild);
    }
    eventsList.scrollTop = eventsList.scrollHeight;
  }

  function connectEventsSocket() {
    if (eventsWs) {
      eventsWs.close();
      eventsWs = null;
    }
    const sock = new WebSocket(buildWsUrl("/ws/events"));
    eventsWs = sock;
    sock.addEventListener("message", (event) => {
      let data;
      try {
        data = JSON.parse(event.data);
      } catch {
        return;
      }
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

  // --- Modals ---
  function openNewChatModal() {
    newChatSearch.value = "";
    renderNewChatModalList();
    newChatModal.hidden = false;
    newChatSearch.focus();
  }

  function closeNewChatModal() {
    newChatModal.hidden = true;
  }

  function renderNewChatModalList() {
    const q = newChatSearch.value.trim().toLowerCase();
    newChatList.textContent = "";

    for (const u of roomOnlineUsers) {
      if (u.nickname === myNick) continue;
      if (q && !u.nickname.toLowerCase().includes(q)) continue;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "menu-item";
      btn.textContent = `${u.nickname}${u.kind === "TCP" ? " (TCP)" : ""}`;
      btn.addEventListener("click", () => {
        closeNewChatModal();
        openPrivateChat(u.nickname);
      });
      newChatList.appendChild(btn);
    }

    for (const r of roomCounts.keys()) {
      if (q && !r.toLowerCase().includes(q)) continue;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "menu-item";
      btn.textContent = `#${r} (${roomCounts.get(r)} online)`;
      btn.addEventListener("click", () => {
        closeNewChatModal();
        selectChat("room", r);
      });
      newChatList.appendChild(btn);
    }
  }

  function openConfirmModal(title, message, onConfirm) {
    confirmTitle.textContent = title;
    confirmMsg.textContent = message;
    pendingConfirm = onConfirm;
    confirmModal.hidden = false;
    confirmOk.focus();
  }

  function closeConfirmModal() {
    confirmModal.hidden = true;
    pendingConfirm = null;
  }

  // --- WebSocket Connection ---
  function enterChatScreen() {
    authScreen.hidden = true;
    chatScreen.hidden = false;
    const shownName = myDisplayName || myNick;
    styleAvatar(meAvatar, shownName, false);
    meName.textContent = shownName;
    menuAdminLink.hidden = !isAdmin;
    setConnStatus("connected");
    updateConversationHeader();
    renderChatList();
    renderActiveMessages();
    connectEventsSocket();
    msgInput.focus();
  }

  function exitToAuthScreen(reason) {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (eventsWs) {
      eventsWs.close();
      eventsWs = null;
    }
    chatScreen.hidden = true;
    authScreen.hidden = false;
    appShell.classList.remove("mobile-chat-open");
    chatStore.clear();
    roomOnlineUsers.length = 0;
    refreshJoinStatus();
    if (reason) showAuthError(loginError, reason);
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
    if (!isReconnect) {
      manualDisconnect = false;
      reconnectAttempts = 0;
    }
    const socket = new WebSocket(buildWsUrl("/ws"));
    ws = socket;
    let joined = isReconnect;
    let authRejected = false;

    socket.addEventListener("open", () => {
      reconnectAttempts = 0;
    });

    socket.addEventListener("message", (event) => {
      recordRawFrame("RX", event.data);
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch {
        return;
      }

      if (msg.type === "ping") {
        socket.send(JSON.stringify({ type: "pong", ts: msg.ts }));
        return;
      }

      if (msg.type === "ban") {
        authRejected = true;
        manualDisconnect = true;
        socket.close();
        exitToAuthScreen(msg.text || "This account is banned");
      } else if (msg.type === "kicked") {
        authRejected = true;
        manualDisconnect = true;
        socket.close();
        exitToAuthScreen(msg.text || "You were kicked by an admin.");
      } else if (msg.type === "hello") {
        currentRoom = msg.room || "general";
        if (Array.isArray(msg.rooms)) {
          roomCounts.clear();
          for (const r of msg.rooms) roomCounts.set(r.room, r.count);
        }
        if (Array.isArray(msg.users)) {
          roomOnlineUsers.length = 0;
          roomOnlineUsers.push(...msg.users);
          for (const u of msg.users) {
            if (u.display_name) displayNames.set(u.nickname, u.display_name);
          }
        }

        const roomChat = ensureChat("room", currentRoom);
        roomChat.messages = [];
        if (Array.isArray(msg.history)) {
          for (const h of msg.history) {
            roomChat.messages.push({
              kind: "msg",
              sender: h.sender || "unknown",
              transport: "WS",
              text: h.text || "",
              ts: h.ts || null,
            });
          }
          const last = roomChat.messages[roomChat.messages.length - 1];
          if (last) {
            roomChat.preview = `${last.sender}: ${last.text}`;
            roomChat.lastTs = last.ts || Date.now() / 1000;
          }
        }
        roomChat.messages.push({ kind: "system", text: msg.text, ts: Date.now() / 1000 });

        if (!joined || chatScreen.hidden) {
          joined = true;
          activeChat = { kind: "room", id: currentRoom };
          enterChatScreen();
        } else {
          setConnStatus("connected");
          updateConversationHeader();
          renderOnlineStrip();
          renderChatList();
          renderActiveMessages();
        }
        renderOnlineStrip();
        renderChatList();
      } else if (msg.type === "typing") {
        if (msg.sender && msg.sender !== myNick) {
          if (typingTimers.has(msg.sender)) clearTimeout(typingTimers.get(msg.sender));
          typingTimers.set(
            msg.sender,
            setTimeout(() => {
              typingTimers.delete(msg.sender);
              updateConversationSubtitle();
            }, 2500)
          );
          updateConversationSubtitle();
        }
      } else if (msg.type === "chat") {
        pushMessageToChat("room", msg.room || currentRoom, {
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
        pushMessageToChat(activeChat.kind, activeChat.id, {
          kind: "announce",
          sender: msg.sender || "admin",
          text: msg.text || "",
          ts: msg.ts || Date.now() / 1000,
        });
      } else if (msg.type === "join" || msg.type === "leave") {
        pushMessageToChat("room", msg.room || currentRoom, {
          kind: "system",
          text: msg.text,
          ts: Date.now() / 1000,
        });
      } else if (msg.type === "users" && Array.isArray(msg.users)) {
        roomOnlineUsers.length = 0;
        roomOnlineUsers.push(...msg.users);
        for (const u of msg.users) {
          if (u.display_name) displayNames.set(u.nickname, u.display_name);
        }
        if (Array.isArray(msg.rooms)) {
          roomCounts.clear();
          for (const r of msg.rooms) roomCounts.set(r.room, r.count);
        }
        renderOnlineStrip();
        renderChatList();
        updateConversationSubtitle();
      } else if (msg.type === "error") {
        const errText = msg.text || msg.message || "Something went wrong.";
        if (!joined || chatScreen.hidden) {
          authRejected = true;
          manualDisconnect = true;
          exitToAuthScreen(errText);
        } else {
          pushMessageToChat(activeChat.kind, activeChat.id, {
            kind: "system",
            text: errText,
            ts: Date.now() / 1000,
          });
        }
      }
    });

    socket.addEventListener("close", () => {
      if (authRejected || manualDisconnect) return;
      if (!joined) {
        exitToAuthScreen("Can't reach the server. Retrying...");
        return;
      }
      scheduleReconnect();
    });
  }

  async function postJson(url, body) {
    const resp = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.detail || "Request failed");
    }
    return data;
  }

  function startSession(user) {
    myNick = user.username;
    myDisplayName = user.display_name || user.username;
    isAdmin = user.role === "admin";
    displayNames.set(myNick, myDisplayName);
    connectWebSocket(false);
  }

  async function checkAutoLogin() {
    try {
      const resp = await fetch("/api/me");
      if (resp.ok) {
        const user = await resp.json();
        startSession(user);
        return;
      }
    } catch {
      // fall through to auth screen
    }
    refreshJoinStatus();
  }

  // --- Event Wiring ---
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
      const user = await postJson("/api/login", {
        username: loginUsername.value.trim(),
        password: loginPassword.value,
      });
      startSession(user);
    } catch (err) {
      showAuthError(loginError, err.message || "Unable to log in");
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
      const user = await postJson("/api/register", {
        username: regUsername.value.trim(),
        display_name: regDisplay.value.trim() || null,
        password: regPassword.value,
      });
      startSession(user);
    } catch (err) {
      showAuthError(regError, err.message || "Unable to create account");
    } finally {
      regBtn.disabled = false;
      regBtn.textContent = "Create account";
    }
  });

  leftMenuBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    const open = leftMenu.hidden;
    leftMenu.hidden = !open;
    leftMenuBtn.setAttribute("aria-expanded", String(open));
  });

  menuNetworkBtn.addEventListener("click", () => {
    leftMenu.hidden = true;
    openNetworkDrawer();
  });

  menuThemeBtn.addEventListener("click", () => {
    cycleTheme();
  });

  menuLogoutBtn.addEventListener("click", async () => {
    leftMenu.hidden = true;
    manualDisconnect = true;
    try {
      await fetch("/api/logout", { method: "POST" });
    } catch {
      // ignore
    }
    if (ws) {
      ws.close();
      ws = null;
    }
    exitToAuthScreen("");
  });

  chatSearchInput.addEventListener("input", renderChatList);
  mobileBackBtn.addEventListener("click", () => {
    appShell.classList.remove("mobile-chat-open");
  });

  networkBtn.addEventListener("click", openNetworkDrawer);
  drawerCloseBtn.addEventListener("click", closeNetworkDrawer);
  drawerBackdrop.addEventListener("click", closeNetworkDrawer);
  tabSockets.addEventListener("click", () => switchDrawerTab("sockets"));
  tabProtocol.addEventListener("click", () => switchDrawerTab("protocol"));
  tabLayers.addEventListener("click", () => switchDrawerTab("layers"));

  newChatBtn.addEventListener("click", openNewChatModal);
  newChatClose.addEventListener("click", closeNewChatModal);
  newChatSearch.addEventListener("input", renderNewChatModalList);
  joinRoomForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const room = newRoomInput.value.trim();
    if (!room) return;
    newRoomInput.value = "";
    closeNewChatModal();
    selectChat("room", room);
  });

  confirmCancel.addEventListener("click", closeConfirmModal);
  confirmOk.addEventListener("click", () => {
    const fn = pendingConfirm;
    closeConfirmModal();
    if (fn) fn();
  });

  document.addEventListener("click", () => {
    leftMenu.hidden = true;
    leftMenuBtn.setAttribute("aria-expanded", "false");
    closeRowMenu();
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!networkDrawer.hidden) closeNetworkDrawer();
      if (!newChatModal.hidden) closeNewChatModal();
      if (!confirmModal.hidden) closeConfirmModal();
      leftMenu.hidden = true;
      closeRowMenu();
    }
  });

  window.addEventListener("offline", () => {
    setConnStatus("offline", "You are offline. Reconnecting...");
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
