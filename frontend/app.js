(() => {
  const ICONS = ["🚀", "🎓", "⚡", "🧠", "🛠️", "🌐", "🤖", "🐳", "📊", "🔥", "📦", "🧩", "🎮", "🔬", "📡", "💎"];
  const COLORS = ["#6366f1", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#ec4899", "#8b5cf6", "#14b8a6"];

  const state = {
    projects: [],
    selectedCategory: "全部",
    searchQuery: "",
    activeLogProjectId: null,
    logTimer: null,
  };

  const $ = (id) => document.getElementById(id);

  function showToast(msg, ms = 2400) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.add("hidden"), ms);
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // ---------- Render Pickers ----------

  function initPickers() {
    const iconBox = $("icon-picker");
    iconBox.innerHTML = "";
    ICONS.forEach((ic) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "icon-opt";
      b.textContent = ic;
      b.dataset.icon = ic;
      b.addEventListener("click", () => selectIcon(ic));
      iconBox.appendChild(b);
    });

    const colorBox = $("color-picker");
    colorBox.innerHTML = "";
    COLORS.forEach((c) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "color-opt";
      b.style.background = c;
      b.dataset.color = c;
      b.addEventListener("click", () => selectColor(c));
      colorBox.appendChild(b);
    });
  }

  function selectIcon(ic) {
    $("field-icon").value = ic;
    document.querySelectorAll(".icon-opt").forEach((b) => {
      b.classList.toggle("active", b.dataset.icon === ic);
    });
  }

  function selectColor(c) {
    $("field-color").value = c;
    document.querySelectorAll(".color-opt").forEach((b) => {
      b.classList.toggle("active", b.dataset.color === c);
    });
  }

  // ---------- Fetch & Render Projects ----------

  async function loadProjects() {
    try {
      const resp = await fetch("/api/projects");
      const data = await resp.json();
      state.projects = data.projects || [];
      renderProjects();
    } catch (err) {
      console.error(err);
    }
  }

  function renderProjects() {
    const runningCount = state.projects.filter((p) => p.runtime && p.runtime.running).length;
    const pill = $("running-pill");
    pill.classList.toggle("active", runningCount > 0);
    $("running-count-text").textContent = `${runningCount} 运行中`;

    const q = state.searchQuery.trim().toLowerCase();
    const filtered = state.projects.filter((p) => {
      const catOk = state.selectedCategory === "全部" || p.category === state.selectedCategory;
      const qOk =
        !q ||
        p.name.toLowerCase().includes(q) ||
        (p.description || "").toLowerCase().includes(q) ||
        (p.command || "").toLowerCase().includes(q);
      return catOk && qOk;
    });

    const grid = $("projects-grid");
    if (filtered.length === 0) {
      grid.innerHTML = `
        <div class="empty-state">
          <div style="font-size:36px;margin-bottom:8px;">🚀</div>
          <div>${state.projects.length === 0 ? "还没有添加项目，点击右上角「＋ 添加项目」开始吧" : "当前筛选条件下没有匹配的项目"}</div>
        </div>
      `;
      return;
    }

    grid.innerHTML = "";
    for (const p of filtered) {
      const rt = p.runtime || {};
      const isRunning = Boolean(rt.running);
      const card = document.createElement("div");
      card.className = "project-card" + (isRunning ? " running" : "");

      const isReady = rt.ready !== false;
      const statusText = isRunning
        ? !isReady
          ? `⏳ 正在初始化端口... (PID ${rt.pid || ""})`
          : rt.pid
            ? `● 运行中 · PID ${rt.pid}`
            : "● 运行中 (外部启动)"
        : "○ 已停止 · 点击图标一键启动";

      card.innerHTML = `
        <div class="card-main" title="${isRunning && p.url ? "点击打开项目网页" : "点击一键启动"}">
          <div class="app-icon-box" style="background: linear-gradient(135deg, ${escapeHtml(p.color)}, #1e1b4b);">
            <span>${escapeHtml(p.icon || "🚀")}</span>
            <span class="status-ring"></span>
          </div>
          <div class="card-info">
            <div class="card-title-row">
              <div class="card-title">${escapeHtml(p.name)}</div>
              <span class="card-cat">${escapeHtml(p.category)}</span>
            </div>
            <div class="card-desc">${escapeHtml(p.description || p.command)}</div>
            <div class="card-status-line">${statusText}</div>
          </div>
        </div>

        <div class="card-actions">
          <div class="action-left">
            ${
              isRunning
                ? `<button class="btn-stop" data-act="stop">⏹ 停止</button>`
                : `<button class="btn-launch" data-act="start">▶ 启动</button>`
            }
            ${isRunning && p.url ? `<button class="btn-launch" data-act="open-url">🌐 打开</button>` : ""}
          </div>
          <div class="action-right">
            <button class="btn-icon" data-act="logs" title="查看实时日志">📄</button>
            <button class="btn-icon" data-act="folder" title="打开项目目录">📂</button>
            <button class="btn-icon" data-act="edit" title="编辑配置">✏️</button>
            <button class="btn-icon danger" data-act="delete" title="删除项目">🗑️</button>
          </div>
        </div>
      `;

      // Clicking icon/card body: start if stopped, or open URL if running
      card.querySelector(".card-main").addEventListener("click", () => {
        if (isRunning && p.url) {
          triggerAction(p, "open-url");
        } else if (!isRunning) {
          triggerAction(p, "start");
        } else {
          openLogs(p);
        }
      });

      card.querySelectorAll("[data-act]").forEach((btn) => {
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          triggerAction(p, btn.dataset.act);
        });
      });

      grid.appendChild(card);
    }
  }

  async function triggerAction(project, act) {
    try {
      if (act === "start") {
        showToast(`正在启动 ${project.name}...`);
        const resp = await fetch(`/api/projects/${project.id}/start`, { method: "POST" });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.detail || "启动失败");
        showToast(data.status === "already_running" ? `${project.name} 已在运行` : `${project.name} 启动成功！`);
        await loadProjects();
      } else if (act === "stop") {
        const resp = await fetch(`/api/projects/${project.id}/stop`, { method: "POST" });
        if (!resp.ok) throw new Error("停止失败");
        showToast(`已停止 ${project.name}`);
        await loadProjects();
      } else if (act === "open-url") {
        await fetch(`/api/projects/${project.id}/open-url`, { method: "POST" });
      } else if (act === "folder") {
        const resp = await fetch(`/api/projects/${project.id}/open-folder`, { method: "POST" });
        if (!resp.ok) {
          const data = await resp.json();
          throw new Error(data.detail || "无法打开目录");
        }
      } else if (act === "logs") {
        openLogs(project);
      } else if (act === "edit") {
        openModal(project);
      } else if (act === "delete") {
        if (!confirm(`确定从 DevDock 移除「${project.name}」吗？（不会删除硬盘上的代码文件）`)) return;
        await fetch(`/api/projects/${project.id}`, { method: "DELETE" });
        showToast(`已移除 ${project.name}`);
        await loadProjects();
      }
    } catch (err) {
      showToast(`⚠️ ${err.message}`, 3200);
    }
  }

  // ---------- Logs Drawer ----------

  async function fetchLogs() {
    if (!state.activeLogProjectId) return;
    try {
      const resp = await fetch(`/api/projects/${state.activeLogProjectId}/logs`);
      if (!resp.ok) return;
      const data = await resp.json();
      const el = $("log-content");
      const lines = data.logs || [];
      el.textContent = lines.length ? lines.join("\n") : "暂无日志输出（仅展示由 DevDock 启动的进程日志）";
      el.scrollTop = el.scrollHeight;
    } catch {
      // ignore polling hiccup
    }
  }

  function openLogs(project) {
    state.activeLogProjectId = project.id;
    $("log-project-name").textContent = project.name;
    $("log-drawer").classList.remove("hidden");
    fetchLogs();
    clearInterval(state.logTimer);
    state.logTimer = setInterval(fetchLogs, 1500);
  }

  function closeLogs() {
    state.activeLogProjectId = null;
    $("log-drawer").classList.add("hidden");
    clearInterval(state.logTimer);
  }

  // ---------- Add / Edit Modal ----------

  function openModal(project = null) {
    $("modal-title").textContent = project ? `编辑项目：${project.name}` : "添加新项目";
    $("field-id").value = project ? project.id : "";
    $("field-name").value = project ? project.name : "";
    $("field-category").value = project ? project.category : "Web 服务";
    $("field-desc").value = project ? project.description : "";
    $("field-dir").value = project ? project.working_dir : "";
    $("field-cmd").value = project ? project.command : "";
    $("field-url").value = project ? project.url : "";
    $("field-auto-open").checked = project ? Boolean(project.auto_open) : true;
    selectIcon(project ? project.icon : "🚀");
    selectColor(project ? project.color : "#6366f1");
    $("project-modal").classList.remove("hidden");
  }

  function closeModal() {
    $("project-modal").classList.add("hidden");
  }

  // ---------- Bind Events ----------

  $("btn-add-project").addEventListener("click", () => openModal(null));
  $("btn-close-modal").addEventListener("click", closeModal);
  $("btn-cancel-modal").addEventListener("click", closeModal);
  $("btn-close-logs").addEventListener("click", closeLogs);
  $("btn-refresh-logs").addEventListener("click", fetchLogs);

  $("btn-stop-all").addEventListener("click", async () => {
    const resp = await fetch("/api/stop-all", { method: "POST" });
    const data = await resp.json();
    showToast(`已停止 ${data.stopped_count || 0} 个运行中的项目`);
    await loadProjects();
  });

  $("search-input").addEventListener("input", (e) => {
    state.searchQuery = e.target.value;
    renderProjects();
  });

  document.querySelectorAll(".cat-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".cat-pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.selectedCategory = btn.dataset.cat;
      renderProjects();
    });
  });

  $("project-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = $("field-id").value;
    const payload = {
      name: $("field-name").value.trim(),
      category: $("field-category").value,
      description: $("field-desc").value.trim(),
      icon: $("field-icon").value,
      color: $("field-color").value,
      working_dir: $("field-dir").value.trim(),
      command: $("field-cmd").value.trim(),
      url: $("field-url").value.trim(),
      auto_open: $("field-auto-open").checked,
    };

    const url = id ? `/api/projects/${id}` : "/api/projects";
    const method = id ? "PUT" : "POST";
    const resp = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (resp.ok) {
      closeModal();
      showToast(id ? "项目配置已更新" : "项目已添加到启动台！");
      await loadProjects();
    } else {
      showToast("保存失败，请检查输入");
    }
  });

  // Boot + periodic status sync
  initPickers();
  loadProjects();
  setInterval(loadProjects, 3500);
})();
