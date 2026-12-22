import { createBattleScene } from "./scene.js";

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

const LEGACY_TOKEN_STORAGE_KEYS = [
  "tankgo_student_token",
  "tankgo_teacher_token",
];

function clearLegacyStoredTokens() {
  try {
    for (const key of LEGACY_TOKEN_STORAGE_KEYS) {
      localStorage.removeItem(key);
    }
  } catch {
    // Ignore storage access errors in restricted environments
  }
}

const MAX_ONNX_BYTES = 10 * 1024 * 1024;
const DEFAULT_MAX_TICKS = 120;

function getTankClassMeta(tank) {
  const isSniper = tank?.tank_class === "sniper" || (tank?.tank_class == null && tank?.slot === 1);
  const fireCooldown = Number(tank?.fire_cooldown ?? (isSniper ? 3 : 2));
  return {
    isSniper,
    tankClass: tank?.tank_class || (isSniper ? "sniper" : "assault"),
    classLabel: tank?.class_label || (isSniper ? "远程狙击" : "重甲突击"),
    shortTag: isSniper ? "狙击" : "重甲",
    maxHp: Math.max(1, Number(tank?.max_hp ?? (isSniper ? 3 : 6))),
    fireRange: Number(tank?.fire_range ?? (isSniper ? 9 : 5)),
    fireCooldown,
    reloadMax: Number(tank?.reload_max ?? Math.max(1, fireCooldown - 1)),
  };
}

function formatInputMode(mode) {
  switch (String(mode || "").toLowerCase()) {
    case "grid":
      return "Grid 14ch";
    case "grid_v2":
      return "Grid 18ch";
    case "grid_v3":
      return "Grid 22ch (v3)";
    case "joint_hadt":
      return "Light-HADT 联合双控";
    case "vector":
      return "Vector 20d";
    case "vector_v2":
      return "Vector 36d";
    default:
      return mode ? String(mode).toUpperCase() : "—";
  }
}

function formatActionDim(actionDim) {
  const dim = Number(actionDim);
  if (dim === 7) return "7-Action";
  if (dim === 6) return "6-Action";
  return "";
}

const MODEL_CLASSES = ["assault", "sniper"].map((tank_class) => getTankClassMeta({ tank_class }));
const MODEL_STATUS = {
  ready: { label: "已就绪", className: "is-ready" },
  partial: { label: "部分就绪", className: "is-partial" },
  outdated: { label: "需升级", className: "is-paused" },
  missing: { label: "待上传", className: "is-missing" },
};
const PARTIAL_MODEL_NOTICE = "部分就绪：请为未就绪兵种上传 ONNX 模型，或在下方上传双兵种通用模型。";

const state = {
  env: "student",
  studentTeam: null,
  teacherAuth: false,
  teacherInfo: null,
  teacherSquad: null,
  teacherDashboard: null,
  overview: null,
  historyMode: "ranked",
  challengeMode: "ranked",
  tacticalOverlay: false,
  watchingMatchId: null,
  watchingMatchDetail: null,
  retainedFinishedMatchId: null,
  lastLiveIds: new Set(),
  liveEventsByMatch: new Map(),
  lastAliveSnapshot: { matchId: null, tick: -1, map: new Map() },
  killBannerTimer: null,
  breakdownMatch: null,
  sse: {
    matchId: null,
    source: null,
    connected: false,
    failed: false,
  },
  scene: null,
  toastTimer: null,
  pollTimer: null,
  lastOverviewPollAt: 0,
  isPolling: false,
  authMode: "login",
  pendingConfirmAction: null,
  replay: {
    active: false,
    match: null,
    frames: [],
    allEvents: [],
    markers: [],
    index: 0,
    playing: false,
    speed: 1,
    timer: null,
  },
};

function escapeHtml(value) {
  return String(value ?? "").replace(
    /[&<>"']/g,
    (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char],
  );
}

function formatTeamDisplay(name, isTeacher, suffix = "（官方）") {
  const clean = String(name || "待命");
  if (!isTeacher || clean.includes("教师")) return clean;
  return `${clean}${suffix}`;
}

function formatTime(iso) {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

function formatShape(shape) {
  if (!shape) return "—";
  if (Array.isArray(shape)) return `[${shape.join(", ")}]`;
  return String(shape);
}

function formatWinRate(team) {
  if (!team || !team.games) return 0;
  if (typeof team.win_rate === "number" && Number.isFinite(team.win_rate)) {
    return Math.round(team.win_rate);
  }
  return Math.round(((team.wins + (team.draws || 0) * 0.5) / team.games) * 100);
}

function formatDelta(delta) {
  const value = Math.round(Number(delta || 0));
  if (value > 0) return { text: `+${value}`, cls: "is-up" };
  if (value < 0) return { text: `${value}`, cls: "is-down" };
  return { text: "0", cls: "is-flat" };
}

function formatStreakCell(team) {
  const form = Array.isArray(team.recent_form) ? team.recent_form.slice(-5) : [];
  const streak = Number(team.streak || 0);
  const dots = form
    .map((item) => {
      const cls = item === "W" ? "is-win" : item === "L" ? "is-loss" : "is-draw";
      const label = item === "W" ? "胜" : item === "L" ? "负" : "平";
      return `<i class="streak-dot ${cls}" title="${label}"></i>`;
    })
    .join("");
  const streakBadge =
    streak >= 2
      ? `<span class="streak-pill">${streak}连胜</span>`
      : streak <= -2
        ? `<span class="badge badge-red">${Math.abs(streak)}连败</span>`
        : "";
  if (!dots && !streakBadge) {
    return '<span class="delta is-flat">—</span>';
  }
  return `<div class="streak-group">${dots}${streakBadge}</div>`;
}

function showToast(message, type = "info") {
  const toast = $("#toast");
  if (!toast) return;
  toast.textContent = message;
  toast.className = `toast is-visible is-${type}`;
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => {
    toast.classList.remove("is-visible");
  }, 3400);
}

function setInlineAlert(el, message, type = "info") {
  if (!el) return;
  if (!message) {
    el.hidden = true;
    el.textContent = "";
    el.className = "inline-alert";
    return;
  }
  el.hidden = false;
  el.textContent = message;
  el.className = `inline-alert is-${type}`;
}

function openModal(id) {
  const modal = document.getElementById(id);
  if (!modal) return;
  modal.hidden = false;
  const focusable = modal.querySelector("input:not([hidden]), select, button.btn-primary");
  if (focusable) setTimeout(() => focusable.focus(), 20);
}

function closeModal(id) {
  const modal = document.getElementById(id);
  if (!modal) return;
  modal.hidden = true;
}

function openConfirmDialog({ title, message, confirmLabel = "确认执行", onConfirm }) {
  $("#confirm-modal-title").textContent = title;
  $("#confirm-modal-message").textContent = message;
  $("#confirm-modal-ok").textContent = confirmLabel;
  state.pendingConfirmAction = onConfirm;
  openModal("confirm-modal");
}

async function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});

  const isFormData = options.body instanceof FormData;
  if (options.body && !isFormData && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(url, {
    credentials: "same-origin",
    cache: "no-store",
    ...options,
    headers,
  });

  let payload = {};
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    try {
      payload = await response.json();
    } catch {
      payload = {};
    }
  } else {
    const text = await response.text();
    payload = text ? { error: text } : {};
  }

  if (!response.ok) {
    if (response.status === 401 && url.startsWith("/api/teacher/") && !url.endsWith("/login")) {
      state.teacherAuth = false;
      state.teacherInfo = null;
      clearLegacyStoredTokens();
      updateTopbarAuth();
      if (state.env === "teacher") {
        setEnvironment("student");
        openModal("teacher-auth-modal");
      }
    }
    throw new Error(payload.error || `请求失败 (${response.status})`);
  }
  return payload;
}

/* ==================== 环境切换 ==================== */

function setEnvironment(targetEnv) {
  if (targetEnv === "teacher" && !state.teacherAuth) {
    setInlineAlert($("#teacher-auth-error"), "");
    openModal("teacher-auth-modal");
    return;
  }

  state.env = targetEnv;
  document.body.dataset.env = targetEnv;

  const isTeacher = targetEnv === "teacher";
  $("#student-view").hidden = isTeacher;
  $("#teacher-view").hidden = !isTeacher;
  $("#env-student-btn").classList.toggle("is-active", !isTeacher);
  $("#env-teacher-btn").classList.toggle("is-active", isTeacher);
  $("#brand-subtitle").textContent = isTeacher ? "教师管理工作台" : "AI 坦克对抗赛场";

  if (isTeacher) {
    state.scene?.setPausedRendering?.(true);
    disconnectLiveStream();
    refreshTeacherDashboard();
  } else {
    state.scene?.setPausedRendering?.(false);
    refreshAll(true);
  }
}

/* ==================== 顶部栏 & 身份状态 ==================== */

function updateTopbarAuth() {
  const authedStudent = Boolean(state.studentTeam);
  $("#topbar-student-chip").hidden = !authedStudent;
  $("#topbar-student-auth-btn").hidden = authedStudent;
  $("#topbar-teacher-logout-btn").hidden = !state.teacherAuth;

  if (state.studentTeam) {
    const name = state.studentTeam.team_name || "我的队伍";
    const rd = Number.isFinite(Number(state.studentTeam.rating_rd)) ? Math.round(Number(state.studentTeam.rating_rd)) : null;
    $("#topbar-student-avatar").textContent = name.slice(0, 1).toUpperCase();
    $("#topbar-student-name").textContent = name;
    const metaEl = $("#topbar-student-meta");
    metaEl.textContent = `${Math.round(state.studentTeam.rating ?? 1200)} 分`;
    metaEl.title = rd != null ? `Glicko-2 天梯分（不确定度 RD ±${rd}）` : "Glicko-2 天梯分";
  }
}

function getTeamModelStatus(team) {
  if (Object.hasOwn(MODEL_STATUS, team?.model_status)) return team.model_status;
  const mode = team?.models?.mode;
  if (mode === "split" || mode === "shared") return "ready";
  if (Object.hasOwn(MODEL_STATUS, mode)) return mode;
  return team?.model_ready ? "ready" : "missing";
}

function getTeamModels(team) {
  if (team?.models) return team.models;
  const status = getTeamModelStatus(team);
  if (status === "missing" || status === "partial") return { mode: status };
  const legacy = team.model;
  const shared = {
    status,
    dedicated: false,
    filename: team.model_filename ?? legacy?.filename,
    input_mode: team.model_input_mode ?? legacy?.input_mode,
    parameter_count: team.model_parameter_count ?? legacy?.parameter_count,
    smoke_latency_ms: team.model_smoke_latency_ms ?? legacy?.smoke_latency_ms,
    updated_at: legacy?.uploaded_at ?? team.model_uploaded_at,
  };
  return { mode: status === "ready" ? "shared" : status, assault: shared, sniper: shared };
}

function getSplitModelTitle(models) {
  if (models?.mode !== "split") return "";
  return MODEL_CLASSES
    .map(({ tankClass, classLabel }) => `${classLabel}: ${models[tankClass]?.filename || "—"}`)
    .join(" | ");
}

function getTeamModelNotice(team) {
  const status = getTeamModelStatus(team);
  if (status === "partial") return PARTIAL_MODEL_NOTICE;
  if (status === "outdated") {
    return team.model_notice || "模型需升级至 15×15 规范，请重新上传 .onnx。";
  }
  return "";
}

function renderTeamModelBadges(team) {
  const status = getTeamModelStatus(team);
  const { label, className } = MODEL_STATUS[status];
  const notice = status === "partial" ? getTeamMatchModelError(team) : getTeamModelNotice(team) || team.model_notice;
  const models = getTeamModels(team);
  const splitTitle = getSplitModelTitle(team.models);
  const slotModels = [models?.assault, models?.sniper].filter(Boolean);
  const hasV3 = slotModels.some((m) => String(m?.input_mode || "").toLowerCase() === "grid_v3");
  const hasHadt = slotModels.some((m) => String(m?.input_mode || "").toLowerCase() === "joint_hadt");
  const has7Act = slotModels.some((m) => Number(m?.action_dim) === 7);
  return `
    <span class="status-pill ${className}" title="${escapeHtml(notice)}">${label}</span>
    ${splitTitle ? `<span class="badge badge-neutral" title="${escapeHtml(splitTitle)}">双模型</span>` : ""}
    ${hasHadt ? '<span class="badge badge-indigo" title="Light-HADT 2v2 自回归联合双控模型">Light-HADT 联合双控</span>' : ""}
    ${hasV3 ? '<span class="badge badge-indigo" title="V2.0 22通道 180°规范化网格输入">Grid 22ch (v3)</span>' : ""}
    ${has7Act ? '<span class="badge badge-blue" title="V2.0 7动作显式选靶输出">7-Action</span>' : ""}
  `;
}

function modelSlotMarkup({ tankClass, classLabel, maxHp, fireRange, fireCooldown, reloadMax }) {
  const perk = tankClass === "sniper" ? "≥6格 2伤暴击" : "可破砖墙";
  return `
    <section class="model-slot" data-model-slot="${tankClass}">
      <div class="model-slot-heading">
        <h4>${classLabel}</h4>
        <p class="form-hint tabular" title="${escapeHtml(`${classLabel}：开局满弹，射后装填 ${reloadMax} 回合（每 ${fireCooldown} 回合 1 炮）· ${perk}`)}">HP ${maxHp} · 射程 ${fireRange} · 装填 ${reloadMax}T · ${perk}</p>
      </div>
      <div class="model-slot-meta"></div>
    </section>
  `;
}

function renderModelSlots(grid, models) {
  const key = JSON.stringify(models);
  if (grid.dataset.renderedKey === key) return;
  grid.dataset.renderedKey = key;
  for (const { tankClass } of MODEL_CLASSES) {
    const model = models[tankClass];
    const status = model?.status ?? "missing";
    const { className } = MODEL_STATUS[status];
    const label = status === "ready"
      ? (model.dedicated ? "独立模型已就绪" : "通用模型已就绪")
      : status === "outdated" ? "旧版需升级" : "待上传";
    const filename = model?.filename || "—";
    const parameters = Number.isFinite(model?.parameter_count)
      ? model.parameter_count.toLocaleString("zh-CN")
      : "—";
    const latency = Number.isFinite(model?.smoke_latency_ms)
      ? `${model.smoke_latency_ms.toFixed(1)} ms`
      : "—";
    const actionBadge = formatActionDim(model?.action_dim);
    grid.querySelector(`[data-model-slot="${tankClass}"] .model-slot-meta`).innerHTML = `
      <div class="model-badges">
        <span class="status-pill ${className}">${label}</span>
        ${actionBadge ? `<span class="badge ${Number(model?.action_dim) === 7 ? "badge-blue" : "badge-neutral"}">${actionBadge}</span>` : ""}
      </div>
      <dl class="model-slot-details">
        <div class="model-slot-file">
          <dt>模型文件</dt>
          <dd class="model-file-name" title="${escapeHtml(filename)}">${escapeHtml(filename)}</dd>
        </div>
        <div><dt>输入模式</dt><dd>${escapeHtml(formatInputMode(model?.input_mode))}</dd></div>
        <div><dt>参数量</dt><dd>${parameters}</dd></div>
        <div><dt>试跑耗时</dt><dd>${latency}</dd></div>
      </dl>
    `;
  }
}

function renderModelPanel(panel, team) {
  const notice = panel.querySelector(".model-panel-notice");
  const message = getTeamModelNotice(team);
  if (notice.textContent !== message) notice.textContent = message;
  notice.hidden = !message;
  renderModelSlots(panel.querySelector(".model-slot-grid"), getTeamModels(team));
}

function teamModelOption(team) {
  const status = getTeamModelStatus(team);
  const splitTitle = getSplitModelTitle(team.models);
  const teamName = formatTeamDisplay(team.team_name, team.is_teacher);
  const rating = Math.round(team.rating ?? 1200);
  return {
    value: team.id,
    label: `${teamName} · ${rating} 分${status === "partial" ? " · 部分就绪" : ""}${splitTitle ? " · 双模型" : ""}`,
    disabled: status !== "ready",
    title: splitTitle || getTeamMatchModelError(team),
  };
}

function getStudentOpponentOptions() {
  return (state.overview?.leaderboard || [])
    .filter((team) =>
      team.id !== state.studentTeam.id
      && team.enabled !== false
      && ["ready", "partial"].includes(getTeamModelStatus(team)),
    )
    .map((team) => teamModelOption(team));
}

function getTeamMatchModelError(team) {
  const status = getTeamModelStatus(team);
  if (status === "ready") return "";
  const name = `队伍「${team.team_name}」`;
  if (status === "partial") {
    const pending = MODEL_CLASSES
      .filter(({ tankClass }) => team.models?.[tankClass]?.status !== "ready")
      .map(({ classLabel }) => classLabel);
    const detail = team.models && pending.length ? `（${pending.join("、")}尚未就绪）` : "";
    return `${name}的模型部分就绪${detail}，请先完成双兵种模型配置。`;
  }
  if (status === "outdated") return `${name}的模型需要升级，请重新上传符合 15×15 规范的 ONNX 模型。`;
  return `${name}尚未上传有效的 ONNX 模型。`;
}

function syncSelectOptions(selectEl, options, placeholder) {
  if (!selectEl) return;
  const currentValue = selectEl.value;
  const serialized = JSON.stringify({ placeholder, options });
  if (selectEl.dataset.renderedKey === serialized) return;
  selectEl.dataset.renderedKey = serialized;

  const html = [
    placeholder ? `<option value="">${escapeHtml(placeholder)}</option>` : "",
    ...options.map((opt) =>
      `<option value="${escapeHtml(opt.value)}"${opt.disabled ? " disabled" : ""} title="${escapeHtml(opt.title)}">${escapeHtml(opt.label)}</option>`,
    ),
  ].join("");
  selectEl.innerHTML = html;

  if (currentValue && options.some((opt) => opt.value === currentValue && !opt.disabled)) {
    selectEl.value = currentValue;
  } else {
    selectEl.value = placeholder ? "" : options.find((opt) => !opt.disabled)?.value ?? "";
  }
}

function renderStudentPanel() {
  const guestBox = $("#student-guest-box");
  const authedBox = $("#student-authed-box");
  const badge = $("#student-panel-badge");

  if (!state.studentTeam) {
    guestBox.hidden = false;
    authedBox.hidden = true;
    badge.innerHTML = '<span class="badge badge-neutral">未登录</span>';
    return;
  }

  guestBox.hidden = true;
  authedBox.hidden = false;

  const team = state.studentTeam;
  badge.innerHTML = renderTeamModelBadges(team);

  const name = team.team_name || "学生队伍";
  const rd = Number.isFinite(Number(team.rating_rd)) ? Math.round(Number(team.rating_rd)) : null;
  $("#my-team-avatar").textContent = name.slice(0, 1).toUpperCase();
  $("#my-team-name").textContent = name;
  $("#my-team-record").textContent = `${team.wins || 0}胜 ${team.draws || 0}平 ${team.losses || 0}负 · 胜率 ${formatWinRate(team)}%`;
  $("#my-team-rank").textContent = team.rank_qualified === false ? "待定级" : team.rank ? `#${team.rank}` : "—";
  const eloEl = $("#my-team-elo");
  eloEl.textContent = String(Math.round(team.rating ?? 1200));
  eloEl.title = rd != null ? `Glicko-2 不确定度 RD ±${rd}` : "Glicko-2 天梯分";

  renderModelPanel($("#student-model-panel"), team);

  const opponents = getStudentOpponentOptions();
  const hasReadyOpponent = opponents.some((option) => !option.disabled);
  const selfReady = getTeamModelStatus(team) === "ready";

  syncSelectOptions(
    $("#quick-opponent-select"),
    opponents,
    hasReadyOpponent ? "选择对手队伍…" : "暂无已就绪的对手",
  );
  $("#quick-challenge-btn").disabled = !selfReady || !hasReadyOpponent;
  const matchmakeBtn = $("#quick-matchmake-btn");
  if (matchmakeBtn) matchmakeBtn.disabled = !selfReady || !hasReadyOpponent;
  syncChallengeModeUI();
}

function syncChallengeModeUI() {
  const isRanked = state.challengeMode === "ranked";
  for (const containerId of ["#quick-mode-toggle", "#challenge-mode-toggle"]) {
    const group = $(containerId);
    if (!group) continue;
    group.querySelectorAll("[data-ranked]").forEach((btn) => {
      const active = (btn.dataset.ranked === "true") === isRanked;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
  }
  const quickSeed = $("#quick-practice-seed-field");
  if (quickSeed) quickSeed.hidden = isRanked;
  const modalSeed = $("#challenge-practice-seed-field");
  if (modalSeed) modalSeed.hidden = isRanked;

  const quickHint = $("#quick-challenge-hint");
  if (quickHint) {
    quickHint.textContent = isRanked
      ? "排位赛由服务器生成两张独立随机地图并先后手换边，以 Bo2 双图换边总分结算 Glicko-2 天梯分。"
      : "练习赛不计入天梯分与 RD，可选填固定地图 Seed 用于复现与模型调优。";
  }
  const quickBtn = $("#quick-challenge-btn");
  if (quickBtn) quickBtn.textContent = isRanked ? "发起排位赛 (Bo2 双图换边)" : "发起练习赛 (不计分)";
  const modalSubmit = $("#challenge-submit-btn");
  if (modalSubmit) modalSubmit.textContent = isRanked ? "发起排位 Bo2" : "发起练习赛";
  const quickMmBtn = $("#quick-matchmake-btn");
  if (quickMmBtn) quickMmBtn.textContent = isRanked ? "自动匹配相近对手 (排位)" : "自动匹配相近对手 (练习)";
  const modalMmBtn = $("#challenge-matchmake-btn");
  if (modalMmBtn) modalMmBtn.textContent = isRanked ? "自动匹配相近对手 (排位)" : "自动匹配相近对手 (练习)";
}

/* ==================== 实时对决切换条 ==================== */

function renderLiveStrip(liveMatches) {
  const count = liveMatches.length;
  const badge = $("#live-count-badge");
  badge.className = count > 0 ? "badge badge-green" : "badge badge-neutral";
  badge.innerHTML = `${count > 0 ? '<i class="live-dot"></i>' : ""}<span>${count} 场进行中</span>`;

  const dot = $("#stat-live-dot");
  if (dot) dot.classList.toggle("is-idle", count === 0);

  const listEl = $("#live-match-list");
  const emptyEl = $("#live-strip-empty");

  if (!count) {
    listEl.innerHTML = "";
    emptyEl.hidden = false;
    return;
  }

  emptyEl.hidden = true;
  listEl.innerHTML = liveMatches
    .map((match) => {
      const isWatching = !state.replay.active && state.watchingMatchId === match.id;
      const maxTicks = Math.max(1, Number(match.max_ticks || DEFAULT_MAX_TICKS));
      const tick = Number(match.tick || 0);
      const pct = Math.min(100, Math.round((tick / maxTicks) * 100));
      const aliveGreen = match.alive_tanks?.[0] ?? 0;
      const aliveOrange = match.alive_tanks?.[1] ?? 0;
      const homeScore = match.home_score ?? match.score?.[match.home_side ?? 0] ?? 0;
      const awayScore = match.away_score ?? match.score?.[1 - (match.home_side ?? 0)] ?? 0;
      const homeLabel = formatTeamDisplay(match.home_name, match.home_is_teacher, " · 官方");
      const awayLabel = formatTeamDisplay(match.away_name, match.away_is_teacher, " · 官方");

      return `
        <button type="button" class="live-match-card ${isWatching ? "is-watching" : "is-background"}" data-watch-match="${escapeHtml(match.id)}">
          <div class="live-card-top">
            <span class="live-card-id mono">
              <i class="live-dot ${match.paused ? "is-idle" : ""}"></i>
              #${escapeHtml(String(match.id).slice(0, 8).toUpperCase())}
            </span>
            <span class="badge ${isWatching ? "badge-watching" : match.paused ? "badge-orange" : "badge-background"}">
              ${isWatching ? "正在观看" : match.paused ? "已暂停" : "后台进行中"}
            </span>
          </div>
          <div class="live-teams">
            <span class="live-team-name" title="${escapeHtml(homeLabel)}">${escapeHtml(homeLabel)}</span>
            <span class="live-score tabular">${homeScore} : ${awayScore}</span>
            <span class="live-team-name" title="${escapeHtml(awayLabel)}">${escapeHtml(awayLabel)}</span>
          </div>
          <div class="live-progress"><span class="live-progress-fill" style="width:${pct}%"></span></div>
          <div class="live-card-foot">
            <span class="tabular">存活 绿 ${aliveGreen} · 橙 ${aliveOrange}</span>
            <span class="live-turn tabular">回合 ${String(tick).padStart(2, "0")} / ${maxTicks}</span>
          </div>
        </button>
      `;
    })
    .join("");
}

/* ==================== 3D 赛场与计分板 ==================== */

function showKillBanner(badge, message, variant = "") {
  const el = $("#kill-banner");
  if (!el) return;
  el.className = `kill-banner ${variant}`.trim();
  el.innerHTML = `<span class="kill-banner-badge">${escapeHtml(badge)}</span><span>${escapeHtml(message)}</span>`;
  el.hidden = false;
  clearTimeout(state.killBannerTimer);
  state.killBannerTimer = setTimeout(() => {
    el.hidden = true;
  }, 2400);
}

function updateArenaV2Hud(arena) {
  const strip = $("#arena-v2-status");
  const kothEl = $("#hud-koth-pill");
  const hazardEl = $("#hud-hazard-pill");
  const hqEl = $("#hud-hq-pill");
  if (!strip) return;

  if (!arena) {
    strip.hidden = true;
    return;
  }

  let anyVisible = false;

  if (Array.isArray(arena.koth_ticks)) {
    const g = Number(arena.koth_ticks[0] || 0);
    const o = Number(arena.koth_ticks[1] || 0);
    const ctrl = arena.koth_controller ?? arena.koth_owner;
    if (g > 0 || o > 0 || ctrl === 0 || ctrl === 1) {
      kothEl.hidden = false;
      kothEl.className = `v2-hud-pill ${ctrl === 0 ? "is-green" : ctrl === 1 ? "is-orange" : ""}`.trim();
      kothEl.textContent = `中心据点 绿 ${g}/25 · 橙 ${o}/25`;
      anyVisible = true;
    } else {
      kothEl.hidden = true;
    }
  } else {
    kothEl.hidden = true;
  }

  const hazardRing = Number(arena.hazard_ring || 0);
  if (hazardRing > 0) {
    hazardEl.hidden = false;
    hazardEl.textContent = `缩圈毒圈 R${hazardRing}`;
    anyVisible = true;
  } else {
    hazardEl.hidden = true;
  }

  if (Array.isArray(arena.base_capture)) {
    const c0 = Number(arena.base_capture[0] || 0);
    const c1 = Number(arena.base_capture[1] || 0);
    if (c0 > 0 || c1 > 0) {
      hqEl.hidden = false;
      hqEl.textContent = c0 >= c1 ? `绿方攻占基地 ${c0}/3` : `橙方攻占基地 ${c1}/3`;
      anyVisible = true;
    } else {
      hqEl.hidden = true;
    }
  } else {
    hqEl.hidden = true;
  }

  strip.hidden = !anyVisible;
}

function renderArenaFrame(arena, meta = {}) {
  const {
    matchId = "waiting",
    statusLabel: rawStatusLabel = "待开赛",
    hudClass = "",
    homeIsTeacher = false,
    awayIsTeacher = false,
    isReplay = false,
    paused = false,
    cumulativeEvents = null,
    seriesSummary = null,
  } = meta;

  const bo2ForHud = seriesSummary ? getBo2Summary({ series_summary: seriesSummary }) : getBo2Summary(arena);
  const statusLabel = rawStatusLabel === "已结束" && bo2ForHud ? formatBo2CompactHud(bo2ForHud) : rawStatusLabel;

  const pill = $("#live-pill");
  pill.className = `hud-live-pill ${hudClass}`.trim();
  pill.innerHTML = `${hudClass === "is-live" ? '<i class="live-dot"></i>' : ""}${escapeHtml(statusLabel)}`;

  if (!arena) {
    $("#match-id").textContent = "MATCH —";
    $("#match-seed").textContent = "SEED —";
    $("#match-clock").textContent = "00:00";
    $("#home-team-name").textContent = "绿方待命";
    $("#away-team-name").textContent = "橙方待命";
    $("#home-team-model").textContent = "等待对局启动";
    $("#away-team-model").textContent = "等待对局启动";
    $("#home-score").textContent = "0";
    $("#away-score").textContent = "0";
    $("#tick-counter").textContent = "00";
    $("#tick-total").textContent = String(DEFAULT_MAX_TICKS);
    $("#tick-readout").textContent = "等待对局开始";
    $("#aside-round").textContent = "15×15 STANDBY";
    $("#roster").innerHTML = '<div class="empty-state empty-state-compact"><small>选择或发起对局后显示双方重甲与狙击单位状态</small></div>';
    $("#event-list").innerHTML = '<div class="empty-state empty-state-compact"><small>开赛后实时记录击毁与得分事件</small></div>';
    $("#event-count").textContent = "0 条";
    updateArenaV2Hud(null);
    const kb = $("#kill-banner");
    if (kb) kb.hidden = true;
    state.scene?.update(null, "waiting", { paused: false });
    return;
  }

  state.scene?.update(arena, matchId, { paused });
  updateArenaV2Hud(arena);

  const homeSide = arena.home_side ?? 0;
  const homeScore = arena.score?.[homeSide] ?? 0;
  const awayScore = arena.score?.[1 - homeSide] ?? 0;
  const tick = Number(arena.tick ?? 0);
  const maxTicks = Number(arena.max_ticks ?? DEFAULT_MAX_TICKS);
  const boardSize = Number(arena.board_size ?? 15);
  const tickSec = Number(arena.tick_interval || 0.4);

  $("#match-id").textContent = `MATCH ${String(matchId).replace(/^replay-/, "").slice(0, 8).toUpperCase()}`;
  $("#match-seed").textContent = `SEED ${arena.seed ?? "—"}`;
  const secs = Math.floor(tick * tickSec);
  $("#match-clock").textContent = `${String(Math.floor(secs / 60)).padStart(2, "0")}:${String(secs % 60).padStart(2, "0")}`;

  $("#home-team-name").textContent = formatTeamDisplay(arena.home || "主队", homeIsTeacher, " · 官方");
  $("#away-team-name").textContent = formatTeamDisplay(arena.away || "客队", awayIsTeacher, " · 官方");
  $("#home-team-model").textContent = homeSide === 0 ? "绿方 · 重甲突击 + 远程狙击" : "橙方 · 重甲突击 + 远程狙击";
  $("#away-team-model").textContent = homeSide === 1 ? "绿方 · 重甲突击 + 远程狙击" : "橙方 · 重甲突击 + 远程狙击";

  const homeBlock = $("#home-score-block");
  const awayBlock = $("#away-score-block");
  homeBlock.classList.toggle("team-green", homeSide === 0);
  homeBlock.classList.toggle("team-orange", homeSide === 1);
  awayBlock.classList.toggle("team-green", homeSide === 1);
  awayBlock.classList.toggle("team-orange", homeSide === 0);

  $("#home-score").textContent = String(homeScore);
  $("#away-score").textContent = String(awayScore);
  $("#tick-counter").textContent = String(tick).padStart(2, "0");
  $("#tick-total").textContent = String(maxTicks);
  $("#tick-readout").textContent = `${isReplay ? "REPLAY" : "LIVE"} · T${String(tick).padStart(3, "0")} / ${maxTicks}`;
  $("#aside-round").textContent = `${boardSize}×${boardSize} · SEED ${arena.seed ?? "—"}`;

  // Detect fresh kills / objective captures for the crisp Kill Banner overlay
  const tanks = Array.isArray(arena.tanks) ? arena.tanks : [];
  const prevSnap = state.lastAliveSnapshot;
  const isSameMatchForward = prevSnap.matchId === matchId && tick > prevSnap.tick;
  if (isSameMatchForward) {
    for (const tank of tanks) {
      if (prevSnap.map.get(tank.id) === true && !tank.alive) {
        const victimMeta = getTankClassMeta(tank);
        const killerSide = 1 - tank.side;
        const killerSideName = killerSide === 0 ? "绿方" : "橙方";
        const victimSideName = tank.side === 0 ? "绿方" : "橙方";
        showKillBanner(
          "KILL",
          `${killerSideName} 击毁 ${victimSideName} ${tank.slot === 0 ? "01" : "02"} ${victimMeta.classLabel}`,
          killerSide === 0 ? "is-green" : "is-orange",
        );
      }
    }
    if (arena.win_reason === "koth") {
      showKillBanner("据点占领", "中心 3×3 据点占领达成 · +40 胜分!", "is-objective");
    } else if (arena.win_reason === "base_capture") {
      showKillBanner("基地攻占", "敌方 HQ 基地占领达成 · +40 胜分!", "is-objective");
    }
  }
  state.lastAliveSnapshot = {
    matchId,
    tick,
    map: new Map(tanks.map((t) => [t.id, Boolean(t.alive)])),
  };

  // Use cumulative events in replay (and accumulated live events in live mode) so feed never wipes blank!
  const rawEvents = Array.isArray(cumulativeEvents)
    ? cumulativeEvents
    : Array.isArray(arena.events)
      ? arena.events
      : [];
  const events = [...rawEvents].reverse();
  $("#event-count").textContent = `${events.length} 条`;
  $("#event-list").innerHTML = events.length
    ? events
        .map(
          (ev) => `
        <div class="event-item">
          <span class="event-tick tabular">T${String(ev.tick ?? 0).padStart(2, "0")}</span>
          <span class="event-msg">${escapeHtml(ev.text || "")}</span>
        </div>
      `,
        )
        .join("")
    : '<div class="empty-state empty-state-compact"><small>暂无战报事件</small></div>';

  const sides = [0, 1].map((side) => {
    const sideTanks = tanks.filter((t) => t.side === side).sort((a, b) => (a.slot ?? 0) - (b.slot ?? 0));
    const teamName = sideTanks[0]?.team || (side === homeSide ? arena.home : arena.away) || "待命";
    return { side, sideTanks, teamName };
  });

  $("#roster").innerHTML = sides
    .map(
      ({ side, sideTanks, teamName }) => `
      <div class="roster-team ${side === 1 ? "team-orange" : ""}">
        <div class="roster-team-title">
          <i></i>
          <span>${side === 0 ? "绿方" : "橙方"} · ${escapeHtml(teamName)}</span>
        </div>
        ${sideTanks
          .map((tank) => {
            const tMeta = getTankClassMeta(tank);
            const hp = Math.max(0, Number(tank.hp ?? 0));
            const cd = Math.max(0, Number(tank.cooldown ?? 0));
            const ammoReady = tank.alive && (tank.ammo_ready !== undefined ? Boolean(tank.ammo_ready) : cd === 0);
            const reloadHint = `${tMeta.classLabel}：开局满弹，射后装填 ${tMeta.reloadMax} 回合（每 ${tMeta.fireCooldown} 回合 1 炮）`;
            const ammoBadge = !tank.alive
              ? { cls: "is-destroyed", text: "已击毁", title: "该单位已被击毁" }
              : ammoReady
                ? { cls: "ready", text: "弹药 1/1 · 就绪", title: reloadHint }
                : { cls: "is-cooling", text: `装填中 · 剩${Math.max(1, cd)}T`, title: reloadHint };
            const posText = tank.x != null && tank.y != null ? `(${tank.x},${tank.y})` : "—";
            const pips = Array.from(
              { length: tMeta.maxHp },
              (_, i) => `<i class="${i >= hp || !tank.alive ? "is-empty" : ""}"></i>`,
            ).join("");
            const guardBadge = tank.alive && tank.guarded
              ? '<span class="roster-guard-tag" title="本回合护盾激活：减伤 -1 + 装填 -1T">护盾</span>'
              : "";
            return `
          <div class="roster-tank ${tank.alive ? "" : "is-destroyed"}">
            <div class="roster-tank-head">
              <span class="roster-tank-name">
                <span class="tabular">${tank.slot === 0 ? "01" : "02"}</span>
                <span class="tank-class-tag ${tMeta.isSniper ? "is-sniper" : "is-assault"}" title="${escapeHtml(tMeta.classLabel)}">${escapeHtml(tMeta.shortTag)}</span>
                ${guardBadge}
              </span>
              <span class="hp-pips ${tank.alive && hp <= 1 ? "is-low" : ""}" aria-label="生命值 ${hp}/${tMeta.maxHp}" title="生命值 ${hp}/${tMeta.maxHp}">
                ${pips}
              </span>
            </div>
            <div class="roster-tank-meta tabular">
              <span class="roster-tank-pos">${posText}</span>
              <span class="roster-tank-stat">射程 ${tMeta.fireRange}</span>
              <span class="roster-cd ${ammoBadge.cls}" title="${escapeHtml(ammoBadge.title)}">${ammoBadge.text}</span>
            </div>
          </div>
        `;
          })
          .join("")}
      </div>
    `,
    )
    .join("");
}

/* ==================== 赛后战术复盘与模型诊断 (V2.0) ==================== */

function toPercentValue(raw) {
  const num = Number(raw);
  if (!Number.isFinite(num)) return null;
  // Support both 0..1 ratio and 0..100 percentage cleanly
  return num <= 1.0001 ? num * 100 : num;
}

function extractSideBreakdown(matchStats, sideIndex, match) {
  if (!matchStats || typeof matchStats !== "object") return null;
  const homeSide = Number(match?.home_side ?? 0);
  const roleKey = sideIndex === homeSide ? "home" : "away";
  const sideKey = String(sideIndex);

  let sideData = null;
  if (Array.isArray(matchStats.sides) && matchStats.sides[sideIndex]) {
    sideData = matchStats.sides[sideIndex];
  } else if (matchStats.sides && typeof matchStats.sides === "object" && (matchStats.sides[sideKey] || matchStats.sides[sideIndex])) {
    sideData = matchStats.sides[sideKey] || matchStats.sides[sideIndex];
  } else if (matchStats[roleKey] && typeof matchStats[roleKey] === "object") {
    sideData = matchStats[roleKey];
  } else if (Array.isArray(matchStats.teams) && matchStats.teams[sideIndex]) {
    sideData = matchStats.teams[sideIndex];
  } else if (matchStats.teams && typeof matchStats.teams === "object" && (matchStats.teams[roleKey] || matchStats.teams[sideKey])) {
    sideData = matchStats.teams[roleKey] || matchStats.teams[sideKey];
  }

  // Pull per-class stats from sideData or flat tanks map/array
  const tanksMap = sideData?.tanks || sideData?.classes || matchStats.tanks || matchStats.per_tank || {};
  const findTankStats = (tankClass, slot) => {
    if (sideData?.[tankClass] && typeof sideData[tankClass] === "object") return sideData[tankClass];
    if (Array.isArray(tanksMap)) {
      return tanksMap.find(
        (t) => Number(t.side) === sideIndex && (t.tank_class === tankClass || Number(t.slot) === slot),
      ) || null;
    }
    if (tanksMap && typeof tanksMap === "object") {
      return (
        tanksMap[tankClass] ||
        tanksMap[`${sideIndex}-${slot}`] ||
        tanksMap[`side_${sideIndex}_${tankClass}`] ||
        null
      );
    }
    return null;
  };

  const assault = findTankStats("assault", 0);
  const sniper = findTankStats("sniper", 1);
  if (!sideData && !assault && !sniper) return null;

  const normUnit = (u) => ({
    shots: Number(u?.shots ?? u?.shots_fired ?? 0),
    hits: Number(u?.hits ?? 0),
    crits: Number(u?.crits ?? u?.sniper_crits ?? 0),
    damage: Number(u?.damage_dealt ?? u?.damage ?? 0),
    blocks: Number(u?.guard_blocks ?? u?.shield_blocks ?? u?.blocks ?? 0),
    kills: Number(u?.kills ?? 0),
    survival: Number(u?.survival_ticks ?? u?.alive_ticks ?? 0),
  });

  const guardPct = toPercentValue(sideData?.guard_rate ?? sideData?.guard_ratio ?? assault?.guard_rate);
  const oscPct = toPercentValue(sideData?.oscillation_rate ?? sideData?.oscillation_ratio ?? sideData?.ab_oscillation_rate);
  const collPct = toPercentValue(sideData?.collision_fail_rate ?? sideData?.move_fail_rate ?? sideData?.collision_rate);
  const entropyRaw = sideData?.avg_entropy ?? sideData?.policy_entropy ?? sideData?.entropy;
  const p95Raw = sideData?.p95_latency_ms ?? sideData?.onnx_p95_latency_ms ?? sideData?.latency_p95_ms;

  return {
    side: sideIndex,
    teamName: sideData?.team_name || (sideIndex === homeSide ? match?.home_name : match?.away_name) || (sideIndex === 0 ? "绿方" : "橙方"),
    score: sideData?.score ?? (sideIndex === homeSide ? match?.home_score : match?.away_score),
    assault: normUnit(assault),
    sniper: normUnit(sniper),
    guardPct,
    oscPct,
    collPct,
    entropy: Number.isFinite(Number(entropyRaw)) ? Number(entropyRaw) : null,
    p95Ms: Number.isFinite(Number(p95Raw)) ? Number(p95Raw) : null,
  };
}

function formatWinReasonLabel(reason) {
  switch (reason) {
    case "elimination":
      return "全歼";
    case "koth":
      return "占点";
    case "base_capture":
      return "攻占基地";
    case "timeout":
    case "max_ticks":
    case "score":
      return "超时";
    default:
      return reason ? String(reason) : "常规结算";
  }
}

function getBo2Summary(match) {
  const raw = match?.series_summary || match?.match_stats?.series_summary;
  if (!raw || typeof raw !== "object" || !raw.leg1 || !raw.leg2) return null;

  const l1 = raw.leg1;
  const l2 = raw.leg2;
  const leg1Seed = l1.seed ?? raw.leg1_seed ?? raw.seed ?? match?.seed ?? "—";
  const leg2Seed = l2.seed ?? raw.leg2_seed ?? raw.seed ?? match?.seed ?? "—";
  const leg1HomeSide = Number(l1.home_side ?? match?.home_side ?? 0) === 1 ? 1 : 0;
  const leg2HomeSide = l2.home_side != null ? (Number(l2.home_side) === 1 ? 1 : 0) : 1 - leg1HomeSide;
  const leg1HomeScore = Number(l1.home_score ?? 0);
  const leg1AwayScore = Number(l1.away_score ?? 0);
  const leg2HomeScore = Number(l2.home_score ?? 0);
  const leg2AwayScore = Number(l2.away_score ?? 0);
  const leg1Winner = l1.winner || (leg1HomeScore > leg1AwayScore ? "home" : leg1AwayScore > leg1HomeScore ? "away" : "draw");
  const leg2Winner = l2.winner || (leg2HomeScore > leg2AwayScore ? "home" : leg2AwayScore > leg2HomeScore ? "away" : "draw");

  const computedWins = { home: 0, away: 0, draws: 0 };
  for (const w of [leg1Winner, leg2Winner]) {
    if (w === "home") computedWins.home += 1;
    else if (w === "away") computedWins.away += 1;
    else computedWins.draws += 1;
  }
  const rawWins = raw.leg_wins && typeof raw.leg_wins === "object" ? raw.leg_wins : null;
  const legWins = {
    home: rawWins && rawWins.home != null ? Number(rawWins.home) : computedWins.home,
    away: rawWins && rawWins.away != null ? Number(rawWins.away) : computedWins.away,
    draws: rawWins && rawWins.draws != null ? Number(rawWins.draws) : computedWins.draws,
  };

  const aggHome = Number(raw.aggregate_home_score ?? match?.home_score ?? leg1HomeScore + leg2HomeScore);
  const aggAway = Number(raw.aggregate_away_score ?? match?.away_score ?? leg1AwayScore + leg2AwayScore);
  const winner = raw.winner || match?.winner || (aggHome > aggAway ? "home" : aggAway > aggHome ? "away" : "draw");

  return {
    distinctMaps: raw.distinct_maps != null ? Boolean(raw.distinct_maps) : String(leg1Seed) !== String(leg2Seed),
    leg1: {
      seed: leg1Seed,
      home_side: leg1HomeSide,
      home_score: leg1HomeScore,
      away_score: leg1AwayScore,
      winner: leg1Winner,
      ticks: l1.ticks ?? match?.ticks ?? "—",
      win_reason: l1.win_reason || match?.win_reason || match?.match_stats?.win_reason || "",
    },
    leg2: {
      seed: leg2Seed,
      home_side: leg2HomeSide,
      home_score: leg2HomeScore,
      away_score: leg2AwayScore,
      winner: leg2Winner,
      ticks: l2.ticks ?? "—",
      win_reason: l2.win_reason || "",
    },
    legWins,
    aggHome,
    aggAway,
    winner,
  };
}

function formatBo2CompactHud(bo2) {
  if (!bo2) return "已结束";
  return `Bo2 完赛 · G1 ${bo2.leg1.home_score}:${bo2.leg1.away_score} / G2 ${bo2.leg2.home_score}:${bo2.leg2.away_score} · 总分 ${bo2.aggHome}:${bo2.aggAway}`;
}

function formatBo2LegRecord(legWins) {
  const h = Number(legWins?.home ?? 0);
  const a = Number(legWins?.away ?? 0);
  const d = Number(legWins?.draws ?? 0);
  if (d === 0) return `主队 ${h}胜 ${a}负`;
  if (a === 0) return `主队 ${h}胜 ${d}平`;
  if (h === 0) return `主队 ${d}平 ${a}负`;
  return `主队 ${h}胜 ${d}平 ${a}负`;
}

function formatBo2WinnerBadge(winner, homeName, awayName) {
  if (winner === "home") return { text: `${homeName} 胜`, cls: "is-win" };
  if (winner === "away") return { text: `${awayName} 胜`, cls: "is-win" };
  return { text: "平局", cls: "is-draw" };
}

function renderBo2SummaryStrip(bo2, homeName, awayName) {
  const legCards = [
    { label: "第 1 局", swapped: false, leg: bo2.leg1 },
    { label: "第 2 局", swapped: true, leg: bo2.leg2 },
  ].map(({ label, swapped, leg }) => {
    const isGreen = leg.home_side === 0;
    const sideCls = isGreen ? "is-green" : "is-orange";
    const sideText = `主队：${isGreen ? "绿方" : "橙方"}${swapped ? "（换边）" : ""}`;
    const winBadge = formatBo2WinnerBadge(leg.winner, homeName, awayName);
    const ticksText = leg.ticks === "—" || leg.ticks == null ? "—" : `${leg.ticks}T`;
    const reasonText = formatWinReasonLabel(leg.win_reason);

    return `
      <div class="bo2-leg-card ${sideCls}">
        <div class="bo2-leg-head">
          <div class="bo2-leg-title">
            <span>${escapeHtml(label)}</span>
            <span class="bo2-side-tag ${sideCls}"><i></i>${escapeHtml(sideText)}</span>
          </div>
          <span class="bo2-leg-seed">SEED ${escapeHtml(String(leg.seed))}</span>
        </div>
        <div class="bo2-leg-score-row">
          <strong class="bo2-leg-score">${escapeHtml(String(leg.home_score))} : ${escapeHtml(String(leg.away_score))}</strong>
          <span class="result-pill ${winBadge.cls}">${escapeHtml(winBadge.text)}</span>
        </div>
        <div class="bo2-leg-meta">
          <span>回合 ${escapeHtml(ticksText)}</span>
          <span>胜因：${escapeHtml(reasonText)}</span>
        </div>
      </div>
    `;
  });

  const totalBadge = formatBo2WinnerBadge(bo2.winner, homeName, awayName);
  const totalTag = bo2.distinctMaps ? "Bo2 双图换边" : "Bo2 同图换边";
  const recordText = formatBo2LegRecord(bo2.legWins);

  const totalCard = `
    <div class="bo2-leg-card is-total">
      <div class="bo2-leg-head">
        <div class="bo2-leg-title">
          <span>两局总计</span>
        </div>
        <span class="badge badge-blue">${escapeHtml(totalTag)}</span>
      </div>
      <div class="bo2-leg-score-row">
        <strong class="bo2-leg-score">${escapeHtml(String(bo2.aggHome))} : ${escapeHtml(String(bo2.aggAway))}</strong>
        <span class="result-pill ${totalBadge.cls}">${escapeHtml(totalBadge.text)}</span>
      </div>
      <div class="bo2-leg-meta">
        <span>局数战绩：${escapeHtml(recordText)}</span>
        <span>${escapeHtml(homeName)} vs ${escapeHtml(awayName)}</span>
      </div>
    </div>
  `;

  return `<div class="bo2-summary-strip">${legCards.join("")}${totalCard}</div>`;
}

function renderTacticalBreakdown(match) {
  const card = $("#tactical-breakdown-card");
  const body = $("#breakdown-body");
  if (!card || !body) return;

  const stats = match?.match_stats && typeof match.match_stats === "object" ? match.match_stats : null;
  const bo2 = getBo2Summary(match);
  const sides = stats && Object.keys(stats).length > 0
    ? [0, 1].map((s) => extractSideBreakdown(stats, s, match)).filter(Boolean)
    : [];

  if (!bo2 && !sides.length) {
    card.hidden = true;
    state.breakdownMatch = null;
    return;
  }

  state.breakdownMatch = match;
  card.hidden = false;

  const homeName = match.home_name || "主队";
  const awayName = match.away_name || "客队";
  const winReason = match.win_reason || stats?.win_reason;
  if (bo2) {
    $("#breakdown-subtitle").textContent = `${homeName} vs ${awayName}（Bo2 双图换边 · 第1局 ${bo2.leg1.home_score}:${bo2.leg1.away_score} · 第2局 ${bo2.leg2.home_score}:${bo2.leg2.away_score} · 总分 ${bo2.aggHome}:${bo2.aggAway}）`;
    $("#breakdown-meta-badge").textContent = `Bo2 · SEED ${bo2.leg1.seed} / ${bo2.leg2.seed}`;
  } else {
    const seriesTag = match.series_format === "bo2" ? " · Bo2 双图换边" : "";
    $("#breakdown-subtitle").textContent = `${homeName} vs ${awayName}（${match.home_score ?? 0} : ${match.away_score ?? 0} · ${match.ticks ?? stats?.ticks ?? 0} 回合${seriesTag}）`;
    $("#breakdown-meta-badge").textContent = winReason === "koth"
      ? "中心据点占领"
      : winReason === "base_capture"
        ? "敌方基地攻占"
        : `SEED ${match.seed ?? "—"}`;
  }

  const formatPct = (v) => (v == null ? "—" : `${v.toFixed(1)}%`);

  const bo2BannerHtml = bo2 ? renderBo2SummaryStrip(bo2, homeName, awayName) : "";
  const bo2NoteHtml = bo2 && sides.length > 0
    ? `<p class="bo2-breakdown-note">以下单兵战报对应第 1 局直播场次（SEED ${escapeHtml(String(bo2.leg1.seed))}），两局总分与换边战绩请参考上方 Bo2 汇总卡片。</p>`
    : "";

  const unitGridHtml = sides.length > 0 ? `
    <div class="breakdown-grid">
      ${sides
        .map((side) => {
          const rows = [
            { label: "01 重甲突击", tagCls: "is-assault", tag: "重甲", data: side.assault },
            { label: "02 远程狙击", tagCls: "is-sniper", tag: "狙击", data: side.sniper },
          ];
          const oscWarn = side.oscPct != null && side.oscPct > 25;
          const oscCls = side.oscPct == null ? "" : oscWarn ? "is-warn" : side.oscPct <= 10 ? "is-good" : "";
          const collCls = side.collPct != null && side.collPct > 15 ? "is-warn" : "";
          const latCls = side.p95Ms != null && side.p95Ms > 15 ? "is-warn" : side.p95Ms != null ? "is-good" : "";

          return `
          <div class="breakdown-team-panel ${side.side === 0 ? "is-green" : "is-orange"}">
            <div class="breakdown-team-head">
              <div class="breakdown-team-title">
                <span class="team-dot" style="background:${side.side === 0 ? "var(--team-green)" : "var(--team-orange)"}"></span>
                <span>${side.side === 0 ? "绿方" : "橙方"} · ${escapeHtml(side.teamName)}</span>
              </div>
              <span class="breakdown-team-score">${escapeHtml(String(side.score ?? "—"))} 分</span>
            </div>

            <div class="table-wrap">
              <table class="breakdown-class-table">
                <thead>
                  <tr>
                    <th>兵种</th>
                    <th>开火</th>
                    <th>命中</th>
                    <th>暴击</th>
                    <th>伤害</th>
                    <th>格挡</th>
                    <th>击毁</th>
                    <th>存活</th>
                  </tr>
                </thead>
                <tbody>
                  ${rows
                    .map(({ tagCls, tag, data }) => {
                      const acc = data.shots > 0 ? Math.round((data.hits / data.shots) * 100) : 0;
                      return `
                      <tr>
                        <td><span class="tank-class-tag ${tagCls}">${tag}</span></td>
                        <td>${data.shots}</td>
                        <td title="命中率 ${acc}%">${data.hits}${data.shots > 0 ? ` <small style="color:var(--label-tertiary)">(${acc}%)</small>` : ""}</td>
                        <td>${data.crits}</td>
                        <td><strong>${data.damage}</strong></td>
                        <td>${data.blocks}</td>
                        <td>${data.kills}</td>
                        <td>${data.survival}T</td>
                      </tr>
                    `;
                    })
                    .join("")}
                </tbody>
              </table>
            </div>

            <div class="breakdown-health-row">
              <span class="health-chip" title="主动护盾 (guard) 行动占比">
                <small>Guard</small> ${formatPct(side.guardPct)}
              </span>
              <span class="health-chip ${oscCls}" title="${oscWarn ? "警告：A↔B 两格往返震荡率超过 25%，建议检查策略循环或探索熵" : "A↔B 两格往返震荡率"}">
                <small>A↔B 震荡</small> ${formatPct(side.oscPct)}${oscWarn ? " ⚠" : ""}
              </span>
              <span class="health-chip ${collCls}" title="移动碰撞被取消的比例">
                <small>碰撞失败</small> ${formatPct(side.collPct)}
              </span>
              <span class="health-chip" title="ONNX 策略分布平均香农熵">
                <small>平均熵</small> ${side.entropy != null ? side.entropy.toFixed(2) : "—"}
              </span>
              <span class="health-chip ${latCls}" title="单步 ONNX 推理 P95 耗时">
                <small>ONNX P95</small> ${side.p95Ms != null ? `${side.p95Ms.toFixed(1)} ms` : "—"}
              </span>
            </div>
          </div>
        `;
        })
        .join("")}
    </div>
  ` : "";

  body.innerHTML = `${bo2BannerHtml}${bo2NoteHtml}${unitGridHtml}`;
}

/* ==================== 排行榜与历史对局 ==================== */

function renderLeaderboardRow(team, qualifiedIndex, isQualified) {
  const rank = isQualified ? (team.rank || qualifiedIndex + 1) : null;
  const rankCls = rank === 1 ? "rank-1" : rank === 2 ? "rank-2" : rank === 3 ? "rank-3" : "";
  const eloDelta = formatDelta(team.last_rating_delta);
  const rdVal = Number.isFinite(Number(team.rating_rd)) ? Math.round(Number(team.rating_rd)) : null;
  const winRate = formatWinRate(team);
  const isSelf = state.studentTeam && state.studentTeam.id === team.id;
  const isDisabledTeam = team.enabled === false;
  const modelStatus = getTeamModelStatus(team);
  const models = getTeamModels(team);
  const sharedFilename = models.mode === "shared" ? models.assault?.filename : "";

  let actionBtn = "";
  if (isSelf) {
    actionBtn = '<span class="badge badge-blue">我的队伍</span>';
  } else if (isDisabledTeam) {
    actionBtn = '<button type="button" class="btn btn-ghost btn-sm" disabled>暂未开放</button>';
  } else if (modelStatus !== "ready") {
    actionBtn = `<button type="button" class="btn btn-ghost btn-sm" disabled title="${escapeHtml(getTeamMatchModelError(team))}">${MODEL_STATUS[modelStatus].label}</button>`;
  } else {
    actionBtn = `<button type="button" class="btn btn-tinted btn-sm" data-challenge-team="${escapeHtml(team.id)}">发起对决</button>`;
  }

  const tierLabel = team.tier?.label || (modelStatus !== "ready" ? "未上传模型" : isQualified ? "天梯选手" : "待定级");
  const rdHtml = rdVal != null
    ? `<span class="elo-rd" title="Glicko-2 评分不确定度 RD ±${rdVal}（参赛越充分 RD 越低）">±${rdVal}</span>`
    : "";

  return `
    <tr class="${isSelf ? "is-current-team" : ""} ${isQualified ? "" : "is-unqualified"}">
      <td>
        ${isQualified
          ? `<span class="rank-pill ${rankCls} tabular">${rank <= 3 ? `#${rank}` : String(rank).padStart(2, "0")}</span>`
          : '<span class="rank-pill is-unranked" title="需上传模型并完成至少 3 场排位赛进入正式天梯榜">待定</span>'}
      </td>
      <td>
        <div class="team-cell">
          <span class="team-avatar ${team.is_teacher ? "is-teacher" : ""}">${escapeHtml((team.team_name || "T").slice(0, 1))}</span>
          <div class="team-cell-meta">
            <span class="team-cell-name">
              ${escapeHtml(team.team_name)}
              ${team.is_teacher ? `<span class="badge badge-teacher">${String(team.team_name || "").includes("教师") ? "官方" : "教师小队"}</span>` : ""}
              ${!isQualified && modelStatus === "ready" ? '<span class="badge badge-neutral">定级中</span>' : ""}
            </span>
            <span class="team-cell-sub">${escapeHtml(tierLabel)}${sharedFilename ? ` · ${escapeHtml(sharedFilename)}` : ""}</span>
          </div>
        </div>
      </td>
      <td>
        <div class="elo-cell tabular">
          <span class="elo-val">${Math.round(team.rating ?? 1200)}</span>
          ${rdHtml}
          ${team.games ? `<span class="delta ${eloDelta.cls}">${eloDelta.text}</span>` : ""}
        </div>
      </td>
      <td class="tabular">${team.wins || 0} / ${team.draws || 0} / ${team.losses || 0}</td>
      <td>
        <div class="win-rate-cell tabular">
          <span class="win-bar"><i style="width:${winRate}%"></i></span>
          <span>${winRate}%</span>
        </div>
      </td>
      <td>${formatStreakCell(team)}</td>
      <td>
        <div class="model-badges">${renderTeamModelBadges(team)}</div>
      </td>
      <td>${actionBtn}</td>
    </tr>
  `;
}

function renderLeaderboard(leaderboard) {
  const tbody = $("#leaderboard-body");
  $("#leaderboard-count").textContent = `${leaderboard.length} 支队伍`;

  if (!leaderboard.length) {
    tbody.innerHTML = '<tr><td colspan="8"><div class="empty-state empty-state-compact">暂无参赛队伍，注册学生队伍后即可上榜</div></td></tr>';
    return;
  }

  const hasQualifiedFlag = leaderboard.some((t) => typeof t.rank_qualified === "boolean");
  const isTeamQualified = (team) =>
    hasQualifiedFlag
      ? team.rank_qualified !== false
      : getTeamModelStatus(team) === "ready" && Number(team.games || 0) >= 3;

  const qualified = leaderboard.filter(isTeamQualified);
  const unqualified = leaderboard.filter((t) => !isTeamQualified(t));

  const rows = [];
  if (qualified.length > 0 && unqualified.length > 0) {
    rows.push(`
      <tr class="leaderboard-section-divider">
        <td colspan="8">
          <div class="leaderboard-divider-inner">
            <span>正式天梯榜</span>
            <span class="badge badge-blue tabular">${qualified.length} 支</span>
          </div>
        </td>
      </tr>
    `);
  }
  qualified.forEach((team, idx) => rows.push(renderLeaderboardRow(team, idx, true)));

  if (unqualified.length > 0) {
    rows.push(`
      <tr class="leaderboard-section-divider">
        <td colspan="8">
          <div class="leaderboard-divider-inner">
            <span>待定级 / 未就绪队伍</span>
            <span class="badge badge-neutral tabular">${unqualified.length} 支</span>
          </div>
        </td>
      </tr>
    `);
    unqualified.forEach((team, idx) => rows.push(renderLeaderboardRow(team, idx, false)));
  }

  tbody.innerHTML = rows.join("");
}

function renderHistory(recentMatches) {
  const rankedMatches = Array.isArray(recentMatches) ? recentMatches : [];
  const practiceMatches = Array.isArray(state.overview?.recent_practice_matches)
    ? state.overview.recent_practice_matches
    : [];
  const practiceCount = Number(state.overview?.stats?.practice_matches || 0);
  const filter = $("#history-mode-filter");
  const emptyEl = $("#history-empty");
  const tbody = $("#history-body");
  $("#history-practice-count").textContent = String(practiceCount);
  $("#history-practice-count").hidden = practiceCount <= 0;
  filter.querySelectorAll("[data-mode]").forEach((button) => {
    const active = button.dataset.mode === state.historyMode;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", String(active));
  });

  let visibleMatches = rankedMatches;
  if (state.historyMode === "practice") {
    visibleMatches = practiceMatches;
  } else if (state.historyMode === "all") {
    const matchesById = new Map();
    [...rankedMatches, ...practiceMatches].forEach((match) => {
      const existing = matchesById.get(match.id);
      const existingDate = new Date(existing?.finished_at || existing?.created_at || 0).getTime();
      const matchDate = new Date(match.finished_at || match.created_at || 0).getTime();
      if (!existing || matchDate > existingDate) matchesById.set(match.id, match);
    });
    visibleMatches = Array.from(matchesById.values())
      .sort((a, b) => new Date(b.finished_at || b.created_at || 0) - new Date(a.finished_at || a.created_at || 0))
      .slice(0, 20);
  }

  $("#archive-count").textContent = `${visibleMatches.length} 场`;

  if (!visibleMatches.length) {
    emptyEl.hidden = false;
    emptyEl.querySelector("strong").textContent = {
      ranked: "暂无排位对局",
      practice: "暂无练习对局",
      all: "暂无对局记录",
    }[state.historyMode];
    tbody.innerHTML = "";
    return;
  }

  emptyEl.hidden = true;
  tbody.innerHTML = visibleMatches
    .map((match) => {
      const isPractice = match.ranked === false || match.mode === "practice";
      const isBo2 = match.series_format === "bo2";
      const modeLabel = isPractice ? "练习赛" : match.mode === "tournament" ? "锦标赛" : isBo2 ? "排位 Bo2" : "排位";
      const isStopped = match.status === "stopped" || match.winner === "stopped";
      const failed = match.status === "error" || match.winner === "error";
      const winnerLabel = isStopped
        ? "已终止"
        : failed
          ? "异常中止"
          : match.winner === "draw"
            ? "平局"
            : match.winner === "home"
              ? `${match.home_name} 胜`
              : match.winner === "away"
                ? `${match.away_name} 胜`
                : "已结束";
      const resultCls = failed ? "is-error" : isStopped || match.winner === "draw" ? "is-draw" : "is-win";
      const homeDelta = formatDelta(match.home_rating_delta);
      const awayDelta = formatDelta(match.away_rating_delta);
      const homeScore = match.home_score ?? 0;
      const awayScore = match.away_score ?? 0;
      const bo2 = getBo2Summary(match);
      const scoreCellHtml = bo2
        ? `<td class="tabular history-score-cell" title="${escapeHtml(`第1局(SEED ${bo2.leg1.seed}) ${bo2.leg1.home_score}:${bo2.leg1.away_score} | 第2局(SEED ${bo2.leg2.seed}) ${bo2.leg2.home_score}:${bo2.leg2.away_score}`)}">
            <strong>${escapeHtml(String(homeScore))} : ${escapeHtml(String(awayScore))}</strong>
            <div class="history-bo2-sub">G1 ${escapeHtml(String(bo2.leg1.home_score))}:${escapeHtml(String(bo2.leg1.away_score))} · G2 ${escapeHtml(String(bo2.leg2.home_score))}:${escapeHtml(String(bo2.leg2.away_score))}</div>
          </td>`
        : `<td class="tabular"><strong>${escapeHtml(String(homeScore))} : ${escapeHtml(String(awayScore))}</strong></td>`;

      return `
        <tr>
          <td class="tabular">${escapeHtml(formatTime(match.finished_at || match.created_at))}</td>
          <td><strong>${escapeHtml(match.home_name)}</strong> <span class="delta is-flat">vs</span> <strong>${escapeHtml(match.away_name)}</strong></td>
          <td><span class="badge ${isPractice ? "badge-neutral" : match.mode === "tournament" ? "badge-indigo" : "badge-blue"}">${modeLabel}</span></td>
          ${scoreCellHtml}
          <td><span class="result-pill ${resultCls}" title="${failed ? escapeHtml(match.error || "") : ""}">${escapeHtml(winnerLabel)}</span></td>
          <td class="tabular">
            ${isPractice ? '<span class="history-rating-note">不计天梯分</span>' : `
            <span class="delta ${homeDelta.cls}">${homeDelta.text}</span>
            <span class="delta is-flat">/</span>
            <span class="delta ${awayDelta.cls}">${awayDelta.text}</span>
            `}
          </td>
          <td class="tabular">${match.ticks ?? 0}</td>
          <td>
            <button type="button" class="btn btn-secondary btn-sm" data-replay-match="${escapeHtml(match.id)}">观看回放</button>
          </td>
        </tr>
      `;
    })
    .join("");
}

function renderOverview(data) {
  state.overview = data;

  const stats = data.stats || {};
  const liveMatches = Array.isArray(data.live_matches) ? data.live_matches : [];
  const leaderboard = Array.isArray(data.leaderboard) ? data.leaderboard : [];
  const recentMatches = Array.isArray(data.recent_matches) ? data.recent_matches : [];
  const recentPracticeMatches = Array.isArray(data.recent_practice_matches) ? data.recent_practice_matches : [];
  const practiceMatches = Number(stats.practice_matches || 0);

  $("#stat-live-matches").textContent = String(stats.live_matches ?? liveMatches.length);
  $("#stat-live-note").textContent =
    liveMatches.length > 1
      ? `${liveMatches.length} 场并发推进中`
      : liveMatches.length === 1
        ? "1 场实时对战进行中"
        : "支持多场并发观战";
  $("#stat-ready-teams").textContent = String(stats.ready_teams ?? leaderboard.filter((t) => getTeamModelStatus(t) === "ready").length);
  $("#stat-teams-note").textContent = `共 ${stats.total_teams ?? leaderboard.length} 支队伍（学生 ${stats.student_teams ?? leaderboard.filter((t) => !t.is_teacher).length} 支）`;
  $("#stat-completed-matches").textContent = String(stats.completed_matches ?? recentMatches.length);
  $("#stat-completed-sub").textContent = practiceMatches > 0
    ? `Glicko-2 天梯自动结算 · 另有 ${practiceMatches} 场练习赛`
    : "Glicko-2 天梯自动结算";
  $("#stat-season").textContent = data.season?.label || `S${data.season?.number ?? 1}`;
  $("#stat-queue-note").textContent = data.queued_matches ? `队列等待 ${data.queued_matches} 场` : "ONNX 推理引擎在线";

  if (state.studentTeam) {
    const latestSelf = leaderboard.find((t) => t.id === state.studentTeam.id);
    if (latestSelf) {
      state.studentTeam = { ...state.studentTeam, ...latestSelf };
      updateTopbarAuth();
    }
  }

  const liveIdSet = new Set(liveMatches.map((m) => m.id));
  if (state.watchingMatchId && !liveIdSet.has(state.watchingMatchId) && state.lastLiveIds.has(state.watchingMatchId)) {
    const finishedId = state.watchingMatchId;
    disconnectLiveStream();
    const finished = [...recentMatches, ...recentPracticeMatches].find((m) => m.id === finishedId);
    if (finished) {
      const isPractice = finished.ranked === false || finished.mode === "practice";
      const isStopped = finished.status === "stopped" || finished.winner === "stopped";
      const isError = finished.status === "error" || finished.winner === "error";
      const resultText = isStopped
        ? "已终止"
        : isError
          ? "异常中止"
          : finished.winner === "draw"
            ? "平局收官"
            : `${finished.winner === "home" ? finished.home_name : finished.away_name} 获胜`;
      const completionText = isStopped || isError
        ? "对局未计入天梯分"
        : isPractice
          ? "练习赛已完成（不计入天梯分）"
          : "Glicko-2 天梯分已结算";
      const bo2 = getBo2Summary(finished);
      const bo2ScoreText = bo2
        ? `，第1局 ${bo2.leg1.home_score}:${bo2.leg1.away_score} / 第2局 ${bo2.leg2.home_score}:${bo2.leg2.away_score} · 总分 ${bo2.aggHome}:${bo2.aggAway}`
        : "";
      showToast(`对局结束：${finished.home_name} vs ${finished.away_name}（${resultText}${bo2ScoreText}，${completionText}）`, isError ? "error" : "success");
      if (bo2 && !liveMatches.length) {
        const pill = $("#live-pill");
        if (pill) {
          pill.className = "hud-live-pill";
          pill.textContent = formatBo2CompactHud(bo2);
        }
      }
      if (finished.match_stats || finished.series_summary) {
        renderTacticalBreakdown(finished);
      } else {
        apiFetch(`/api/matches/${encodeURIComponent(finishedId)}`)
          .then((res) => {
            if (res?.match?.match_stats || res?.match?.series_summary) renderTacticalBreakdown(res.match);
          })
          .catch(() => {});
      }
    }
    state.watchingMatchId = liveMatches[0]?.id || null;
    if (!state.watchingMatchId) {
      // Retain final frame & scoreboard on screen until user switches match/replay or starts a new match
      state.retainedFinishedMatchId = finishedId;
    } else {
      state.retainedFinishedMatchId = null;
    }
  }
  state.lastLiveIds = liveIdSet;

  if (!state.watchingMatchId && liveMatches.length > 0) {
    state.retainedFinishedMatchId = null;
    state.watchingMatchId = liveMatches[0].id;
  }

  pruneLiveEventsCache(liveIdSet);

  if (state.env === "student" && !state.replay.active && state.watchingMatchId) {
    if (state.sse.matchId !== state.watchingMatchId && !state.sse.failed) {
      connectLiveStream(state.watchingMatchId);
    }
  } else {
    disconnectLiveStream();
  }

  renderLiveStrip(liveMatches);
  renderLeaderboard(leaderboard);
  renderStudentPanel();
  renderHistory(recentMatches);

  if (!state.replay.active && !state.watchingMatchId && !state.retainedFinishedMatchId) {
    renderArenaFrame(null);
  }
}

/* ==================== 实时观战 (SSE + 轮询兜底) & 历史回放 ==================== */

function pruneLiveEventsCache(liveIdSet) {
  for (const matchId of state.liveEventsByMatch.keys()) {
    if (
      !liveIdSet.has(matchId) &&
      matchId !== state.watchingMatchId &&
      matchId !== state.retainedFinishedMatchId
    ) {
      state.liveEventsByMatch.delete(matchId);
    }
  }
}

function mergeLiveEvents(matchId, incomingEvents) {
  if (!Array.isArray(incomingEvents)) return state.liveEventsByMatch.get(matchId) || [];
  let bucket = state.liveEventsByMatch.get(matchId);
  if (!bucket) {
    bucket = [];
    state.liveEventsByMatch.set(matchId, bucket);
  }
  const seen = new Set(bucket.map((ev) => `${ev.tick ?? 0}|${ev.text || ""}`));
  for (const ev of incomingEvents) {
    if (!ev) continue;
    const key = `${ev.tick ?? 0}|${ev.text || ""}`;
    if (!seen.has(key)) {
      seen.add(key);
      bucket.push(ev);
    }
  }
  if (bucket.length > 240) bucket.splice(0, bucket.length - 240);
  return bucket;
}

function disconnectLiveStream() {
  if (state.sse.source) {
    try {
      state.sse.source.close();
    } catch {
      // Ignore close error
    }
  }
  state.sse.source = null;
  state.sse.matchId = null;
  state.sse.connected = false;
  state.sse.failed = false;
}

function handleStreamPayload(matchId, rawData, isDone = false) {
  if (state.watchingMatchId !== matchId || state.replay.active) return;
  let payload;
  try {
    payload = JSON.parse(rawData);
  } catch {
    return;
  }
  const match = payload.match || state.watchingMatchDetail || {};
  const arena = payload.arena || (payload.tanks ? payload : match.arena);
  if (payload.match) {
    state.watchingMatchDetail = payload.match;
  }
  if (arena) {
    const mergedArena = {
      home: match.home_name ?? arena.home,
      away: match.away_name ?? arena.away,
      home_side: match.home_side ?? arena.home_side ?? 0,
      seed: match.seed ?? arena.seed,
      ...arena,
    };
    const bo2 = isDone ? getBo2Summary(match) : null;
    const cumulativeEvents = mergeLiveEvents(matchId, mergedArena.events);
    renderArenaFrame(mergedArena, {
      matchId,
      statusLabel: isDone ? (bo2 ? formatBo2CompactHud(bo2) : "已结束") : match.paused ? "已暂停" : "实时直播 (SSE)",
      hudClass: !isDone && !match.paused ? "is-live" : "",
      homeIsTeacher: Boolean(match.home_is_teacher),
      awayIsTeacher: Boolean(match.away_is_teacher),
      isReplay: false,
      paused: Boolean(match.paused),
      cumulativeEvents,
      seriesSummary: match.series_summary || match.match_stats?.series_summary || null,
    });
  }
  if (isDone) {
    if (payload.match?.match_stats || payload.match?.series_summary) {
      renderTacticalBreakdown(payload.match);
    }
    disconnectLiveStream();
    refreshAll();
  }
}

function connectLiveStream(matchId) {
  if (!matchId || state.replay.active || typeof EventSource === "undefined") return;
  if (state.sse.matchId === matchId && state.sse.source) return;
  disconnectLiveStream();

  state.sse.matchId = matchId;
  state.sse.connected = false;
  state.sse.failed = false;

  try {
    const url = `/api/matches/${encodeURIComponent(matchId)}/stream?from_tick=latest`;
    const source = new EventSource(url);
    state.sse.source = source;

    source.onopen = () => {
      if (state.sse.source !== source) return;
      state.sse.connected = true;
      state.sse.failed = false;
    };
    source.addEventListener("init", (event) => {
      if (state.sse.source !== source) return;
      state.sse.connected = true;
      handleStreamPayload(matchId, event.data, false);
    });
    source.addEventListener("frame", (event) => {
      if (state.sse.source !== source) return;
      state.sse.connected = true;
      handleStreamPayload(matchId, event.data, false);
    });
    source.addEventListener("done", (event) => {
      if (state.sse.source !== source) return;
      handleStreamPayload(matchId, event.data, true);
    });
    source.onmessage = (event) => {
      if (state.sse.source !== source) return;
      state.sse.connected = true;
      handleStreamPayload(matchId, event.data, false);
    };
    source.onerror = () => {
      if (state.sse.source !== source) return;
      // Gracefully fall back to polling without disrupting spectator view
      try {
        source.close();
      } catch {
        // Ignore
      }
      state.sse.source = null;
      state.sse.connected = false;
      state.sse.failed = true;
      if (state.watchingMatchId === matchId && !state.replay.active) {
        fetchWatchedMatch(matchId);
      }
    };
  } catch {
    state.sse.source = null;
    state.sse.connected = false;
    state.sse.failed = true;
  }
}

async function fetchWatchedMatch(matchId) {
  if (!matchId || state.replay.active) return;
  if (state.sse.matchId === matchId && state.sse.source && !state.sse.failed) return;
  try {
    const result = await apiFetch(`/api/matches/${encodeURIComponent(matchId)}`);
    if (state.watchingMatchId !== matchId || state.replay.active) return;
    if (state.sse.matchId === matchId && state.sse.connected) return;
    const match = result.match;
    state.watchingMatchDetail = match;
    if (match?.arena) {
      const bo2 = match.status !== "running" ? getBo2Summary(match) : null;
      const cumulativeEvents = mergeLiveEvents(matchId, match.arena.events);
      renderArenaFrame(match.arena, {
        matchId: match.id,
        statusLabel: match.paused ? "已暂停" : match.status === "running" ? "实时直播" : bo2 ? formatBo2CompactHud(bo2) : "已结束",
        hudClass: match.status === "running" && !match.paused ? "is-live" : "",
        homeIsTeacher: Boolean(match.home_is_teacher),
        awayIsTeacher: Boolean(match.away_is_teacher),
        isReplay: false,
        paused: Boolean(match.paused),
        cumulativeEvents,
        seriesSummary: match.series_summary || match.match_stats?.series_summary || null,
      });
    }
    if (match?.match_stats || match?.series_summary) {
      renderTacticalBreakdown(match);
    }
  } catch {
    // Next overview poll reconciles finished/removed matches
  }
}

function selectLiveMatch(matchId, scrollToArena = false) {
  exitReplay(false);
  disconnectLiveStream();
  state.retainedFinishedMatchId = null;
  state.watchingMatchId = matchId;
  renderLiveStrip(state.overview?.live_matches || []);
  connectLiveStream(matchId);
  if (!state.sse.source || state.sse.failed) {
    fetchWatchedMatch(matchId);
  }
  if (scrollToArena) {
    $("#arena-section")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

function stopReplayTimer() {
  if (state.replay.timer) {
    clearInterval(state.replay.timer);
    state.replay.timer = null;
  }
}

function buildReplayIndexData(frames) {
  const allEvents = [];
  const seenEvents = new Set();
  const markers = [];
  let prevAlive = null;

  frames.forEach((frame, frameIdx) => {
    const frameTick = Number(frame?.tick ?? frameIdx);
    const evs = Array.isArray(frame?.events) ? frame.events : [];
    let hasKill = false;
    let hasObjective = false;

    for (const ev of evs) {
      if (!ev) continue;
      const evTick = Number(ev.tick ?? frameTick);
      const text = String(ev.text || "");
      const key = `${evTick}|${text}`;
      if (!seenEvents.has(key)) {
        seenEvents.add(key);
        allEvents.push({ tick: evTick, text });
      }
      if (/击毁|摧毁|消灭/.test(text)) hasKill = true;
      if (/占领|攻占|补给/.test(text)) hasObjective = true;
    }

    const tanks = Array.isArray(frame?.tanks) ? frame.tanks : [];
    const curAlive = new Map(tanks.map((t) => [t.id, Boolean(t.alive)]));
    if (prevAlive) {
      for (const [id, alive] of curAlive.entries()) {
        if (prevAlive.get(id) === true && !alive) {
          hasKill = true;
        }
      }
    }
    prevAlive = curAlive;

    if (hasKill) {
      markers.push({ index: frameIdx, tick: frameTick, type: "kill" });
    } else if (hasObjective) {
      markers.push({ index: frameIdx, tick: frameTick, type: "objective" });
    }
  });

  allEvents.sort((a, b) => a.tick - b.tick);
  return { allEvents, markers };
}

function renderReplayMarkers(markers, totalFrames) {
  const container = $("#replay-markers");
  if (!container) return;
  const maxIdx = Math.max(1, totalFrames - 1);
  container.innerHTML = markers
    .map((m) => {
      const pct = Math.max(0, Math.min(100, (m.index / maxIdx) * 100));
      const cls = m.type === "objective" ? "is-objective" : "is-kill";
      const label = m.type === "objective" ? `T${m.tick} 目标事件` : `T${m.tick} 击毁事件`;
      return `<i class="replay-marker ${cls}" style="left:${pct.toFixed(2)}%" title="${label}"></i>`;
    })
    .join("");
}

function renderReplayFrameAt(index) {
  const { frames, match, allEvents } = state.replay;
  if (!frames.length) return;
  const clamped = Math.max(0, Math.min(index, frames.length - 1));
  state.replay.index = clamped;
  $("#replay-scrubber").value = String(clamped);

  const frame = frames[clamped];
  const currentTick = Number(frame?.tick ?? clamped);
  const cumulativeEvents = allEvents.filter((ev) => ev.tick <= currentTick);

  const enrichedFrame = {
    home: match?.home_name,
    away: match?.away_name,
    home_side: match?.home_side ?? 0,
    seed: match?.seed,
    ...frame,
  };

  const bo2 = getBo2Summary(match);
  const replayStatus = bo2
    ? `${state.replay.playing ? "回放中" : "已暂停"} · ${formatBo2CompactHud(bo2)}`
    : state.replay.playing
      ? "回放播放中"
      : "回放已暂停";

  renderArenaFrame(enrichedFrame, {
    matchId: `replay-${match?.id || "frame"}`,
    statusLabel: replayStatus,
    hudClass: "is-replay",
    homeIsTeacher: Boolean(match?.home_is_teacher),
    awayIsTeacher: Boolean(match?.away_is_teacher),
    isReplay: true,
    paused: !state.replay.playing,
    cumulativeEvents,
    seriesSummary: match?.series_summary || match?.match_stats?.series_summary || null,
  });
}

function stepReplay(delta) {
  if (!state.replay.active || !state.replay.frames.length) return;
  if (state.replay.playing) {
    state.replay.playing = false;
    stopReplayTimer();
    $("#replay-play-btn").textContent = "播放";
  }
  renderReplayFrameAt(state.replay.index + delta);
}

function toggleReplayPlay() {
  if (!state.replay.active) return;
  if (state.replay.playing) {
    state.replay.playing = false;
    stopReplayTimer();
    $("#replay-play-btn").textContent = "播放";
    renderReplayFrameAt(state.replay.index);
  } else {
    if (state.replay.index >= state.replay.frames.length - 1) {
      state.replay.index = 0;
    }
    startReplayLoop();
  }
}

function startReplayLoop() {
  stopReplayTimer();
  state.replay.playing = true;
  $("#replay-play-btn").textContent = "暂停";
  const intervalMs = Math.max(80, Math.round(400 / state.replay.speed));
  state.replay.timer = setInterval(() => {
    if (state.replay.index >= state.replay.frames.length - 1) {
      state.replay.playing = false;
      $("#replay-play-btn").textContent = "重播";
      stopReplayTimer();
      renderReplayFrameAt(state.replay.index);
      return;
    }
    renderReplayFrameAt(state.replay.index + 1);
  }, intervalMs);
}

/* ==================== 离线回放补丁 ==================== */
// 赛场原版 app.js 从这里 fetch 线上 API。离线版只读本地 JSON（或 .json.gz，
// 由 serve.py 用 Content-Encoding: gzip 透明解压），绝不访问线上接口。
async function loadLocalReplay(src) {
  const url = String(src || "replays/replay.json").trim();
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) throw new Error(`读取本地回放失败：${url} (HTTP ${response.status})`);
  const data = await response.json();
  if (!data || !Array.isArray(data.frames) || !data.frames.length) {
    throw new Error(`本地回放没有可用 frames：${url}`);
  }
  return data;
}

async function openReplay(matchId) {
  try {
    const data = await loadLocalReplay(matchId);
    const frames = Array.isArray(data.frames) ? data.frames : [];
    if (!frames.length) {
      showToast("该对局暂无可用的回放帧数据", "error");
      return;
    }
    disconnectLiveStream();
    stopReplayTimer();
    state.retainedFinishedMatchId = null;
    const { allEvents, markers } = buildReplayIndexData(frames);
    state.replay.active = true;
    state.replay.match = data.match;
    state.replay.frames = frames;
    state.replay.allEvents = allEvents;
    state.replay.markers = markers;
    state.replay.index = 0;
    state.replay.speed = 1;

    const bo2 = getBo2Summary(data.match);
    $("#replay-banner").hidden = false;
    $("#replay-banner-text").textContent = bo2
      ? `历史回放：${data.match.home_name} vs ${data.match.away_name}（Bo2 第1局 ${bo2.leg1.home_score}:${bo2.leg1.away_score} / 第2局 ${bo2.leg2.home_score}:${bo2.leg2.away_score} · 总分 ${bo2.aggHome}:${bo2.aggAway}）`
      : `历史回放：${data.match.home_name} vs ${data.match.away_name}（${data.match.home_score} : ${data.match.away_score}）`;
    $("#replay-controls").hidden = false;
    $("#replay-scrubber").max = String(frames.length - 1);
    $("#replay-scrubber").value = "0";
    $("#replay-speed-btn").textContent = "1x";
    renderReplayMarkers(markers, frames.length);

    if (data.match?.match_stats || data.match?.series_summary) {
      renderTacticalBreakdown(data.match);
    } else {
      renderTacticalBreakdown(null);
    }

    renderLiveStrip(state.overview?.live_matches || []);
    renderReplayFrameAt(0);
    startReplayLoop();
    $("#arena-section")?.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    showToast(error.message, "error");
  }
}

function exitReplay(fetchCurrent = true) {
  stopReplayTimer();
  state.replay.active = false;
  state.replay.playing = false;
  state.replay.match = null;
  state.replay.frames = [];
  state.replay.allEvents = [];
  state.replay.markers = [];
  state.replay.index = 0;
  state.scene?.setPaused(false);

  $("#replay-banner").hidden = true;
  $("#replay-controls").hidden = true;
  renderLiveStrip(state.overview?.live_matches || []);

  if (fetchCurrent) {
    state.retainedFinishedMatchId = null;
    if (state.watchingMatchId) {
      connectLiveStream(state.watchingMatchId);
      if (!state.sse.source || state.sse.failed) {
        fetchWatchedMatch(state.watchingMatchId);
      }
    } else {
      renderArenaFrame(null);
    }
  }
}

/* ==================== 教师工作台渲染 ==================== */

function renderTeacherDashboard(data) {
  state.teacherDashboard = data;
  state.teacherSquad = data.teacher_squad || null;

  const stats = data.stats || {};
  const liveMatches = Array.isArray(data.live_matches) ? data.live_matches : [];
  const teams = Array.isArray(data.teams) ? data.teams : [];
  const studentTeams = teams.filter((t) => !t.is_teacher);
  const squad = data.teacher_squad;

  if (data.teacher?.username) {
    $("#teacher-account-label").textContent = `管理员账号：${data.teacher.username} · 维护教师小队基准 ONNX 模型、管理注册学生队伍并调度并发对局。`;
  }

  $("#tw-stat-live").textContent = String(liveMatches.length);
  $("#tw-stat-queued").textContent = `队列待开赛 ${data.queued_matches || 0} 场`;
  $("#tw-stat-students").textContent = String(studentTeams.length);
  $("#tw-stat-ready").textContent = `模型就绪 ${studentTeams.filter((t) => getTeamModelStatus(t) === "ready").length} 支`;
  $("#tw-stat-teacher-elo").textContent = String(Math.round(squad?.rating ?? 1200));
  $("#tw-stat-teacher-rank").textContent = squad?.rank ? `天梯第 ${squad.rank} 名` : "暂未定级";
  $("#tw-stat-matches").textContent = String(stats.completed_matches ?? 0);
  $("#tw-stat-season").textContent = `赛季 ${data.season?.label || `S${data.season?.number ?? 1}`}`;

  if (squad) {
    $("#tw-squad-model-badge").innerHTML = renderTeamModelBadges(squad);
    $("#tw-squad-name").textContent = squad.team_name || "教师小队";
    $("#tw-squad-record").textContent = `第 ${squad.rank || "—"} 名 · ${Math.round(squad.rating ?? 1200)} 分 · ${squad.wins || 0}胜 ${squad.draws || 0}平 ${squad.losses || 0}负`;
    $("#tw-squad-enabled").checked = squad.enabled !== false;

    renderModelPanel($("#teacher-model-panel"), squad);
  }

  const options = teams
    .filter((team) => ["ready", "partial"].includes(getTeamModelStatus(team)))
    .map((team) => teamModelOption(team));
  const readyOptions = options.filter((option) => !option.disabled);
  const placeholder = readyOptions.length ? "" : "暂无就绪队伍";
  syncSelectOptions($("#tw-home-select"), options, placeholder);
  syncSelectOptions($("#tw-away-select"), options, placeholder);

  if (readyOptions.length >= 2 && $("#tw-home-select").value === $("#tw-away-select").value) {
    $("#tw-away-select").value = readyOptions[1].value;
  }
  const canLaunch = readyOptions.length >= 2;
  $("#tw-start-match-btn").disabled = !canLaunch;
  $("#tw-start-tournament-btn").disabled = !canLaunch;

  $("#tw-live-badge").className = liveMatches.length ? "badge badge-green" : "badge badge-neutral";
  $("#tw-live-badge").innerHTML = `${liveMatches.length ? '<i class="live-dot"></i>' : ""}<span>${liveMatches.length} 场运行中</span>`;
  $("#tw-monitor-count").textContent = `${liveMatches.length} 场`;

  const monitorEl = $("#teacher-live-list");
  if (!liveMatches.length) {
    monitorEl.innerHTML = '<div class="empty-state empty-state-compact"><small>当前暂无运行中的对局</small></div>';
  } else {
    monitorEl.innerHTML = liveMatches
      .map((match) => {
        const homeScore = match.home_score ?? match.score?.[match.home_side ?? 0] ?? 0;
        const awayScore = match.away_score ?? match.score?.[1 - (match.home_side ?? 0)] ?? 0;
        return `
          <div class="teacher-live-item">
            <div class="teacher-live-info">
              <i class="live-dot ${match.paused ? "is-idle" : ""}"></i>
              <div class="team-cell-meta">
                <strong class="team-cell-name">${escapeHtml(match.home_name)} vs ${escapeHtml(match.away_name)}</strong>
                <span class="teacher-live-meta">比分 ${homeScore} : ${awayScore} · 回合 ${match.tick || 0} / ${match.max_ticks || DEFAULT_MAX_TICKS}${match.paused ? " · 已暂停" : ""}</span>
              </div>
            </div>
            <div class="teacher-live-actions">
              <button type="button" class="btn btn-tinted btn-sm" data-tw-watch="${escapeHtml(match.id)}">观战</button>
              <button type="button" class="btn btn-secondary btn-sm" data-tw-pause="${escapeHtml(match.id)}">${match.paused ? "继续" : "暂停"}</button>
              <button type="button" class="btn btn-ghost btn-sm" data-tw-stop="${escapeHtml(match.id)}">终止</button>
            </div>
          </div>
        `;
      })
      .join("");
  }

  $("#tw-teams-count").textContent = `${studentTeams.length} 支学生队伍`;
  const emptyEl = $("#tw-teams-empty");
  const tbody = $("#tw-teams-body");

  if (!studentTeams.length) {
    emptyEl.hidden = false;
    tbody.innerHTML = "";
    return;
  }

  emptyEl.hidden = true;
  tbody.innerHTML = studentTeams
    .map((team) => {
      const models = getTeamModels(team);
      const updatedAt = [models.assault?.updated_at, models.sniper?.updated_at].filter(Boolean).sort().at(-1);
      return `
      <tr>
        <td>
          <div class="team-cell">
            <span class="team-avatar">${escapeHtml((team.team_name || "S").slice(0, 1))}</span>
            <div class="team-cell-meta">
              <span class="team-cell-name">${escapeHtml(team.team_name)}</span>
              <span class="team-cell-sub mono">${escapeHtml(team.team_code || team.id)}</span>
            </div>
          </div>
        </td>
        <td>
          <div class="model-badges">
            ${renderTeamModelBadges(team)}
            ${models.mode === "shared" && models.assault?.filename ? `<span class="mono">${escapeHtml(models.assault.filename)}</span>` : ""}
          </div>
        </td>
        <td class="tabular">${escapeHtml(formatTime(updatedAt || team.model?.uploaded_at))}</td>
        <td class="tabular"><strong>${Math.round(team.rating ?? 1200)}</strong></td>
        <td class="tabular">${team.wins || 0} / ${team.draws || 0} / ${team.losses || 0}</td>
        <td class="tabular">${escapeHtml(formatTime(team.created_at))}</td>
        <td>
          <button type="button" class="btn btn-danger btn-sm" data-tw-delete-team="${escapeHtml(team.id)}" data-tw-delete-name="${escapeHtml(team.team_name)}">移除</button>
        </td>
      </tr>
    `;
    })
    .join("");
}

/* ==================== 数据拉取与轮询 ==================== */

async function fetchSession() {
  try {
    const me = await apiFetch("/api/auth/me");
    state.studentTeam = me.authenticated ? me.team : null;
    state.teacherAuth = Boolean(me.teacher_authenticated);
    state.teacherInfo = me.teacher || null;
    updateTopbarAuth();
  } catch {
    // Keep local state on transient failure
  }
}

async function refreshTeacherDashboard() {
  if (!state.teacherAuth) return;
  try {
    const data = await apiFetch("/api/teacher/dashboard");
    renderTeacherDashboard(data);
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function refreshAll(force = false) {
  if (state.isPolling) return;
  const now = Date.now();
  // When SSE is actively pushing every tick, reduce overview polling cadence to save bandwidth
  if (!force && state.sse.connected && now - state.lastOverviewPollAt < 1500) {
    return;
  }
  state.isPolling = true;
  state.lastOverviewPollAt = now;
  try {
    const overview = await apiFetch("/api/overview");
    renderOverview(overview);

    if (state.env === "student" && state.watchingMatchId && !state.replay.active) {
      if (!state.sse.connected && (!state.sse.source || state.sse.failed)) {
        await fetchWatchedMatch(state.watchingMatchId);
      }
    } else if (state.env === "teacher" && state.teacherAuth) {
      const dash = await apiFetch("/api/teacher/dashboard");
      renderTeacherDashboard(dash);
    }
  } catch {
    // Transient network disconnect; next poll retries automatically
  } finally {
    state.isPolling = false;
  }
}

/* ==================== 上传 ONNX 模型 ==================== */

function validateOnnxFileClient(file) {
  if (!file) return "请选择一个 .onnx 模型文件";
  if (!file.name.toLowerCase().endsWith(".onnx")) {
    return "仅支持 .onnx 格式的深度学习模型文件";
  }
  if (file.size === 0) return "所选模型文件为空，请重新选择";
  if (file.size > MAX_ONNX_BYTES) return "模型文件体积超过 10 MB 限制";
  return null;
}

async function uploadOnnxModel({ file, endpoint, tankClass, alertEl, onSuccess }) {
  const clientError = validateOnnxFileClient(file);
  if (clientError) {
    setInlineAlert(alertEl, clientError, "error");
    showToast(clientError, "error");
    return false;
  }

  setInlineAlert(alertEl, `正在校验并上传 ${file.name}…`, "info");
  try {
    const formData = new FormData();
    formData.append("file", file, file.name);
    formData.append("tank_class", tankClass);
    const result = await apiFetch(`${endpoint}?tank_class=${tankClass}`, { method: "POST", body: formData });
    const shapeHint = result.model?.input_shape ? ` · 输入 ${formatShape(result.model.input_shape)}` : "";
    setInlineAlert(alertEl, `模型 ${file.name} 校验通过并已生效${shapeHint}`, "success");
    showToast(`ONNX 模型已上传：${file.name}`, "success");
    await onSuccess(result);
    return true;
  } catch (error) {
    setInlineAlert(alertEl, error.message, "error");
    showToast(error.message, "error");
    return false;
  }
}

function bindModelPanel(panel, endpoint, onSuccess) {
  panel.append($("#model-panel-template").content.cloneNode(true));
  panel.querySelector(".model-slot-grid").innerHTML = MODEL_CLASSES.map(modelSlotMarkup).join("");

  const slots = Array.from(panel.querySelectorAll("[data-model-slot]"));
  const uploads = slots.map((slot) => {
    const tankClass = slot.dataset.modelSlot;
    const label = slot.querySelector("h4").textContent;
    const form = $("#model-upload-template").content.firstElementChild.cloneNode(true);
    const input = form.querySelector('input[type="file"]');
    const pick = form.querySelector("[data-model-pick]");
    const submit = form.querySelector('[type="submit"]');
    const filename = form.querySelector(".model-upload-filename");
    const alert = form.querySelector(".inline-alert");
    pick.setAttribute("aria-label", `选择文件 · ${label}`);
    submit.setAttribute("aria-label", `上传 · ${label}`);
    slot.append(form);
    return { slot, tankClass, form, input, pick, submit, filename, alert, file: null };
  });
  let uploading = false;

  function updateUploadButtons() {
    for (const upload of uploads) {
      upload.pick.disabled = uploading;
      upload.input.disabled = uploading;
      upload.submit.disabled = uploading || !upload.file;
    }
  }

  for (const upload of uploads) {
    const { slot, tankClass, form, input, pick, submit, filename, alert } = upload;
    const selectFile = (file) => {
      if (!file || uploading) return;
      upload.file = file;
      filename.textContent = file.name;
      filename.title = file.name;
      setInlineAlert(alert, "");
      updateUploadButtons();
    };

    pick.addEventListener("click", () => input.click());
    input.addEventListener("change", () => {
      selectFile(input.files[0]);
      input.value = "";
    });
    form.addEventListener("reset", () => {
      upload.file = null;
      filename.textContent = "";
      filename.removeAttribute("title");
      setInlineAlert(alert, "");
      updateUploadButtons();
    });
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (uploading || !upload.file) return;
      uploading = true;
      updateUploadButtons();
      submit.textContent = "上传中…";
      try {
        const succeeded = await uploadOnnxModel({ file: upload.file, endpoint, tankClass, alertEl: alert, onSuccess });
        if (succeeded) {
          upload.file = null;
          filename.textContent = "";
          filename.removeAttribute("title");
        }
      } finally {
        uploading = false;
        submit.textContent = "上传";
        updateUploadButtons();
      }
    });

    for (const eventName of ["dragenter", "dragover"]) {
      slot.addEventListener(eventName, (event) => {
        event.preventDefault();
        if (!uploading) slot.classList.add("is-dragover");
      });
    }
    slot.addEventListener("dragleave", (event) => {
      if (!slot.contains(event.relatedTarget)) slot.classList.remove("is-dragover");
    });
    slot.addEventListener("drop", (event) => {
      event.preventDefault();
      slot.classList.remove("is-dragover");
      selectFile(event.dataTransfer?.files[0]);
    });
  }
}

/* ==================== 对决发起 ==================== */

async function launchStudentChallenge(opponentId, options = {}) {
  if (!state.studentTeam) {
    openStudentAuthModal("login");
    showToast("请先登录或注册学生队伍", "info");
    return;
  }
  const ownModelError = getTeamMatchModelError(state.studentTeam);
  if (ownModelError) {
    showToast(ownModelError, "error");
    $("#student-panel")?.scrollIntoView({ behavior: "smooth", block: "center" });
    return;
  }
  if (!opponentId) {
    showToast("请选择一个已就绪的对手队伍", "error");
    return;
  }
  const opponent = state.overview?.leaderboard?.find((team) => team.id === opponentId);
  if (opponent) {
    const opponentModelError = getTeamMatchModelError(opponent);
    if (opponentModelError) throw new Error(opponentModelError);
    if (opponent.enabled === false) throw new Error(`队伍「${opponent.team_name}」暂未开放挑战。`);
  }

  const ranked = options.ranked !== undefined ? Boolean(options.ranked) : state.challengeMode === "ranked";
  const payload = { opponent_team_id: opponentId, ranked };
  if (ranked) {
    payload.series_format = "bo2";
  } else if (options.seed !== undefined && options.seed !== null && String(options.seed).trim() !== "") {
    const parsedSeed = Number.parseInt(String(options.seed).trim(), 10);
    if (!Number.isInteger(parsedSeed) || parsedSeed < 0) {
      throw new Error("自定义地图 Seed 必须为非负整数。");
    }
    payload.seed = parsedSeed;
  }

  const result = await apiFetch("/api/matches", {
    method: "POST",
    body: JSON.stringify(payload),
  });

  const matchId = result.match?.id;
  const modeNote = ranked ? "排位赛 (Bo2 双图换边)" : "练习赛 (不计分)";
  showToast(`${modeNote}已启动（当前 ${result.live_count || 1} 场并发进行中）`, "success");
  closeModal("challenge-modal");
  await refreshAll(true);
  if (matchId) {
    selectLiveMatch(matchId, true);
  }
}

async function launchAutoMatchmake(options = {}) {
  if (!state.studentTeam) {
    openStudentAuthModal("login");
    showToast("请先登录学生队伍再自动匹配对手", "info");
    return;
  }
  const ownModelError = getTeamMatchModelError(state.studentTeam);
  if (ownModelError) {
    showToast(ownModelError, "error");
    $("#student-panel")?.scrollIntoView({ behavior: "smooth", block: "center" });
    return;
  }

  const ranked = options.ranked !== undefined ? Boolean(options.ranked) : state.challengeMode === "ranked";
  const body = { ranked };
  if (ranked) {
    body.series_format = "bo2";
  } else if (options.seed !== undefined && options.seed !== null && String(options.seed).trim() !== "") {
    const parsedSeed = Number.parseInt(String(options.seed).trim(), 10);
    if (!Number.isInteger(parsedSeed) || parsedSeed < 0) {
      throw new Error("自定义地图 Seed 必须为非负整数。");
    }
    body.seed = parsedSeed;
  }

  const result = await apiFetch("/api/matches/matchmake", {
    method: "POST",
    body: JSON.stringify(body),
  });
  const match = result.match;
  const opponentName =
    result.opponent?.team_name ||
    (match?.home_team_id === state.studentTeam.id ? match?.away_name : match?.home_name) ||
    "相近对手";
  const opponentRating = Number.isFinite(Number(result.opponent?.rating))
    ? `（${Math.round(Number(result.opponent.rating))} 分）`
    : "";
  const modeLabel = ranked ? "排位赛 (Bo2 双图换边)" : "练习赛 (不计分)";
  showToast(`已自动匹配对手「${opponentName}」${opponentRating}，${modeLabel}已启动！`, "success");
  closeModal("challenge-modal");
  await refreshAll(true);
  if (match?.id) {
    selectLiveMatch(match.id, true);
  }
}

function openChallengeModal(preselectedOpponentId = "") {
  if (!state.studentTeam) {
    openStudentAuthModal("login");
    return;
  }
  renderModelSlots($("#challenge-self-summary"), getTeamModels(state.studentTeam));
  const opponents = getStudentOpponentOptions();
  const hasReadyOpponent = opponents.some((option) => !option.disabled);

  const selectEl = $("#challenge-opponent-select");
  selectEl.dataset.renderedKey = "";
  syncSelectOptions(selectEl, opponents, hasReadyOpponent ? "" : "暂无已就绪对手");
  if (preselectedOpponentId && opponents.some((o) => o.value === preselectedOpponentId && !o.disabled)) {
    selectEl.value = preselectedOpponentId;
  }

  const modelError = getTeamMatchModelError(state.studentTeam);
  const canLaunch = !modelError && hasReadyOpponent;
  $("#challenge-submit-btn").disabled = !canLaunch;
  const modalMmBtn = $("#challenge-matchmake-btn");
  if (modalMmBtn) modalMmBtn.disabled = !canLaunch;
  setInlineAlert($("#challenge-error"), modelError, "error");
  syncChallengeModeUI();
  openModal("challenge-modal");
}

/* ==================== 登录与注册弹窗 ==================== */

function setStudentAuthMode(mode) {
  state.authMode = mode;
  const isRegister = mode === "register";
  $("#auth-tab-login").classList.toggle("is-active", !isRegister);
  $("#auth-tab-register").classList.toggle("is-active", isRegister);
  $("#auth-team-name-field").hidden = !isRegister;
  $("#auth-team-name").required = isRegister;
  $("#student-auth-submit").textContent = isRegister ? "注册并登录" : "登录";
  $("#auth-password").autocomplete = isRegister ? "new-password" : "current-password";
  setInlineAlert($("#student-auth-error"), "");
}

function openStudentAuthModal(mode = "login") {
  setStudentAuthMode(mode);
  $("#student-auth-form").reset();
  openModal("student-auth-modal");
}

/* ==================== 事件绑定与初始化 ==================== */

function initScene() {
  const stage = $("#game-board");
  try {
    state.scene = createBattleScene(stage);
    $("#reset-camera").addEventListener("click", () => state.scene?.resetCamera());
    const tacticalBtn = $("#toggle-tactical-overlay");
    if (tacticalBtn) {
      tacticalBtn.addEventListener("click", () => {
        state.tacticalOverlay = !state.tacticalOverlay;
        tacticalBtn.classList.toggle("is-active", state.tacticalOverlay);
        tacticalBtn.setAttribute("aria-pressed", String(state.tacticalOverlay));
        state.scene?.setTacticalOverlay(state.tacticalOverlay);
      });
    }
  } catch (error) {
    console.error("Failed to initialize 3D scene:", error);
    $("#scene-loading").hidden = true;
    $("#scene-fallback").hidden = false;
  }
}

function bindEvents() {
  bindModelPanel($("#student-model-panel"), "/api/student/model", async (result) => {
    if (result.team && result.team.id === state.studentTeam?.id) {
      state.studentTeam = result.team;
      renderStudentPanel();
    }
    await refreshAll();
  });
  bindModelPanel($("#teacher-model-panel"), "/api/teacher/squad/model", refreshTeacherDashboard);
  $("#challenge-self-summary").innerHTML = MODEL_CLASSES.map(modelSlotMarkup).join("");

  $("#history-mode-filter").addEventListener("click", (event) => {
    const button = event.target.closest("[data-mode]");
    if (!button || !state.overview) return;
    state.historyMode = button.dataset.mode;
    renderHistory(state.overview.recent_matches);
  });

  $("#env-student-btn").addEventListener("click", () => setEnvironment("student"));
  $("#env-teacher-btn").addEventListener("click", () => setEnvironment("teacher"));
  $("#teacher-back-student-btn").addEventListener("click", () => setEnvironment("student"));
  $("#brand-home").addEventListener("click", (event) => {
    event.preventDefault();
    setEnvironment("student");
    window.scrollTo({ top: 0, behavior: "smooth" });
  });

  $("#open-spec-btn").addEventListener("click", () => openModal("spec-modal"));
  $("#topbar-student-auth-btn").addEventListener("click", () => openStudentAuthModal("login"));
  $("#panel-login-btn").addEventListener("click", () => openStudentAuthModal("login"));
  $("#panel-register-btn").addEventListener("click", () => openStudentAuthModal("register"));

  $("#hero-upload-btn").addEventListener("click", () => {
    if (!state.studentTeam) {
      openStudentAuthModal("register");
      return;
    }
    $("#student-panel")?.scrollIntoView({ behavior: "smooth", block: "center" });
    $('#student-model-panel [data-model-slot="both"] [data-model-pick]').click();
  });

  $("#hero-challenge-btn").addEventListener("click", () => openChallengeModal());

  const handleStudentLogout = async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST", body: "{}" });
    } catch {
      // Ignore logout error
    }
    state.studentTeam = null;
    $$("#student-model-panel .model-upload").forEach((form) => form.reset());
    clearLegacyStoredTokens();
    updateTopbarAuth();
    renderStudentPanel();
    renderLeaderboard(state.overview?.leaderboard || []);
    showToast("已退出学生队伍账号", "info");
  };
  $("#topbar-student-logout").addEventListener("click", handleStudentLogout);

  const handleTeacherLogout = async () => {
    try {
      await apiFetch("/api/teacher/logout", { method: "POST", body: "{}" });
    } catch {
      // Ignore logout error
    }
    state.teacherAuth = false;
    state.teacherInfo = null;
    clearLegacyStoredTokens();
    updateTopbarAuth();
    if (state.env === "teacher") setEnvironment("student");
    showToast("已退出教师工作台", "info");
  };
  $("#topbar-teacher-logout-btn").addEventListener("click", handleTeacherLogout);
  $("#teacher-logout-btn").addEventListener("click", handleTeacherLogout);

  $("#auth-tab-login").addEventListener("click", () => setStudentAuthMode("login"));
  $("#auth-tab-register").addEventListener("click", () => setStudentAuthMode("register"));
  $("#student-auth-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const submitBtn = $("#student-auth-submit");
    submitBtn.disabled = true;
    setInlineAlert($("#student-auth-error"), "");

    const username = $("#auth-username").value.trim();
    const password = $("#auth-password").value;
    const teamName = $("#auth-team-name").value.trim();

    try {
      const endpoint = state.authMode === "register" ? "/api/auth/register" : "/api/auth/login";
      const body =
        state.authMode === "register"
          ? { username, password, team_name: teamName || username }
          : { username, password };
      const result = await apiFetch(endpoint, { method: "POST", body: JSON.stringify(body) });
      clearLegacyStoredTokens();
      state.studentTeam = result.team;
      updateTopbarAuth();
      closeModal("student-auth-modal");
      showToast(
        state.authMode === "register" ? `欢迎加入 TankGo，${result.team.team_name}` : `已登录：${result.team.team_name}`,
        "success",
      );
      await refreshAll();
    } catch (error) {
      setInlineAlert($("#student-auth-error"), error.message, "error");
    } finally {
      submitBtn.disabled = false;
    }
  });

  $("#teacher-auth-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const submitBtn = $("#teacher-auth-submit");
    submitBtn.disabled = true;
    setInlineAlert($("#teacher-auth-error"), "");

    try {
      const result = await apiFetch("/api/teacher/login", {
        method: "POST",
        body: JSON.stringify({
          username: $("#teacher-username").value.trim(),
          password: $("#teacher-password").value,
        }),
      });
      clearLegacyStoredTokens();
      state.teacherAuth = true;
      state.teacherInfo = result.teacher || { username: $("#teacher-username").value.trim() };
      state.teacherSquad = result.teacher_squad || null;
      $("#teacher-password").value = "";
      updateTopbarAuth();
      closeModal("teacher-auth-modal");
      showToast("已进入教师工作台", "success");
      setEnvironment("teacher");
    } catch (error) {
      setInlineAlert($("#teacher-auth-error"), error.message, "error");
    } finally {
      submitBtn.disabled = false;
    }
  });

  const handleChallengeModeClick = (event) => {
    const btn = event.target.closest("[data-ranked]");
    if (!btn) return;
    state.challengeMode = btn.dataset.ranked === "true" ? "ranked" : "practice";
    syncChallengeModeUI();
  };
  $("#quick-mode-toggle")?.addEventListener("click", handleChallengeModeClick);
  $("#challenge-mode-toggle")?.addEventListener("click", handleChallengeModeClick);

  $("#close-breakdown-btn")?.addEventListener("click", () => {
    $("#tactical-breakdown-card").hidden = true;
  });

  $("#quick-challenge-btn").addEventListener("click", async () => {
    const opponentId = $("#quick-opponent-select").value;
    const seed = $("#quick-practice-seed")?.value;
    try {
      await launchStudentChallenge(opponentId, { seed });
    } catch (error) {
      showToast(error.message, "error");
    }
  });

  $("#quick-matchmake-btn")?.addEventListener("click", async (event) => {
    const btn = event.currentTarget;
    btn.disabled = true;
    try {
      await launchAutoMatchmake({ seed: $("#quick-practice-seed")?.value });
    } catch (error) {
      showToast(error.message, "error");
    } finally {
      renderStudentPanel();
    }
  });

  $("#challenge-matchmake-btn")?.addEventListener("click", async (event) => {
    const btn = event.currentTarget;
    btn.disabled = true;
    setInlineAlert($("#challenge-error"), "");
    try {
      await launchAutoMatchmake({ seed: $("#challenge-practice-seed")?.value });
    } catch (error) {
      setInlineAlert($("#challenge-error"), error.message, "error");
    } finally {
      btn.disabled = getTeamModelStatus(state.studentTeam) !== "ready"
        || !getStudentOpponentOptions().some((option) => !option.disabled);
    }
  });

  $("#challenge-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const submitBtn = $("#challenge-submit-btn");
    submitBtn.disabled = true;
    setInlineAlert($("#challenge-error"), "");
    try {
      await launchStudentChallenge($("#challenge-opponent-select").value, {
        seed: $("#challenge-practice-seed")?.value,
      });
    } catch (error) {
      setInlineAlert($("#challenge-error"), error.message, "error");
    } finally {
      submitBtn.disabled = getTeamModelStatus(state.studentTeam) !== "ready"
        || !getStudentOpponentOptions().some((option) => !option.disabled);
    }
  });

  $("#live-match-list").addEventListener("click", (event) => {
    const card = event.target.closest("[data-watch-match]");
    if (!card) return;
    selectLiveMatch(card.dataset.watchMatch, false);
  });

  $("#leaderboard-body").addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-challenge-team]");
    if (!btn) return;
    const opponentId = btn.dataset.challengeTeam;
    if (!state.studentTeam) {
      openStudentAuthModal("login");
      showToast("请先登录学生队伍再发起挑战", "info");
      return;
    }
    if (getTeamModelStatus(state.studentTeam) !== "ready") {
      openChallengeModal(opponentId);
      return;
    }
    btn.disabled = true;
    try {
      await launchStudentChallenge(opponentId);
    } catch (error) {
      showToast(error.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  $("#history-body").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-replay-match]");
    if (!btn) return;
    openReplay(btn.dataset.replayMatch);
  });

  $("#exit-replay-btn").addEventListener("click", () => exitReplay(true));
  $("#replay-prev-btn")?.addEventListener("click", () => stepReplay(-1));
  $("#replay-next-btn")?.addEventListener("click", () => stepReplay(1));
  $("#replay-play-btn").addEventListener("click", () => toggleReplayPlay());
  $("#replay-scrubber").addEventListener("input", (event) => {
    if (!state.replay.active) return;
    renderReplayFrameAt(Number(event.target.value));
  });
  $("#replay-speed-btn").addEventListener("click", () => {
    if (!state.replay.active) return;
    const speeds = [0.5, 1, 2, 4];
    const next = speeds[(speeds.indexOf(state.replay.speed) + 1) % speeds.length];
    state.replay.speed = next;
    $("#replay-speed-btn").textContent = `${next}x`;
    if (state.replay.playing) startReplayLoop();
  });

  $("#refresh-button").addEventListener("click", () => refreshAll(true));
  $("#tw-refresh-btn").addEventListener("click", () => refreshTeacherDashboard());

  $("#tw-squad-enabled").addEventListener("change", async (event) => {
    const enabled = event.target.checked;
    try {
      await apiFetch("/api/teacher/squad", {
        method: "PATCH",
        body: JSON.stringify({ enabled }),
      });
      showToast(enabled ? "教师小队已开放学生挑战" : "教师小队已暂停接受挑战", "success");
      await refreshTeacherDashboard();
    } catch (error) {
      event.target.checked = !enabled;
      showToast(error.message, "error");
    }
  });

  $("#tw-start-match-btn").addEventListener("click", async () => {
    const homeId = $("#tw-home-select").value;
    const awayId = $("#tw-away-select").value;
    if (!homeId || !awayId) {
      showToast("请选择主队和客队", "error");
      return;
    }
    if (homeId === awayId) {
      showToast("请选择两支不同的队伍进行对决", "error");
      return;
    }
    const teams = state.teacherDashboard?.teams || [];
    for (const id of [homeId, awayId]) {
      const team = teams.find((item) => item.id === id);
      const error = team && getTeamMatchModelError(team);
      if (error) {
        showToast(error, "error");
        return;
      }
    }
    try {
      const result = await apiFetch("/api/teacher/matches", {
        method: "POST",
        body: JSON.stringify({ home_team_id: homeId, away_team_id: awayId, ranked: true }),
      });
      showToast(`对局已启动（当前 ${result.live_count || 1} 场并发运行中）`, "success");
      await refreshTeacherDashboard();
    } catch (error) {
      showToast(error.message, "error");
    }
  });

  $("#tw-start-tournament-btn").addEventListener("click", async () => {
    const rounds = Number($("#tw-rounds-select").value || 1);
    const concurrency = Number($("#tw-concurrency-select").value || 3);
    try {
      const result = await apiFetch("/api/teacher/tournaments", {
        method: "POST",
        body: JSON.stringify({ rounds, concurrency, swap_sides: true, ranked: true }),
      });
      showToast(`循环赛已排期：共 ${result.scheduled} 场，立即并发开赛 ${result.started_immediately} 场`, "success");
      await refreshTeacherDashboard();
    } catch (error) {
      showToast(error.message, "error");
    }
  });

  $("#teacher-live-list").addEventListener("click", async (event) => {
    const watchBtn = event.target.closest("[data-tw-watch]");
    if (watchBtn) {
      const matchId = watchBtn.dataset.twWatch;
      setEnvironment("student");
      selectLiveMatch(matchId, true);
      return;
    }

    const pauseBtn = event.target.closest("[data-tw-pause]");
    if (pauseBtn) {
      try {
        const result = await apiFetch(`/api/teacher/matches/${encodeURIComponent(pauseBtn.dataset.twPause)}/pause`, {
          method: "POST",
          body: "{}",
        });
        showToast(result.paused ? "对局已暂停" : "对局继续运行", "info");
        await refreshTeacherDashboard();
      } catch (error) {
        showToast(error.message, "error");
      }
      return;
    }

    const stopBtn = event.target.closest("[data-tw-stop]");
    if (stopBtn) {
      try {
        await apiFetch(`/api/teacher/matches/${encodeURIComponent(stopBtn.dataset.twStop)}/stop`, {
          method: "POST",
          body: "{}",
        });
        showToast("已终止该场对局", "info");
        await refreshTeacherDashboard();
      } catch (error) {
        showToast(error.message, "error");
      }
    }
  });

  $("#tw-teams-body").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-tw-delete-team]");
    if (!btn) return;
    const teamId = btn.dataset.twDeleteTeam;
    const teamName = btn.dataset.twDeleteName || teamId;
    openConfirmDialog({
      title: `移除学生队伍「${teamName}」`,
      message: "移除后该队伍账号与已上传的 ONNX 模型将被删除，无法撤销。确认继续吗？",
      confirmLabel: "确认移除",
      onConfirm: async () => {
        await apiFetch(`/api/teacher/teams/${encodeURIComponent(teamId)}`, { method: "DELETE" });
        showToast(`已移除队伍：${teamName}`, "success");
        await refreshTeacherDashboard();
      },
    });
  });

  $("#tw-reset-ladder-btn").addEventListener("click", () => {
    openConfirmDialog({
      title: "重置天梯积分与对局记录",
      message: "所有队伍的天梯分将重置为 1200 并开启新赛季，已注册队伍与 ONNX 模型会被保留。",
      confirmLabel: "重置天梯",
      onConfirm: async () => {
        await apiFetch("/api/teacher/reset/ladder", { method: "POST", body: "{}" });
        showToast("天梯积分已重置并开启新赛季", "success");
        await refreshTeacherDashboard();
      },
    });
  });

  $("#tw-reset-system-btn").addEventListener("click", () => {
    openConfirmDialog({
      title: "重置全部系统数据",
      message: "将清空所有已注册学生队伍、学生 ONNX 模型及全部历史对局，仅保留教师小队。",
      confirmLabel: "确认清空",
      onConfirm: async () => {
        await apiFetch("/api/teacher/reset/system", { method: "POST", body: "{}" });
        state.studentTeam = null;
        clearLegacyStoredTokens();
        updateTopbarAuth();
        showToast("系统数据已重置，仅保留教师小队", "success");
        await refreshTeacherDashboard();
      },
    });
  });

  $("#confirm-modal-ok").addEventListener("click", async () => {
    const action = state.pendingConfirmAction;
    closeModal("confirm-modal");
    state.pendingConfirmAction = null;
    if (!action) return;
    try {
      await action();
    } catch (error) {
      showToast(error.message, "error");
    }
  });

  $$("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });
  $$(".modal-backdrop").forEach((backdrop) => {
    backdrop.addEventListener("click", (event) => {
      if (event.target === backdrop) closeModal(backdrop.id);
    });
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      $$(".modal-backdrop:not([hidden])").forEach((m) => closeModal(m.id));
      return;
    }
    if (!state.replay.active) return;
    if (document.querySelector(".modal-backdrop:not([hidden])")) return;
    const target = event.target;
    if (
      target &&
      (target.isContentEditable ||
        ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))
    ) {
      return;
    }
    if (event.code === "Space" || event.key === " ") {
      event.preventDefault();
      toggleReplayPlay();
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      stepReplay(-1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      stepReplay(1);
    }
  });
}

async function init() {
  // 离线模式：不登录、不拉 overview / matches、不轮询，只加载本地回放。
  clearLegacyStoredTokens();
  initScene();
  bindEvents();
  const params = new URLSearchParams(window.location.search);
  const src = params.get("replay") || params.get("match") || "replays/replay.json";
  document.title = `TankGo · 离线回放 · ${src}`;
  await openReplay(src);
}

init();
