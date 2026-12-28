/* LittleQ web console — vanilla JS, no external dependencies. */
(() => {
  "use strict";

  const STATE_INFO = {
    idle: { label: "空闲", hint: "等待你的消息" },
    listening: { label: "聆听中", hint: "正在听你说话" },
    thinking: { label: "思考中", hint: "正在组织回应" },
    speaking: { label: "说话中", hint: "正在输出回复" },
    working: { label: "工作中", hint: "正在调用工具" },
  };

  const MOOD_LABELS = {
    calm: "平静",
    happy: "开心",
    curious: "好奇",
    focused: "专注",
    concerned: "担忧",
  };

  const PERMISSIONS = {
    safe: { text: "safe · 安全", cls: "perm-safe" },
    confirm: { text: "confirm · 需确认", cls: "perm-confirm" },
    dangerous: { text: "dangerous · 危险", cls: "perm-danger" },
  };

  const CONN_LABELS = {
    disconnected: "未连接",
    connecting: "连接中",
    connected: "已连接",
  };

  const THINKING_TEXT = {
    idle: "小Q 正在准备…",
    listening: "小Q 正在聆听…",
    thinking: "小Q 正在思考…",
    speaking: "小Q 正在回应…",
    working: "小Q 正在处理任务…",
  };

  const AGENT_ORDER = ["manager", "emotion", "identity", "safety", "plan", "developer", "memory"];

  const AGENT_ROLES = {
    manager: { name: "总指挥", tag: "Manager" },
    emotion: { name: "情感分析", tag: "Emotion" },
    identity: { name: "身份认知", tag: "Identity" },
    safety: { name: "安全审查", tag: "Safety" },
    plan: { name: "任务规划", tag: "Plan" },
    developer: { name: "软件开发", tag: "Developer" },
    memory: { name: "记忆管理", tag: "Memory" },
  };

  const AGENT_STATUS = {
    idle: { label: "空闲", icon: "tpl-icon-ended" },
    working: { label: "工作中", icon: "tpl-icon-pending" },
    done: { label: "完成", icon: "tpl-icon-ok" },
    fail: { label: "失败", icon: "tpl-icon-fail" },
  };

  const TOOL_AGENT = {
    analyze_emotion: "emotion",
    consult_identity: "identity",
    safety_review: "safety",
    create_plan: "plan",
    delegate_developer: "developer",
    list_directory: "developer",
    read_file: "developer",
    write_file: "developer",
    run_command: "developer",
    recall_memory: "memory",
    manage_memory: "memory",
  };

  const CHROME_DEVTOOLS_TOOLS = new Set([
    "click",
    "close_page",
    "drag",
    "emulate",
    "evaluate_script",
    "fill",
    "fill_form",
    "get_console_message",
    "get_css_styles",
    "get_devtools_comments",
    "get_network_request",
    "handle_dialog",
    "hover",
    "lighthouse_audit",
    "list_console_messages",
    "list_network_requests",
    "list_pages",
    "navigate_page",
    "new_page",
    "performance_analyze_custom_track",
    "performance_analyze_insight",
    "performance_start_trace",
    "performance_stop_trace",
    "press_key",
    "resize_page",
    "resolve_devtools_comment",
    "reveal_in_devtools",
    "screencast_start",
    "screencast_stop",
    "select_page",
    "set_logpoints",
    "take_heapsnapshot",
    "take_screenshot",
    "take_snapshot",
    "type_text",
    "upload_file",
    "wait_for",
  ]);

  const TOKEN_KEY = "littleq.token";
  const MAX_OUTPUT_CHARS = 480;
  const MAX_ANNOUNCE_CHARS = 500;
  const HEARTBEAT_MS = 25000;
  const CONNECT_TIMEOUT_MS = 10000;

  const MEMORY_LIMITS = { surfaceContent: 120, deepTitle: 80, deepContent: 20000 };
  const MEMORY_FIELD_LABELS = {
    layer: "层级",
    title: "标题",
    content: "内容",
    importance: "重要度",
    deep_ids: "关联深层记忆",
  };
  const MEMORY_FIELD_IDS = {
    layer: "memory-layer-choice",
    title: "memory-title",
    content: "memory-content",
    importance: "memory-importance",
    deep_ids: "memory-deep-links",
  };
  const MEMORY_SEARCH_DEBOUNCE_MS = 250;
  const MEMORY_REFRESH_DEBOUNCE_MS = 350;
  const MEMORY_STATUS_RESET_MS = 2600;

  const $ = (id) => document.getElementById(id);
  const els = {
    app: $("app"),
    connBadge: $("conn-badge"),
    connBadgeText: $("conn-badge-text"),
    connectBtn: $("connect-btn"),
    settingsToggle: $("settings-toggle"),
    settingsPanel: $("conn-settings"),
    tokenInput: $("token-input"),
    tokenToggle: $("token-toggle"),
    wsUrl: $("ws-url"),
    connNotice: $("conn-notice"),
    connNoticeText: $("conn-notice-text"),
    vitalState: $("vital-state"),
    vitalEmotion: $("vital-emotion"),
    stateLabel: $("state-label"),
    stateHint: $("state-hint"),
    moodLabel: $("mood-label"),
    energyValue: $("energy-value"),
    energyMeter: $("energy-meter"),
    energyFill: $("energy-fill"),
    affinityValue: $("affinity-value"),
    affinityMeter: $("affinity-meter"),
    affinityFill: $("affinity-fill"),
    agentGrid: $("agent-grid"),
    agentLive: $("agent-live"),
    relayStatus: $("relay-status"),
    activityPanel: $("activity-panel"),
    activityToggle: $("activity-toggle"),
    activityClose: $("activity-close"),
    drawerBackdrop: $("drawer-backdrop"),
    sessionLabel: $("session-label"),
    turnStatus: $("turn-status"),
    chatLog: $("chat-log"),
    chatEmpty: $("chat-empty"),
    messages: $("messages"),
    composer: $("composer"),
    messageInput: $("message-input"),
    composerHint: $("composer-hint"),
    cancelBtn: $("cancel-btn"),
    sendBtn: $("send-btn"),
    activityList: $("activity-list"),
    activityEmpty: $("activity-empty"),
    activityCount: $("activity-count"),
    confirmDialog: $("confirm-dialog"),
    confirmTool: $("confirm-tool"),
    confirmAgentField: $("confirm-agent-field"),
    confirmAgent: $("confirm-agent"),
    confirmPermission: $("confirm-permission"),
    confirmDesc: $("confirm-desc"),
    confirmArguments: $("confirm-arguments"),
    confirmReject: $("confirm-reject"),
    confirmApprove: $("confirm-approve"),
    confirmCancelTurn: $("confirm-cancel-turn"),
    announcer: $("sr-announcer"),
    chatWorkspace: $("chat-workspace"),
    modeNavButtons: Array.from(document.querySelectorAll(".mode-nav-btn")),
    viewTabButtons: Array.from(document.querySelectorAll(".view-tab")),
    memoryWorkspace: $("memory-workspace"),
    memoryCounts: $("memory-counts"),
    memoryNew: $("memory-new"),
    memoryRefresh: $("memory-refresh"),
    memorySearch: $("memory-search"),
    memorySearchClear: $("memory-search-clear"),
    memoryFilterBtns: Array.from(document.querySelectorAll(".memory-filter-btn")),
    memoryFilterAllCount: $("memory-filter-all-count"),
    memoryFilterSurfaceCount: $("memory-filter-surface-count"),
    memoryFilterDeepCount: $("memory-filter-deep-count"),
    memoryListArea: $("memory-list-area"),
    memoryListLive: $("memory-list-live"),
    memoryListSkeleton: $("memory-list-skeleton"),
    memoryList: $("memory-list"),
    memoryListState: $("memory-list-state"),
    memoryListTitle: $("memory-list-title"),
    memoryStateTitle: $("memory-state-title"),
    memoryStateText: $("memory-state-text"),
    memoryStateActions: $("memory-state-actions"),
    memoryLimitHint: $("memory-limit-hint"),
    memoryBack: $("memory-back"),
    memoryDetailTitle: $("memory-detail-title"),
    memoryDetailSub: $("memory-detail-sub"),
    memoryDirty: $("memory-dirty"),
    memorySaveStatus: $("memory-save-status"),
    memoryDetailEmpty: $("memory-detail-empty"),
    memoryDetailBody: $("memory-detail-body"),
    memoryDetailAuth: $("memory-detail-auth"),
    memoryDetailAuthTitle: $("memory-detail-auth-title"),
    memoryDetailAuthText: $("memory-detail-auth-text"),
    memoryDetailAuthNote: $("memory-detail-auth-note"),
    memoryDetailAuthActions: $("memory-detail-auth-actions"),
    memoryForm: $("memory-form"),
    memoryFields: $("memory-fields"),
    memoryErrorSummary: $("memory-error-summary"),
    memoryErrorList: $("memory-error-list"),
    memoryFormError: $("memory-form-error"),
    memoryLayerChoice: $("memory-layer-choice"),
    memoryLayerRadios: Array.from(document.querySelectorAll('input[name="memory-layer"]')),
    memoryLayerReadonly: $("memory-layer-readonly"),
    memoryLayerBadge: $("memory-layer-badge"),
    memoryTitleField: $("memory-title-field"),
    memoryTitle: $("memory-title"),
    memoryTitleError: $("memory-title-error"),
    memoryContent: $("memory-content"),
    memoryContentLabel: $("memory-content-label"),
    memoryContentCount: $("memory-content-count"),
    memoryContentHelp: $("memory-content-help"),
    memoryContentError: $("memory-content-error"),
    memoryImportance: $("memory-importance"),
    memoryDeepLinksField: $("memory-deep-links-field"),
    memoryDeepLinks: $("memory-deep-links"),
    memoryDeepLinksEmpty: $("memory-deep-links-empty"),
    memoryDeepLinksRetry: $("memory-deep-links-retry"),
    memorySurfaceLinksField: $("memory-surface-links-field"),
    memorySurfaceLinks: $("memory-surface-links"),
    memorySurfaceLinksEmpty: $("memory-surface-links-empty"),
    memoryMeta: $("memory-meta"),
    memoryMetaId: $("memory-meta-id"),
    memoryMetaCreated: $("memory-meta-created"),
    memoryMetaUpdated: $("memory-meta-updated"),
    memoryDelete: $("memory-delete"),
    memoryReset: $("memory-reset"),
    memorySave: $("memory-save"),
    memoryDialog: $("memory-dialog"),
    memoryDialogTitle: $("memory-dialog-title"),
    memoryDialogDesc: $("memory-dialog-desc"),
    memoryDialogCancel: $("memory-dialog-cancel"),
    memoryDialogConfirm: $("memory-dialog-confirm"),
  };

  const query = new URLSearchParams(window.location.search);
  const sessionId = makeSessionId();

  let ws = null;
  let connStatus = "disconnected";
  let wasReady = false;
  let manualClose = false;
  let connectErrored = false;
  let pingTimer = null;
  let connectTimer = null;

  let busy = false;
  let cancelPending = false;
  let streamMsg = null;
  let thinkingRow = null;
  let activeTurn = 0;
  let savedChatScroll = null;

  const activityEntries = new Map();
  const allActivityEntries = new Set();
  let activityTotal = 0;

  const agentStates = {};
  for (const id of AGENT_ORDER) {
    agentStates[id] = { pending: new Set(), lastResult: null };
  }
  const agentEls = {};
  const agentCallOwners = new Map();

  let confirmQueue = [];
  let activeConfirm = null;
  let dialogOpener = null;

  let announceTimer = null;
  const flashTimers = new WeakMap();

  let memoryDialogState = null;
  const memory = {
    items: [],
    total: 0,
    counts: { surface: 0, deep: 0 },
    loaded: false,
    loading: false,
    status: "idle",
    error: "",
    layer: "",
    query: "",
    deepItems: [],
    deepStatus: "idle",
    cache: new Map(),
    selectedId: null,
    selected: null,
    creating: false,
    draft: defaultMemoryDraft(),
    baseline: draftSnapshot(defaultMemoryDraft()),
    mobilePane: "list",
    saving: false,
    deleting: false,
    fieldErrors: {},
    formError: "",
    listAbort: null,
    deepAbort: null,
    searchTimer: null,
    refreshTimer: null,
    saveStatusTimer: null,
    resetListScroll: false,
    detailMode: "empty",
    linkedLoadingId: null,
    returnView: "chat",
  };

  /* Helpers --------------------------------------------------------------- */

  function makeSessionId() {
    try {
      if (window.crypto && typeof window.crypto.randomUUID === "function") {
        return "web-" + window.crypto.randomUUID().slice(0, 8);
      }
      if (window.crypto && typeof window.crypto.getRandomValues === "function") {
        const buf = new Uint8Array(4);
        window.crypto.getRandomValues(buf);
        return (
          "web-" +
          Array.from(buf, (b) => b.toString(16).padStart(2, "0")).join("")
        );
      }
    } catch {
      /* fall through */
    }
    return "web-" + Math.random().toString(36).slice(2, 10);
  }

  function pad2(n) {
    return String(n).padStart(2, "0");
  }

  function formatTime(date) {
    const d = date instanceof Date ? date : new Date();
    return `${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`;
  }

  function normalizeId(value) {
    if (typeof value === "string") return value;
    if (typeof value === "number" && Number.isFinite(value)) return String(value);
    return "";
  }

  function formatJson(value) {
    if (value === undefined) return "{}";
    try {
      const text = JSON.stringify(value, null, 2);
      return text === undefined ? String(value) : text;
    } catch {
      return String(value);
    }
  }

  function formatOutput(value) {
    if (typeof value === "string") return value;
    return formatJson(value);
  }

  function truncateForAnnounce(text) {
    const clean = text.replace(/\s+/g, " ").trim();
    if (clean.length <= MAX_ANNOUNCE_CHARS) return clean;
    return clean.slice(0, MAX_ANNOUNCE_CHARS) + "……内容较长，可在对话中查看全文。";
  }

  function announce(message) {
    if (!els.announcer) return;
    window.clearTimeout(announceTimer);
    els.announcer.textContent = "";
    announceTimer = window.setTimeout(() => {
      els.announcer.textContent = message;
    }, 30);
  }

  function readStoredToken() {
    try {
      return window.sessionStorage.getItem(TOKEN_KEY) || "";
    } catch {
      return "";
    }
  }

  function writeStoredToken(value) {
    try {
      if (value) window.sessionStorage.setItem(TOKEN_KEY, value);
      else window.sessionStorage.removeItem(TOKEN_KEY);
    } catch {
      /* storage unavailable — token still works for this connection */
    }
  }

  function stripTokenFromUrl() {
    try {
      const url = new URL(window.location.href);
      if (!url.searchParams.has("token")) return;
      url.searchParams.delete("token");
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    } catch {
      /* history API unavailable — keep current address */
    }
  }

  function iconFromTemplate(templateId) {
    const tpl = document.getElementById(templateId);
    if (!tpl) return document.createElement("span");
    return tpl.content.firstElementChild.cloneNode(true);
  }

  function replaceIcon(slot, templateId) {
    slot.replaceChildren(iconFromTemplate(templateId));
  }

  /* Agent team ------------------------------------------------------------ */

  function agentForTool(toolName) {
    const name = typeof toolName === "string" ? toolName.trim() : "";
    if (!name) return "manager";
    if (Object.prototype.hasOwnProperty.call(TOOL_AGENT, name)) {
      return TOOL_AGENT[name];
    }
    if (CHROME_DEVTOOLS_TOOLS.has(name)) return "developer";
    if (/chrome|devtools/i.test(name)) {
      const suffix = name.split(/__|[:/]/).pop();
      if (suffix && CHROME_DEVTOOLS_TOOLS.has(suffix)) return "developer";
    }
    return "manager";
  }

  function agentCallKey(callId, turn = activeTurn) {
    return `${turn}:${callId}`;
  }

  function renderAgent(id) {
    const refs = agentEls[id];
    const agent = agentStates[id];
    if (!refs || !agent) return;
    const status =
      agent.pending.size > 0 ? "working" : agent.lastResult || "idle";
    const info = AGENT_STATUS[status] || AGENT_STATUS.idle;
    if (refs.status === status) return;
    const previousStatus = refs.status;
    refs.status = status;
    refs.root.dataset.status = status;
    refs.textEl.textContent = info.label;
    replaceIcon(refs.iconSlot, info.icon);
    if (
      els.agentLive &&
      (status !== "idle" || (previousStatus && previousStatus !== "idle"))
    ) {
      const message =
        status === "idle"
          ? "Agent 团队已空闲"
          : `${AGENT_ROLES[id].tag} ${info.label}`;
      if (els.agentLive.textContent !== message) {
        els.agentLive.textContent = message;
      }
    }
    updateRelayStatus();
  }

  function updateRelayStatus() {
    if (!els.relayStatus) return;
    const working = AGENT_ORDER.filter(
      (id) => agentStates[id] && agentStates[id].pending.size > 0
    );
    let nextText = busy ? "Manager 正在思考" : "Manager 待命";
    if (working.length > 0) {
      const names = working.slice(0, 2).map((id) => AGENT_ROLES[id].tag).join(" · ");
      const suffix = working.length > 2 ? ` +${working.length - 2}` : "";
      nextText = `接力中 · ${names}${suffix}`;
    }
    if (els.relayStatus.textContent !== nextText) {
      els.relayStatus.textContent = nextText;
    }
    els.relayStatus.classList.toggle("is-active", working.length > 0 || busy);
  }

  function initAgentTeam() {
    if (!els.agentGrid) return;
    for (const cell of els.agentGrid.querySelectorAll("[data-agent]")) {
      const id = cell.getAttribute("data-agent");
      if (!Object.prototype.hasOwnProperty.call(AGENT_ROLES, id)) continue;
      const iconSlot = cell.querySelector(".agent-status-icon");
      const textEl = cell.querySelector(".agent-status-text");
      if (!iconSlot || !textEl) continue;
      agentEls[id] = { root: cell, iconSlot, textEl, status: "" };
      renderAgent(id);
    }
  }

  function registerAgentPending(callId, turn, agentId) {
    if (!agentId || !agentStates[agentId]) return;
    const key = agentCallKey(callId, turn);
    const previous = agentCallOwners.get(key);
    if (previous && previous !== agentId && agentStates[previous]) {
      agentStates[previous].pending.delete(key);
      renderAgent(previous);
    }
    agentCallOwners.set(key, agentId);
    agentStates[agentId].pending.add(key);
    renderAgent(agentId);
  }

  function resolveAgentResult(callId, turn, ok, fallbackAgentId) {
    const key = agentCallKey(callId, turn);
    const agentId = agentCallOwners.get(key) || fallbackAgentId;
    if (!agentId || !agentStates[agentId]) return;
    const agent = agentStates[agentId];
    const wasPending = agent.pending.delete(key);
    agentCallOwners.delete(key);
    if (!wasPending && agent.pending.size > 0) return;
    agent.lastResult = ok ? "done" : "fail";
    renderAgent(agentId);
  }

  function settleAgentTurn({ clearResults = false } = {}) {
    for (const id of AGENT_ORDER) {
      const agent = agentStates[id];
      if (agent.pending.size > 0) {
        agent.pending.clear();
        agent.lastResult = null;
      }
      if (clearResults) agent.lastResult = null;
    }
    agentCallOwners.clear();
    for (const id of AGENT_ORDER) renderAgent(id);
  }

  /* URL and connection notice -------------------------------------------- */

  function baseWsUrl() {
    const override = query.get("ws");
    if (override) return override;
    const scheme = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${scheme}//${window.location.host}/ws`;
  }

  function buildWsUrl(tokenValue) {
    let url;
    try {
      url = new URL(baseWsUrl(), window.location.href);
    } catch {
      throw new Error("WebSocket 地址无效，请检查地址。");
    }
    if (url.protocol !== "ws:" && url.protocol !== "wss:") {
      throw new Error("WebSocket 地址需以 ws:// 或 wss:// 开头。");
    }
    if (tokenValue && !url.searchParams.has("token")) {
      url.searchParams.set("token", tokenValue);
    }
    return url;
  }

  function displayWsUrl() {
    try {
      const url = buildWsUrl("");
      url.searchParams.delete("token");
      return url.toString();
    } catch {
      return baseWsUrl();
    }
  }

  function showConnNotice(message) {
    els.connNoticeText.textContent = message;
    els.connNotice.hidden = false;
  }

  function hideConnNotice() {
    els.connNotice.hidden = true;
    els.connNoticeText.textContent = "";
    els.tokenInput.removeAttribute("aria-invalid");
  }

  function setSettingsOpen(open) {
    els.settingsToggle.setAttribute("aria-expanded", String(open));
    els.settingsPanel.hidden = !open;
  }

  function applyViewState() {
    const mode = els.app.dataset.mode === "memory" ? "memory" : "chat";
    const mobileView = els.app.dataset.mobileView || "chat";
    if (els.chatWorkspace) els.chatWorkspace.hidden = mode === "memory";
    if (els.memoryWorkspace) els.memoryWorkspace.hidden = mode !== "memory";
    els.modeNavButtons.forEach((btn) => {
      const active = (btn.dataset.mode || "chat") === mode;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
    els.viewTabButtons.forEach((btn) => {
      const active = btn.dataset.view === mobileView;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
  }

  function setMobileView(view, { focus = false } = {}) {
    const allowed = ["chat", "team", "activity", "memory"];
    const next = allowed.includes(view) ? view : "chat";
    const prev = els.app.dataset.mobileView || "chat";
    if (prev === "chat" && next !== "chat") {
      savedChatScroll = {
        top: els.chatLog.scrollTop,
        nearBottom: isChatNearBottom(),
      };
    }
    els.app.dataset.mobileView = next;
    els.app.dataset.mode = next === "memory" ? "memory" : "chat";
    if (next !== "memory") {
      memory.returnView = next;
      memory.linkedLoadingId = null;
    }
    applyViewState();
    if (next === "memory") {
      setActivityDrawerOpen(false);
      if (prev !== "memory" && isMobileLayout()) {
        memory.mobilePane = "list";
      }
      renderMemoryPane();
      onEnterMemoryMode();
    }
    if (next === "chat" && prev !== "chat" && savedChatScroll) {
      const saved = savedChatScroll;
      savedChatScroll = null;
      window.requestAnimationFrame(() => {
        if (saved.nearBottom) scrollChatToBottom();
        else els.chatLog.scrollTop = saved.top;
      });
    }
    if (focus && next === "chat" && els.messageInput) {
      window.requestAnimationFrame(() => els.messageInput.focus({ preventScroll: true }));
    }
    if (focus && next === "memory" && !isMobileLayout() && els.memorySearch) {
      window.requestAnimationFrame(() => els.memorySearch.focus({ preventScroll: true }));
    }
  }

  function setMode(mode, options = {}) {
    const next = mode === "memory" ? "memory" : "chat";
    const prev = els.app.dataset.mode === "memory" ? "memory" : "chat";
    if (prev === next) return;
    if (next === "memory") {
      const previousView = els.app.dataset.mobileView || "chat";
      if (previousView !== "memory") memory.returnView = previousView;
    }
    els.app.dataset.mode = next;
    els.app.dataset.mobileView =
      next === "chat" ? memory.returnView || "chat" : "memory";
    if (next !== "memory") memory.linkedLoadingId = null;
    applyViewState();
    if (next === "memory") {
      setActivityDrawerOpen(false);
      if (isMobileLayout()) memory.mobilePane = "list";
      renderMemoryPane();
      onEnterMemoryMode();
      return;
    }
    if (isMobileLayout() && savedChatScroll) {
      const saved = savedChatScroll;
      savedChatScroll = null;
      window.requestAnimationFrame(() => {
        if (saved.nearBottom) scrollChatToBottom();
        else els.chatLog.scrollTop = saved.top;
      });
    }
    if (options.focus && els.messageInput) {
      window.requestAnimationFrame(() => els.messageInput.focus({ preventScroll: true }));
    }
  }

  async function requestModeChange(mode) {
    const next = mode === "memory" ? "memory" : "chat";
    if ((els.app.dataset.mode === "memory" ? "memory" : "chat") === next) return;
    if (memory.saving || memory.deleting) {
      announce("请等待当前保存或删除完成");
      return;
    }
    if (next === "chat" && isMemoryDirty()) {
      const ok = await confirmDiscardMemoryEdits();
      if (!ok) return;
      discardMemoryDraft();
    }
    setMode(next, { focus: next === "chat" });
  }

  async function requestMobileView(view, options = {}) {
    const allowed = ["chat", "team", "activity", "memory"];
    const next = allowed.includes(view) ? view : "chat";
    if (memory.saving || memory.deleting) {
      announce("请等待当前保存或删除完成");
      return;
    }
    const leavingMemory =
      (els.app.dataset.mode === "memory" ? "memory" : "chat") === "memory" &&
      next !== "memory";
    if (leavingMemory && isMemoryDirty()) {
      const ok = await confirmDiscardMemoryEdits();
      if (!ok) return;
      discardMemoryDraft();
    }
    setMobileView(next, options);
  }

  function isTabletLayout() {
    return window.matchMedia("(min-width: 768px) and (max-width: 1279px)").matches;
  }

  function isMobileLayout() {
    return window.matchMedia("(max-width: 767px)").matches;
  }

  function setDrawerBackgroundInert(inert) {
    document.querySelectorAll(".topbar, #agent-team, .chat-panel").forEach((el) => {
      el.inert = inert;
    });
  }

  function setActivityDrawerOpen(open) {
    if (!els.activityPanel) return;
    const wasOpen = els.activityPanel.classList.contains("is-open");
    const next = Boolean(open && isTabletLayout());
    els.activityPanel.classList.toggle("is-open", next);
    if (els.drawerBackdrop) els.drawerBackdrop.hidden = !next;
    if (els.activityToggle) els.activityToggle.setAttribute("aria-expanded", String(next));
    if (next) {
      els.activityPanel.setAttribute("role", "dialog");
      els.activityPanel.setAttribute("aria-modal", "true");
    } else {
      els.activityPanel.removeAttribute("role");
      els.activityPanel.removeAttribute("aria-modal");
    }
    setDrawerBackgroundInert(next);
    if (next && !wasOpen) {
      if (els.activityClose) {
        window.requestAnimationFrame(() => els.activityClose.focus({ preventScroll: true }));
      }
    } else if (
      !next &&
      wasOpen &&
      els.activityToggle &&
      els.activityToggle.offsetParent !== null
    ) {
      els.activityToggle.focus({ preventScroll: true });
    }
  }

  function openSettingsAndFocus() {
    setSettingsOpen(true);
    els.tokenInput.focus();
  }

  function setTokenVisible(visible) {
    els.tokenInput.type = visible ? "text" : "password";
    els.tokenToggle.setAttribute("aria-pressed", String(visible));
    const label = visible ? "隐藏 token" : "显示 token";
    els.tokenToggle.setAttribute("aria-label", label);
    els.tokenToggle.title = label;
    const eye = els.tokenToggle.querySelector(".icon-eye");
    const eyeOff = els.tokenToggle.querySelector(".icon-eye-off");
    if (eye) eye.hidden = visible;
    if (eyeOff) eyeOff.hidden = !visible;
  }

  /* Connection lifecycle -------------------------------------------------- */

  function setConnStatus(status) {
    connStatus = status;
    els.app.dataset.conn = status;
    els.connBadge.dataset.status = status;
    els.connBadgeText.textContent = CONN_LABELS[status] || status;
    if (status === "connecting") {
      els.connectBtn.textContent = "取消连接";
      els.connectBtn.disabled = false;
    } else if (status === "connected") {
      els.connectBtn.textContent = "断开";
      els.connectBtn.disabled = false;
    } else {
      els.connectBtn.textContent = "连接";
      els.connectBtn.disabled = false;
    }
    updateComposer();
  }

  function connect() {
    if (connStatus === "connecting" || connStatus === "connected") return;

    const value = els.tokenInput.value.trim();
    writeStoredToken(value);

    let url;
    try {
      url = buildWsUrl(value);
    } catch (error) {
      showConnNotice(error.message);
      setSettingsOpen(true);
      return;
    }

    if (!url.searchParams.get("token")) {
      showConnNotice("请先填写访问 token，再连接后端。");
      els.tokenInput.setAttribute("aria-invalid", "true");
      openSettingsAndFocus();
      return;
    }

    hideConnNotice();
    manualClose = false;
    wasReady = false;
    connectErrored = false;
    setConnStatus("connecting");

    let socket;
    try {
      socket = new WebSocket(url.toString());
    } catch (error) {
      setConnStatus("disconnected");
      showConnNotice(
        "无法创建 WebSocket 连接：" +
          (error && error.message ? error.message : "未知错误")
      );
      return;
    }

    ws = socket;
    socket.addEventListener("message", (event) => {
      if (ws === socket) handleMessage(event);
    });
    socket.addEventListener("error", () => {
      if (ws === socket) connectErrored = true;
    });
    socket.addEventListener("close", (event) => {
      if (ws === socket) handleSocketClose(event);
    });

    window.clearTimeout(connectTimer);
    connectTimer = window.setTimeout(() => {
      connectTimer = null;
      if (ws === socket && connStatus === "connecting") {
        connectErrored = true;
        try {
          socket.close();
        } catch {
          handleSocketClose({ code: 1006, reason: "connect_timeout" });
        }
      }
    }, CONNECT_TIMEOUT_MS);
  }

  function disconnect() {
    if (!ws || (connStatus !== "connected" && connStatus !== "connecting") || manualClose) return;
    manualClose = true;
    els.connectBtn.textContent = "断开中…";
    try {
      ws.close(1000, "client_disconnect");
    } catch {
      const socket = ws;
      if (socket) handleSocketClose({ code: 1000, reason: "" });
    }
  }

  function handleSocketClose(event) {
    if (connectTimer !== null) {
      window.clearTimeout(connectTimer);
      connectTimer = null;
    }
    ws = null;
    stopHeartbeat();

    const wasManual = manualClose;
    const ready = wasReady;
    const errored = connectErrored;
    manualClose = false;
    wasReady = false;
    connectErrored = false;

    setConnStatus("disconnected");

    if (busy) {
      finishTurn({
        closeDialog: true,
        pendingText: "连接已断开，未完成",
        confirmText: "连接已断开，未确认",
      });
      appendErrorCard({
        author: "连接中断",
        code: "connection",
        message: "连接已断开，本轮回复可能不完整。",
        cancelled: true,
      });
      if (!busy) els.chatLog.setAttribute("aria-live", "polite");
      announce("连接已断开，本轮回复已中断。");
    }

    settleAgentTurn({ clearResults: true });

    if (wasManual) {
      hideConnNotice();
      return;
    }

    let message;
    if (event && event.code === 4401) {
      message = "连接被拒绝：token 无效或已失效（4401）。请检查 token 后重试。";
      els.tokenInput.setAttribute("aria-invalid", "true");
      setSettingsOpen(true);
    } else if (errored || !ready) {
      message = "无法连接到后端服务，请确认服务已启动且地址正确。";
    } else {
      message = `连接已断开${event && event.code ? `（代码 ${event.code}）` : ""}，请重新连接。`;
    }
    showConnNotice(message);
  }

  function startHeartbeat() {
    stopHeartbeat();
    pingTimer = window.setInterval(() => {
      if (ws && ws.readyState === WebSocket.OPEN && wasReady) {
        sendJson({ type: "ping" });
      }
    }, HEARTBEAT_MS);
  }

  function stopHeartbeat() {
    if (pingTimer !== null) {
      window.clearInterval(pingTimer);
      pingTimer = null;
    }
  }

  function sendJson(payload) {
    if (!ws || ws.readyState !== WebSocket.OPEN) return false;
    try {
      ws.send(JSON.stringify(payload));
      return true;
    } catch {
      return false;
    }
  }

  /* Incoming protocol messages ------------------------------------------- */

  function handleMessage(event) {
    if (typeof event.data !== "string") return;
    let msg;
    try {
      msg = JSON.parse(event.data);
    } catch {
      return;
    }
    if (!msg || typeof msg !== "object" || typeof msg.type !== "string") return;

    if (typeof msg.session_id === "string" && msg.session_id !== sessionId) return;

    switch (msg.type) {
      case "ready":
        if (connectTimer !== null) {
          window.clearTimeout(connectTimer);
          connectTimer = null;
        }
        wasReady = true;
        setConnStatus("connected");
        hideConnNotice();
        startHeartbeat();
        if (els.app.dataset.mode === "memory") refreshMemoryFromServer();
        break;
      case "pong":
        break;
      case "state":
        handleState(msg);
        break;
      case "emotion":
        handleEmotion(msg);
        break;
      case "token":
        handleToken(msg);
        break;
      case "tool_call":
        handleToolCall(msg);
        break;
      case "tool_result":
        handleToolResult(msg);
        break;
      case "confirm_request":
        handleConfirmRequest(msg);
        break;
      case "done":
        handleDone();
        break;
      case "error":
        handleError(msg);
        break;
      case "asr_partial":
      case "asr_final":
        break;
      default:
        break;
    }
  }

  function flashVital(el) {
    const previous = flashTimers.get(el);
    if (previous) window.clearTimeout(previous);
    el.classList.remove("is-flash");
    void el.offsetWidth;
    el.classList.add("is-flash");
    flashTimers.set(
      el,
      window.setTimeout(() => {
        el.classList.remove("is-flash");
        flashTimers.delete(el);
      }, 520)
    );
  }

  function handleState(msg) {
    const state = typeof msg.state === "string" ? msg.state : "";
    if (!Object.prototype.hasOwnProperty.call(STATE_INFO, state)) return;
    const info = STATE_INFO[state];
    els.vitalState.dataset.state = state;
    els.stateLabel.textContent = info.label;
    els.stateHint.textContent = info.hint;
    els.vitalState.querySelectorAll("[data-state-icon]").forEach((icon) => {
      icon.hidden = icon.getAttribute("data-state-icon") !== state;
    });
    flashVital(els.vitalState);
    if (state === "idle") settleAgentTurn({ clearResults: false });
    if (thinkingRow) {
      const label = thinkingRow.querySelector(".thinking-text");
      if (label) label.textContent = THINKING_TEXT[state] || "小Q 正在处理…";
    }
  }

  function toRatio(value) {
    if (typeof value !== "number" || !Number.isFinite(value)) return null;
    return Math.min(1, Math.max(0, value));
  }

  function setMeter(meter, fill, valueEl, ratio) {
    const pct = Math.round(ratio * 100);
    fill.style.width = pct + "%";
    meter.setAttribute("aria-valuenow", String(pct));
    meter.setAttribute("aria-valuetext", pct + "%");
    valueEl.textContent = pct + "%";
  }

  function handleEmotion(msg) {
    let touched = false;
    if (typeof msg.mood === "string" && msg.mood) {
      els.moodLabel.textContent = MOOD_LABELS[msg.mood] || msg.mood;
      touched = true;
    }
    const energy = toRatio(msg.energy);
    if (energy !== null) {
      setMeter(els.energyMeter, els.energyFill, els.energyValue, energy);
      touched = true;
    }
    const affinity = toRatio(msg.affinity);
    if (affinity !== null) {
      setMeter(els.affinityMeter, els.affinityFill, els.affinityValue, affinity);
      touched = true;
    }
    if (touched) flashVital(els.vitalEmotion);
  }

  /* Chat ------------------------------------------------------------------ */

  function hideChatEmpty() {
    els.chatEmpty.hidden = true;
  }

  function isChatNearBottom() {
    const el = els.chatLog;
    return el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  }

  function scrollChatToBottom() {
    els.chatLog.scrollTop = els.chatLog.scrollHeight;
  }

  function appendUserMessage(text) {
    const root = document.createElement("article");
    root.className = "msg msg-user";

    const meta = document.createElement("div");
    meta.className = "msg-meta";
    const author = document.createElement("span");
    author.className = "msg-author";
    author.textContent = "你";
    const time = document.createElement("time");
    time.className = "msg-time";
    time.textContent = formatTime(new Date());
    meta.append(author, time);

    const body = document.createElement("div");
    body.className = "msg-body";
    body.textContent = text;

    root.append(meta, body);
    hideChatEmpty();
    els.messages.append(root);
  }

  function ensureStreamMessage() {
    if (streamMsg) return streamMsg;

    const root = document.createElement("article");
    root.className = "msg msg-assistant";
    root.setAttribute("aria-busy", "true");

    const meta = document.createElement("div");
    meta.className = "msg-meta";
    const author = document.createElement("span");
    author.className = "msg-author";
    author.textContent = "小Q";
    const time = document.createElement("time");
    time.className = "msg-time";
    time.textContent = formatTime(new Date());
    meta.append(author, time);

    const body = document.createElement("div");
    body.className = "msg-body";
    const textSpan = document.createElement("span");
    textSpan.className = "msg-text";
    const cursor = document.createElement("span");
    cursor.className = "stream-cursor";
    cursor.setAttribute("aria-hidden", "true");
    body.append(textSpan, cursor);

    root.append(meta, body);
    hideChatEmpty();
    els.messages.append(root);

    streamMsg = { root, textSpan, cursor, text: "" };
    return streamMsg;
  }

  function ensureIncomingTurn() {
    if (busy) return;
    busy = true;
    cancelPending = false;
    els.chatLog.setAttribute("aria-live", "off");
    updateComposer();
  }

  function handleToken(msg) {
    if (typeof msg.text !== "string" || msg.text.length === 0) return;
    ensureIncomingTurn();
    const stick = isChatNearBottom();
    removeThinkingRow();
    const stream = ensureStreamMessage();
    stream.text += msg.text;
    stream.textSpan.textContent = stream.text;
    if (stick) scrollChatToBottom();
  }

  function thinkingText() {
    const state = els.vitalState.dataset.state || "idle";
    return THINKING_TEXT[state] || "小Q 正在处理…";
  }

  function showThinkingRow() {
    if (thinkingRow) {
      const label = thinkingRow.querySelector(".thinking-text");
      if (label) label.textContent = thinkingText();
      return;
    }
    const row = document.createElement("div");
    row.className = "thinking-row";
    const dots = document.createElement("span");
    dots.className = "thinking-dots";
    dots.setAttribute("aria-hidden", "true");
    for (let i = 0; i < 3; i += 1) dots.append(document.createElement("span"));
    const label = document.createElement("span");
    label.className = "thinking-text";
    label.textContent = thinkingText();
    row.append(dots, label);
    hideChatEmpty();
    els.messages.append(row);
    thinkingRow = row;
  }

  function removeThinkingRow() {
    if (thinkingRow) {
      thinkingRow.remove();
      thinkingRow = null;
    }
  }

  function appendErrorCard({ author, code, message, cancelled }) {
    els.chatLog.setAttribute("aria-live", "off");

    const root = document.createElement("article");
    root.className = "msg msg-error" + (cancelled ? " is-cancelled" : "");

    const meta = document.createElement("div");
    meta.className = "msg-meta";
    const authorEl = document.createElement("span");
    authorEl.className = "msg-author";
    authorEl.textContent = author;
    const codeEl = document.createElement("span");
    codeEl.className = "msg-code";
    codeEl.textContent = code;
    const time = document.createElement("time");
    time.className = "msg-time";
    time.textContent = formatTime(new Date());
    meta.append(authorEl, codeEl, time);

    const body = document.createElement("div");
    body.className = "msg-body";
    body.textContent = message;

    root.append(meta, body);
    hideChatEmpty();
    els.messages.append(root);
    scrollChatToBottom();
  }

  function finalizeActivityEntry(entry, status, text) {
    if (!entry || entry.status !== "pending") return;
    entry.status = status;
    entry.root.dataset.status = status;
    replaceIcon(entry.iconSlot, status === "ended" ? "tpl-icon-ended" : "tpl-icon-fail");
    entry.pendingEl.hidden = false;
    entry.pendingEl.textContent = text;
  }

  function finalizePendingActivities(text) {
    for (const entry of allActivityEntries) {
      if (entry.status === "pending") finalizeActivityEntry(entry, "ended", text);
    }
  }

  function finishTurn(options = {}) {
    const cancelHadFocus = document.activeElement === els.cancelBtn;
    const pendingText = options.pendingText || "本轮已结束，未完成";
    const confirmText = options.confirmText || "本轮已结束，未确认";

    busy = false;
    cancelPending = false;
    removeThinkingRow();
    settleAgentTurn({ clearResults: false });

    if (streamMsg) {
      if (streamMsg.cursor) streamMsg.cursor.remove();
      streamMsg.root.removeAttribute("aria-busy");
      streamMsg = null;
    }

    if (options.closeDialog) closeConfirmForTermination(confirmText);
    finalizePendingActivities(pendingText);

    els.chatLog.setAttribute("aria-live", "polite");
    resetCancelButton();
    updateComposer();
    if (cancelHadFocus && connStatus === "connected" && !els.confirmDialog.open) {
      els.messageInput.focus({ preventScroll: true });
    }
  }

  function resetCancelButton() {
    els.cancelBtn.disabled = false;
    const label = els.cancelBtn.querySelector("span");
    if (label) label.textContent = "取消";
  }

  function handleDone() {
    const completed = streamMsg ? streamMsg.text.trim() : "";
    const hadAssistant = Boolean(streamMsg);
    finishTurn({ closeDialog: true });
    if (hadAssistant && completed) {
      announce("小Q 回复：" + truncateForAnnounce(completed));
    } else {
      announce("小Q 已完成本轮回复");
    }
    if (els.app.dataset.mode === "memory") refreshMemoryFromServer();
  }

  function handleError(msg) {
    const isSessionError =
      typeof msg.session_id === "string" && msg.session_id === sessionId;
    const code = typeof msg.code === "string" && msg.code ? msg.code : "unknown_error";
    const message =
      typeof msg.message === "string" && msg.message ? msg.message : "发生未知错误";
    const cancelled = code === "cancelled";

    let author = "协议错误";
    if (isSessionError) author = cancelled ? "本轮已取消" : "本轮出错";

    appendErrorCard({ author, code, message, cancelled });
    announce(
      isSessionError
        ? cancelled
          ? "本轮已取消"
          : `出错：${message}`
        : `服务端错误：${message}`
    );

    if (isSessionError) {
      finishTurn({
        closeDialog: true,
        pendingText: cancelled ? "本轮已取消，未完成" : "本轮出错，未完成",
        confirmText: cancelled ? "本轮已取消，未确认" : "本轮出错，未确认",
      });
    } else {
      if (!busy) els.chatLog.setAttribute("aria-live", "polite");
    }
  }

  /* Composer -------------------------------------------------------------- */

  function autoGrowComposer() {
    const el = els.messageInput;
    el.style.height = "auto";
    const next = Math.min(Math.max(el.scrollHeight, 44), 140);
    el.style.height = next + "px";
  }

  function updateComposer() {
    const connected = connStatus === "connected";
    const hasText = els.messageInput.value.trim().length > 0;
    els.sendBtn.disabled = !(connected && !busy && hasText);
    els.cancelBtn.hidden = !busy;

    if (!connected) {
      els.composerHint.textContent = "未连接，请先连接后再发送";
      els.composerHint.classList.add("is-warn");
      els.messageInput.placeholder = "连接后即可开始对话…";
    } else if (busy) {
      els.composerHint.textContent = cancelPending
        ? "正在取消本轮…"
        : "本轮进行中 · 可点击取消";
      els.composerHint.classList.remove("is-warn");
      els.messageInput.placeholder = "对小Q说点什么…";
    } else {
      els.composerHint.textContent = "Enter 发送 · Shift+Enter 换行";
      els.composerHint.classList.remove("is-warn");
      els.messageInput.placeholder = "对小Q说点什么…";
    }

    els.turnStatus.textContent = busy ? "本轮进行中" : "";
    updateRelayStatus();
  }

  function sendMessage() {
    if (busy) return;

    if (connStatus !== "connected") {
      showConnNotice("尚未连接到后端，请先连接后再发送。");
      openSettingsAndFocus();
      return;
    }

    const text = els.messageInput.value.trim();
    if (!text) {
      els.messageInput.focus();
      return;
    }

    if (!sendJson({ type: "chat", session_id: sessionId, text })) {
      showConnNotice("发送失败：连接已断开，请重新连接。");
      return;
    }

    activeTurn += 1;
    settleAgentTurn({ clearResults: true });
    els.chatLog.setAttribute("aria-live", "off");
    appendUserMessage(text);
    els.messageInput.value = "";
    autoGrowComposer();

    busy = true;
    cancelPending = false;
    resetCancelButton();
    showThinkingRow();
    updateComposer();
    scrollChatToBottom();
    els.messageInput.focus();
  }

  function cancelTurn() {
    if (!busy || cancelPending || connStatus !== "connected") return false;
    if (!sendJson({ type: "cancel", session_id: sessionId })) {
      showConnNotice("取消失败：连接已断开。");
      return false;
    }
    cancelPending = true;
    els.cancelBtn.disabled = true;
    const label = els.cancelBtn.querySelector("span");
    if (label) label.textContent = "取消中…";
    updateComposer();
    announce("正在取消本轮");
    return true;
  }

  /* Activity timeline ----------------------------------------------------- */

  function activityKey(callId, turn = activeTurn) {
    return `${turn}:${callId}`;
  }

  function getActivityEntry(callId, turn = activeTurn) {
    if (!callId) return null;
    return activityEntries.get(activityKey(callId, turn)) || null;
  }

  function ensureActivityEntry(callId, turn = activeTurn) {
    const key = callId ? activityKey(callId, turn) : "";
    if (key && activityEntries.has(key)) return activityEntries.get(key);

    const root = document.createElement("article");
    root.className = "activity-item";
    root.dataset.status = "pending";

    const head = document.createElement("div");
    head.className = "activity-head";
    const iconSlot = document.createElement("span");
    iconSlot.className = "activity-status-icon";
    iconSlot.append(iconFromTemplate("tpl-icon-pending"));
    const nameEl = document.createElement("span");
    nameEl.className = "activity-name";
    const agentEl = document.createElement("span");
    agentEl.className = "agent-badge";
    agentEl.hidden = true;
    const permEl = document.createElement("span");
    permEl.className = "perm-badge perm-unknown";
    permEl.hidden = true;
    head.append(iconSlot, nameEl, agentEl, permEl);

    const meta = document.createElement("div");
    meta.className = "activity-meta";
    const callEl = document.createElement("span");
    callEl.className = "activity-callid";
    callEl.textContent = callId || "call_id —";
    const timeEl = document.createElement("time");
    timeEl.className = "activity-time";
    timeEl.textContent = formatTime(new Date());
    meta.append(callEl, timeEl);

    const pendingEl = document.createElement("p");
    pendingEl.className = "activity-pending";
    pendingEl.textContent = "等待结果…";

    const resultEl = document.createElement("div");
    resultEl.className = "activity-result";
    resultEl.hidden = true;

    const resultHead = document.createElement("div");
    resultHead.className = "activity-result-head";
    const resultIconSlot = document.createElement("span");
    resultIconSlot.className = "result-icon";
    const resultLabelEl = document.createElement("span");
    resultHead.append(resultIconSlot, resultLabelEl);

    const summaryEl = document.createElement("p");
    summaryEl.className = "activity-summary";

    const detailsEl = document.createElement("details");
    detailsEl.className = "activity-details";
    detailsEl.hidden = true;
    const detailsSummary = document.createElement("summary");
    detailsSummary.textContent = "查看参数与输出";
    const detailBody = document.createElement("div");
    detailBody.className = "activity-detail-body";

    const argsLabel = document.createElement("span");
    argsLabel.className = "activity-section-label";
    argsLabel.textContent = "参数";
    const argsEl = document.createElement("pre");
    argsEl.className = "code-block activity-args";
    argsEl.tabIndex = 0;

    const outputWrap = document.createElement("div");
    outputWrap.className = "activity-output-wrap";
    outputWrap.hidden = true;
    const outputLabel = document.createElement("span");
    outputLabel.className = "activity-output-label";
    outputLabel.textContent = "输出";
    const outputEl = document.createElement("pre");
    outputEl.className = "code-block activity-output";
    outputEl.tabIndex = 0;
    outputWrap.append(outputLabel, outputEl);

    detailBody.append(argsLabel, argsEl, outputWrap);
    detailsEl.append(detailsSummary, detailBody);
    resultEl.append(resultHead, summaryEl);
    root.append(head, meta, pendingEl, resultEl, detailsEl);

    const entry = {
      callId,
      turn,
      root,
      iconSlot,
      nameEl,
      agentEl,
      permEl,
      callEl,
      timeEl,
      argsLabel,
      argsEl,
      pendingEl,
      resultEl,
      resultIconSlot,
      resultLabelEl,
      summaryEl,
      detailsEl,
      outputWrap,
      outputLabel,
      outputEl,
      hasCallInfo: false,
      permission: "",
      agentId: "",
      status: "pending",
    };

    if (key) activityEntries.set(key, entry);
    allActivityEntries.add(entry);
    activityTotal += 1;

    const stick = isActivityNearBottom();
    els.activityEmpty.hidden = true;
    els.activityList.append(root);
    els.activityCount.textContent = `${activityTotal} 条`;
    if (stick) els.activityList.scrollTop = els.activityList.scrollHeight;
    return entry;
  }

  function isActivityNearBottom() {
    const el = els.activityList;
    return el.scrollHeight - el.scrollTop - el.clientHeight < 60;
  }

  function setPermissionBadge(el, permission) {
    const info = PERMISSIONS[permission] || {
      text: permission ? `未知 · ${permission}` : "未知权限",
      cls: "perm-unknown",
    };
    el.className = "perm-badge " + info.cls;
    el.textContent = info.text;
    el.hidden = false;
  }

  function setEntryAgent(entry, agentId) {
    if (!entry || !entry.agentEl) return;
    const role = agentId ? AGENT_ROLES[agentId] : null;
    if (!role) {
      entry.agentId = "";
      entry.agentEl.hidden = true;
      entry.agentEl.textContent = "";
      return;
    }
    entry.agentId = agentId;
    entry.agentEl.textContent = role.tag;
    entry.agentEl.hidden = false;
  }

  function updateActivityDetails(entry) {
    if (!entry || !entry.detailsEl) return;
    const hasArgs = !entry.argsEl.hidden && entry.argsEl.textContent.length > 0;
    const hasOutput = !entry.outputWrap.hidden;
    if (entry.argsLabel) entry.argsLabel.hidden = !hasArgs;
    entry.detailsEl.hidden = !(hasArgs || hasOutput);
  }

  function setEntryCall(entry, { name, permission, args, time }) {
    entry.hasCallInfo = true;
    entry.permission = permission;
    entry.nameEl.textContent = name;
    setPermissionBadge(entry.permEl, permission);
    entry.callEl.textContent = entry.callId || "call_id —";
    entry.timeEl.textContent = formatTime(time);
    entry.argsEl.hidden = false;
    entry.argsEl.textContent = formatJson(args);
    updateActivityDetails(entry);
    if (entry.status === "pending" && entry.pendingEl.textContent !== "等待你的确认…") {
      entry.pendingEl.hidden = false;
      entry.pendingEl.textContent = "等待结果…";
    }
  }

  function handleToolCall(msg) {
    const callId = normalizeId(msg.call_id);
    const entry = ensureActivityEntry(callId);
    const rawName = typeof msg.name === "string" ? msg.name.trim() : "";
    const name = rawName || "未命名工具";
    const permission =
      typeof msg.permission === "string" ? msg.permission : "";
    const agentId = agentForTool(name);
    setEntryCall(entry, {
      name,
      permission,
      args: msg.arguments,
      time: new Date(),
    });
    if (agentId) setEntryAgent(entry, agentId);
    registerAgentPending(callId, activeTurn, agentId);
  }

  function handleToolResult(msg) {
    const callId = normalizeId(msg.call_id);
    const entry = ensureActivityEntry(callId);
    const stick = isActivityNearBottom();

    if (!entry.hasCallInfo) {
      entry.nameEl.textContent = "工具调用";
      entry.callEl.textContent = entry.callId || "call_id —";
      entry.timeEl.textContent = formatTime(new Date());
      entry.argsEl.hidden = true;
      entry.permEl.hidden = true;
    }

    const ok = msg.ok === true;
    const resultKey = agentCallKey(callId, activeTurn);
    const resultAgentId =
      agentCallOwners.get(resultKey) || entry.agentId || "manager";
    setEntryAgent(entry, resultAgentId);
    resolveAgentResult(callId, activeTurn, ok, resultAgentId);
    entry.status = ok ? "ok" : "fail";
    entry.root.dataset.status = entry.status;
    replaceIcon(entry.iconSlot, ok ? "tpl-icon-ok" : "tpl-icon-fail");
    entry.pendingEl.hidden = true;
    entry.resultEl.hidden = false;
    replaceIcon(entry.resultIconSlot, ok ? "tpl-icon-ok" : "tpl-icon-fail");
    entry.resultLabelEl.textContent = ok ? "执行成功" : "执行失败";
    entry.summaryEl.textContent =
      typeof msg.summary === "string" && msg.summary
        ? msg.summary
        : ok
          ? "已完成"
          : "执行失败";

    if (
      Object.prototype.hasOwnProperty.call(msg, "output") &&
      msg.output !== undefined &&
      msg.output !== null
    ) {
      const raw = formatOutput(msg.output);
      if (raw.length > 0) {
        const truncated = raw.length > MAX_OUTPUT_CHARS;
        const shown = truncated ? "…\n" + raw.slice(-MAX_OUTPUT_CHARS) : raw;
        entry.outputLabel.textContent = truncated ? "输出尾部" : "输出";
        entry.outputEl.textContent = shown;
        entry.outputWrap.hidden = false;
      }
    }
    updateActivityDetails(entry);

    announce(
      `工具 ${entry.nameEl.textContent}${ok ? "执行成功" : "执行失败"}：` +
        truncateForAnnounce(entry.summaryEl.textContent)
    );
    if (stick) els.activityList.scrollTop = els.activityList.scrollHeight;
  }

  /* Confirmation dialog --------------------------------------------------- */

  function handleConfirmRequest(msg) {
    const rawCallId = msg.call_id;
    if (typeof rawCallId !== "string" && typeof rawCallId !== "number") return;
    const callId = normalizeId(rawCallId);
    const turn = activeTurn;

    if (callId) {
      const activeSame =
        activeConfirm && activeConfirm.callId === callId && activeConfirm.turn === turn;
      const queuedSame = confirmQueue.some(
        (queued) => queued.callId === callId && queued.turn === turn
      );
      if (activeSame || queuedSame) return;
    }

    const rawTool = typeof msg.tool === "string" ? msg.tool.trim() : "";
    const tool = rawTool || "未知工具";
    const description =
      typeof msg.description === "string" && msg.description
        ? msg.description
        : "该操作需要你的确认。";
    const item = {
      callId,
      tool,
      description,
      arguments: msg.arguments,
      turn,
      agentId: null,
    };

    const entry = ensureActivityEntry(callId, turn);
    const toolAgentId = rawTool
      ? agentForTool(rawTool)
      : entry.agentId || agentForTool(tool);
    if (!entry.hasCallInfo) {
      entry.nameEl.textContent = tool;
      entry.argsEl.hidden = false;
      entry.argsEl.textContent = formatJson(msg.arguments);
      entry.callEl.textContent = callId;
      entry.timeEl.textContent = formatTime(new Date());
      entry.permEl.hidden = true;
      updateActivityDetails(entry);
    }
    if (toolAgentId) setEntryAgent(entry, toolAgentId);
    const ownerId = toolAgentId || entry.agentId || "manager";
    item.agentId = ownerId;
    registerAgentPending(callId, turn, ownerId);
    if (entry.status === "pending") {
      entry.pendingEl.hidden = false;
      entry.pendingEl.textContent = "等待你的确认…";
    }

    confirmQueue.push(item);
    openNextConfirm();
  }

  function openNextConfirm() {
    if (activeConfirm || confirmQueue.length === 0) return;
    const item = confirmQueue.shift();
    activeConfirm = item;

    const entry = getActivityEntry(item.callId, item.turn);
    const permission = (entry && entry.permission) || "confirm";
    const info = PERMISSIONS[permission] || PERMISSIONS.confirm;
    els.confirmPermission.className = "perm-badge " + info.cls;
    els.confirmPermission.textContent = info.text;
    els.confirmTool.textContent = item.tool;
    const agentRole = item.agentId ? AGENT_ROLES[item.agentId] : null;
    els.confirmAgentField.hidden = !agentRole;
    els.confirmAgent.textContent = agentRole ? agentRole.tag : "";
    els.confirmDesc.textContent = item.description;
    els.confirmArguments.textContent = formatJson(item.arguments);
    els.confirmApprove.disabled = false;
    els.confirmReject.disabled = false;
    els.confirmCancelTurn.disabled = false;
    els.confirmCancelTurn.textContent = "取消本轮";

    const focused = document.activeElement;
    dialogOpener =
      focused instanceof HTMLElement && focused !== document.body
        ? focused
        : els.messageInput;

    if (!els.confirmDialog.open) {
      try {
        els.confirmDialog.showModal();
      } catch {
        /* dialog is already open or unavailable */
      }
    }
    els.confirmReject.focus();
  }

  function resolveConfirm(approved) {
    if (!activeConfirm) {
      if (els.confirmDialog.open) els.confirmDialog.close();
      return;
    }
    if (els.confirmApprove.disabled) return;

    const item = activeConfirm;
    els.confirmApprove.disabled = true;
    els.confirmReject.disabled = true;
    els.confirmCancelTurn.disabled = true;

    const sent = sendJson({
      type: "confirm_response",
      session_id: sessionId,
      call_id: item.callId,
      approved: Boolean(approved),
    });

    const entry = getActivityEntry(item.callId, item.turn);
    if (entry && entry.status === "pending") {
      entry.pendingEl.hidden = false;
      entry.pendingEl.textContent = sent
        ? approved
          ? "已批准，等待结果…"
          : "已拒绝，等待结果…"
        : "确认结果未能发送：连接已断开";
    }

    activeConfirm = null;
    if (els.confirmDialog.open) els.confirmDialog.close();
    if (!sent) showConnNotice("确认结果未能发送：连接已断开。");
    announce(approved ? `已批准 ${item.tool}` : `已拒绝 ${item.tool}`);
  }

  function closeConfirmForTermination(confirmText = "本轮已结束，未确认") {
    const pending = [];
    if (activeConfirm) pending.push(activeConfirm);
    if (confirmQueue.length > 0) pending.push(...confirmQueue);
    activeConfirm = null;
    confirmQueue = [];
    for (const item of pending) {
      const entry = getActivityEntry(item.callId, item.turn);
      finalizeActivityEntry(entry, "ended", confirmText);
    }
    if (els.confirmDialog.open) els.confirmDialog.close();
  }

  /* Memory workspace ------------------------------------------------------ */

  function makeEl(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function normalizeImportance(value) {
    const num = Number(value);
    if (!Number.isFinite(num)) return 3;
    const int = Math.round(num);
    return Math.min(5, Math.max(1, int));
  }

  function normalizeIdList(list) {
    if (!Array.isArray(list)) return [];
    const seen = new Set();
    const out = [];
    for (const raw of list) {
      const num = Number(raw);
      if (!Number.isFinite(num) || seen.has(num)) continue;
      seen.add(num);
      out.push(num);
    }
    return out;
  }

  function sortedIdList(list) {
    return normalizeIdList(list).sort((a, b) => a - b);
  }

  function previewText(value, limit) {
    const clean = String(value === undefined || value === null ? "" : value)
      .replace(/\s+/g, " ")
      .trim();
    if (clean.length <= limit) return clean;
    return clean.slice(0, limit).trimEnd() + "…";
  }

  function formatMemoryTime(value) {
    if (typeof value !== "string" || !value) return "—";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "—";
    return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())} ${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
  }

  function defaultMemoryDraft() {
    return { layer: "surface", title: "", content: "", importance: 3, deepIds: [] };
  }

  function draftFromRecord(record) {
    if (!record) return defaultMemoryDraft();
    const layer = record.layer === "deep" ? "deep" : "surface";
    return {
      layer,
      title: layer === "deep" ? record.title || "" : "",
      content: record.content || "",
      importance: normalizeImportance(record.importance),
      deepIds: layer === "surface" ? normalizeIdList(record.deep_ids) : [],
    };
  }

  function draftSnapshot(draft) {
    const layer = draft.layer === "deep" ? "deep" : "surface";
    return JSON.stringify({
      layer,
      title: layer === "deep" ? draft.title : "",
      content: draft.content,
      importance: String(normalizeImportance(draft.importance)),
      deepIds: layer === "surface" ? sortedIdList(draft.deepIds) : [],
    });
  }

  function isMemoryDirty() {
    if (!memory.creating && !memory.selected) return false;
    return draftSnapshot(memory.draft) !== memory.baseline;
  }

  function normalizeMemoryItem(raw) {
    const item = raw && typeof raw === "object" ? raw : {};
    const layer = item.layer === "deep" ? "deep" : "surface";
    const id = item.id;
    return {
      id: id === undefined || id === null ? "" : id,
      layer,
      title: typeof item.title === "string" ? item.title : "",
      content: typeof item.content === "string" ? item.content : "",
      importance: normalizeImportance(item.importance),
      created_at: typeof item.created_at === "string" ? item.created_at : "",
      updated_at: typeof item.updated_at === "string" ? item.updated_at : "",
      deep_ids: layer === "surface" ? normalizeIdList(item.deep_ids) : [],
      surface_ids: layer === "deep" ? normalizeIdList(item.surface_ids) : [],
    };
  }

  function getMemoryToken() {
    const fromInput = els.tokenInput ? els.tokenInput.value.trim() : "";
    return fromInput || readStoredToken();
  }

  function memoryAuthBlocked() {
    return memory.status === "no-token" || memory.status === "auth";
  }

  function canEditMemory() {
    return !memoryAuthBlocked() && Boolean(getMemoryToken());
  }

  function resetMemoryLoadedState() {
    memory.loaded = false;
    memory.total = 0;
    memory.counts = { surface: 0, deep: 0 };
  }

  function localizeMemoryValidationMessage(message) {
    if (!message) return "";
    let text = String(message).trim();
    const maxMatch = text.match(/String should have at most (\d+) characters?/i);
    if (maxMatch) return `不能超过 ${maxMatch[1]} 个字符`;
    if (/String should have at least 1 character/i.test(text)) return "不能为空";
    if (/Field required/i.test(text)) return "此项为必填项";
    if (/Input should be a valid integer/i.test(text)) return "需为整数";
    if (/Input should be greater than or equal to/i.test(text)) return "数值过小";
    if (/Input should be less than or equal to/i.test(text)) return "数值过大";
    text = text.replace(/^Value error,\s*/i, "");
    return text;
  }

  function formatMemoryApiDetail(detail) {
    if (typeof detail === "string") return detail.trim();
    if (Array.isArray(detail)) {
      const parts = [];
      for (const entry of detail) {
        if (typeof entry === "string") {
          const text = localizeMemoryValidationMessage(entry);
          if (text) parts.push(text);
          continue;
        }
        if (!entry || typeof entry !== "object") continue;
        const loc = Array.isArray(entry.loc) ? entry.loc.filter((part) => part !== "body") : [];
        const key = loc.length ? String(loc[loc.length - 1]) : "";
        const label = MEMORY_FIELD_LABELS[key] || "";
        const msg = localizeMemoryValidationMessage(entry.msg);
        if (label && msg) parts.push(`${label}：${msg}`);
        else if (msg) parts.push(msg);
        else if (label) parts.push(label);
      }
      return parts.join("；");
    }
    if (detail && typeof detail === "object") {
      try {
        return JSON.stringify(detail);
      } catch {
        return "";
      }
    }
    return "";
  }

  function describeMemoryApiError(status, payload) {
    const detail =
      payload && typeof payload === "object" && "detail" in payload
        ? formatMemoryApiDetail(payload.detail)
        : "";
    if (status === 401) return "token 无效或已失效，请更新连接设置后重试。";
    if (status === 404) return detail || "记忆不存在，可能已被删除。";
    if (status === 422) {
      return detail || "提交的内容不符合要求，请检查后重试。";
    }
    if (status >= 500) {
      return detail ? `服务暂时不可用：${detail}` : "服务暂时不可用，请稍后重试。";
    }
    return detail || `请求失败（${status}），请稍后重试。`;
  }

  async function apiRequest(path, options = {}) {
    const method = options.method || "GET";
    const token = getMemoryToken();
    if (!token) {
      const error = new Error("尚未设置访问 token");
      error.kind = "no-token";
      throw error;
    }
    const headers = {
      Authorization: `Bearer ${token}`,
      Accept: "application/json",
    };
    let body;
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(options.body);
    }
    let response;
    try {
      response = await fetch(path, {
        method,
        headers,
        body,
        cache: "no-store",
        signal: options.signal,
      });
    } catch (error) {
      if (error && error.name === "AbortError") throw error;
      const networkError = new Error("无法连接后端服务，请确认服务已启动后重试。");
      networkError.kind = "network";
      throw networkError;
    }
    if (response.status === 204) return null;
    let payload = null;
    let text = "";
    try {
      text = await response.text();
    } catch {
      text = "";
    }
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch {
        payload = null;
      }
    }
    if (!response.ok) {
      const error = new Error(describeMemoryApiError(response.status, payload));
      error.status = response.status;
      error.kind =
        response.status === 401
          ? "auth"
          : response.status === 404
            ? "not-found"
            : response.status === 422
              ? "validation"
              : "http";
      error.detail = payload && typeof payload === "object" ? payload.detail : undefined;
      throw error;
    }
    if (payload === null) {
      const error = new Error("服务返回了无法解析的数据，请稍后重试。");
      error.kind = "bad-response";
      throw error;
    }
    return payload;
  }

  function refreshMemoryFromServer() {
    loadMemories();
    loadDeepMemories({ silent: memory.deepStatus === "ready" });
  }

  function scheduleMemoryRefresh() {
    window.clearTimeout(memory.refreshTimer);
    memory.refreshTimer = window.setTimeout(() => {
      memory.refreshTimer = null;
      if (els.app.dataset.mode !== "memory") return;
      const token = getMemoryToken();
      if (!token) {
        if (memory.listAbort) {
          memory.listAbort.abort();
          memory.listAbort = null;
        }
        if (memory.deepAbort) {
          memory.deepAbort.abort();
          memory.deepAbort = null;
        }
        memory.loading = false;
        memory.status = "no-token";
        memory.error = "";
        memory.items = [];
        resetMemoryLoadedState();
        memory.deepItems = [];
        memory.deepStatus = "no-token";
        renderMemoryList();
        renderMemoryControls();
        renderMemoryDetail();
        return;
      }
      refreshMemoryFromServer();
    }, MEMORY_REFRESH_DEBOUNCE_MS);
  }

  function onEnterMemoryMode() {
    renderMemoryPane();
    renderMemoryList();
    renderMemoryControls();
    renderMemoryDetail();
    refreshMemoryFromServer();
  }

  function renderMemoryPane() {
    if (!els.memoryWorkspace) return;
    els.memoryWorkspace.dataset.pane = memory.mobilePane === "detail" ? "detail" : "list";
  }

  async function loadMemories() {
    const token = getMemoryToken();
    if (memory.listAbort) {
      memory.listAbort.abort();
      memory.listAbort = null;
    }
    if (!token) {
      memory.loading = false;
      memory.status = "no-token";
      memory.error = "";
      memory.items = [];
      resetMemoryLoadedState();
      renderMemoryList();
      renderMemoryControls();
      renderMemoryDetail();
      return;
    }
    const controller = new AbortController();
    memory.listAbort = controller;
    const params = new URLSearchParams();
    if (memory.layer) params.set("layer", memory.layer);
    const q = memory.query.trim();
    if (q) params.set("q", q);
    params.set("limit", "200");
    params.set("offset", "0");
    memory.loading = true;
    if (memory.items.length > 0) memory.status = "ready";
    renderMemoryList();
    renderMemoryControls();
    try {
      const payload = await apiRequest(`/api/memories?${params.toString()}`, {
        signal: controller.signal,
      });
      if (memory.listAbort !== controller) return;
      memory.listAbort = null;
      const rawItems = Array.isArray(payload && payload.items) ? payload.items : [];
      const items = [];
      for (const raw of rawItems) {
        const item = normalizeMemoryItem(raw);
        if (item.id === "") continue;
        items.push(item);
        memory.cache.set(String(item.id), item);
      }
      const rawCounts =
        payload && typeof payload.counts === "object" && payload.counts ? payload.counts : {};
      memory.counts = {
        surface: Math.max(0, Number(rawCounts.surface) || 0),
        deep: Math.max(0, Number(rawCounts.deep) || 0),
      };
      const rawTotal = payload ? payload.total : undefined;
      memory.total =
        rawTotal !== undefined && rawTotal !== null && Number.isFinite(Number(rawTotal))
          ? Math.max(0, Number(rawTotal))
          : items.length;
      memory.items = items;
      memory.loaded = true;
      memory.loading = false;
      memory.status = "ready";
      memory.error = "";
      refreshSelectedFromItems();
      renderMemoryList();
      renderMemoryControls();
      if (memory.detailMode === "auth" || memory.detailMode === "empty") {
        renderMemoryDetail();
      } else {
        updateMemoryEditorChrome();
      }
    } catch (error) {
      if (error && error.name === "AbortError") return;
      if (memory.listAbort !== controller) return;
      memory.listAbort = null;
      memory.loading = false;
      if (error.kind === "no-token") {
        memory.status = "no-token";
        memory.error = "";
      } else if (error.kind === "auth") {
        memory.status = "auth";
        memory.error = error.message;
        announce("访问 token 无效或已失效，请检查连接设置");
      } else {
        memory.status = "error";
        memory.error = error.message;
      }
      resetMemoryLoadedState();
      renderMemoryList();
      renderMemoryControls();
      if (memory.detailMode === "auth" || error.kind === "auth" || error.kind === "no-token") {
        renderMemoryDetail();
      } else {
        updateMemoryEditorChrome();
      }
    }
  }

  async function loadDeepMemories(options = {}) {
    const token = getMemoryToken();
    if (memory.deepAbort) {
      memory.deepAbort.abort();
      memory.deepAbort = null;
    }
    if (!token) {
      memory.deepItems = [];
      memory.deepStatus = "no-token";
      refreshDeepPickerIfNeeded();
      return;
    }
    const controller = new AbortController();
    memory.deepAbort = controller;
    if (memory.deepStatus !== "ready" || !options.silent) {
      memory.deepStatus = "loading";
      refreshDeepPickerIfNeeded();
    }
    try {
      const payload = await apiRequest("/api/memories?layer=deep&limit=200", {
        signal: controller.signal,
      });
      if (memory.deepAbort !== controller) return;
      memory.deepAbort = null;
      const rawItems = Array.isArray(payload && payload.items) ? payload.items : [];
      const items = [];
      for (const raw of rawItems) {
        const item = normalizeMemoryItem(raw);
        if (item.id === "" || item.layer !== "deep") continue;
        items.push(item);
        memory.cache.set(String(item.id), item);
      }
      memory.deepItems = items;
      memory.deepStatus = "ready";
      refreshDeepPickerIfNeeded();
    } catch (error) {
      if (error && error.name === "AbortError") return;
      if (memory.deepAbort !== controller) return;
      memory.deepAbort = null;
      memory.deepStatus = error.kind === "no-token" ? "no-token" : "error";
      refreshDeepPickerIfNeeded();
    }
  }

  function refreshDeepPickerIfNeeded() {
    if (memory.detailMode !== "form" || memory.draft.layer !== "surface") return;
    if (els.memoryDeepLinks.contains(document.activeElement)) return;
    renderMemoryDeepLinkPicker();
  }

  function refreshSelectedFromItems() {
    if (memory.creating || !memory.selected || memory.selectedId === null) return;
    const fresh = memory.items.find(
      (item) => String(item.id) === String(memory.selectedId)
    );
    if (!fresh) return;
    if (memory.detailMode !== "form") {
      if (isMemoryDirty()) return;
      memory.selected = fresh;
      memory.draft = draftFromRecord(fresh);
      memory.baseline = draftSnapshot(memory.draft);
      return;
    }
    if (isMemoryDirty()) return;
    if (
      els.memoryForm &&
      !els.memoryForm.hidden &&
      els.memoryForm.contains(document.activeElement)
    ) {
      return;
    }
    memory.selected = fresh;
    memory.draft = draftFromRecord(fresh);
    memory.baseline = draftSnapshot(memory.draft);
    syncMemoryFormFields();
  }

  function renderMemoryList() {
    const empty = memory.items.length === 0;
    const showSkeleton = empty && (memory.loading || memory.status === "idle");
    const showState =
      !showSkeleton &&
      (memory.status === "auth" ||
        memory.status === "no-token" ||
        memory.status === "error" ||
        (memory.status === "ready" && empty));
    const showList = !showSkeleton && !showState && !empty;
    const previousScroll = els.memoryListArea.scrollTop;
    els.memoryListSkeleton.hidden = !showSkeleton;
    els.memoryListState.hidden = !showState;
    els.memoryList.hidden = !showList;
    els.memoryListArea.setAttribute("aria-busy", memory.loading ? "true" : "false");
    if (memory.loading && memory.items.length === 0) {
      if (els.memoryListLive.textContent !== "正在加载记忆…") {
        els.memoryListLive.textContent = "正在加载记忆…";
      }
    } else if (els.memoryListLive.textContent) {
      els.memoryListLive.textContent = "";
    }
    if (showList) {
      renderMemoryRows();
    } else {
      els.memoryList.replaceChildren();
    }
    if (showState) {
      renderMemoryListState();
    }
    if (memory.resetListScroll) {
      memory.resetListScroll = false;
      els.memoryListArea.scrollTop = 0;
    } else if (showList) {
      els.memoryListArea.scrollTop = previousScroll;
    } else {
      els.memoryListArea.scrollTop = 0;
    }
    renderMemoryCounts();
    renderMemoryLimitHint();
  }

  function renderMemoryRows() {
    const active = document.activeElement;
    const focusedKey =
      active && els.memoryList.contains(active) ? active.dataset.memoryId || "" : "";
    const fragment = document.createDocumentFragment();
    const selectedKey =
      !memory.creating && memory.selectedId !== null ? String(memory.selectedId) : "";
    for (const item of memory.items) {
      fragment.append(buildMemoryRow(item, selectedKey === String(item.id)));
    }
    els.memoryList.replaceChildren(fragment);
    if (focusedKey) {
      const rows = Array.from(els.memoryList.querySelectorAll(".memory-row"));
      let target = rows.find((row) => row.dataset.memoryId === focusedKey);
      if (!target) target = els.memoryList.querySelector(".memory-row.is-selected");
      if (!target) target = els.memoryListTitle;
      if (target && typeof target.focus === "function") {
        target.focus({ preventScroll: true });
      }
    }
  }

  function revealSelectedMemoryRow() {
    const row = els.memoryList.querySelector(".memory-row.is-selected");
    if (row && row.offsetParent !== null) row.scrollIntoView({ block: "nearest" });
  }

  function buildMemoryRow(item, selected) {
    const li = makeEl("li", "memory-row-item");
    const button = makeEl("button", "memory-row" + (selected ? " is-selected" : ""));
    button.type = "button";
    button.dataset.memoryId = String(item.id);
    if (selected) button.setAttribute("aria-current", "true");

    const top = makeEl("span", "memory-row-top");
    const isDeep = item.layer === "deep";
    top.append(
      makeEl(
        "span",
        "memory-badge " + (isDeep ? "memory-badge-deep" : "memory-badge-surface"),
        isDeep ? "深层" : "表层"
      )
    );
    if (isDeep) {
      top.append(
        makeEl(
          "span",
          "memory-row-title",
          item.title || previewText(item.content, 40) || "（无标题）"
        )
      );
    } else {
      top.append(
        makeEl("span", "memory-row-surface", previewText(item.content, 120) || "（空）")
      );
    }
    button.append(top);

    if (isDeep) {
      button.append(
        makeEl("span", "memory-row-preview", previewText(item.content, 150) || "（无详细内容）")
      );
    }

    const meta = makeEl("span", "memory-row-meta");
    const time = document.createElement("time");
    time.className = "memory-row-time";
    time.dateTime = item.updated_at || "";
    time.textContent = formatMemoryTime(item.updated_at || item.created_at);
    const metaRight = makeEl("span", "memory-row-meta-right");
    metaRight.append(makeEl("span", "memory-row-meta-item", `重要度 ${item.importance}`));
    if (!isDeep && item.deep_ids.length > 0) {
      metaRight.append(
        makeEl("span", "memory-row-meta-item", `关联 ${item.deep_ids.length} 条深层`)
      );
    }
    if (isDeep && item.surface_ids.length > 0) {
      metaRight.append(
        makeEl("span", "memory-row-meta-item", `${item.surface_ids.length} 条表层引用`)
      );
    }
    meta.append(time, metaRight);
    button.append(meta);

    button.addEventListener("click", () => {
      selectMemoryRecord(item);
    });
    li.append(button);
    return li;
  }

  function renderMemoryCounts() {
    if (memory.loaded) {
      const surface = memory.counts.surface || 0;
      const deep = memory.counts.deep || 0;
      els.memoryCounts.textContent = `表层 ${surface} · 深层 ${deep}`;
      els.memoryFilterAllCount.textContent = String(surface + deep);
      els.memoryFilterSurfaceCount.textContent = String(surface);
      els.memoryFilterDeepCount.textContent = String(deep);
    } else {
      els.memoryCounts.textContent = "表层 — · 深层 —";
      els.memoryFilterAllCount.textContent = "—";
      els.memoryFilterSurfaceCount.textContent = "—";
      els.memoryFilterDeepCount.textContent = "—";
    }
    for (const btn of els.memoryFilterBtns) {
      const active = (btn.dataset.layer || "") === memory.layer;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    }
    updateMemorySearchClearVisibility();
  }

  function updateMemorySearchClearVisibility() {
    if (!els.memorySearchClear) return;
    els.memorySearchClear.hidden = els.memorySearch.value.length === 0;
  }

  function renderMemoryLimitHint() {
    if (memory.status === "ready" && memory.total > memory.items.length) {
      els.memoryLimitHint.hidden = false;
      els.memoryLimitHint.textContent = `显示前 ${memory.items.length} 条（共 ${memory.total} 条）`;
    } else {
      els.memoryLimitHint.hidden = true;
      els.memoryLimitHint.textContent = "";
    }
  }

  function memoryStateButton(label, style, onClick) {
    const button = makeEl("button", "btn " + (style || "btn-outline"), label);
    button.type = "button";
    button.addEventListener("click", onClick);
    return button;
  }

  function retryMemoryFromListState() {
    refreshMemoryFromServer();
    if (els.memoryListTitle) els.memoryListTitle.focus({ preventScroll: true });
  }

  function renderMemoryListState() {
    const status = memory.status;
    let title = "";
    let text = "";
    const actions = [];
    if (status === "no-token") {
      title = "尚未设置访问 token";
      text = "在连接设置中填写访问 token 后，即可查看和管理记忆。";
      actions.push(memoryStateButton("打开连接设置", "btn-primary", openSettingsAndFocus));
    } else if (status === "auth") {
      title = "访问 token 无效或已失效";
      text = "请检查连接设置中的 token，然后重试。";
      actions.push(memoryStateButton("打开连接设置", "btn-primary", openSettingsAndFocus));
      actions.push(memoryStateButton("重试", "btn-outline", retryMemoryFromListState));
    } else if (status === "error") {
      title = "无法加载记忆";
      text = memory.error || "无法连接到后端服务，请稍后重试。";
      actions.push(memoryStateButton("重试", "btn-outline", retryMemoryFromListState));
    } else if (status === "ready") {
      const filtered = memory.query.trim().length > 0 || memory.layer !== "";
      if (filtered) {
        title = "没有匹配的记忆";
        text = "换个关键词，或清除筛选后再看看。";
        actions.push(memoryStateButton("清除筛选", "btn-outline", clearMemoryFilters));
      } else {
        title = "这里还空着";
        text = "小Q 还没有记住什么。新建第一条记忆，它会在这里慢慢积累。";
      }
    }
    els.memoryStateTitle.textContent = title;
    els.memoryStateText.textContent = text;
    els.memoryStateActions.replaceChildren(...actions);
    els.memoryStateActions.hidden = actions.length === 0;
  }

  function clearMemoryFilters() {
    memory.query = "";
    memory.layer = "";
    memory.resetListScroll = true;
    els.memorySearch.value = "";
    if (memory.searchTimer !== null) {
      window.clearTimeout(memory.searchTimer);
      memory.searchTimer = null;
    }
    updateMemorySearchClearVisibility();
    renderMemoryCounts();
    renderMemoryControls();
    loadMemories();
    if (!els.memorySearch.disabled) {
      window.requestAnimationFrame(() => els.memorySearch.focus({ preventScroll: true }));
    }
  }

  function clearMemorySearch() {
    if (!els.memorySearch.value) return;
    memory.query = "";
    memory.resetListScroll = true;
    els.memorySearch.value = "";
    if (memory.searchTimer !== null) {
      window.clearTimeout(memory.searchTimer);
      memory.searchTimer = null;
    }
    updateMemorySearchClearVisibility();
    loadMemories();
    els.memorySearch.focus({ preventScroll: true });
  }

  function renderMemoryControls() {
    const token = getMemoryToken();
    const blocked = memoryAuthBlocked() || !token;
    const busy = memory.saving || memory.deleting;
    els.memoryNew.disabled = blocked || busy;
    els.memoryRefresh.disabled = memory.loading || !token || busy;
    els.memoryRefresh.setAttribute("aria-busy", memory.loading ? "true" : "false");
    els.memorySearch.disabled = blocked;
    els.memorySearchClear.disabled = blocked;
    for (const btn of els.memoryFilterBtns) btn.disabled = blocked;
    updateMemorySearchClearVisibility();
  }

  function renderMemoryDetail() {
    const authBlocked = memoryAuthBlocked();
    const hasEditor = memory.creating || Boolean(memory.selected);
    const busy = memory.saving || memory.deleting;
    els.memoryDetailEmpty.hidden = authBlocked || hasEditor;
    els.memoryDetailAuth.hidden = !authBlocked;
    els.memoryForm.hidden = authBlocked || !hasEditor;
    if (els.memoryBack) els.memoryBack.disabled = busy;
    if (authBlocked) {
      memory.detailMode = "auth";
      els.memoryDirty.hidden = true;
      els.memoryFields.disabled = true;
      els.memorySave.disabled = true;
      els.memoryReset.disabled = true;
      els.memoryDelete.disabled = true;
      renderMemoryDetailAuth();
      renderMemoryDetailHeader();
      return;
    }
    if (!hasEditor) {
      memory.detailMode = "empty";
      els.memoryDirty.hidden = true;
      els.memoryFields.disabled = busy;
      renderMemoryDetailHeader();
      return;
    }
    memory.detailMode = "form";
    syncMemoryFormFields();
  }

  function renderMemoryDetailHeader() {
    const hasEditor = memory.creating || Boolean(memory.selected);
    if (memory.creating) {
      els.memoryDetailTitle.textContent = "新建记忆";
      els.memoryDetailSub.textContent =
        memory.draft.layer === "deep" ? "深层记忆" : "表层记忆";
      return;
    }
    if (hasEditor && memory.selected) {
      els.memoryDetailTitle.textContent = "记忆详情";
      const idText = `#${memory.selected.id}`;
      const updated = formatMemoryTime(memory.selected.updated_at);
      els.memoryDetailSub.textContent = updated !== "—" ? `${idText} · 更新于 ${updated}` : idText;
      return;
    }
    els.memoryDetailTitle.textContent = "记忆详情";
    els.memoryDetailSub.textContent = "";
  }

  function renderMemoryDetailAuth() {
    const noToken = memory.status === "no-token" || !getMemoryToken();
    let title;
    let text;
    if (noToken) {
      title = "尚未设置访问 token";
      text = "在连接设置中填写访问 token 后，即可查看和编辑记忆。";
    } else {
      title = "访问 token 无效或已失效";
      text = "请检查连接设置中的 token，然后重试。";
    }
    els.memoryDetailAuthTitle.textContent = title;
    els.memoryDetailAuthText.textContent = text;
    const hasEditor = memory.creating || Boolean(memory.selected);
    const dirty = hasEditor && isMemoryDirty();
    els.memoryDetailAuthNote.hidden = !dirty;
    els.memoryDetailAuthNote.textContent = dirty
      ? "未保存的修改已保留；更新 token 后可以继续编辑。"
      : "";
    const actions = [
      memoryStateButton(
        "打开连接设置",
        isMobileLayout() ? "btn-primary" : "btn-outline",
        openSettingsAndFocus
      ),
    ];
    if (!noToken) {
      actions.push(memoryStateButton("重试", "btn-outline", refreshMemoryFromServer));
    }
    els.memoryDetailAuthActions.replaceChildren(...actions);
  }

  function updateMemoryEditorChrome() {
    const hasEditor = memory.creating || Boolean(memory.selected);
    const busy = memory.saving || memory.deleting;
    els.memoryNew.disabled = !canEditMemory() || busy;
    els.memoryRefresh.disabled = memory.loading || !getMemoryToken() || busy;
    if (!hasEditor) return;
    const dirty = isMemoryDirty();
    els.memoryDirty.hidden = !(dirty && !busy);
    els.memorySave.disabled = busy || (!memory.creating && !dirty);
    els.memorySave.textContent = memory.creating
      ? memory.saving
        ? "创建中…"
        : "创建记忆"
      : memory.saving
        ? "保存中…"
        : "保存修改";
    els.memoryReset.disabled = busy || !dirty;
    els.memoryDelete.hidden = memory.creating || !memory.selected;
    els.memoryDelete.disabled = busy;
    els.memoryFields.disabled = busy;
    els.memoryForm.setAttribute("aria-busy", busy ? "true" : "false");
    if (els.memoryBack) els.memoryBack.disabled = busy;
  }

  function syncMemoryFormFields() {
    if (!memory.creating && !memory.selected) return;
    const draft = memory.draft;
    const isDeep = draft.layer === "deep";
    if (memory.creating) {
      els.memoryLayerChoice.hidden = false;
      els.memoryLayerReadonly.hidden = true;
      for (const radio of els.memoryLayerRadios) {
        radio.checked = radio.value === draft.layer;
      }
    } else {
      els.memoryLayerChoice.hidden = true;
      els.memoryLayerReadonly.hidden = false;
      els.memoryLayerBadge.textContent = isDeep ? "深层" : "表层";
      els.memoryLayerBadge.className =
        "memory-badge " + (isDeep ? "memory-badge-deep" : "memory-badge-surface");
    }
    els.memoryTitleField.hidden = !isDeep;
    els.memoryTitle.value = draft.title;
    els.memoryTitle.required = isDeep;
    els.memoryContent.value = draft.content;
    els.memoryContent.required = true;
    els.memoryContent.maxLength = isDeep
      ? MEMORY_LIMITS.deepContent
      : MEMORY_LIMITS.surfaceContent;
    els.memoryContent.rows = isDeep ? 10 : 3;
    els.memoryContent.placeholder = isDeep ? "按时间或主题分点记录…" : "一句话或几个字…";
    els.memoryContentLabel.textContent = isDeep ? "详细内容" : "表层摘要";
    els.memoryContentHelp.textContent = isDeep
      ? "完整、详细地记录，可按时间或主题分点，保持有序"
      : "一句话或几个字，作为深层记忆的精简总结";
    els.memoryImportance.value = String(draft.importance);
    els.memoryDeepLinksField.hidden = isDeep;
    els.memorySurfaceLinksField.hidden = !isDeep;
    updateMemoryContentCounter();
    renderMemoryDeepLinkPicker();
    renderLinkedSurfaces();
    renderMemoryMetadata();
    renderMemoryErrors();
    renderMemoryDetailHeader();
    updateMemoryEditorChrome();
  }

  function renderMemoryMetadata() {
    if (memory.creating || !memory.selected) {
      els.memoryMeta.hidden = true;
      return;
    }
    const record = memory.selected;
    els.memoryMeta.hidden = false;
    els.memoryMetaId.textContent = String(record.id);
    els.memoryMetaCreated.textContent = formatMemoryTime(record.created_at);
    els.memoryMetaUpdated.textContent = formatMemoryTime(record.updated_at);
  }

  function updateMemoryContentCounter() {
    const isDeep = memory.draft.layer === "deep";
    const max = isDeep ? MEMORY_LIMITS.deepContent : MEMORY_LIMITS.surfaceContent;
    const length = els.memoryContent.value.length;
    els.memoryContentCount.textContent = `${length} / ${max}`;
    els.memoryContentCount.classList.toggle(
      "is-near",
      length >= Math.floor(max * 0.9) && length <= max
    );
    els.memoryContentCount.classList.toggle("is-over", length > max);
  }

  function buildDeepCheckItem(item, checked, { missing = false } = {}) {
    const label = makeEl("label", "memory-check-item");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.value = String(item.id);
    input.checked = checked;
    const copy = makeEl("span", "memory-check-copy");
    const title = item.title || previewText(item.content, 24) || `深层记忆 #${item.id}`;
    copy.append(makeEl("span", "memory-check-title", title));
    copy.append(
      makeEl(
        "span",
        "memory-check-preview",
        missing ? "不在当前深层记忆列表中" : previewText(item.content, 72) || "（无详细内容）"
      )
    );
    label.append(input, copy);
    return label;
  }

  function renderMemoryDeepLinkPicker() {
    if (memory.draft.layer !== "surface") return;
    const container = els.memoryDeepLinks;
    const helper = els.memoryDeepLinksEmpty;
    const retry = els.memoryDeepLinksRetry;
    if (retry) retry.hidden = true;
    const status = memory.deepStatus;
    if (status === "idle" || status === "loading") {
      container.hidden = true;
      container.replaceChildren();
      helper.hidden = false;
      helper.textContent = "正在加载深层记忆…";
      return;
    }
    if (status === "no-token") {
      container.hidden = true;
      container.replaceChildren();
      helper.hidden = false;
      helper.textContent = "尚未设置访问 token";
      return;
    }
    if (status === "error") {
      container.hidden = true;
      container.replaceChildren();
      helper.hidden = false;
      helper.textContent = "深层记忆列表加载失败。";
      if (retry) retry.hidden = false;
      return;
    }
    const items = memory.deepItems || [];
    const selected = new Set(normalizeIdList(memory.draft.deepIds).map(String));
    const available = new Set(items.map((item) => String(item.id)));
    const unknownIds = Array.from(selected).filter((key) => !available.has(key));
    if (items.length === 0 && unknownIds.length === 0) {
      container.hidden = true;
      container.replaceChildren();
      helper.hidden = false;
      helper.textContent = "还没有深层记忆可关联";
      return;
    }
    helper.hidden = true;
    helper.textContent = "";
    container.hidden = false;
    const fragment = document.createDocumentFragment();
    for (const item of items) {
      fragment.append(buildDeepCheckItem(item, selected.has(String(item.id))));
    }
    for (const key of unknownIds) {
      const numeric = Number(key);
      const placeholder = {
        id: Number.isFinite(numeric) ? numeric : key,
        title: `深层记忆 #${key}`,
        content: "",
      };
      fragment.append(buildDeepCheckItem(placeholder, true, { missing: true }));
    }
    container.replaceChildren(fragment);
  }

  function renderLinkedSurfaces() {
    if (memory.draft.layer !== "deep") return;
    const list = els.memorySurfaceLinks;
    const empty = els.memorySurfaceLinksEmpty;
    list.replaceChildren();
    const record = !memory.creating ? memory.selected : null;
    const ids =
      record && record.layer === "deep" ? normalizeIdList(record.surface_ids) : [];
    if (ids.length === 0) {
      list.hidden = true;
      empty.hidden = false;
      empty.textContent = "暂无表层记忆关联";
      return;
    }
    list.hidden = false;
    empty.hidden = true;
    empty.textContent = "";
    for (const id of ids) {
      const cached = memory.cache.get(String(id)) || null;
      const li = makeEl("li", "memory-linked-item");
      const button = makeEl("button", "memory-linked-btn" + (cached ? "" : " is-missing"));
      button.type = "button";
      button.dataset.surfaceId = String(id);
      button.append(makeEl("span", "memory-badge memory-badge-surface", "表层"));
      button.append(
        makeEl(
          "span",
          "memory-linked-text",
          cached
            ? previewText(cached.content || cached.title || "", 70) || `表层记忆 #${id}`
            : `表层记忆 #${id}`
        )
      );
      button.addEventListener("click", () => openLinkedSurface(id, button));
      li.append(button);
      list.append(li);
    }
  }

  function renderMemoryErrorRegion() {
    const message = memory.formError || "";
    els.memoryFormError.textContent = message;
    els.memoryFormError.hidden = !message;
  }

  function renderMemoryErrors() {
    const errors = memory.fieldErrors || {};
    const titleError = errors.title || "";
    const contentError = errors.content || "";
    els.memoryTitleError.textContent = titleError;
    els.memoryTitleError.hidden = !titleError;
    if (titleError) els.memoryTitle.setAttribute("aria-invalid", "true");
    else els.memoryTitle.removeAttribute("aria-invalid");
    els.memoryContentError.textContent = contentError;
    els.memoryContentError.hidden = !contentError;
    if (contentError) els.memoryContent.setAttribute("aria-invalid", "true");
    else els.memoryContent.removeAttribute("aria-invalid");
    const order = ["title", "content", "importance", "deep_ids", "layer"];
    const entries = [];
    for (const key of order) {
      const message = errors[key];
      if (!message) continue;
      const label =
        key === "content"
          ? memory.draft.layer === "deep"
            ? "详细内容"
            : "表层摘要"
          : MEMORY_FIELD_LABELS[key] || key;
      const link = document.createElement("a");
      link.href = "#" + (MEMORY_FIELD_IDS[key] || "memory-form");
      link.className = "memory-error-link";
      link.dataset.errorField = key;
      link.textContent = message.includes(label) ? message : `${label}：${message}`;
      const li = document.createElement("li");
      li.append(link);
      entries.push(li);
    }
    els.memoryErrorList.replaceChildren(...entries);
    els.memoryErrorSummary.hidden = entries.length === 0;
    renderMemoryErrorRegion();
  }

  function clearMemoryFieldError(field) {
    if (!memory.fieldErrors || !memory.fieldErrors[field]) return;
    delete memory.fieldErrors[field];
    renderMemoryErrors();
  }

  function clearMemoryFormError() {
    if (!memory.formError) return;
    memory.formError = "";
    renderMemoryErrorRegion();
  }

  function focusMemoryField(field) {
    let target = null;
    if (field === "title") target = els.memoryTitle;
    else if (field === "content") target = els.memoryContent;
    else if (field === "importance") target = els.memoryImportance;
    else if (field === "deep_ids") {
      target = els.memoryDeepLinks.querySelector("input") || els.memoryDeepLinks;
    } else if (field === "layer") {
      target = els.memoryLayerChoice.querySelector("input") || els.memoryLayerChoice;
    }
    if (!target) return;
    if (typeof target.focus === "function") target.focus({ preventScroll: true });
    if (typeof target.scrollIntoView === "function") {
      target.scrollIntoView({ block: "nearest" });
    }
  }

  function focusFirstMemoryField() {
    if (!memory.creating && !memory.selected) return;
    const target = memory.draft.layer === "deep" ? els.memoryTitle : els.memoryContent;
    if (target && !target.disabled) target.focus({ preventScroll: true });
  }

  function resetMemoryDetailScroll() {
    if (els.memoryDetailBody) els.memoryDetailBody.scrollTop = 0;
  }

  function readMemoryFormIntoDraft() {
    memory.draft.title = els.memoryTitle.value;
    memory.draft.content = els.memoryContent.value;
    memory.draft.importance = normalizeImportance(els.memoryImportance.value);
  }

  function validateMemoryDraft() {
    const errors = {};
    const layer = memory.draft.layer === "deep" ? "deep" : "surface";
    const content = memory.draft.content.trim();
    if (!content) {
      errors.content = layer === "deep" ? "请填写详细内容" : "请填写表层摘要";
    } else if (layer === "deep" && content.length > MEMORY_LIMITS.deepContent) {
      errors.content = `详细内容不能超过 ${MEMORY_LIMITS.deepContent} 个字符`;
    } else if (layer === "surface" && content.length > MEMORY_LIMITS.surfaceContent) {
      errors.content = `表层摘要不能超过 ${MEMORY_LIMITS.surfaceContent} 个字符`;
    }
    if (layer === "deep") {
      const title = memory.draft.title.trim();
      if (!title) errors.title = "请填写标题";
      else if (title.length > MEMORY_LIMITS.deepTitle) {
        errors.title = `标题不能超过 ${MEMORY_LIMITS.deepTitle} 个字符`;
      }
    }
    const importance = Number(memory.draft.importance);
    if (!Number.isInteger(importance) || importance < 1 || importance > 5) {
      errors.importance = "重要度需为 1 到 5 的整数";
    }
    return errors;
  }

  function buildMemoryPayload(creating) {
    const layer = memory.draft.layer === "deep" ? "deep" : "surface";
    const content = memory.draft.content.trim();
    const importance = normalizeImportance(memory.draft.importance);
    if (layer === "surface") {
      const deepIds = sortedIdList(memory.draft.deepIds);
      if (creating) {
        return {
          layer: "surface",
          content,
          importance,
          deep_ids: deepIds,
        };
      }
      const body = { content, importance };
      const baselineIds = memory.selected
        ? sortedIdList(memory.selected.deep_ids)
        : [];
      if (JSON.stringify(deepIds) !== JSON.stringify(baselineIds)) {
        body.deep_ids = deepIds;
      }
      return body;
    }
    const title = memory.draft.title.trim();
    if (creating) {
      return {
        layer: "deep",
        title,
        content,
        importance,
      };
    }
    return { title, content, importance };
  }

  async function submitMemoryForm(event) {
    event.preventDefault();
    if (memory.saving || memory.deleting) return;
    if (!memory.creating && !memory.selected) return;
    if (!memory.creating && !isMemoryDirty()) return;
    readMemoryFormIntoDraft();
    memory.formError = "";
    const errors = validateMemoryDraft();
    memory.fieldErrors = errors;
    renderMemoryErrors();
    if (Object.keys(errors).length > 0) {
      els.memoryErrorSummary.focus({ preventScroll: false });
      return;
    }
    const creating = memory.creating;
    const requestBody = buildMemoryPayload(creating);
    memory.saving = true;
    memory.fieldErrors = {};
    renderMemoryErrors();
    updateMemoryEditorChrome();
    try {
      const saved = creating
        ? await apiRequest("/api/memories", { method: "POST", body: requestBody })
        : await apiRequest(`/api/memories/${encodeURIComponent(String(memory.selectedId))}`, {
            method: "PATCH",
            body: requestBody,
          });
      applySavedMemory(saved, { created: creating });
    } catch (error) {
      memory.saving = false;
      if (error.kind === "auth" || error.kind === "no-token") {
        memory.status = error.kind === "no-token" ? "no-token" : "auth";
        memory.error = error.message;
        resetMemoryLoadedState();
        renderMemoryList();
        renderMemoryControls();
        renderMemoryDetail();
        announce(error.message);
        return;
      }
      if (error.kind === "not-found") {
        const detail = formatMemoryApiDetail(error.detail);
        memory.formError =
          detail && detail !== "记忆不存在"
            ? `保存失败：${detail}。请刷新列表后重试。`
            : "这条记忆已不存在，可能已被删除。请刷新列表后重试。";
      } else if (error.kind === "validation") {
        memory.formError = `保存失败：${error.message || "提交的内容不符合要求，请检查后重试。"}`;
      } else {
        memory.formError = error.message || "保存失败，请稍后重试。";
      }
      renderMemoryErrorRegion();
      updateMemoryEditorChrome();
    }
  }

  function resetMemoryForm() {
    if (memory.saving || memory.deleting) return;
    if (!memory.creating && !memory.selected) return;
    memory.draft = memory.creating
      ? defaultMemoryDraft()
      : draftFromRecord(memory.selected);
    memory.baseline = draftSnapshot(memory.draft);
    memory.fieldErrors = {};
    memory.formError = "";
    setMemorySaveStatus("");
    syncMemoryFormFields();
    resetMemoryDetailScroll();
    focusFirstMemoryField();
  }

  function handleMemoryLayerChange(event) {
    const target = event.target;
    if (!(target instanceof HTMLInputElement)) return;
    if (target.name !== "memory-layer" || !memory.creating) return;
    const next = target.value === "deep" ? "deep" : "surface";
    if (memory.draft.layer === next) return;
    memory.draft.layer = next;
    memory.fieldErrors = {};
    memory.formError = "";
    setMemorySaveStatus("");
    syncMemoryFormFields();
  }

  function handleMemoryTitleInput() {
    memory.draft.title = els.memoryTitle.value;
    clearMemoryFieldError("title");
    clearMemoryFormError();
    setMemorySaveStatus("");
    updateMemoryEditorChrome();
  }

  function handleMemoryContentInput() {
    memory.draft.content = els.memoryContent.value;
    updateMemoryContentCounter();
    clearMemoryFieldError("content");
    clearMemoryFormError();
    setMemorySaveStatus("");
    updateMemoryEditorChrome();
  }

  function handleMemoryImportanceChange() {
    memory.draft.importance = normalizeImportance(els.memoryImportance.value);
    clearMemoryFieldError("importance");
    clearMemoryFormError();
    setMemorySaveStatus("");
    updateMemoryEditorChrome();
  }

  function handleMemoryDeepLinkChange(event) {
    const target = event.target;
    if (!(target instanceof HTMLInputElement) || target.type !== "checkbox") return;
    const id = Number(target.value);
    if (!Number.isFinite(id)) return;
    const current = new Set(normalizeIdList(memory.draft.deepIds));
    if (target.checked) current.add(id);
    else current.delete(id);
    memory.draft.deepIds = Array.from(current).sort((a, b) => a - b);
    clearMemoryFieldError("deep_ids");
    clearMemoryFormError();
    setMemorySaveStatus("");
    updateMemoryEditorChrome();
  }

  function applySelectedRecord(record, options = {}) {
    memory.creating = false;
    memory.selected = record;
    memory.selectedId = String(record.id);
    memory.draft = draftFromRecord(record);
    memory.baseline = draftSnapshot(memory.draft);
    memory.fieldErrors = {};
    memory.formError = "";
    memory.linkedLoadingId = null;
    memory.mobilePane = options.pane === "list" ? "list" : "detail";
  }

  function focusMemoryBack() {
    if (!isMobileLayout() || !els.memoryBack || els.memoryBack.disabled) return;
    window.requestAnimationFrame(() => {
      if (els.memoryBack && els.memoryBack.offsetParent !== null) {
        els.memoryBack.focus({ preventScroll: true });
      }
    });
  }

  async function selectMemoryRecord(item) {
    if (!item || memory.saving || memory.deleting) return;
    const key = String(item.id);
    if (!memory.creating && String(memory.selectedId) === key) {
      if (memory.mobilePane !== "detail") {
        memory.mobilePane = "detail";
        renderMemoryPane();
        focusMemoryBack();
      }
      return;
    }
    if (isMemoryDirty()) {
      const ok = await confirmDiscardMemoryEdits();
      if (!ok) return;
    }
    memory.cache.set(key, item);
    applySelectedRecord(item, { pane: "detail" });
    setMemorySaveStatus("");
    renderMemoryList();
    renderMemoryDetail();
    renderMemoryPane();
    resetMemoryDetailScroll();
    focusMemoryBack();
  }

  async function startCreateMemory() {
    if (!canEditMemory() || memory.saving || memory.deleting) return;
    if (memory.creating) {
      memory.mobilePane = "detail";
      renderMemoryPane();
      focusFirstMemoryField();
      return;
    }
    if (isMemoryDirty()) {
      const ok = await confirmDiscardMemoryEdits();
      if (!ok) return;
    }
    memory.creating = true;
    memory.selected = null;
    memory.selectedId = null;
    memory.draft = defaultMemoryDraft();
    memory.baseline = draftSnapshot(memory.draft);
    memory.fieldErrors = {};
    memory.formError = "";
    memory.linkedLoadingId = null;
    memory.mobilePane = "detail";
    setMemorySaveStatus("");
    renderMemoryList();
    renderMemoryDetail();
    renderMemoryPane();
    resetMemoryDetailScroll();
    window.requestAnimationFrame(() => focusFirstMemoryField());
  }

  async function backToMemoryList() {
    if (memory.saving || memory.deleting) return;
    if (isMemoryDirty()) {
      const ok = await confirmDiscardMemoryEdits();
      if (!ok) return;
      discardMemoryDraft();
    }
    if (memory.creating) {
      memory.creating = false;
      memory.selected = null;
      memory.selectedId = null;
      memory.draft = defaultMemoryDraft();
      memory.baseline = draftSnapshot(memory.draft);
      memory.fieldErrors = {};
      memory.formError = "";
    }
    memory.mobilePane = "list";
    memory.linkedLoadingId = null;
    renderMemoryPane();
    renderMemoryList();
    window.requestAnimationFrame(() => {
      const selectedRow = els.memoryList.querySelector(".memory-row.is-selected");
      let target = selectedRow;
      if (selectedRow) selectedRow.scrollIntoView({ block: "nearest" });
      if (!target && els.memoryNew && !els.memoryNew.disabled && els.memoryNew.offsetParent !== null) {
        target = els.memoryNew;
      }
      if (!target) target = els.memoryListTitle;
      if (target && typeof target.focus === "function") {
        target.focus({ preventScroll: true });
      }
    });
  }

  async function openLinkedSurface(id, trigger) {
    if (memory.saving || memory.deleting || memory.linkedLoadingId !== null) return;
    const requestedId = String(id);
    const requestSelectedId = memory.selectedId;
    const requestCreating = memory.creating;
    const requestMode = els.app.dataset.mode || "chat";
    const requestPane = memory.mobilePane;
    const requestToken = getMemoryToken();
    const isStale = () =>
      memory.linkedLoadingId !== requestedId ||
      memory.selectedId !== requestSelectedId ||
      memory.creating !== requestCreating ||
      memory.mobilePane !== requestPane ||
      (els.app.dataset.mode || "chat") !== requestMode ||
      getMemoryToken() !== requestToken;
    const releaseTrigger = () => {
      if (trigger && document.contains(trigger)) {
        trigger.disabled = false;
        trigger.removeAttribute("aria-busy");
      }
    };
    let item = memory.cache.get(requestedId) || null;
    if (!item) {
      memory.linkedLoadingId = requestedId;
      if (trigger) {
        trigger.disabled = true;
        trigger.setAttribute("aria-busy", "true");
      }
      try {
        const payload = await apiRequest(`/api/memories/${encodeURIComponent(requestedId)}`);
        if (isStale()) {
          if (memory.linkedLoadingId === requestedId) memory.linkedLoadingId = null;
          releaseTrigger();
          return;
        }
        item = normalizeMemoryItem(payload);
        if (item.id === "") {
          const invalid = new Error("服务返回了无法解析的记忆数据。");
          invalid.kind = "bad-response";
          throw invalid;
        }
        memory.cache.set(String(item.id), item);
      } catch (error) {
        const stale = isStale();
        if (memory.linkedLoadingId === requestedId) memory.linkedLoadingId = null;
        releaseTrigger();
        if (stale) return;
        if (error.kind === "auth" || error.kind === "no-token") {
          memory.status = error.kind === "no-token" ? "no-token" : "auth";
          memory.error = error.message;
          resetMemoryLoadedState();
          renderMemoryList();
          renderMemoryControls();
          renderMemoryDetail();
          announce(error.message);
          return;
        }
        if (error.kind === "not-found") {
          memory.formError = "关联的表层记忆已不存在，可能已被删除。";
        } else {
          memory.formError = `无法加载关联的表层记忆：${error.message}`;
        }
        renderMemoryErrorRegion();
        return;
      }
      if (memory.linkedLoadingId === requestedId) memory.linkedLoadingId = null;
    }
    if (isMemoryDirty()) {
      const ok = await confirmDiscardMemoryEdits();
      if (!ok) {
        releaseTrigger();
        return;
      }
    }
    memory.cache.set(String(item.id), item);
    applySelectedRecord(item, { pane: "detail" });
    setMemorySaveStatus("");
    renderMemoryList();
    renderMemoryDetail();
    renderMemoryPane();
    resetMemoryDetailScroll();
    focusMemoryBack();
  }

  function confirmDiscardMemoryEdits() {
    return showMemoryDialog({
      title: "放弃未保存的修改？",
      desc: "当前记忆有未保存的修改，继续操作将丢失这些修改。",
      confirmLabel: "放弃修改",
      cancelLabel: "继续编辑",
      danger: true,
    });
  }

  function discardMemoryDraft() {
    if (memory.creating) {
      memory.draft = defaultMemoryDraft();
    } else if (memory.selected) {
      memory.draft = draftFromRecord(memory.selected);
    } else {
      memory.draft = defaultMemoryDraft();
    }
    memory.baseline = draftSnapshot(memory.draft);
    memory.fieldErrors = {};
    memory.formError = "";
    if (memory.detailMode === "form" && !els.memoryForm.hidden) {
      syncMemoryFormFields();
    } else {
      updateMemoryEditorChrome();
    }
  }

  function showMemoryDialog(options = {}) {
    if (memoryDialogState) return Promise.resolve(false);
    return new Promise((resolve) => {
      const state = {
        resolve,
        onConfirm: typeof options.onConfirm === "function" ? options.onConfirm : null,
        skipOpenerOnSuccess: Boolean(options.skipOpenerOnSuccess),
        busyLabel: options.busyLabel || "处理中…",
        busy: false,
        opener: document.activeElement instanceof HTMLElement ? document.activeElement : null,
      };
      memoryDialogState = state;
      els.memoryDialogTitle.textContent = options.title || "需要确认";
      els.memoryDialogDesc.textContent = options.desc || "";
      els.memoryDialogConfirm.textContent = options.confirmLabel || "确认";
      els.memoryDialogConfirm.className =
        "btn " + (options.danger === false ? "btn-primary" : "btn-danger");
      els.memoryDialogConfirm.disabled = false;
      els.memoryDialogCancel.textContent = options.cancelLabel || "取消";
      els.memoryDialogCancel.disabled = false;
      if (!els.memoryDialog.open) {
        try {
          els.memoryDialog.showModal();
        } catch {
          memoryDialogState = null;
          resolve(false);
          return;
        }
      }
      els.memoryDialogCancel.focus({ preventScroll: true });
    });
  }

  function closeMemoryDialog(result, options = {}) {
    const state = memoryDialogState;
    if (!state) return;
    memoryDialogState = null;
    if (els.memoryDialog.open) els.memoryDialog.close();
    state.resolve(Boolean(result));
    const skipOpener = Boolean(options.skipOpener);
    const focusAfterClose = () => {
      let target = skipOpener ? null : state.opener;
      if (
        !target ||
        !document.contains(target) ||
        (target instanceof HTMLButtonElement && target.disabled) ||
        target.offsetParent === null
      ) {
        const selectedRow = els.memoryList.querySelector(".memory-row.is-selected");
        if (selectedRow && selectedRow.offsetParent !== null) target = selectedRow;
        else if (els.memoryNew && !els.memoryNew.disabled && els.memoryNew.offsetParent !== null) {
          target = els.memoryNew;
        } else if (els.memoryBack && !els.memoryBack.disabled && els.memoryBack.offsetParent !== null) {
          target = els.memoryBack;
        } else {
          target = null;
        }
      }
      if (target && typeof target.focus === "function" && target.offsetParent !== null) {
        if (typeof target.scrollIntoView === "function") {
          target.scrollIntoView({ block: "nearest" });
        }
        target.focus({ preventScroll: true });
      }
    };
    window.requestAnimationFrame(focusAfterClose);
  }

  async function confirmMemoryDialog() {
    const state = memoryDialogState;
    if (!state || state.busy) return;
    if (!state.onConfirm) {
      closeMemoryDialog(true);
      return;
    }
    state.busy = true;
    els.memoryDialogConfirm.disabled = true;
    els.memoryDialogCancel.disabled = true;
    els.memoryDialogConfirm.textContent = state.busyLabel;
    let result = false;
    try {
      result = await state.onConfirm();
    } catch {
      result = false;
    }
    if (memoryDialogState === state) {
      closeMemoryDialog(Boolean(result), {
        skipOpener: Boolean(result) && state.skipOpenerOnSuccess,
      });
    }
  }

  function cancelMemoryDialog() {
    const state = memoryDialogState;
    if (!state || state.busy) return;
    closeMemoryDialog(false);
  }

  async function requestDeleteMemory() {
    if (!memory.selected || memory.creating || memory.saving || memory.deleting) return;
    const record = memory.selected;
    const layerLabel = record.layer === "deep" ? "深层记忆" : "表层记忆";
    const name =
      record.layer === "deep"
        ? previewText(record.title || record.content, 40)
        : previewText(record.content, 40);
    const extra =
      record.layer === "deep" && record.surface_ids.length > 0
        ? `关联的 ${record.surface_ids.length} 条表层记忆会保留，但不再指向它。`
        : "";
    let attempted = false;
    const confirmed = await showMemoryDialog({
      title: `删除这条${layerLabel}？`,
      desc: `将删除${layerLabel}「${name || "未命名"}」。删除后不可恢复。${extra}`,
      confirmLabel: "删除记忆",
      cancelLabel: "取消",
      danger: true,
      busyLabel: "删除中…",
      skipOpenerOnSuccess: true,
      onConfirm: () => {
        attempted = true;
        return performDeleteMemory(record);
      },
    });
    if (!confirmed && attempted && memory.formError) {
      window.requestAnimationFrame(() => {
        if (
          els.memoryFormError &&
          !els.memoryFormError.hidden &&
          !els.memoryForm.hidden
        ) {
          els.memoryFormError.focus({ preventScroll: false });
        }
      });
    }
  }

  async function performDeleteMemory(record) {
    memory.deleting = true;
    updateMemoryEditorChrome();
    try {
      await apiRequest(`/api/memories/${encodeURIComponent(String(record.id))}`, {
        method: "DELETE",
      });
    } catch (error) {
      memory.deleting = false;
      if (error.kind === "not-found") {
        applyDeletedMemory(record);
        return true;
      }
      if (error.kind === "auth" || error.kind === "no-token") {
        memory.status = error.kind === "no-token" ? "no-token" : "auth";
        memory.error = error.message;
        resetMemoryLoadedState();
        renderMemoryList();
        renderMemoryControls();
        renderMemoryDetail();
        return false;
      }
      memory.formError = `删除失败：${error.message}`;
      renderMemoryErrorRegion();
      updateMemoryEditorChrome();
      return false;
    }
    memory.deleting = false;
    applyDeletedMemory(record);
    return true;
  }

  function applyDeletedMemory(record) {
    const key = String(record.id);
    memory.cache.delete(key);
    memory.deleting = false;
    const index = memory.items.findIndex((item) => String(item.id) === key);
    const nextItem =
      index >= 0
        ? memory.items[index + 1] || memory.items[index - 1] || null
        : memory.items[0] || null;
    memory.items = memory.items.filter((item) => String(item.id) !== key);
    memory.deepItems = memory.deepItems.filter((item) => String(item.id) !== key);
    const layer = record.layer === "deep" ? "deep" : "surface";
    memory.counts[layer] = Math.max(0, (memory.counts[layer] || 0) - 1);
    if (index >= 0) memory.total = Math.max(0, memory.total - 1);
    if (record.layer === "deep") {
      const strip = (item) => {
        if (!item || item.layer !== "surface") return;
        item.deep_ids = item.deep_ids.filter((value) => String(value) !== key);
      };
      for (const item of memory.items) strip(item);
      for (const item of memory.cache.values()) strip(item);
    } else {
      const strip = (item) => {
        if (!item || item.layer !== "deep") return;
        item.surface_ids = item.surface_ids.filter((value) => String(value) !== key);
      };
      for (const item of memory.items) strip(item);
      for (const item of memory.cache.values()) strip(item);
      for (const item of memory.deepItems) strip(item);
    }
    memory.fieldErrors = {};
    memory.formError = "";
    setMemorySaveStatus("");
    if (nextItem) {
      applySelectedRecord(nextItem, { pane: isMobileLayout() ? "list" : "detail" });
    } else {
      memory.creating = false;
      memory.selected = null;
      memory.selectedId = null;
      memory.draft = defaultMemoryDraft();
      memory.baseline = draftSnapshot(memory.draft);
      memory.mobilePane = "list";
    }
    renderMemoryList();
    renderMemoryDetail();
    renderMemoryPane();
    if (nextItem) resetMemoryDetailScroll();
    updateMemoryEditorChrome();
    announce("已删除");
    refreshMemoryFromServer();
  }

  function memoryMatchesCurrentView(item) {
    if (memory.layer && item.layer !== memory.layer) return false;
    const q = memory.query.trim().toLowerCase();
    if (!q) return true;
    if (item.layer === "deep") {
      return `${item.title} ${item.content}`.toLowerCase().includes(q);
    }
    return `${item.content} ${item.title}`.toLowerCase().includes(q);
  }

  function syncMemoryLinksAfterSave(saved) {
    if (!saved || saved.layer !== "surface") return;
    const sid = String(saved.id);
    const linked = new Set(normalizeIdList(saved.deep_ids).map(String));
    const update = (item) => {
      if (!item || item.layer !== "deep") return;
      const key = String(item.id);
      const ids = normalizeIdList(item.surface_ids);
      const has = ids.some((value) => String(value) === sid);
      if (linked.has(key) && !has) {
        ids.push(saved.id);
        item.surface_ids = ids;
      } else if (!linked.has(key) && has) {
        item.surface_ids = ids.filter((value) => String(value) !== sid);
      }
    };
    for (const item of memory.items) update(item);
    for (const item of memory.cache.values()) update(item);
    for (const item of memory.deepItems) update(item);
  }

  function setMemorySaveStatus(text) {
    if (!els.memorySaveStatus) return;
    window.clearTimeout(memory.saveStatusTimer);
    memory.saveStatusTimer = null;
    els.memorySaveStatus.textContent = text || "";
    if (text) {
      memory.saveStatusTimer = window.setTimeout(() => {
        memory.saveStatusTimer = null;
        if (els.memorySaveStatus) els.memorySaveStatus.textContent = "";
      }, MEMORY_STATUS_RESET_MS);
    }
  }

  function applySavedMemory(rawSaved, options = {}) {
    const created = Boolean(options.created);
    const saved = normalizeMemoryItem(rawSaved);
    if (saved.id === "") {
      memory.saving = false;
      memory.formError = "服务返回了无法解析的记忆数据，请刷新列表确认。";
      renderMemoryErrorRegion();
      updateMemoryEditorChrome();
      return;
    }
    memory.saving = false;
    memory.cache.set(String(saved.id), saved);
    applySelectedRecord(saved, { pane: "detail" });
    if (created) {
      const layer = saved.layer === "deep" ? "deep" : "surface";
      memory.counts[layer] = (memory.counts[layer] || 0) + 1;
    }
    const matchesView = memoryMatchesCurrentView(saved);
    const existingIndex = memory.items.findIndex(
      (item) => String(item.id) === String(saved.id)
    );
    if (existingIndex >= 0) memory.items.splice(existingIndex, 1);
    if (matchesView) {
      memory.items.unshift(saved);
      if (existingIndex < 0) memory.total += 1;
      if (memory.items.length > 200) memory.items.length = 200;
      memory.resetListScroll = true;
    } else if (existingIndex >= 0) {
      memory.total = Math.max(0, memory.total - 1);
    }
    syncMemoryLinksAfterSave(saved);
    renderMemoryList();
    renderMemoryDetail();
    renderMemoryPane();
    renderMemoryControls();
    window.requestAnimationFrame(revealSelectedMemoryRow);
    setMemorySaveStatus(created ? "已创建" : "已保存");
    refreshMemoryFromServer();
  }

  function handleMemorySearchInput() {
    memory.query = els.memorySearch.value;
    updateMemorySearchClearVisibility();
    window.clearTimeout(memory.searchTimer);
    memory.searchTimer = window.setTimeout(() => {
      memory.searchTimer = null;
      memory.resetListScroll = true;
      loadMemories();
    }, MEMORY_SEARCH_DEBOUNCE_MS);
  }

  function handleMemorySearchKeydown(event) {
    if (event.key !== "Enter" || event.isComposing || event.keyCode === 229) return;
    event.preventDefault();
    if (memory.searchTimer !== null) {
      window.clearTimeout(memory.searchTimer);
      memory.searchTimer = null;
    }
    memory.query = els.memorySearch.value;
    memory.resetListScroll = true;
    loadMemories();
  }

  function handleMemoryRefreshClick() {
    if (memory.searchTimer !== null) {
      window.clearTimeout(memory.searchTimer);
      memory.searchTimer = null;
    }
    refreshMemoryFromServer();
  }

  /* Event wiring ---------------------------------------------------------- */

  els.connectBtn.addEventListener("click", () => {
    if (connStatus === "connected" || connStatus === "connecting") disconnect();
    else connect();
  });

  els.settingsToggle.addEventListener("click", () => {
    setSettingsOpen(els.settingsPanel.hidden);
  });

  document.addEventListener("pointerdown", (event) => {
    if (els.settingsPanel.hidden) return;
    const target = event.target;
    if (
      target instanceof Node &&
      (els.settingsPanel.contains(target) || els.settingsToggle.contains(target))
    ) {
      return;
    }
    setSettingsOpen(false);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || els.confirmDialog.open || els.memoryDialog.open) return;
    if (!els.settingsPanel.hidden) {
      setSettingsOpen(false);
      els.settingsToggle.focus({ preventScroll: true });
      return;
    }
    if (els.activityPanel && els.activityPanel.classList.contains("is-open")) {
      setActivityDrawerOpen(false);
    }
  });

  els.viewTabButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      requestMobileView(btn.dataset.view || "chat", { focus: true });
    });
  });

  els.modeNavButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      requestModeChange(btn.dataset.mode || "chat");
    });
  });

  const skipLink = document.querySelector(".skip-link");
  if (skipLink) {
    skipLink.addEventListener("click", async (event) => {
      event.preventDefault();
      const inChat = els.app.dataset.mobileView === "chat" && els.app.dataset.mode === "chat";
      if (!inChat) {
        await requestMobileView("chat");
        if (!(els.app.dataset.mobileView === "chat" && els.app.dataset.mode === "chat")) {
          return;
        }
      }
      window.requestAnimationFrame(() => els.chatLog.focus({ preventScroll: true }));
    });
  }

  if (els.activityToggle) {
    els.activityToggle.addEventListener("click", () => {
      const open = els.activityPanel
        ? els.activityPanel.classList.contains("is-open")
        : false;
      setActivityDrawerOpen(!open);
    });
  }
  if (els.activityClose) {
    els.activityClose.addEventListener("click", () => {
      setActivityDrawerOpen(false);
    });
  }
  if (els.drawerBackdrop) {
    els.drawerBackdrop.addEventListener("click", () => {
      setActivityDrawerOpen(false);
    });
  }

  els.tokenToggle.addEventListener("click", () => {
    setTokenVisible(els.tokenInput.type === "password");
  });

  els.tokenInput.addEventListener("input", () => {
    writeStoredToken(els.tokenInput.value.trim());
    els.tokenInput.removeAttribute("aria-invalid");
    if (connStatus === "disconnected" && !els.connNotice.hidden) hideConnNotice();
    updateComposer();
    scheduleMemoryRefresh();
  });

  els.tokenInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.isComposing && event.keyCode !== 229) {
      event.preventDefault();
      if (connStatus === "disconnected") connect();
    }
  });

  $("conn-form").addEventListener("submit", (event) => {
    event.preventDefault();
    if (connStatus === "disconnected") connect();
  });

  els.composer.addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessage();
  });

  els.messageInput.addEventListener("input", () => {
    autoGrowComposer();
    updateComposer();
  });

  document.querySelectorAll(".prompt-example").forEach((btn) => {
    btn.addEventListener("click", () => {
      els.messageInput.value = btn.textContent.trim();
      autoGrowComposer();
      updateComposer();
      els.messageInput.focus();
    });
  });

  els.messageInput.addEventListener("keydown", (event) => {
    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.isComposing &&
      event.keyCode !== 229
    ) {
      if (connStatus === "connected" && !busy && els.messageInput.value.trim()) {
        event.preventDefault();
        if (typeof els.composer.requestSubmit === "function") {
          els.composer.requestSubmit();
        } else {
          sendMessage();
        }
      }
    }
  });

  els.cancelBtn.addEventListener("click", () => {
    cancelTurn();
  });

  els.confirmApprove.addEventListener("click", () => resolveConfirm(true));
  els.confirmReject.addEventListener("click", () => resolveConfirm(false));
  els.confirmCancelTurn.addEventListener("click", () => {
    if (!cancelTurn()) return;
    els.confirmApprove.disabled = true;
    els.confirmReject.disabled = true;
    els.confirmCancelTurn.disabled = true;
    els.confirmCancelTurn.textContent = "取消中…";
    if (els.confirmDialog.open) els.confirmDialog.focus({ preventScroll: true });
  });

  els.confirmDialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    resolveConfirm(false);
  });

  els.confirmDialog.addEventListener("close", () => {
    const opener = dialogOpener;
    dialogOpener = null;
    let target =
      opener &&
      document.contains(opener) &&
      !opener.hidden &&
      !(opener instanceof HTMLButtonElement && opener.disabled)
        ? opener
        : els.messageInput;
    if (target === els.messageInput && els.messageInput.offsetParent === null) {
      target =
        document.querySelector('.view-tab[data-view="chat"]') || els.messageInput;
    }
    if (target && typeof target.focus === "function") {
      target.focus({ preventScroll: true });
    }
    if (confirmQueue.length > 0) {
      window.setTimeout(openNextConfirm, 0);
    }
  });

  els.memoryNew.addEventListener("click", () => {
    startCreateMemory();
  });

  els.memoryRefresh.addEventListener("click", handleMemoryRefreshClick);

  els.memorySearch.addEventListener("input", handleMemorySearchInput);
  els.memorySearch.addEventListener("search", handleMemorySearchInput);
  els.memorySearch.addEventListener("keydown", handleMemorySearchKeydown);
  els.memorySearchClear.addEventListener("click", clearMemorySearch);

  els.memoryFilterBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.disabled) return;
      const next = btn.dataset.layer || "";
      if (memory.layer === next) return;
      memory.layer = next;
      memory.resetListScroll = true;
      if (memory.searchTimer !== null) {
        window.clearTimeout(memory.searchTimer);
        memory.searchTimer = null;
      }
      renderMemoryCounts();
      loadMemories();
    });
  });

  els.memoryBack.addEventListener("click", () => {
    backToMemoryList();
  });

  els.memoryForm.addEventListener("submit", submitMemoryForm);
  els.memoryLayerChoice.addEventListener("change", handleMemoryLayerChange);
  els.memoryTitle.addEventListener("input", handleMemoryTitleInput);
  els.memoryContent.addEventListener("input", handleMemoryContentInput);
  els.memoryImportance.addEventListener("change", handleMemoryImportanceChange);
  els.memoryDeepLinks.addEventListener("change", handleMemoryDeepLinkChange);
  els.memoryDeepLinksRetry.addEventListener("click", () => {
    loadDeepMemories({ silent: false });
  });
  els.memoryReset.addEventListener("click", resetMemoryForm);
  els.memoryDelete.addEventListener("click", () => {
    requestDeleteMemory();
  });

  els.memoryErrorSummary.addEventListener("click", (event) => {
    const target = event.target;
    const link =
      target instanceof Element ? target.closest("[data-error-field]") : null;
    if (!(link instanceof HTMLElement) || !els.memoryErrorSummary.contains(link)) return;
    event.preventDefault();
    focusMemoryField(link.dataset.errorField || "");
  });

  els.memoryDialogCancel.addEventListener("click", cancelMemoryDialog);
  els.memoryDialogConfirm.addEventListener("click", confirmMemoryDialog);
  els.memoryDialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    cancelMemoryDialog();
  });
  els.memoryDialog.addEventListener("close", () => {
    if (!memoryDialogState) return;
    const state = memoryDialogState;
    memoryDialogState = null;
    state.resolve(false);
  });
  els.memoryDialog.addEventListener("click", (event) => {
    if (event.target !== els.memoryDialog) return;
    const rect = els.memoryDialog.getBoundingClientRect();
    const inside =
      event.clientX >= rect.left &&
      event.clientX <= rect.right &&
      event.clientY >= rect.top &&
      event.clientY <= rect.bottom;
    if (!inside) cancelMemoryDialog();
  });

  window.addEventListener("resize", () => {
    autoGrowComposer();
    if (!isTabletLayout()) setActivityDrawerOpen(false);
  });

  /* Init ------------------------------------------------------------------ */

  function init() {
    const urlToken = (query.get("token") || "").trim();
    const storedToken = readStoredToken();
    const initialToken = urlToken || storedToken;

    els.tokenInput.value = initialToken;
    if (initialToken) writeStoredToken(initialToken);
    if (urlToken) stripTokenFromUrl();
    els.sessionLabel.textContent = `会话 ${sessionId}`;
    els.wsUrl.textContent = displayWsUrl();
    initAgentTeam();
    setMobileView("chat");
    setActivityDrawerOpen(false);

    if (urlToken) {
      setSettingsOpen(false);
    } else {
      setSettingsOpen(true);
    }

    setConnStatus("disconnected");
    autoGrowComposer();

    if (urlToken) connect();
  }

  init();
})();
