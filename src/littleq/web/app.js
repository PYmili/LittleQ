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

  const AGENT_ORDER = ["manager", "emotion", "identity", "safety", "plan", "developer"];

  const AGENT_ROLES = {
    manager: { name: "总指挥", tag: "Manager" },
    emotion: { name: "情感分析", tag: "Emotion" },
    identity: { name: "身份认知", tag: "Identity" },
    safety: { name: "安全审查", tag: "Safety" },
    plan: { name: "任务规划", tag: "Plan" },
    developer: { name: "软件开发", tag: "Developer" },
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

  function setMobileView(view, { focus = false } = {}) {
    const allowed = ["chat", "team", "activity"];
    const next = allowed.includes(view) ? view : "chat";
    const prev = els.app.dataset.mobileView || "chat";
    if (prev === "chat" && next !== "chat") {
      savedChatScroll = {
        top: els.chatLog.scrollTop,
        nearBottom: isChatNearBottom(),
      };
    }
    els.app.dataset.mobileView = next;
    document.querySelectorAll(".view-tab").forEach((btn) => {
      const active = btn.dataset.view === next;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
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
  }

  function isTabletLayout() {
    return window.matchMedia("(min-width: 768px) and (max-width: 1279px)").matches;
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
    if (event.key !== "Escape" || els.confirmDialog.open) return;
    if (!els.settingsPanel.hidden) {
      setSettingsOpen(false);
      els.settingsToggle.focus({ preventScroll: true });
      return;
    }
    if (els.activityPanel && els.activityPanel.classList.contains("is-open")) {
      setActivityDrawerOpen(false);
    }
  });

  document.querySelectorAll(".view-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      setMobileView(btn.dataset.view || "chat", { focus: true });
    });
  });

  const skipLink = document.querySelector(".skip-link");
  if (skipLink) {
    skipLink.addEventListener("click", (event) => {
      event.preventDefault();
      if (els.app.dataset.mobileView !== "chat") setMobileView("chat");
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
