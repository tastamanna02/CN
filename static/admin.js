(() => {
  const authScreen = document.getElementById("admin-auth-screen");
  const authMsg = document.getElementById("admin-auth-msg");
  const authError = document.getElementById("admin-auth-error");
  const adminDash = document.getElementById("admin-dash");

  const statConns = document.getElementById("stat-conns");
  const statIn = document.getElementById("stat-in");
  const statOut = document.getElementById("stat-out");
  const statLat = document.getElementById("stat-lat");
  const connTbody = document.getElementById("conn-tbody");
  const bansList = document.getElementById("bans-list");
  const serverLog = document.getElementById("server-log");

  let ws = null;

  function applyTheme() {
    let pref = "system";
    try {
      pref = localStorage.getItem("netchat_theme") || "system";
    } catch {}
    const dark = pref === "dark" || (pref === "system" && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
  }
  applyTheme();

  function buildAdminWsUrl() {
    const scheme = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${scheme}//${window.location.host}/ws/admin`;
  }

  function formatDuration(connectedAt) {
    const sec = Math.max(0, Math.floor(Date.now() / 1000 - connectedAt));
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${m}m ${s}s`;
  }

  function formatTs(ts) {
    return new Date(ts * 1000).toTimeString().slice(0, 8);
  }

  function sendAdminCmd(cmd, target) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "cmd", cmd, target }));
    }
  }

  function renderSnapshot(data) {
    const stats = data.stats || {};
    statConns.textContent = String(stats.total_connections ?? 0);
    statIn.textContent = `${stats.total_bytes_in ?? 0} B`;
    statOut.textContent = `${stats.total_bytes_out ?? 0} B`;
    statLat.textContent = `${stats.avg_latency_ms ?? 0} ms`;

    connTbody.textContent = "";
    for (const c of stats.connections || []) {
      const tr = document.createElement("tr");

      const tdNick = document.createElement("td");
      tdNick.textContent = c.nickname;
      tr.appendChild(tdNick);

      const tdKind = document.createElement("td");
      const badge = document.createElement("span");
      badge.className = c.kind === "TCP" ? "tag tag-tcp" : "tag tag-ws";
      badge.textContent = c.kind;
      tdKind.appendChild(badge);
      tr.appendChild(tdKind);

      const tdAddr = document.createElement("td");
      tdAddr.className = "mono-cell";
      tdAddr.textContent = c.remote_addr;
      tr.appendChild(tdAddr);

      const tdTime = document.createElement("td");
      tdTime.className = "mono-cell";
      tdTime.textContent = formatDuration(c.connected_at);
      tr.appendChild(tdTime);

      const tdBytes = document.createElement("td");
      tdBytes.className = "mono-cell";
      tdBytes.textContent = `${c.bytes_in} / ${c.bytes_out} B`;
      tr.appendChild(tdBytes);

      const tdLat = document.createElement("td");
      tdLat.className = "mono-cell";
      tdLat.textContent = c.latency_ms !== null && c.latency_ms !== undefined ? `${c.latency_ms} ms` : "-";
      tr.appendChild(tdLat);

      const tdAct = document.createElement("td");
      tdAct.className = "action-cell";
      if (!c.is_admin) {
        const kickBtn = document.createElement("button");
        kickBtn.type = "button";
        kickBtn.className = "btn-small";
        kickBtn.textContent = "Kick";
        kickBtn.addEventListener("click", () => {
          if (window.confirm(`Kick @${c.nickname} from the server?`)) {
            sendAdminCmd("kick", c.nickname);
          }
        });
        tdAct.appendChild(kickBtn);

        const banBtn = document.createElement("button");
        banBtn.type = "button";
        banBtn.className = "btn-danger";
        banBtn.textContent = "Ban";
        banBtn.addEventListener("click", () => {
          if (window.confirm(`Ban @${c.nickname}? They will not be able to log in again.`)) {
            sendAdminCmd("ban", c.nickname);
          }
        });
        tdAct.appendChild(banBtn);
      } else {
        tdAct.className = "mono-cell muted";
        tdAct.textContent = "protected";
      }
      tr.appendChild(tdAct);
      connTbody.appendChild(tr);
    }

    bansList.textContent = "";
    const bans = data.bans || [];
    if (bans.length === 0) {
      const li = document.createElement("li");
      li.className = "muted";
      li.textContent = "No banned users.";
      bansList.appendChild(li);
    } else {
      for (const b of bans) {
        const li = document.createElement("li");
        li.textContent = `${b.name} (${formatTs(b.banned_at)})`;
        bansList.appendChild(li);
      }
    }

    serverLog.textContent = "";
    for (const ev of data.events || []) {
      const row = document.createElement("div");
      row.className = "log-line";
      row.textContent = `[${formatTs(ev.ts)}] ${ev.num} ${ev.step}() ${ev.detail}`;
      serverLog.appendChild(row);
    }
    serverLog.scrollTop = serverLog.scrollHeight;
  }

  async function initAdmin() {
    try {
      const resp = await fetch("/api/me");
      if (!resp.ok) {
        authMsg.textContent = "Not signed in.";
        authError.textContent = "Please log in as an admin account first.";
        authError.hidden = false;
        return;
      }
      const me = await resp.json();
      if (me.role !== "admin") {
        authMsg.textContent = `Signed in as ${me.username}`;
        authError.textContent = "Access denied: admin role required.";
        authError.hidden = false;
        return;
      }
    } catch {
      authError.textContent = "Unable to verify session.";
      authError.hidden = false;
      return;
    }

    ws = new WebSocket(buildAdminWsUrl());
    ws.addEventListener("message", (event) => {
      let data;
      try {
        data = JSON.parse(event.data);
      } catch {
        return;
      }
      if (data.type === "refuse") {
        authError.textContent = "Access denied: admin role required.";
        authError.hidden = false;
        ws.close();
      } else if (data.type === "snapshot") {
        authScreen.hidden = true;
        adminDash.hidden = false;
        renderSnapshot(data);
      }
    });
  }

  initAdmin();
})();
