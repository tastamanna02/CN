(() => {
  const authScreen = document.getElementById("admin-auth-screen");
  const authMsg = document.getElementById("admin-auth-msg");
  const authError = document.getElementById("admin-auth-error");
  const adminDash = document.getElementById("admin-dash");

  const meNameEl = document.getElementById("admin-me-name");
  const roleChipEl = document.getElementById("admin-role-chip");
  const themeBtn = document.getElementById("admin-theme-btn");
  const navSettingsBtn = document.getElementById("nav-settings-btn");
  const navReportsBadge = document.getElementById("nav-reports-badge");

  const reauthModal = document.getElementById("reauth-modal");
  const reauthForm = document.getElementById("reauth-form");
  const reauthPassword = document.getElementById("reauth-password");
  const reauthError = document.getElementById("reauth-error");

  let myUser = null;
  let activeTab = "overview";
  let usersPage = 1;
  let reportFilterStatus = "open";
  let netPaused = false;
  let wsEvents = null;
  let lastSettingsSnapshot = null;
  let pendingReauthResolve = null;

  function applyTheme(mode) {
    let pref = mode;
    if (!pref) {
      try { pref = localStorage.getItem("netchat_theme") || "system"; } catch { pref = "system"; }
    }
    const dark = pref === "dark" || (pref === "system" && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
  }
  applyTheme();

  themeBtn.addEventListener("click", () => {
    const cur = document.documentElement.dataset.theme === "dark" ? "dark" : "light";
    const next = cur === "dark" ? "light" : "dark";
    try { localStorage.setItem("netchat_theme", next); } catch {}
    applyTheme(next);
  });

  async function apiJson(url, opts = {}) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const err = new Error(data.detail || `HTTP ${resp.status}`);
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  function fmtTime(ts) {
    if (!ts) return "-";
    return new Date(ts * 1000).toLocaleString();
  }

  function promptReauth() {
    return new Promise((resolve) => {
      pendingReauthResolve = resolve;
      reauthPassword.value = "";
      reauthError.hidden = true;
      reauthModal.hidden = false;
      reauthPassword.focus();
    });
  }

  reauthForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    reauthError.hidden = true;
    try {
      await apiJson("/api/admin/reauth", { method: "POST", body: JSON.stringify({ password: reauthPassword.value }) });
      reauthModal.hidden = true;
      if (pendingReauthResolve) pendingReauthResolve(true);
      pendingReauthResolve = null;
    } catch (err) {
      reauthError.textContent = err.message;
      reauthError.hidden = false;
    }
  });

  function closeReauth() {
    reauthModal.hidden = true;
    if (pendingReauthResolve) pendingReauthResolve(false);
    pendingReauthResolve = null;
  }
  document.getElementById("reauth-close").addEventListener("click", closeReauth);
  document.getElementById("reauth-cancel").addEventListener("click", closeReauth);

  async function callWithReauth(fn) {
    try {
      return await fn();
    } catch (err) {
      if (err.status === 403 && String(err.message).toLowerCase().includes("re-auth")) {
        const ok = await promptReauth();
        if (ok) return await fn();
      }
      throw err;
    }
  }

  function renderSvgBarChart(containerId, series, summaryLabel) {
    const el = document.getElementById(containerId);
    el.textContent = "";
    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", "0 0 280 90");
    svg.setAttribute("width", "100%");
    svg.setAttribute("height", "90");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", `${summaryLabel}: ${series.map((s) => `${s.label} ${s.value}`).join(", ")}`);
    const maxVal = Math.max(1, ...series.map((s) => s.value));
    series.forEach((pt, idx) => {
      const barH = Math.max(4, Math.round((pt.value / maxVal) * 60));
      const rect = document.createElementNS(svgNS, "rect");
      rect.setAttribute("x", String(idx * 38 + 10));
      rect.setAttribute("y", String(70 - barH));
      rect.setAttribute("width", "24");
      rect.setAttribute("height", String(barH));
      rect.setAttribute("rx", "4");
      rect.setAttribute("fill", "var(--accent)");
      svg.appendChild(rect);
      const lbl = document.createElementNS(svgNS, "text");
      lbl.setAttribute("x", String(idx * 38 + 22));
      lbl.setAttribute("y", "84");
      lbl.setAttribute("text-anchor", "middle");
      lbl.setAttribute("font-size", "9");
      lbl.setAttribute("fill", "var(--muted)");
      lbl.textContent = pt.label;
      svg.appendChild(lbl);
    });
    el.appendChild(svg);
  }

  // --- Tabs ---
  function switchTab(tab) {
    activeTab = tab;
    document.querySelectorAll(".admin-nav-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === tab);
    });
    document.querySelectorAll(".admin-section").forEach((s) => {
      s.hidden = s.id !== `tab-${tab}`;
    });
    if (tab === "overview") loadOverview();
    if (tab === "users") loadUsers();
    if (tab === "reports") loadReports();
    if (tab === "groups") loadGroups();
    if (tab === "network") loadNetwork();
    if (tab === "security") loadSecurity();
    if (tab === "announcements") loadAnnouncements();
    if (tab === "settings") loadSettings();
    if (tab === "audit") loadAudit();
    if (tab === "health") loadHealth();
  }

  document.getElementById("admin-nav").addEventListener("click", (e) => {
    const btn = e.target.closest(".admin-nav-btn");
    if (btn) switchTab(btn.dataset.tab);
  });

  // --- Overview ---
  async function loadOverview() {
    try {
      const d = await apiJson("/api/admin/overview");
      const cards = [
        ["USERS", d.total_users],
        ["ONLINE NOW", d.online_now],
        ["NEW (7D)", d.new_7d],
        ["OPEN REPORTS", d.open_reports],
        ["GROUPS", d.groups_count],
        ["AVG LATENCY", `${d.avg_latency_ms} ms`],
      ];
      const wrap = document.getElementById("overview-cards");
      wrap.textContent = "";
      for (const [label, val] of cards) {
        const c = document.createElement("div");
        c.className = "stat-card";
        const l = document.createElement("span");
        l.className = "tile-label";
        l.textContent = label;
        const v = document.createElement("span");
        v.className = "stat-val";
        v.textContent = String(val);
        c.appendChild(l);
        c.appendChild(v);
        wrap.appendChild(c);
      }
      if (d.open_reports > 0) {
        navReportsBadge.textContent = String(d.open_reports);
        navReportsBadge.hidden = false;
      } else {
        navReportsBadge.hidden = true;
      }
      renderSvgBarChart("chart-users", d.series.new_users_7d || [], "New users 7 days");
      renderSvgBarChart("chart-msgs", d.series.messages_7d || [], "Messages 7 days");
      renderSvgBarChart("chart-conns", d.series.peak_connections_7d || [], "Peak connections 7 days");

      const recEl = document.getElementById("overview-recent-audit");
      recEl.textContent = "";
      for (const a of d.recent_actions || []) {
        const row = document.createElement("div");
        row.className = "result-card";
        row.textContent = `#${a.id} ${a.actor_name} -> ${a.action} (${a.target_type}:${a.target_name})`;
        recEl.appendChild(row);
      }
    } catch {}
  }

  // --- Users ---
  async function loadUsers() {
    const q = document.getElementById("users-search").value;
    const status = document.getElementById("users-status-filter").value;
    const role = document.getElementById("users-role-filter").value;
    const sort = document.getElementById("users-sort").value;
    const d = await apiJson(`/api/admin/users?q=${encodeURIComponent(q)}&status=${encodeURIComponent(status)}&role=${encodeURIComponent(role)}&sort=${encodeURIComponent(sort)}&page=${usersPage}`);
    const tbody = document.getElementById("users-tbody");
    tbody.textContent = "";
    for (const u of d.users || []) {
      const tr = document.createElement("tr");
      tr.style.cursor = "pointer";
      const cells = [`@${u.username}`, u.display_name, u.role, u.status, fmtTime(u.last_login_at), String(u.report_count)];
      for (const txt of cells) {
        const td = document.createElement("td");
        td.textContent = txt;
        tr.appendChild(td);
      }
      tr.addEventListener("click", () => openUserDetail(u.id));
      tbody.appendChild(tr);
    }
    document.getElementById("users-page-info").textContent = `Page ${d.page} (${d.total} total)`;
  }

  async function openUserDetail(userId) {
    const u = await apiJson(`/api/admin/users/${userId}`);
    const panel = document.getElementById("user-detail-panel");
    panel.hidden = false;
    document.getElementById("ud-title").textContent = `${u.display_name} (@${u.username})`;
    const meta = document.getElementById("ud-meta");
    meta.textContent = "";
    const lines = [
      `Role: ${u.role} | Status: ${u.status}`,
      `Contacts: ${u.counts.contacts} | Groups: ${u.counts.groups} | Messages: ${u.counts.messages}`,
      `Reports against: ${u.counts.reports_against} | Sessions: ${u.counts.sessions}`,
    ];
    for (const l of lines) {
      const p = document.createElement("div");
      p.className = "field-hint";
      p.textContent = l;
      meta.appendChild(p);
    }
    const acts = document.getElementById("ud-actions");
    acts.textContent = "";
    const addBtn = (label, cls, fn) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = cls;
      b.textContent = label;
      b.addEventListener("click", async () => {
        try { await fn(); openUserDetail(userId); loadUsers(); } catch (err) { alert(err.message); }
      });
      acts.appendChild(b);
    };
    if (u.status === "active") {
      addBtn("Suspend", "btn-secondary", async () => {
        const hrs = parseInt(prompt("Suspend for how many hours?", "24") || "0", 10);
        const reason = prompt("Reason (min 5 chars):", "") || "";
        if (hrs > 0 && reason) await callWithReauth(() => apiJson(`/api/admin/users/${userId}/suspend`, { method: "POST", body: JSON.stringify({ hours: hrs, reason }) }));
      });
    } else if (u.status === "suspended") {
      addBtn("Unsuspend", "btn-secondary", () => apiJson(`/api/admin/users/${userId}/unsuspend`, { method: "POST" }));
    }
    if (["admin", "owner"].includes(myUser.role)) {
      if (u.status !== "banned") {
        addBtn("Ban", "btn-danger", async () => {
          const reason = prompt("Ban reason (min 5 chars):", "") || "";
          if (reason) await callWithReauth(() => apiJson(`/api/admin/users/${userId}/ban`, { method: "POST", body: JSON.stringify({ reason }) }));
        });
      } else {
        addBtn("Unban", "btn-secondary", () => apiJson(`/api/admin/users/${userId}/unban`, { method: "POST" }));
      }
      addBtn("Force logout", "btn-secondary", () => apiJson(`/api/admin/users/${userId}/force-logout`, { method: "POST" }));
      addBtn("Reset PW link", "btn-secondary", async () => {
        const res = await apiJson(`/api/admin/users/${userId}/reset-password-link`, { method: "POST" });
        prompt("One-time password reset link (valid 30 min):", `${window.location.origin}${res.link}`);
      });
      addBtn("Delete account", "btn-danger", async () => {
        const typed = prompt(`Type DELETE ${u.username} to confirm permanent soft-delete:`);
        if (typed !== `DELETE ${u.username}`) return;
        const reason = prompt("Deletion reason (min 5 chars):", "") || "";
        if (reason) await callWithReauth(() => apiJson(`/api/admin/users/${userId}`, { method: "DELETE", body: JSON.stringify({ reason }) }));
      });
    }
    if (myUser.role === "owner") {
      addBtn("Change role", "btn-secondary", async () => {
        const role = prompt("New role (user, moderator, admin, owner):", u.role);
        if (role) await callWithReauth(() => apiJson(`/api/admin/users/${userId}/role`, { method: "POST", body: JSON.stringify({ role }) }));
      });
    }
  }

  ["users-search", "users-status-filter", "users-role-filter", "users-sort"].forEach((id) => {
    document.getElementById(id).addEventListener("change", () => { usersPage = 1; loadUsers(); });
  });
  document.getElementById("users-prev").addEventListener("click", () => { if (usersPage > 1) { usersPage--; loadUsers(); } });
  document.getElementById("users-next").addEventListener("click", () => { usersPage++; loadUsers(); });

  // --- Reports ---
  async function loadReports() {
    const d = await apiJson(`/api/admin/reports?status=${encodeURIComponent(reportFilterStatus)}`);
    const list = document.getElementById("reports-list");
    list.textContent = "";
    if ((d.reports || []).length === 0) {
      const p = document.createElement("p");
      p.className = "muted";
      p.textContent = "No reports in this queue.";
      list.appendChild(p);
      return;
    }
    for (const r of d.reports) {
      const card = document.createElement("div");
      card.className = "admin-panel";
      const head = document.createElement("div");
      head.style.fontWeight = "600";
      head.textContent = `#${r.id} [${r.kind}] ${r.reason} — @${r.reporter_username} reported @${r.target_username || r.target_room_name}`;
      card.appendChild(head);
      if (r.snapshot_text) {
        const snapLbl = document.createElement("div");
        snapLbl.className = "field-hint";
        snapLbl.textContent = "Submitted by the reporter. Only this message is visible to you.";
        const snap = document.createElement("pre");
        snap.className = "mono-field";
        snap.style.whiteSpace = "pre-wrap";
        snap.textContent = `${r.snapshot_sender}: ${r.snapshot_text}`;
        card.appendChild(snapLbl);
        card.appendChild(snap);
      }
      if (r.note) {
        const note = document.createElement("div");
        note.className = "field-hint";
        note.textContent = `Reporter note: ${r.note}`;
        card.appendChild(note);
      }
      if (r.status === "open" || r.status === "in_review") {
        const bar = document.createElement("div");
        bar.className = "dialog-actions";
        bar.style.marginTop = "8px";
        const acts = ["dismiss", "warn", "suspend"];
        if (["admin", "owner"].includes(myUser.role)) acts.push("ban");
        for (const act of acts) {
          const b = document.createElement("button");
          b.type = "button";
          b.className = act === "ban" ? "btn-danger" : "btn-secondary";
          b.textContent = act.charAt(0).toUpperCase() + act.slice(1);
          b.addEventListener("click", async () => {
            const reason = prompt(`Resolution note for ${act} (min 5 chars):`, "") || "";
            if (!reason) return;
            try {
              await callWithReauth(() => apiJson(`/api/admin/reports/${r.id}/resolve`, {
                method: "POST",
                body: JSON.stringify({ action: act, reason, hours: 24 }),
              }));
              loadReports();
              loadOverview();
            } catch (err) { alert(err.message); }
          });
          bar.appendChild(b);
        }
        card.appendChild(bar);
      }
      list.appendChild(card);
    }
  }
  document.querySelectorAll(".rep-filter").forEach((b) => {
    b.addEventListener("click", () => {
      document.querySelectorAll(".rep-filter").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      reportFilterStatus = b.dataset.rstatus;
      loadReports();
    });
  });

  // --- Groups ---
  async function loadGroups() {
    const q = document.getElementById("groups-search").value;
    const d = await apiJson(`/api/admin/groups?q=${encodeURIComponent(q)}`);
    const tbody = document.getElementById("groups-tbody");
    tbody.textContent = "";
    for (const g of d.groups || []) {
      const tr = document.createElement("tr");
      tr.style.cursor = "pointer";
      for (const txt of [g.name, g.owner_username || "-", g.visibility, String(g.member_count), String(g.message_count)]) {
        const td = document.createElement("td");
        td.textContent = txt;
        tr.appendChild(td);
      }
      tr.addEventListener("click", () => openGroupDetail(g.id));
      tbody.appendChild(tr);
    }
  }
  async function openGroupDetail(roomId) {
    const g = await apiJson(`/api/admin/groups/${roomId}`);
    document.getElementById("group-detail-panel").hidden = false;
    document.getElementById("gd-title").textContent = `${g.name} (${g.visibility})`;
    const body = document.getElementById("gd-body");
    body.textContent = "";
    const info = document.createElement("div");
    info.className = "field-hint";
    info.textContent = `Members: ${g.member_count} | Messages: ${g.message_count} | Active invites: ${g.active_invites}`;
    body.appendChild(info);
    for (const m of g.members || []) {
      const row = document.createElement("div");
      row.className = "result-card";
      const sp = document.createElement("span");
      sp.textContent = `${m.display_name} (@${m.username}) [${m.role}]`;
      const rm = document.createElement("button");
      rm.type = "button";
      rm.className = "btn-secondary";
      rm.textContent = "Remove";
      rm.addEventListener("click", async () => {
        await apiJson(`/api/admin/groups/${roomId}/members/${encodeURIComponent(m.username)}/remove`, { method: "POST" });
        openGroupDetail(roomId);
      });
      row.appendChild(sp);
      row.appendChild(rm);
      body.appendChild(row);
    }
    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "btn-danger";
    closeBtn.textContent = "Close group";
    closeBtn.addEventListener("click", async () => {
      const reason = prompt("Reason to close group (min 5 chars):", "") || "";
      if (!reason) return;
      await callWithReauth(() => apiJson(`/api/admin/groups/${roomId}/close`, { method: "POST", body: JSON.stringify({ reason }) }));
      document.getElementById("group-detail-panel").hidden = true;
      loadGroups();
    });
    body.appendChild(closeBtn);
  }
  document.getElementById("groups-search").addEventListener("input", loadGroups);

  // --- Network ---
  function renderConnections(stats) {
    const tbody = document.getElementById("conn-tbody");
    tbody.textContent = "";
    for (const c of (stats && stats.connections) || []) {
      const tr = document.createElement("tr");
      for (const txt of [c.nickname, c.kind, c.remote_addr, `${c.bytes_in}/${c.bytes_out}`, c.latency_ms != null ? `${c.latency_ms} ms` : "-"]) {
        const td = document.createElement("td");
        td.textContent = txt;
        tr.appendChild(td);
      }
      const tdAct = document.createElement("td");
      if (["admin", "owner"].includes(myUser.role)) {
        const kb = document.createElement("button");
        kb.type = "button";
        kb.className = "btn-secondary";
        kb.textContent = "Kick";
        kb.addEventListener("click", async () => {
          const reason = prompt("Kick reason (min 5 chars):", "Policy violation") || "";
          if (reason) await apiJson(`/api/admin/connections/${c.conn_id}/kick`, { method: "POST", body: JSON.stringify({ reason }) });
        });
        tdAct.appendChild(kb);
      }
      tr.appendChild(tdAct);
      tbody.appendChild(tr);
    }
  }
  async function loadIpBlocks() {
    const d = await apiJson("/api/admin/ip-blocks");
    const list = document.getElementById("ip-blocks-list");
    list.textContent = "";
    for (const b of d.ip_blocks || []) {
      const row = document.createElement("div");
      row.className = "result-card";
      const sp = document.createElement("span");
      sp.textContent = `${b.ip_or_cidr} — ${b.reason}`;
      const del = document.createElement("button");
      del.type = "button";
      del.className = "btn-secondary";
      del.textContent = "Remove";
      del.addEventListener("click", async () => {
        await apiJson(`/api/admin/ip-blocks/${b.id}`, { method: "DELETE" });
        loadIpBlocks();
      });
      row.appendChild(sp);
      row.appendChild(del);
      list.appendChild(row);
    }
  }
  async function loadNetwork() {
    const c = await apiJson("/api/admin/connections");
    renderConnections(c);
    loadIpBlocks();
    if (!wsEvents) {
      const scheme = window.location.protocol === "https:" ? "wss:" : "ws:";
      wsEvents = new WebSocket(`${scheme}//${window.location.host}/ws/admin-events`);
      wsEvents.addEventListener("message", (ev) => {
        if (netPaused) return;
        const msg = JSON.parse(ev.data);
        if (msg.stats) renderConnections(msg.stats);
        const feed = document.getElementById("net-events-feed");
        const addEv = (e) => {
          const r = document.createElement("div");
          r.className = "ev-row";
          r.textContent = `${e.num || "00"} ${e.step}(): ${e.detail}`;
          feed.appendChild(r);
          while (feed.children.length > 50) feed.removeChild(feed.firstChild);
          feed.scrollTop = feed.scrollHeight;
        };
        if (msg.type === "init" && msg.events) {
          feed.textContent = "";
          msg.events.forEach(addEv);
        } else if (msg.type === "event" && msg.event) {
          addEv(msg.event);
        }
      });
    }
  }
  document.getElementById("net-pause-btn").addEventListener("click", (e) => {
    netPaused = !netPaused;
    e.target.textContent = netPaused ? "Resume" : "Pause";
  });
  document.getElementById("ip-block-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiJson("/api/admin/ip-blocks", {
        method: "POST",
        body: JSON.stringify({
          ip_or_cidr: document.getElementById("ip-block-spec").value.trim(),
          hours: parseInt(document.getElementById("ip-block-hours").value || "24", 10),
          reason: document.getElementById("ip-block-reason").value.trim(),
        }),
      });
      document.getElementById("ip-block-spec").value = "";
      document.getElementById("ip-block-reason").value = "";
      loadIpBlocks();
    } catch (err) { alert(err.message); }
  });

  // --- Security ---
  async function loadSecurity() {
    const f = await apiJson("/api/admin/security/failed-logins");
    const tbody = document.getElementById("sec-failed-tbody");
    tbody.textContent = "";
    for (const item of f.failed_logins || []) {
      const tr = document.createElement("tr");
      for (const txt of [item.username, item.ip_hash.slice(0, 12), String(item.attempts), item.locked ? "LOCKED" : "ok"]) {
        const td = document.createElement("td");
        td.textContent = txt;
        tr.appendChild(td);
      }
      const tdAct = document.createElement("td");
      if (item.locked) {
        const ub = document.createElement("button");
        ub.type = "button";
        ub.className = "btn-secondary";
        ub.textContent = "Unlock";
        ub.addEventListener("click", async () => {
          await apiJson("/api/admin/security/unlock", { method: "POST", body: JSON.stringify({ username: item.username }) });
          loadSecurity();
        });
        tdAct.appendChild(ub);
      }
      tr.appendChild(tdAct);
      tbody.appendChild(tr);
    }
    const hits = await apiJson("/api/admin/security/rate-limit-hits");
    const rl = document.getElementById("sec-rl-list");
    rl.textContent = "";
    for (const h of hits.hits || []) {
      const row = document.createElement("div");
      row.className = "result-card";
      row.textContent = `${h.kind} (${h.actor}) at ${fmtTime(h.ts)}`;
      rl.appendChild(row);
    }
  }

  // --- Announcements ---
  async function loadAnnouncements() {
    const d = await apiJson("/api/admin/announcements");
    const list = document.getElementById("ann-list");
    list.textContent = "";
    for (const a of d.announcements || []) {
      const row = document.createElement("div");
      row.className = "result-card";
      const sp = document.createElement("span");
      sp.textContent = `[${a.level}] ${a.text} (by ${a.author})`;
      const del = document.createElement("button");
      del.type = "button";
      del.className = "btn-secondary";
      del.textContent = "Delete";
      del.addEventListener("click", async () => {
        await apiJson(`/api/admin/announcements/${a.id}`, { method: "DELETE" });
        loadAnnouncements();
      });
      row.appendChild(sp);
      row.appendChild(del);
      list.appendChild(row);
    }
  }
  document.getElementById("ann-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    await apiJson("/api/admin/announcements", {
      method: "POST",
      body: JSON.stringify({
        text: document.getElementById("ann-text").value.trim(),
        level: document.getElementById("ann-level").value,
      }),
    });
    document.getElementById("ann-text").value = "";
    loadAnnouncements();
  });

  // --- Settings ---
  async function loadSettings() {
    const d = await apiJson("/api/admin/settings");
    const s = d.settings || {};
    lastSettingsSnapshot = s;
    document.getElementById("sys-reg-open").checked = Boolean(s.registration_open);
    document.getElementById("sys-maint-mode").checked = Boolean(s.maintenance_mode);
    document.getElementById("sys-maint-msg").value = s.maintenance_message || "";
    document.getElementById("sys-max-file").value = s.max_file_mb || 5;
    document.getElementById("sys-rate-limit").value = s.rate_limit_per_sec || 5;
    document.getElementById("sys-inv-hours").value = s.invite_default_hours || 24;
    document.getElementById("sys-inv-uses").value = s.invite_max_uses || 20;
  }
  document.getElementById("sys-settings-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const next = {
      registration_open: document.getElementById("sys-reg-open").checked,
      maintenance_mode: document.getElementById("sys-maint-mode").checked,
      maintenance_message: document.getElementById("sys-maint-msg").value,
      max_file_mb: parseInt(document.getElementById("sys-max-file").value, 10),
      rate_limit_per_sec: parseInt(document.getElementById("sys-rate-limit").value, 10),
      invite_default_hours: parseInt(document.getElementById("sys-inv-hours").value, 10),
      invite_max_uses: parseInt(document.getElementById("sys-inv-uses").value, 10),
    };
    const diffs = [];
    for (const [k, v] of Object.entries(next)) {
      if (lastSettingsSnapshot && lastSettingsSnapshot[k] !== v) diffs.push(`${k}: ${lastSettingsSnapshot[k]} -> ${v}`);
    }
    if (diffs.length > 0 && !confirm(`Apply changes?\n${diffs.join("\n")}`)) return;
    try {
      const res = await callWithReauth(() => apiJson("/api/admin/settings", { method: "PUT", body: JSON.stringify(next) }));
      lastSettingsSnapshot = res.settings;
      const msg = document.getElementById("sys-settings-msg");
      msg.textContent = "Settings saved.";
      msg.hidden = false;
    } catch (err) { alert(err.message); }
  });

  // --- Audit ---
  async function loadAudit() {
    const actor = document.getElementById("audit-actor").value;
    const action = document.getElementById("audit-action").value;
    const target = document.getElementById("audit-target").value;
    const d = await apiJson(`/api/admin/audit?actor=${encodeURIComponent(actor)}&action=${encodeURIComponent(action)}&target=${encodeURIComponent(target)}`);
    const tbody = document.getElementById("audit-tbody");
    tbody.textContent = "";
    for (const e of d.entries || []) {
      const tr = document.createElement("tr");
      for (const txt of [String(e.id), fmtTime(e.created_at), e.actor_name, e.action, `${e.target_type}:${e.target_name}`, JSON.stringify(e.details)]) {
        const td = document.createElement("td");
        td.textContent = txt;
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
  }
  document.getElementById("audit-filter-btn").addEventListener("click", loadAudit);
  document.getElementById("audit-verify-btn").addEventListener("click", async () => {
    const res = await apiJson("/api/admin/audit/verify");
    const el = document.getElementById("audit-verify-result");
    el.hidden = false;
    el.style.color = res.ok ? "var(--online)" : "var(--danger)";
    el.textContent = res.ok ? `OK — ${res.count} audit entries verified.` : `BROKEN LINK at #${res.broken_id}: ${res.reason}`;
  });

  // --- Health ---
  async function loadHealth() {
    const h = await apiJson("/api/admin/health/details");
    const wrap = document.getElementById("health-cards");
    wrap.textContent = "";
    const items = [
      ["STATUS", h.status.toUpperCase()],
      ["DATABASE", `${h.db_backend} (${h.db_latency_ms} ms)`],
      ["UPTIME", `${h.uptime_sec} s`],
      ["THREADS", h.threads],
      ["TCP SERVER", h.tcp_enabled ? `ON (:${h.tcp_port})` : "OFF"],
      ["MIGRATION", `v${h.last_migration}`],
    ];
    for (const [k, v] of items) {
      const c = document.createElement("div");
      c.className = "stat-card";
      const l = document.createElement("span");
      l.className = "tile-label";
      l.textContent = k;
      const val = document.createElement("span");
      val.className = "stat-val";
      val.textContent = String(v);
      c.appendChild(l);
      c.appendChild(val);
      wrap.appendChild(c);
    }
  }

  async function init() {
    try {
      const me = await apiJson("/api/me");
      if (!["moderator", "admin", "owner"].includes(me.role)) {
        authMsg.hidden = true;
        authError.textContent = "Admin privileges required.";
        authError.hidden = false;
        return;
      }
      myUser = me;
      meNameEl.textContent = `${me.display_name} (@${me.username})`;
      roleChipEl.textContent = me.role.toUpperCase();
      navSettingsBtn.hidden = me.role !== "owner";
      authScreen.hidden = true;
      adminDash.hidden = false;
      loadOverview();
    } catch {
      authMsg.hidden = true;
      authError.textContent = "Please log in as an admin first.";
      authError.hidden = false;
    }
  }

  init();
})();
