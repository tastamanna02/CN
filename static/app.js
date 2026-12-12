(() => {
  const DEFAULT_ROOMS = ["general", "networking", "lab"];

  const joinScreen = document.getElementById("join-screen");
  const chatScreen = document.getElementById("chat-screen");
  const joinForm = document.getElementById("join-form");
  const nickInput = document.getElementById("nick-input");
  const roomInput = document.getElementById("room-input");
  const adminInput = document.getElementById("admin-input");
  const joinBtn = document.getElementById("join-btn");
  const joinError = document.getElementById("join-error");

  const toggleSidebarBtn = document.getElementById("toggle-sidebar-btn");
  const toggleInspectorBtn = document.getElementById("toggle-inspector-btn");
  const sidebarEl = document.querySelector(".sidebar");
  const lifecyclePanelEl = document.querySelector(".lifecycle-panel");
  const typingBar = document.getElementById("typing-bar");

  const meBadge = document.getElementById("me-badge");
  const encToggleBtn = document.getElementById("enc-toggle-btn");
  const adminLink = document.getElementById("admin-link");
  const connState = document.getElementById("conn-state");
  const disconnectBtn = document.getElementById("disconnect-btn");

  const tileBacklog = document.getElementById("tile-backlog");
  const tileEncoding = document.getElementById("tile-encoding");
  const tileThreads = document.getElementById("tile-threads");
  const tilePort = document.getElementById("tile-port");
  const protoToggleBtn = document.getElementById("proto-toggle-btn");
  const protoViewer = document.getElementById("proto-viewer");
  const demoPlain = document.getElementById("demo-plain");
  const demoCipher = document.getElementById("demo-cipher");
  const layerMapBody = document.getElementById("layer-map-body");
  const lifecycleEvents = document.getElementById("lifecycle-events");

  const fileProgress = document.getElementById("file-progress");
  const fileInput = document.getElementById("file-input");
  const attachBtn = document.getElementById("attach-btn");
  const corruptChk = document.getElementById("corrupt-chk");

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
  let aesKeyObj = null;
  let encryptionEnabled = false;
  let ackResolver = null;
  let manualDisconnect = false;
  let reconnectAttempts = 0;
  let reconnectTimer = null;
  let lastTypingSent = 0;
  const typingTimers = new Map();
  const roomCounts = new Map([["general", 0], ["networking", 0], ["lab", 0]]);
  const unreadCounts = new Map();
  const dmPeers = new Set();
  const recentRawFrames = [];

  // Precomputed CRC32 table for UTF-8 strings and Uint8Array chunks.
  const CRC_TABLE = (() => {
    const tbl = new Uint32Array(256);
    for (let i = 0; i < 256; i++) {
      let c = i;
      for (let k = 0; k < 8; k++) {
        c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
      }
      tbl[i] = c >>> 0;
    }
    return tbl;
  })();

  function crc32Bytes(bytes) {
    let crc = 0xFFFFFFFF;
    for (let i = 0; i < bytes.length; i++) {
      crc = CRC_TABLE[(crc ^ bytes[i]) & 0xFF] ^ (crc >>> 8);
    }
    return (crc ^ 0xFFFFFFFF) >>> 0;
  }

  function crc32Text(text) {
    return crc32Bytes(new TextEncoder().encode(text));
  }

  function bytesToB64(bytes) {
    let bin = "";
    for (let i = 0; i < bytes.length; i++) {
      bin += String.fromCharCode(bytes[i]);
    }
    return btoa(bin);
  }

  function b64ToBytes(b64) {
    const bin = atob(b64);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) {
      out[i] = bin.charCodeAt(i);
    }
    return out;
  }

  function updateEncButton() {
    if (encryptionEnabled && aesKeyObj) {
      encToggleBtn.textContent = "LOCK: AES-256-GCM";
    } else if (window.location.protocol === "https:") {
      encToggleBtn.textContent = "LOCK: TLS/WSS";
    } else {
      encToggleBtn.textContent = "OPEN: Plaintext";
    }
  }

  function setConnStatus(state, label) {
    connState.className = "conn-pill";
    if (state === "reconnecting") {
      connState.classList.add("reconnecting");
    } else if (state === "offline") {
      connState.classList.add("offline");
    }
    connState.textContent = label;
  }

  function setJoinLoading(loading) {
    joinBtn.disabled = loading;
    joinBtn.textContent = loading ? "Connecting..." : "Connect to Hub";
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

  async function setupAesKeyExchange(pubkeyPem) {
    if (!window.crypto || !window.crypto.subtle || !pubkeyPem) {
      encryptionEnabled = false;
      updateEncButton();
      return;
    }
    try {
      const pemBody = pubkeyPem
        .replace(/-----BEGIN PUBLIC KEY-----/g, "")
        .replace(/-----END PUBLIC KEY-----/g, "")
        .replace(/\s+/g, "");
      const der = b64ToBytes(pemBody);
      const rsaPub = await crypto.subtle.importKey(
        "spki",
        der.buffer,
        { name: "RSA-OAEP", hash: "SHA-256" },
        false,
        ["encrypt"]
      );
      const rawAes = crypto.getRandomValues(new Uint8Array(32));
      aesKeyObj = await crypto.subtle.importKey(
        "raw",
        rawAes.buffer,
        { name: "AES-GCM", length: 256 },
        false,
        ["encrypt", "decrypt"]
      );
      const encKeyBuf = await crypto.subtle.encrypt({ name: "RSA-OAEP" }, rsaPub, rawAes);
      const encKeyB64 = bytesToB64(new Uint8Array(encKeyBuf));
      ws.send(JSON.stringify({ type: "key", enc_key: encKeyB64 }));
      encryptionEnabled = true;
    } catch {
      aesKeyObj = null;
      encryptionEnabled = false;
    }
    updateEncButton();
  }

  async function encryptText(plaintext) {
    const nonce = crypto.getRandomValues(new Uint8Array(12));
    const encoded = new TextEncoder().encode(plaintext);
    const ctBuf = await crypto.subtle.encrypt(
      { name: "AES-GCM", iv: nonce },
      aesKeyObj,
      encoded
    );
    return {
      nonce: bytesToB64(nonce),
      ct: bytesToB64(new Uint8Array(ctBuf)),
    };
  }

  async function decryptText(nonceB64, ctB64) {
    const nonce = b64ToBytes(nonceB64);
    const ct = b64ToBytes(ctB64);
    const ptBuf = await crypto.subtle.decrypt(
      { name: "AES-GCM", iv: nonce },
      aesKeyObj,
      ct
    );
    return new TextDecoder().decode(ptBuf);
  }

  function updateCryptoDemo(plaintext, wireCipher) {
    demoPlain.textContent = plaintext || "-";
    demoPlain.classList.remove("muted");
    demoCipher.textContent = wireCipher || "(plaintext)";
    demoCipher.classList.remove("muted");
  }

  function renderLayerMap(info) {
    layerMapBody.textContent = "";
    layerMapBody.classList.remove("muted");
    const layers = [
      ["Application", info.enc ? "JSON + AES-256-GCM + CRC32" : "JSON + CRC32 (Plaintext)"],
      ["Transport", `${info.kind === "TCP" ? "Raw TCP" : "WebSocket/TCP"} (${info.kind === "TCP" ? "55555" : window.location.port || "8000"})`],
      ["Network", `IPv4 (${window.location.hostname || window.location.host})`],
      ["Link", "Ethernet / Loopback (MTU 1500)"],
    ];
    for (const [name, val] of layers) {
      const row = document.createElement("div");
      row.className = "layer-row";
      const k = document.createElement("span");
      k.className = "layer-name";
      k.textContent = name;
      const v = document.createElement("span");
      v.textContent = val;
      row.appendChild(k);
      row.appendChild(v);
      layerMapBody.appendChild(row);
    }
  }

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

  function appendChatMessage({ sender, kind, text, to, isPm = false, isAnnounce = false, ts = null, enc = false }) {
    const emptyEl = messagesEl.querySelector(".empty-state");
    if (emptyEl) emptyEl.remove();

    const row = document.createElement("div");
    if (isAnnounce) {
      row.className = "msg-row announce";
    } else if (isPm) {
      row.className = "msg-row pm";
    } else {
      row.className = "msg-row";
    }
    if (sender === myNick && !isAnnounce) {
      row.classList.add("own");
    }

    row.addEventListener("click", () => {
      for (const el of messagesEl.querySelectorAll(".msg-row.selected")) {
        el.classList.remove("selected");
      }
      row.classList.add("selected");
      renderLayerMap({ kind: kind || "WS", enc });
    });

    const meta = document.createElement("div");
    meta.className = "msg-meta";

    const senderEl = document.createElement("span");
    senderEl.className = "msg-sender";
    senderEl.textContent = to ? `${sender} -> ${to}` : sender;
    meta.appendChild(senderEl);

    if (isPm) {
      const lockTag = document.createElement("span");
      lockTag.className = "tag tag-lock";
      lockTag.textContent = "PM [LOCK]";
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

      const rightWrap = document.createElement("span");
      rightWrap.style.display = "flex";
      rightWrap.style.gap = "4px";

      const unread = unreadCounts.get(room) || 0;
      if (unread > 0) {
        const unreadSpan = document.createElement("span");
        unreadSpan.className = "unread-pill";
        unreadSpan.textContent = String(unread);
        rightWrap.appendChild(unreadSpan);
      }

      const countSpan = document.createElement("span");
      countSpan.className = "count-pill";
      countSpan.textContent = String(count);
      rightWrap.appendChild(countSpan);
      btn.appendChild(rightWrap);

      btn.addEventListener("click", () => {
        activeDmUser = null;
        unreadCounts.set(room, 0);
        sidebarEl.classList.remove("open");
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
    setJoinLoading(false);
    joinScreen.hidden = true;
    chatScreen.hidden = false;
    meBadge.textContent = `${myNick} [WS]`;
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
    lifecycleEvents.textContent = "";
    dmPeers.clear();
    unreadCounts.clear();
    activeDmUser = null;
    if (reason) {
      showJoinError(reason);
    }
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

    socket.addEventListener("message", async (event) => {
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

      if (msg.type === "file_ack") {
        if (ackResolver) {
          const resolve = ackResolver;
          ackResolver = null;
          resolve(msg);
        }
        return;
      }

      if (msg.type === "key_ack") {
        encryptionEnabled = Boolean(msg.enabled);
        updateEncButton();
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
        if (msg.pubkey && msg.encryption !== false) {
          await setupAesKeyExchange(msg.pubkey);
        } else {
          encryptionEnabled = false;
          updateEncButton();
        }
        const history = Array.isArray(msg.history) ? msg.history : [];
        if (history.length === 0) {
          const empty = document.createElement("div");
          empty.className = "empty-state";
          empty.textContent = `No messages in #${currentRoom} yet. Say hello!`;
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
        if (Array.isArray(msg.users)) {
          renderUsers(msg.users);
        }
      } else if (msg.type === "typing") {
        if (msg.sender && msg.sender !== myNick) {
          if (typingTimers.has(msg.sender)) {
            clearTimeout(typingTimers.get(msg.sender));
          }
          const t = setTimeout(() => {
            typingTimers.delete(msg.sender);
            renderTypingBar();
          }, 2500);
          typingTimers.set(msg.sender, t);
          renderTypingBar();
        }
      } else if (msg.type === "chat") {
        let text = msg.text || "";
        if (msg.enc && aesKeyObj) {
          try {
            text = await decryptText(msg.nonce, msg.ct);
            updateCryptoDemo(text, msg.ct);
          } catch {
            text = "<decryption error>";
          }
        } else {
          updateCryptoDemo(text, null);
        }
        if (activeDmUser) {
          unreadCounts.set(currentRoom, (unreadCounts.get(currentRoom) || 0) + 1);
          renderRooms();
        }
        appendChatMessage({
          sender: msg.sender || "unknown",
          kind: msg.kind || "",
          text,
          ts: msg.ts || null,
          enc: Boolean(msg.enc),
        });
      } else if (msg.type === "pm") {
        let text = msg.text || "";
        if (msg.enc && aesKeyObj) {
          try {
            text = await decryptText(msg.nonce, msg.ct);
            updateCryptoDemo(text, msg.ct);
          } catch {
            text = "<decryption error>";
          }
        }
        const peer = msg.sender === myNick ? msg.to : msg.sender;
        if (peer) {
          dmPeers.add(peer);
          renderDms();
        }
        appendChatMessage({
          sender: msg.sender || "unknown",
          kind: msg.kind || "",
          text,
          to: msg.to || null,
          isPm: true,
          ts: msg.ts || null,
          enc: Boolean(msg.enc),
        });
      } else if (msg.type === "file") {
        const row = document.createElement("div");
        row.className = "msg-row";
        const meta = document.createElement("div");
        meta.className = "msg-meta";
        const s = document.createElement("span");
        s.className = "msg-sender";
        s.textContent = `${msg.sender} shared a file`;
        meta.appendChild(s);
        const link = document.createElement("a");
        link.className = "file-link";
        link.href = `/uploads/${encodeURIComponent(msg.filename)}`;
        link.target = "_blank";
        link.textContent = `${msg.filename} (${msg.size} B)`;
        row.appendChild(meta);
        row.appendChild(link);
        messagesEl.appendChild(row);
        messagesEl.scrollTop = messagesEl.scrollHeight;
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
        showJoinError("Unable to connect to server.");
        return;
      }
      scheduleReconnect();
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

  composerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = msgInput.value.trim();
    if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;

    const crc = crc32Text(text);
    let payload;
    if (encryptionEnabled && aesKeyObj) {
      const enc = await encryptText(text);
      payload = activeDmUser
        ? { type: "chat", to: activeDmUser, enc: true, nonce: enc.nonce, ct: enc.ct, crc }
        : { type: "chat", enc: true, nonce: enc.nonce, ct: enc.ct, crc };
      updateCryptoDemo(text, enc.ct);
    } else {
      payload = activeDmUser
        ? { type: "chat", to: activeDmUser, text, crc }
        : { type: "chat", text, crc };
      updateCryptoDemo(text, null);
    }
    const raw = JSON.stringify(payload);
    ws.send(raw);
    recordRawFrame("TX", raw);
    msgInput.value = "";
  });

  encToggleBtn.addEventListener("click", () => {
    if (!aesKeyObj) return;
    encryptionEnabled = !encryptionEnabled;
    updateEncButton();
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "enc_toggle", enabled: encryptionEnabled }));
    }
  });

  function waitForAck(timeoutMs = 2500) {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        ackResolver = null;
        reject(new Error("ACK timeout"));
      }, timeoutMs);
      ackResolver = (msg) => {
        clearTimeout(timer);
        resolve(msg);
      };
    });
  }

  attachBtn.addEventListener("click", () => fileInput.click());

  fileInput.addEventListener("change", async () => {
    const file = fileInput.files && fileInput.files[0];
    fileInput.value = "";
    if (!file || !ws || ws.readyState !== WebSocket.OPEN) return;

    const buf = new Uint8Array(await file.arrayBuffer());
    const hashBuf = await crypto.subtle.digest("SHA-256", buf);
    const sha256 = Array.from(new Uint8Array(hashBuf))
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("");

    const chunkSize = 1024;
    const totalChunks = Math.ceil(buf.length / chunkSize);
    const fileId = Math.random().toString(16).slice(2, 12);
    const corruptOnce = corruptChk.checked;
    let corruptedDone = false;
    let retries = 0;

    fileProgress.hidden = false;
    fileProgress.textContent = `Starting ${file.name} (${buf.length} B, ${totalChunks} chunks)...`;

    ws.send(JSON.stringify({ type: "file_start", file_id: fileId, filename: file.name, size: buf.length }));
    try {
      const startAck = await waitForAck(3000);
      if (!startAck.ok) {
        fileProgress.textContent = "File start rejected.";
        return;
      }
    } catch {
      fileProgress.textContent = "File start ACK timeout.";
      return;
    }

    for (let seq = 0; seq < totalChunks; seq++) {
      const chunk = buf.slice(seq * chunkSize, (seq + 1) * chunkSize);
      const crc = crc32Bytes(chunk);
      const b64 = bytesToB64(chunk);
      let acked = false;

      for (let attempt = 1; attempt <= 5; attempt++) {
        const sendCrc = (corruptOnce && !corruptedDone) ? ((crc ^ 0xFFFF) >>> 0) : crc;
        if (corruptOnce && !corruptedDone) {
          corruptedDone = true;
        }
        ws.send(JSON.stringify({ type: "file_chunk", file_id: fileId, seq, data: b64, crc: sendCrc }));
        try {
          const ack = await waitForAck(2000);
          if (ack.seq === seq && ack.ok) {
            acked = true;
            fileProgress.textContent = `Chunk ${seq + 1}/${totalChunks} | ACK | CRC ok | retries: ${retries}`;
            break;
          }
          retries++;
          fileProgress.textContent = `Chunk ${seq + 1}/${totalChunks} | NACK (${ack.reason}) | retries: ${retries}`;
        } catch {
          retries++;
        }
      }
      if (!acked) {
        fileProgress.textContent = `Failed at chunk ${seq + 1}/${totalChunks}.`;
        return;
      }
    }

    ws.send(JSON.stringify({ type: "file_end", file_id: fileId, sha256 }));
    try {
      const endAck = await waitForAck(3000);
      if (endAck.ok) {
        fileProgress.textContent = `Complete: ${endAck.saved} (${totalChunks}/${totalChunks} chunks, SHA-256 ok, retries: ${retries})`;
      }
    } catch {
      fileProgress.textContent = "Timed out waiting for file_end ACK.";
    }
  });

  protoToggleBtn.addEventListener("click", () => {
    protoViewer.hidden = !protoViewer.hidden;
    if (!protoViewer.hidden) {
      renderProtoViewer();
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

  msgInput.addEventListener("input", () => {
    const now = Date.now();
    if (ws && ws.readyState === WebSocket.OPEN && !activeDmUser && now - lastTypingSent > 1500) {
      lastTypingSent = now;
      ws.send(JSON.stringify({ type: "typing" }));
    }
  });

  toggleSidebarBtn.addEventListener("click", () => {
    lifecyclePanelEl.classList.remove("open");
    sidebarEl.classList.toggle("open");
  });

  toggleInspectorBtn.addEventListener("click", () => {
    sidebarEl.classList.remove("open");
    lifecyclePanelEl.classList.toggle("open");
  });

  window.addEventListener("offline", () => {
    setConnStatus("offline", "OFFLINE");
  });

  window.addEventListener("online", () => {
    if (!manualDisconnect && !chatScreen.hidden && (!ws || ws.readyState !== WebSocket.OPEN)) {
      reconnectAttempts = 0;
      scheduleReconnect();
    }
  });
})();
