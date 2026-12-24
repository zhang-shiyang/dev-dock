(() => {
  const ICONS = ["🚀", "🎓", "⚡", "🧠", "🛠️", "🌐", "🤖", "🐳", "📊", "🔥", "📦", "🧩", "🎮", "🔬", "📡", "💎"];
  const COLORS = ["#6366f1", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#ec4899", "#8b5cf6", "#14b8a6"];

  const invoke = (cmd, args = {}) => window.__TAURI__.core.invoke(cmd, args);

  const state = {
    projects: [],
    selectedCategory: "全部",
    searchQuery: "",
    activeLogProjectId: null,
    logTimer: null,
    busyMap: {}, // projectId -> "starting" | "stopping"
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

  // ---------- Load & Render Projects ----------

  async function loadProjects() {
    try {
      state.projects = (await invoke("list_projects")) || [];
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
      const isReady = rt.ready !== false;
      const busyMode = state.busyMap[p.id] || null;
      const isBusy = Boolean(busyMode);

      const card = document.createElement("div");
      card.className = "project-card" + (isRunning ? " running" : "");

      let statusText = "○ 已停止 · 点击图标一键启动";
      if (busyMode === "stopping") {
        statusText = "⏳ 正在停止...";
      } else if (busyMode === "starting") {
        statusText = "⏳ 正在启动...";
      } else if (isRunning && !isReady) {
        statusText = `⏳ 正在初始化端口... (PID ${rt.pid || ""})`;
      } else if (isRunning) {
        statusText = rt.pid ? `● 运行中 · PID ${rt.pid}` : "● 运行中 (外部启动)";
      }

      const primaryBtnHtml =
        busyMode === "starting"
          ? `<button class="btn-launch" disabled>⏳ 启动中...</button>`
          : busyMode === "stopping"
            ? `<button class="btn-stop" disabled>⏳ 停止中...</button>`
            : isRunning
              ? `<button class="btn-stop" data-act="stop">⏹ 停止</button>`
              : `<button class="btn-launch" data-act="start">▶ 启动</button>`;

      card.innerHTML = `
        <div class="card-main" title="${isBusy ? "操作进行中，请稍候..." : isRunning && p.url ? "点击打开项目网页" : "点击一键启动"}">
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
            ${primaryBtnHtml}
            ${isRunning && isReady && !isBusy && p.url ? `<button class="btn-launch" data-act="open-url">🌐 打开</button>` : ""}
          </div>
          <div class="action-right">
            <button class="btn-icon" data-act="logs" title="查看实时日志">📄</button>
            <button class="btn-icon" data-act="folder" title="打开项目目录">📂</button>
            <button class="btn-icon" data-act="edit" title="编辑配置">✏️</button>
            <button class="btn-icon danger" data-act="delete" title="删除项目">🗑️</button>
          </div>
        </div>
      `;

      card.querySelector(".card-main").addEventListener("click", () => {
        if (state.busyMap[p.id] || (isRunning && !isReady)) {
          showToast(`${p.name} 正在处理中，请稍候...`, 1600);
          return;
        }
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
        if (state.busyMap[project.id]) return;
        state.busyMap[project.id] = "starting";
        renderProjects();
        showToast(`正在启动 ${project.name}...`, 1800);
        try {
          const res = await invoke("start_project", { id: project.id });
          showToast(res === "already_running" ? `${project.name} 已在运行` : `${project.name} 启动成功！`);
        } finally {
          delete state.busyMap[project.id];
          await loadProjects();
        }
      } else if (act === "stop") {
        if (state.busyMap[project.id]) return;
        state.busyMap[project.id] = "stopping";
        renderProjects();
        try {
          await invoke("stop_project", { id: project.id });
          showToast(`已停止 ${project.name}`);
        } finally {
          delete state.busyMap[project.id];
          await loadProjects();
        }
      } else if (act === "open-url") {
        await invoke("open_project_url", { id: project.id });
      } else if (act === "folder") {
        await invoke("open_project_folder", { id: project.id });
      } else if (act === "logs") {
        openLogs(project);
      } else if (act === "edit") {
        openModal(project);
      } else if (act === "delete") {
        if (!confirm(`确定从 DevDock 移除「${project.name}」吗？（不会删除硬盘上的代码文件）`)) return;
        await invoke("delete_project", { id: project.id });
        showToast(`已移除 ${project.name}`);
        await loadProjects();
      }
    } catch (err) {
      showToast(`⚠️ ${err}`, 3200);
    }
  }

  // ---------- Logs Drawer ----------

  async function fetchLogs() {
    if (!state.activeLogProjectId) return;
    try {
      const lines = (await invoke("get_project_logs", { id: state.activeLogProjectId })) || [];
      const el = $("log-content");
      el.textContent = lines.length ? lines.join("\n") : "暂无日志输出（仅展示由 DevDock 启动的进程日志）";
      el.scrollTop = el.scrollHeight;
    } catch {
      // ignore
    }
  }

  function openLogs(project) {
    state.activeLogProjectId = project.id;
    $("log-project-name").textContent = project.name;
    $("log-drawer").classList.remove("hidden");
    fetchLogs();
    clearInterval(state.logTimer);
    state.logTimer = setInterval(fetchLogs, 1200);
  }

  function closeLogs() {
    state.activeLogProjectId = null;
    $("log-drawer").classList.add("hidden");
    clearInterval(state.logTimer);
  }

  // ---------- Modal ----------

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
    const btn = $("btn-stop-all");
    btn.disabled = true;
    btn.textContent = "⏳ 正在全部停止...";
    state.projects.forEach((p) => {
      if (p.runtime && p.runtime.running) state.busyMap[p.id] = "stopping";
    });
    renderProjects();
    try {
      const count = await invoke("stop_all_projects");
      showToast(`已停止 ${count || 0} 个运行中的项目`);
    } finally {
      state.busyMap = {};
      btn.disabled = false;
      btn.textContent = "⏹ 全部停止";
      await loadProjects();
    }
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
    const body = {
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

    try {
      if (id) {
        await invoke("update_project", { id, body });
        showToast("项目配置已更新");
      } else {
        await invoke("create_project", { body });
        showToast("项目已添加到启动台！");
      }
      closeModal();
      await loadProjects();
    } catch (err) {
      showToast(`⚠️ 保存失败：${err}`);
    }
  });

  // Boot + status sync
  initPickers();
  loadProjects();
  setInterval(loadProjects, 2500);
})();
