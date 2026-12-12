(() => {
  const joinScreen = document.getElementById("join-screen");
  const chatScreen = document.getElementById("chat-screen");
  const joinForm = document.getElementById("join-form");
  const nickInput = document.getElementById("nick-input");
  const roomSelect = document.getElementById("room-select");
  const adminField = document.getElementById("admin-field");
  const adminInput = document.getElementById("admin-input");
  const joinBtn = document.getElementById("join-btn");
  const joinError = document.getElementById("join-error");
  const joinStatusLine = document.getElementById("join-status-line");

  const connState = document.getElementById("conn-state");
  const roomsList = document.getElementById("rooms-list");
  const roomForm = document.getElementById("room-form");
  const customRoomInput = document.getElementById("custom-room-input");
  const dmList = document.getElementById("dm-list");
  const usersList = document.getElementById("users-list");
  const userCount = document.getElementById("user-count");
  const footerUser = document.getElementById("footer-user");
  const footerLatency = document.getElementById("footer-latency");
  const disconnectBtn = document.getElementById("disconnect-btn");

  const activeTargetEl = document.getElementById("active-target");
  const headerChips = document.getElementById("header-chips");
  const backToRoomBtn = document.getElementById("back-to-room-btn");
  const adminLink = document.getElementById("admin-link");
  const messagesEl = document.getElementById("messages");
  const typingBar = document.getElementById("typing-bar");
  const composerForm = document.getElementById("composer-form");
  const msgInput = document.getElementById("msg-input");

  const lifecycleEvents = document.getElementById("lifecycle-events");
  const tileBacklog = document.getElementById("tile-backlog");
  const tileEncoding = document.getElementById("tile-encoding");
  const tileThreads = document.getElementById("tile-threads");
  const tilePort = document.getElementById("tile-port");
  const protoToggleBtn = document.getElementById("proto-toggle-btn");
  const protoViewer = document.getElementById("proto-viewer");

  let ws = null;
  let eventsWs = null;
  let myNick = "";
  let currentRoom = "general";
  let activeDmUser = null;
  let manualDisconnect = false;
  let reconnectAttempts = 0;
  let reconnectTimer = null;
  let lastTypingSent = 0;
  const typingTimers = new Map();
  const roomCounts = new Map([["general", 0], ["networking", 0], ["lab", 0]]);
  const unreadCounts = new Map();
  const dmPeers = new Set();
  const recentRawFrames = [];

  function buildWsUrl(path = "/ws") {
    const scheme = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${scheme}//${window.location.host}${path}`;
  }

  function recordRawFrame(dir, rawJson) {
    recentRawFrames.push(`${dir} ${rawJson}`);
    if (recentRawFrames.length > 50) recentRawFrames.shift();
    if (!protoViewer.hidden) renderProtoViewer();
  }

  function renderProtoViewer() {
    protoViewer.textContent = "";
    if (recentRawFrames.length === 0) {
      const empty = document.createElement("div");
      empty.className = "proto-line";
      empty.textContent = "No protocol frames captured yet.";
      protoViewer.appendChild(empty);
      return;
    }
    for (const line of recentRawFrames) {
      const div = document.createElement("div");
      div.className = "proto-line";
      div.textContent = line;
      protoViewer.appendChild(div);
    }
    protoViewer.scrollTop = protoViewer.scrollHeight;
  }

  function updateMetaTiles(meta) {
    if (!meta) return;
    tileBacklog.textContent = String(meta.backlog ?? "-");
    tileEncoding.textContent = String(meta.encoding ?? "UTF-8");
    tileThreads.textContent = String(meta.threads ?? "-");
    tilePort.textContent = String(meta.port ?? "-");
  }

  function appendLifecycleEvent(ev) {
    const hint = lifecycleEvents.querySelector(".empty-hint");
    if (hint) hint.remove();

    const row = document.createElement("div");
    row.className = ev.step === "close" ? "ev-row ev-close" : "ev-row";

    const head = document.createElement("div");
    head.className = "ev-head";

    const num = document.createElement("span");
    num.className = "ev-num";
    num.textContent = ev.num || "00";
    head.appendChild(num);

    const step = document.createElement("span");
    step.className = "ev-step";
    step.textContent = `${ev.step}()`;
    head.appendChild(step);

    const time = document.createElement("span");
    time.className = "msg-time";
    time.textContent = formatTime(ev.ts);
    head.appendChild(time);

    const detail = document.createElement("div");
    detail.className = "ev-detail";
    detail.textContent = ev.detail || "";

    row.appendChild(head);
    row.appendChild(detail);
    lifecycleEvents.appendChild(row);
    while (lifecycleEvents.children.length > 50) {
      lifecycleEvents.removeChild(lifecycleEvents.firstChild);
    }
    lifecycleEvents.scrollTop = lifecycleEvents.scrollHeight;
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
      if (data.meta) updateMetaTiles(data.meta);
      if (data.type === "init" && Array.isArray(data.events)) {
        lifecycleEvents.textContent = "";
        const slice = data.events.slice(-50);
        if (slice.length === 0) {
          const p = document.createElement("p");
          p.className = "empty-hint";
          p.textContent = "Waiting for socket events...";
          lifecycleEvents.appendChild(p);
        } else {
          for (const ev of slice) appendLifecycleEvent(ev);
        }
      } else if (data.type === "event" && data.event) {
        appendLifecycleEvent(data.event);
      }
    });
  }

  async function refreshJoinStatus() {
    try {
      const resp = await fetch("/api/status");
      if (!resp.ok) throw new Error("bad status");
      const data = await resp.json();
      joinStatusLine.textContent = `server online \u00B7 ${window.location.host} \u00B7 ${data.connected} connected`;
      joinStatusLine.style.color = "var(--online)";
    } catch {
      joinStatusLine.textContent = `server unreachable \u00B7 ${window.location.host}`;
      joinStatusLine.style.color = "var(--danger)";
    }
  }

  nickInput.addEventListener("input", () => {
    const isAdmin = nickInput.value.trim().toLowerCase() === "admin";
    adminField.hidden = !isAdmin;
    if (!isAdmin) adminInput.value = "";
  });

  function showJoinError(message) {
    joinError.textContent = message;
    joinError.hidden = false;
  }

  function clearJoinError() {
    joinError.textContent = "";
    joinError.hidden = true;
  }

  function setJoinLoading(loading) {
    joinBtn.disabled = loading;
    joinBtn.textContent = loading ? "Joining..." : "Join chat";
  }

  function setConnStatus(state, label) {
    connState.className = "conn-pill";
    if (state === "reconnecting") connState.classList.add("reconnecting");
    else if (state === "offline") connState.classList.add("offline");
    connState.textContent = label;
  }

  function formatTime(tsSeconds) {
    const d = tsSeconds ? new Date(tsSeconds * 1000) : new Date();
    return d.toTimeString().slice(0, 8);
  }

  function isNearBottom() {
    return messagesEl.scrollHeight - messagesEl.scrollTop - messagesEl.clientHeight < 60;
  }

  function scrollToBottomIfNeeded(wasNearBottom) {
    if (wasNearBottom) {
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }
  }

  function createLockSvg() {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("width", "12");
    svg.setAttribute("height", "12");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2");
    svg.setAttribute("aria-hidden", "true");
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", "3");
    rect.setAttribute("y", "11");
    rect.setAttribute("width", "18");
    rect.setAttribute("height", "11");
    rect.setAttribute("rx", "2");
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", "M7 11V7a5 5 0 0 1 10 0v4");
    svg.appendChild(rect);
    svg.appendChild(path);
    return svg;
  }

  function clearEmptyState() {
    const empty = messagesEl.querySelector(".empty-state");
    if (empty) empty.remove();
  }

  function appendSystemMessage(text, isError = false) {
    const stick = isNearBottom();
    clearEmptyState();
    const row = document.createElement("div");
    row.className = isError ? "msg-row error" : "msg-row system";
    row.textContent = text;
    messagesEl.appendChild(row);
    scrollToBottomIfNeeded(stick);
  }

  function appendAnnouncement({ sender, text, ts }) {
    const stick = isNearBottom();
    clearEmptyState();
    const row = document.createElement("div");
    row.className = "msg-row announce";

    const label = document.createElement("div");
    label.className = "announce-label";
    label.textContent = `ANNOUNCEMENT \u00B7 ONE TO MANY \u00B7 ${sender} \u00B7 ${formatTime(ts)}`;

    const body = document.createElement("div");
    body.className = "msg-text";
    body.textContent = text;

    row.appendChild(label);
    row.appendChild(body);
    messagesEl.appendChild(row);
    scrollToBottomIfNeeded(stick);
  }

  function appendChatMessage({ sender, kind, text, to, isPm = false, ts = null }) {
    const stick = isNearBottom();
    clearEmptyState();

    const row = document.createElement("div");
    row.className = isPm ? "msg-row pm" : "msg-row";
    if (sender === myNick) row.classList.add("own");

    const avatar = document.createElement("div");
    avatar.className = "msg-avatar";
    avatar.textContent = (sender || "?").charAt(0).toUpperCase();
    row.appendChild(avatar);

    const wrap = document.createElement("div");
    wrap.className = "msg-body-wrap";

    const meta = document.createElement("div");
    meta.className = "msg-meta";

    const senderEl = document.createElement("span");
    senderEl.className = "msg-sender";
    senderEl.textContent = sender;
    meta.appendChild(senderEl);

    if (kind === "WS" || kind === "TCP") {
      const tag = document.createElement("span");
      tag.className = kind === "TCP" ? "tag tag-tcp" : "tag tag-ws";
      tag.textContent = kind;
      meta.appendChild(tag);
    }

    if (isPm) {
      const peer = sender === myNick ? to : sender;
      const pmLabel = document.createElement("span");
      pmLabel.className = "pm-label";
      pmLabel.appendChild(createLockSvg());
      const txt = document.createTextNode(`Private \u00B7 only you and ${peer}`);
      pmLabel.appendChild(txt);
      meta.appendChild(pmLabel);
    }

    const timeEl = document.createElement("span");
    timeEl.className = "msg-time";
    timeEl.textContent = formatTime(ts);
    meta.appendChild(timeEl);

    const body = document.createElement("div");
    body.className = "msg-text";
    body.textContent = text;

    wrap.appendChild(meta);
    wrap.appendChild(body);
    row.appendChild(wrap);
    messagesEl.appendChild(row);
    scrollToBottomIfNeeded(stick);
  }

  function updateRoomCounts(rooms) {
    if (!Array.isArray(rooms)) return;
    roomCounts.clear();
    for (const item of rooms) {
      roomCounts.set(item.room, item.count);
    }
    if (!roomCounts.has(currentRoom)) {
      roomCounts.set(currentRoom, 1);
    }
  }

  function renderRooms() {
    roomsList.textContent = "";
    for (const [room, count] of roomCounts.entries()) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = room === currentRoom && !activeDmUser ? "nav-item active" : "nav-item";

      const nameSpan = document.createElement("span");
      nameSpan.textContent = `#${room}`;
      btn.appendChild(nameSpan);

      const badges = document.createElement("span");
      badges.className = "nav-badges";

      const unread = unreadCounts.get(room) || 0;
      if (unread > 0) {
        const unreadSpan = document.createElement("span");
        unreadSpan.className = "unread-pill";
        unreadSpan.textContent = String(unread);
        badges.appendChild(unreadSpan);
      }

      const countSpan = document.createElement("span");
      countSpan.className = "count-pill";
      countSpan.textContent = String(count);
      badges.appendChild(countSpan);
      btn.appendChild(badges);

      btn.addEventListener("click", () => {
        activeDmUser = null;
        unreadCounts.set(room, 0);
        updateHeader();
        if (room !== currentRoom && ws && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "join", room }));
        } else {
          renderRooms();
          renderDms();
        }
      });
      roomsList.appendChild(btn);
    }
  }

  function renderDms() {
    dmList.textContent = "";
    if (dmPeers.size === 0) {
      const hint = document.createElement("p");
      hint.className = "empty-hint";
      hint.textContent = "Click an online user to DM";
      dmList.appendChild(hint);
      return;
    }
    for (const peer of dmPeers) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = activeDmUser === peer ? "nav-item active" : "nav-item";
      btn.textContent = `@${peer}`;
      btn.addEventListener("click", () => {
        activeDmUser = peer;
        updateHeader();
        renderRooms();
        renderDms();
      });
      dmList.appendChild(btn);
    }
  }

  function renderUsers(users) {
    usersList.textContent = "";
    headerChips.textContent = "";
    userCount.textContent = String(users.length);

    for (const user of users) {
      // Header chip
      const chip = document.createElement("span");
      chip.className = "online-chip";
      chip.textContent = `${user.nickname} (${user.kind})`;
      headerChips.appendChild(chip);

      // Sidebar list item
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "user-btn";

      const left = document.createElement("span");
      left.className = "user-left";
      if (user.is_admin) {
        const dot = document.createElement("span");
        dot.className = "admin-dot";
        dot.title = "Admin";
        left.appendChild(dot);
      }
      const nameSpan = document.createElement("span");
      nameSpan.textContent = user.nickname;
      left.appendChild(nameSpan);
      btn.appendChild(left);

      const tag = document.createElement("span");
      tag.className = user.kind === "TCP" ? "tag tag-tcp" : "tag tag-ws";
      tag.textContent = user.kind;
      btn.appendChild(tag);

      if (user.nickname !== myNick) {
        btn.title = `Send private message to ${user.nickname}`;
        btn.addEventListener("click", () => {
          dmPeers.add(user.nickname);
          activeDmUser = user.nickname;
          updateHeader();
          renderRooms();
          renderDms();
          msgInput.focus();
        });
      }

      li.appendChild(btn);
      usersList.appendChild(li);
    }
  }

  function renderTypingBar() {
    const users = Array.from(typingTimers.keys());
    if (users.length === 0) {
      typingBar.hidden = true;
      typingBar.textContent = "";
    } else {
      typingBar.hidden = false;
      typingBar.textContent =
        users.length === 1
          ? `${users[0]} is typing...`
          : `${users.join(", ")} are typing...`;
    }
  }

  function updateHeader() {
    if (activeDmUser) {
      activeTargetEl.textContent = `@ ${activeDmUser}`;
      backToRoomBtn.hidden = false;
      msgInput.placeholder = `Message @${activeDmUser}...`;
    } else {
      activeTargetEl.textContent = `# ${currentRoom}`;
      backToRoomBtn.hidden = true;
      msgInput.placeholder = `Message #${currentRoom}...`;
    }
  }

  function enterChatScreen() {
    setJoinLoading(false);
    joinScreen.hidden = true;
    chatScreen.hidden = false;
    footerUser.textContent = `connected as ${myNick}`;
    adminLink.hidden = myNick.toLowerCase() !== "admin";
    setConnStatus("connected", "CONNECTED");
    updateHeader();
    renderRooms();
    renderDms();
    connectEventsSocket();
    msgInput.focus();
  }

  function exitToJoinScreen(reason) {
    setJoinLoading(false);
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (eventsWs) {
      eventsWs.close();
      eventsWs = null;
    }
    adminLink.hidden = true;
    chatScreen.hidden = true;
    joinScreen.hidden = false;
    messagesEl.textContent = "";
    usersList.textContent = "";
    headerChips.textContent = "";
    lifecycleEvents.textContent = "";
    dmPeers.clear();
    unreadCounts.clear();
    activeDmUser = null;
    refreshJoinStatus();
    if (reason) showJoinError(reason);
  }

  function scheduleReconnect() {
    if (manualDisconnect || !myNick) return;
    if (!navigator.onLine) {
      setConnStatus("offline", "OFFLINE");
      return;
    }
    const delayMs = Math.min(16000, 1000 * Math.pow(2, reconnectAttempts));
    reconnectAttempts++;
    setConnStatus("reconnecting", `RECONNECTING (${Math.round(delayMs / 1000)}s)`);
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      connectWebSocket(myNick, currentRoom, true);
    }, delayMs);
  }

  function connectWebSocket(nickname, room, isReconnect = false) {
    clearJoinError();
    if (!isReconnect) {
      setJoinLoading(true);
      manualDisconnect = false;
      reconnectAttempts = 0;
    }
    const socket = new WebSocket(buildWsUrl("/ws"));
    ws = socket;
    let joined = isReconnect;
    let authRejected = false;

    socket.addEventListener("open", () => {
      reconnectAttempts = 0;
      socket.send(JSON.stringify({ type: "nick", name: nickname, room }));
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
        if (typeof msg.ts === "number") {
          const rtt = Math.max(0, Math.round(Date.now() - msg.ts * 1000));
          footerLatency.textContent = `${rtt} ms`;
        }
        return;
      }

      if (msg.type === "pass") {
        socket.send(JSON.stringify({ type: "auth", password: adminInput.value }));
      } else if (msg.type === "refuse") {
        authRejected = true;
        manualDisconnect = true;
        socket.close();
        exitToJoinScreen("Refused: invalid admin password.");
      } else if (msg.type === "ban") {
        authRejected = true;
        manualDisconnect = true;
        socket.close();
        exitToJoinScreen("You are banned from this server.");
      } else if (msg.type === "kicked") {
        authRejected = true;
        manualDisconnect = true;
        socket.close();
        exitToJoinScreen(msg.text || "You were kicked by an admin.");
      } else if (msg.type === "hello") {
        currentRoom = msg.room || room;
        unreadCounts.set(currentRoom, 0);
        updateRoomCounts(msg.rooms);
        if (!joined || chatScreen.hidden) {
          joined = true;
          enterChatScreen();
        } else {
          setConnStatus("connected", "CONNECTED");
          messagesEl.textContent = "";
          updateHeader();
          renderRooms();
          renderDms();
        }
        const history = Array.isArray(msg.history) ? msg.history : [];
        if (history.length === 0) {
          const empty = document.createElement("div");
          empty.className = "empty-state";
          empty.textContent = `No messages in #${currentRoom} yet. Start the conversation.`;
          messagesEl.appendChild(empty);
        } else {
          for (const h of history) {
            appendChatMessage({
              sender: h.sender || "unknown",
              kind: "",
              text: h.text || "",
              ts: h.ts || null,
            });
          }
        }
        appendSystemMessage(`* ${msg.text}`);
        if (Array.isArray(msg.users)) renderUsers(msg.users);
      } else if (msg.type === "typing") {
        if (msg.sender && msg.sender !== myNick) {
          if (typingTimers.has(msg.sender)) clearTimeout(typingTimers.get(msg.sender));
          const t = setTimeout(() => {
            typingTimers.delete(msg.sender);
            renderTypingBar();
          }, 2500);
          typingTimers.set(msg.sender, t);
          renderTypingBar();
        }
      } else if (msg.type === "chat") {
        if (activeDmUser) {
          unreadCounts.set(currentRoom, (unreadCounts.get(currentRoom) || 0) + 1);
          renderRooms();
        }
        appendChatMessage({
          sender: msg.sender || "unknown",
          kind: msg.kind || "",
          text: msg.text || "",
          ts: msg.ts || null,
        });
      } else if (msg.type === "pm") {
        const peer = msg.sender === myNick ? msg.to : msg.sender;
        if (peer) {
          dmPeers.add(peer);
          renderDms();
        }
        appendChatMessage({
          sender: msg.sender || "unknown",
          kind: msg.kind || "",
          text: msg.text || "",
          to: msg.to || null,
          isPm: true,
          ts: msg.ts || null,
        });
      } else if (msg.type === "announce") {
        appendAnnouncement({
          sender: msg.sender || "admin",
          text: msg.text || "",
          ts: msg.ts || null,
        });
      } else if (msg.type === "join" || msg.type === "leave") {
        appendSystemMessage(`* ${msg.text}`);
      } else if (msg.type === "users" && Array.isArray(msg.users)) {
        updateRoomCounts(msg.rooms);
        renderRooms();
        renderUsers(msg.users);
      } else if (msg.type === "error") {
        const errText = msg.text || msg.message || "Unknown error";
        if (!joined || chatScreen.hidden) {
          authRejected = true;
          manualDisconnect = true;
          setJoinLoading(false);
          showJoinError(errText);
        } else {
          appendSystemMessage(`[ERROR] ${errText}`, true);
        }
      }
    });

    socket.addEventListener("close", () => {
      if (authRejected || manualDisconnect) {
        setJoinLoading(false);
        setConnStatus("offline", "DISCONNECTED");
        return;
      }
      if (!joined) {
        setJoinLoading(false);
        showJoinError("Server unreachable. Check that the server is running.");
        return;
      }
      scheduleReconnect();
    });
  }

  joinForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const nick = nickInput.value.trim();
    const room = roomSelect.value || "general";
    if (!nick) {
      showJoinError("Nickname is required.");
      return;
    }
    myNick = nick;
    currentRoom = room;
    connectWebSocket(nick, room);
  });

  roomForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const room = customRoomInput.value.trim();
    if (!room) return;
    customRoomInput.value = "";
    activeDmUser = null;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "join", room }));
    }
  });

  backToRoomBtn.addEventListener("click", () => {
    activeDmUser = null;
    updateHeader();
    renderRooms();
    renderDms();
  });

  composerForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = msgInput.value.trim();
    if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;
    const payload = activeDmUser
      ? { type: "chat", to: activeDmUser, text }
      : { type: "chat", text };
    const raw = JSON.stringify(payload);
    ws.send(raw);
    recordRawFrame("TX", raw);
    msgInput.value = "";
  });

  protoToggleBtn.addEventListener("click", () => {
    protoViewer.hidden = !protoViewer.hidden;
    if (!protoViewer.hidden) renderProtoViewer();
  });

  msgInput.addEventListener("input", () => {
    const now = Date.now();
    if (ws && ws.readyState === WebSocket.OPEN && !activeDmUser && now - lastTypingSent > 1500) {
      lastTypingSent = now;
      ws.send(JSON.stringify({ type: "typing" }));
    }
  });

  disconnectBtn.addEventListener("click", () => {
    manualDisconnect = true;
    if (ws) {
      ws.close();
      ws = null;
    }
    exitToJoinScreen("");
  });

  window.addEventListener("offline", () => setConnStatus("offline", "OFFLINE"));
  window.addEventListener("online", () => {
    if (!manualDisconnect && !chatScreen.hidden && (!ws || ws.readyState !== WebSocket.OPEN)) {
      reconnectAttempts = 0;
      scheduleReconnect();
    }
  });

  refreshJoinStatus();
})();
