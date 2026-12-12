(() => {
  const DEFAULT_ROOMS = ["general", "networking", "lab"];

  const joinScreen = document.getElementById("join-screen");
  const chatScreen = document.getElementById("chat-screen");
  const joinForm = document.getElementById("join-form");
  const nickInput = document.getElementById("nick-input");
  const roomInput = document.getElementById("room-input");
  const adminInput = document.getElementById("admin-input");
  const joinError = document.getElementById("join-error");

  const meBadge = document.getElementById("me-badge");
  const adminLink = document.getElementById("admin-link");
  const connState = document.getElementById("conn-state");
  const disconnectBtn = document.getElementById("disconnect-btn");

  const tileBacklog = document.getElementById("tile-backlog");
  const tileEncoding = document.getElementById("tile-encoding");
  const tileThreads = document.getElementById("tile-threads");
  const tilePort = document.getElementById("tile-port");
  const protoToggleBtn = document.getElementById("proto-toggle-btn");
  const protoViewer = document.getElementById("proto-viewer");
  const lifecycleEvents = document.getElementById("lifecycle-events");

  const roomsList = document.getElementById("rooms-list");
  const roomForm = document.getElementById("room-form");
  const customRoomInput = document.getElementById("custom-room-input");
  const dmList = document.getElementById("dm-list");
  const usersList = document.getElementById("users-list");
  const userCount = document.getElementById("user-count");

  const activeTargetEl = document.getElementById("active-target");
  const activeSubtitleEl = document.getElementById("active-subtitle");
  const backToRoomBtn = document.getElementById("back-to-room-btn");
  const messagesEl = document.getElementById("messages");
  const composerForm = document.getElementById("composer-form");
  const msgInput = document.getElementById("msg-input");

  let ws = null;
  let eventsWs = null;
  let myNick = "";
  let currentRoom = "general";
  let activeDmUser = null;
  const roomCounts = new Map([["general", 0], ["networking", 0], ["lab", 0]]);
  const dmPeers = new Set();
  const recentRawFrames = [];

  function buildWsUrl(path = "/ws") {
    const scheme = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${scheme}//${window.location.host}${path}`;
  }

  function recordRawFrame(dir, rawJson) {
    recentRawFrames.push(`${dir} ${rawJson}`);
    if (recentRawFrames.length > 50) {
      recentRawFrames.shift();
    }
    if (!protoViewer.hidden) {
      renderProtoViewer();
    }
  }

  function renderProtoViewer() {
    protoViewer.textContent = "";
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
    const row = document.createElement("div");
    row.className = "ev-row";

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
    while (lifecycleEvents.children.length > 200) {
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
      if (data.meta) {
        updateMetaTiles(data.meta);
      }
      if (data.type === "init" && Array.isArray(data.events)) {
        lifecycleEvents.textContent = "";
        for (const ev of data.events) {
          appendLifecycleEvent(ev);
        }
      } else if (data.type === "event" && data.event) {
        appendLifecycleEvent(data.event);
      }
    });
  }

  function showJoinError(message) {
    joinError.textContent = message;
    joinError.hidden = false;
  }

  function clearJoinError() {
    joinError.textContent = "";
    joinError.hidden = true;
  }

  function formatTime(tsSeconds) {
    const d = tsSeconds ? new Date(tsSeconds * 1000) : new Date();
    return d.toTimeString().slice(0, 8);
  }

  function appendSystemMessage(text, isError = false) {
    const row = document.createElement("div");
    row.className = isError ? "msg-row error" : "msg-row system";
    row.textContent = text;
    messagesEl.appendChild(row);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function appendChatMessage({ sender, kind, text, to, isPm = false, isAnnounce = false, ts = null }) {
    const row = document.createElement("div");
    if (isAnnounce) {
      row.className = "msg-row announce";
    } else if (isPm) {
      row.className = "msg-row pm";
    } else {
      row.className = "msg-row";
    }

    const meta = document.createElement("div");
    meta.className = "msg-meta";

    const senderEl = document.createElement("span");
    senderEl.className = "msg-sender";
    senderEl.textContent = to ? `${sender} -> ${to}` : sender;
    meta.appendChild(senderEl);

    if (isPm) {
      const lockTag = document.createElement("span");
      lockTag.className = "tag tag-lock";
      lockTag.textContent = "\uD83D\uDD12 PM";
      meta.appendChild(lockTag);
    }

    if (isAnnounce) {
      const annTag = document.createElement("span");
      annTag.className = "tag tag-announce";
      annTag.textContent = "ANNOUNCE";
      meta.appendChild(annTag);
    }

    if (kind === "WS" || kind === "TCP") {
      const tag = document.createElement("span");
      tag.className = kind === "TCP" ? "tag tag-tcp" : "tag tag-ws";
      tag.textContent = kind;
      meta.appendChild(tag);
    }

    const timeEl = document.createElement("span");
    timeEl.className = "msg-time";
    timeEl.textContent = formatTime(ts);
    meta.appendChild(timeEl);

    const body = document.createElement("div");
    body.className = "msg-text";
    body.textContent = text;

    row.appendChild(meta);
    row.appendChild(body);
    messagesEl.appendChild(row);
    messagesEl.scrollTop = messagesEl.scrollHeight;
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

      const countSpan = document.createElement("span");
      countSpan.className = "count-pill";
      countSpan.textContent = String(count);
      btn.appendChild(countSpan);

      btn.addEventListener("click", () => {
        activeDmUser = null;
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
    userCount.textContent = String(users.length);
    for (const user of users) {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "user-btn";

      const nameSpan = document.createElement("span");
      nameSpan.textContent = user.nickname;
      btn.appendChild(nameSpan);

      const tag = document.createElement("span");
      tag.className = user.kind === "TCP" ? "tag tag-tcp" : "tag tag-ws";
      tag.textContent = user.kind;
      btn.appendChild(tag);

      if (user.nickname !== myNick) {
        btn.title = `Send direct message to ${user.nickname}`;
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

  function updateHeader() {
    if (activeDmUser) {
      activeTargetEl.textContent = `@${activeDmUser}`;
      activeSubtitleEl.textContent = "Direct Message";
      backToRoomBtn.hidden = false;
      msgInput.placeholder = `Message @${activeDmUser}...`;
    } else {
      activeTargetEl.textContent = `#${currentRoom}`;
      activeSubtitleEl.textContent = "Shared WS + TCP room";
      backToRoomBtn.hidden = true;
      msgInput.placeholder = `Message #${currentRoom}...`;
    }
  }

  function enterChatScreen() {
    joinScreen.hidden = true;
    chatScreen.hidden = false;
    meBadge.textContent = `${myNick} [WS]`;
    adminLink.hidden = myNick.toLowerCase() !== "admin";
    connState.textContent = "CONNECTED";
    updateHeader();
    renderRooms();
    renderDms();
    connectEventsSocket();
    msgInput.focus();
  }

  function exitToJoinScreen(reason) {
    if (eventsWs) {
      eventsWs.close();
      eventsWs = null;
    }
    adminLink.hidden = true;
    chatScreen.hidden = true;
    joinScreen.hidden = false;
    messagesEl.textContent = "";
    usersList.textContent = "";
    lifecycleEvents.textContent = "";
    dmPeers.clear();
    activeDmUser = null;
    if (reason) {
      showJoinError(reason);
    }
  }

  function connectWebSocket(nickname, room) {
    clearJoinError();
    const socket = new WebSocket(buildWsUrl());
    ws = socket;
    let joined = false;

    socket.addEventListener("open", () => {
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
        const pong = JSON.stringify({ type: "pong", ts: msg.ts });
        socket.send(pong);
        recordRawFrame("TX", pong);
        return;
      }

      if (msg.type === "pass") {
        socket.send(JSON.stringify({ type: "auth", password: adminInput.value }));
      } else if (msg.type === "refuse") {
        socket.close();
        exitToJoinScreen("Refused: invalid admin password.");
      } else if (msg.type === "ban") {
        socket.close();
        exitToJoinScreen("You are banned from this server.");
      } else if (msg.type === "kicked") {
        socket.close();
        exitToJoinScreen(msg.text || "You were kicked by an admin.");
      } else if (msg.type === "hello") {
        currentRoom = msg.room || room;
        updateRoomCounts(msg.rooms);
        if (!joined) {
          joined = true;
          enterChatScreen();
        } else {
          messagesEl.textContent = "";
          updateHeader();
          renderRooms();
          renderDms();
        }
        if (Array.isArray(msg.history)) {
          for (const h of msg.history) {
            appendChatMessage({
              sender: h.sender || "unknown",
              kind: "",
              text: h.text || "",
              ts: h.ts || null,
            });
          }
        }
        appendSystemMessage(`* ${msg.text}`);
        if (Array.isArray(msg.users)) {
          renderUsers(msg.users);
        }
      } else if (msg.type === "chat") {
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
        appendChatMessage({
          sender: msg.sender || "admin",
          kind: "",
          text: msg.text || "",
          isAnnounce: true,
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
        if (!joined) {
          showJoinError(errText);
        } else {
          appendSystemMessage(`[ERROR] ${errText}`, true);
        }
      }
    });

    socket.addEventListener("close", () => {
      connState.textContent = "DISCONNECTED";
      if (joined) {
        appendSystemMessage("* Disconnected from server.", true);
      }
    });
  }

  joinForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const nick = nickInput.value.trim();
    const room = roomInput.value.trim() || "general";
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
    if (!protoViewer.hidden) {
      renderProtoViewer();
    }
  });

  disconnectBtn.addEventListener("click", () => {
    if (ws) {
      ws.close();
      ws = null;
    }
    exitToJoinScreen("");
  });
})();
