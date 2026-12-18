const tg = window.Telegram?.WebApp;
if (tg) {
  tg.ready();
  tg.expand();
}

const LOCALE = "en-US";

function getAuthHeader() {
  if (tg && tg.initData) {
    return `tma ${tg.initData}`;
  }
  const devId = new URLSearchParams(window.location.search).get("dev_user_id");
  if (devId) {
    return `dev ${devId}`;
  }
  return "";
}

async function parseErrorMessage(res) {
  let message = `Request failed (${res.status})`;
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") {
      message = data.detail;
    } else if (Array.isArray(data?.detail)) {
      message = data.detail
        .map((err) => {
          const msg = err?.msg || "Invalid value";
          const field = Array.isArray(err?.loc)
            ? err.loc.filter((p) => p !== "body").join(".")
            : "";
          return field ? `${field}: ${msg}` : msg;
        })
        .join(" · ");
    } else if (data?.detail && typeof data.detail === "object") {
      message = data.detail.message || JSON.stringify(data.detail);
    } else if (typeof data?.message === "string") {
      message = data.message;
    }
  } catch (_) {
    if (res.status === 502 || res.status === 503) {
      message = "Server is temporarily unavailable.";
    }
  }
  return message;
}

async function apiFetch(path, options = {}) {
  const headers = {
    Authorization: getAuthHeader(),
    ...(options.headers || {}),
  };
  let res;
  try {
    res = await fetch(path, { ...options, headers });
  } catch (_) {
    throw new Error("Network error. Check your connection.");
  }
  if (!res.ok) {
    throw new Error(await parseErrorMessage(res));
  }
  if (res.status === 204) return null;
  return res.json();
}

let toastTimer = null;
function showToast(msg, duration = 3000) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), duration);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatNumber(value) {
  return Number(value ?? 0).toLocaleString(LOCALE);
}

function formatDate(iso) {
  return new Date(iso).toLocaleDateString(LOCALE, {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function formatDateShort(iso) {
  return new Date(iso).toLocaleDateString(LOCALE, {
    month: "short",
    day: "numeric",
  });
}

function formatTime(iso) {
  return new Date(iso).toLocaleTimeString(LOCALE, {
    hour: "numeric",
    minute: "2-digit",
  });
}

function formatDateTime(iso) {
  return `${formatDate(iso)} · ${formatTime(iso)}`;
}

function pluralize(count, singular, plural = `${singular}s`) {
  return `${formatNumber(count)} ${count === 1 ? singular : plural}`;
}

function formatWorkoutTitle(workout) {
  const names = Array.isArray(workout.exercises) ? workout.exercises : [];
  if (!names.length) return `Workout #${workout.workout_id}`;
  if (names.length <= 2) return names.join(" · ");
  return `${names.slice(0, 2).join(" · ")} +${names.length - 2}`;
}

const METRIC_LABELS = {
  max_weight: "Max Weight (kg)",
  total_volume: "Total Volume (kg)",
  best_reps: "Best Reps",
};

// State
let currentSort = "desc";
let currentWorkout = null;
let currentMetric = "max_weight";
let progressData = [];
let chartInstance = null;

// --- TAB NAVIGATION ---
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const tab = btn.dataset.tab;
    document
      .querySelectorAll(".tab-btn")
      .forEach((b) => b.classList.toggle("active", b === btn));
    document
      .querySelectorAll(".tab-panel")
      .forEach((p) => p.classList.toggle("active", p.id === `tab-${tab}`));

    const titles = {
      workouts: "Workouts",
      stats: "Stats",
      progress: "Progress",
    };
    document.getElementById("page-title").textContent = titles[tab];

    if (tab === "stats") loadStats();
    if (tab === "progress") loadExercises();
  });
});

// --- LOAD USER ---
async function loadMe() {
  try {
    const me = await apiFetch("/api/me");
    document.getElementById("user-badge").textContent =
      me.first_name || me.username || `#${me.user_id}`;
  } catch (err) {
    document.getElementById("user-badge").textContent = "Unauthorized";
    showToast(err.message);
  }
}

// --- TAB 1: WORKOUTS ---
async function loadWorkouts() {
  const period = document.getElementById("period-select").value;
  const listEl = document.getElementById("workouts-list");
  listEl.innerHTML = `<p class="muted">Loading…</p>`;

  try {
    const workouts = await apiFetch(
      `/api/workouts?period=${period}&sort=${currentSort}`,
    );
    if (!workouts.length) {
      listEl.innerHTML = `<p class="muted">No workouts found for this period.</p>`;
      return;
    }

    listEl.innerHTML = workouts
      .map((w) => {
        const hasVolume = w.total_volume > 0;
        const volumeText = hasVolume
          ? `${formatNumber(w.total_volume)} kg`
          : "BW";
        return `
      <div class="workout-card" data-id="${w.workout_id}">
        <div class="workout-info">
          <div class="workout-title">${escapeHtml(formatWorkoutTitle(w))}</div>
          <div class="workout-meta">${escapeHtml(formatDateTime(w.started_at))}</div>
          <div class="workout-submeta">${pluralize(w.exercise_count, "exercise")} · ${pluralize(w.set_count, "set")}</div>
        </div>
        <div class="workout-volume${hasVolume ? "" : " bw"}" title="${hasVolume ? "Total volume" : "Bodyweight"}">${volumeText}</div>
      </div>
    `;
      })
      .join("");

    listEl.querySelectorAll(".workout-card").forEach((card) => {
      card.addEventListener("click", () => openWorkoutModal(card.dataset.id));
    });
  } catch (err) {
    listEl.innerHTML = `<p class="muted"></p>`;
    listEl.querySelector("p").textContent = err.message;
  }
}

document
  .getElementById("period-select")
  .addEventListener("change", loadWorkouts);

document.getElementById("sort-toggle").addEventListener("click", (e) => {
  const btn = e.currentTarget;
  currentSort = currentSort === "desc" ? "asc" : "desc";
  btn.dataset.sort = currentSort;
  document.getElementById("sort-label").textContent =
    currentSort === "desc" ? "Newest" : "Oldest";
  loadWorkouts();
});

// --- MODAL: DETAIL / EDIT / DELETE ---
async function openWorkoutModal(workoutId) {
  try {
    const detail = await apiFetch(`/api/workouts/${workoutId}`);
    currentWorkout = detail;
    document.getElementById("modal-title").textContent =
      `Workout #${detail.workout_id}`;
    document.getElementById("modal-date").textContent = formatDateTime(
      detail.started_at,
    );
    renderModalSets();
    document.getElementById("workout-modal").classList.remove("hidden");
  } catch (err) {
    showToast(err.message);
  }
}

function renderModalSets() {
  const container = document.getElementById("modal-sets");
  container.innerHTML = currentWorkout.sets
    .map(
      (s, i) => `
    <div class="set-edit-row" data-index="${i}">
      <span class="set-edit-name">${escapeHtml(s.display_name)}</span>
      <label class="input-pill" title="Weight (kg)">
        <svg class="input-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M6.5 6.5v11M17.5 6.5v11M3.5 9v6M20.5 9v6M6.5 12h11" />
        </svg>
        <input class="set-input weight-input" type="number" inputmode="decimal" step="0.5" min="0" value="${escapeHtml(s.weight ?? "")}" aria-label="Weight in kg" />
        <span class="input-unit">kg</span>
      </label>
      <label class="input-pill" title="Reps">
        <svg class="input-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M17 2l4 4-4 4" />
          <path d="M3 11v-1a4 4 0 0 1 4-4h14" />
          <path d="M7 22l-4-4 4-4" />
          <path d="M21 13v1a4 4 0 0 1-4 4H3" />
        </svg>
        <input class="set-input reps-input" type="number" inputmode="numeric" step="1" min="1" value="${escapeHtml(s.reps ?? "")}" aria-label="Reps" />
      </label>
      <button class="remove-set-btn" data-index="${i}" title="Remove" aria-label="Remove set">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
          <path d="M18 6L6 18M6 6l12 12" />
        </svg>
      </button>
    </div>
  `,
    )
    .join("");

  container.querySelectorAll(".weight-input").forEach((input, i) => {
    input.addEventListener("input", () => {
      currentWorkout.sets[i].weight = input.value;
    });
  });
  container.querySelectorAll(".reps-input").forEach((input, i) => {
    input.addEventListener("input", () => {
      currentWorkout.sets[i].reps = input.value;
    });
  });
  container.querySelectorAll(".remove-set-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = parseInt(btn.dataset.index, 10);
      currentWorkout.sets.splice(idx, 1);
      renderModalSets();
    });
  });
}

function closeModal() {
  document.getElementById("workout-modal").classList.add("hidden");
  currentWorkout = null;
}

document.getElementById("modal-close").addEventListener("click", closeModal);
document.getElementById("modal-close-bg").addEventListener("click", closeModal);

document.getElementById("modal-save").addEventListener("click", async () => {
  if (!currentWorkout) return;
  if (!currentWorkout.sets.length) {
    showToast("Keep at least 1 set, or delete the workout.");
    return;
  }

  const rows = document.querySelectorAll("#modal-sets .set-edit-row");
  const sets = [];
  for (let i = 0; i < rows.length; i++) {
    const rawW = rows[i].querySelector(".weight-input").value.trim();
    const rawR = rows[i].querySelector(".reps-input").value.trim();
    const weight = Number(rawW);
    const reps = Number(rawR);

    if (rawW === "" || !Number.isFinite(weight) || weight < 0) {
      showToast(`Set ${i + 1}: weight must be 0 or higher.`);
      return;
    }
    if (rawR === "" || !Number.isInteger(reps) || reps < 1) {
      showToast(`Set ${i + 1}: reps must be a whole number >= 1.`);
      return;
    }

    sets.push({
      exercise_name: currentWorkout.sets[i].exercise_name,
      weight,
      reps,
    });
  }

  try {
    await apiFetch(`/api/workouts/${currentWorkout.workout_id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sets }),
    });
    showToast("Workout updated!");
    closeModal();
    loadWorkouts();
  } catch (err) {
    showToast(err.message);
  }
});

document.getElementById("modal-delete").addEventListener("click", async () => {
  if (!currentWorkout) return;
  try {
    await apiFetch(`/api/workouts/${currentWorkout.workout_id}`, {
      method: "DELETE",
    });
    showToast("Workout deleted.");
    closeModal();
    loadWorkouts();
  } catch (err) {
    showToast(err.message);
  }
});

// --- TAB 2: GENERAL STATS ---
async function loadStats() {
  try {
    const s = await apiFetch("/api/stats/summary");
    document.getElementById("stat-workouts").textContent = formatNumber(
      s.total_workouts,
    );
    document.getElementById("stat-sets").textContent = formatNumber(
      s.total_sets,
    );
    document.getElementById("stat-reps").textContent = formatNumber(
      s.total_reps,
    );
    document.getElementById("stat-volume").textContent = formatNumber(
      s.total_volume_kg,
    );
  } catch (err) {
    showToast(err.message);
  }
}

// --- TAB 3: PROGRESS & CHARTS ---
async function loadExercises() {
  const select = document.getElementById("exercise-select");
  try {
    const list = await apiFetch("/api/stats/exercises");
    const prev = select.value;
    select.innerHTML = `<option value="">Select an exercise…</option>`;
    list.forEach((ex) => {
      const opt = document.createElement("option");
      opt.value = ex.exercise_name;
      opt.textContent = `${ex.display_name} (${pluralize(ex.total_sets, "set")})`;
      select.appendChild(opt);
    });
    if (prev && list.some((e) => e.exercise_name === prev)) {
      select.value = prev;
      loadProgressChart(prev);
    } else if (list.length > 0) {
      select.value = list[0].exercise_name;
      loadProgressChart(select.value);
    } else {
      progressData = [];
      renderChart();
    }
  } catch (err) {
    showToast(err.message);
  }
}

document.getElementById("exercise-select").addEventListener("change", (e) => {
  if (e.target.value) {
    loadProgressChart(e.target.value);
  } else {
    progressData = [];
    renderChart();
  }
});

document.querySelectorAll(".metric-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    currentMetric = btn.dataset.metric;
    document
      .querySelectorAll(".metric-btn")
      .forEach((b) => b.classList.toggle("active", b === btn));
    renderChart();
  });
});

async function loadProgressChart(exerciseName) {
  try {
    progressData = await apiFetch(`/api/stats/exercises/${exerciseName}`);
    renderChart();
  } catch (err) {
    showToast(err.message);
  }
}

function renderChart() {
  const emptyEl = document.getElementById("chart-empty");
  const canvas = document.getElementById("progress-chart");

  if (!progressData.length) {
    emptyEl.classList.remove("hidden");
    if (chartInstance) {
      chartInstance.destroy();
      chartInstance = null;
    }
    return;
  }
  emptyEl.classList.add("hidden");

  const labels = progressData.map((p) => formatDateShort(p.date));
  const values = progressData.map((p) => p[currentMetric]);
  const label = METRIC_LABELS[currentMetric] || currentMetric;

  if (chartInstance) chartInstance.destroy();
  chartInstance = new Chart(canvas, {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label,
          data: values,
          borderColor: "#3b82f6",
          backgroundColor: "rgba(59, 130, 246, 0.12)",
          tension: 0.3,
          fill: true,
          pointRadius: 3.5,
          pointBackgroundColor: "#3b82f6",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            title: (items) => {
              const point = progressData[items[0]?.dataIndex];
              return point ? formatDateTime(point.date) : "";
            },
            label: (ctx) => `${label}: ${formatNumber(ctx.parsed.y)}`,
          },
        },
      },
      scales: {
        x: {
          ticks: { color: "#8a8a93", font: { family: "Inter", size: 11 } },
          grid: { display: false },
        },
        y: {
          ticks: {
            color: "#8a8a93",
            font: { family: "Inter", size: 11 },
            callback: (val) => formatNumber(val),
          },
          grid: { color: "rgba(255, 255, 255, 0.06)" },
          beginAtZero: true,
        },
      },
    },
  });
}

// --- EXPORTS ---
async function downloadExport(format) {
  try {
    let res;
    try {
      res = await fetch(`/api/export/${format}`, {
        headers: { Authorization: getAuthHeader() },
      });
    } catch (_) {
      throw new Error("Network error. Check your connection.");
    }
    if (!res.ok) throw new Error(await parseErrorMessage(res));

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `4ever_workouts.${format}`;
    a.click();
    URL.revokeObjectURL(url);
    showToast(`${format.toUpperCase()} downloaded!`);
  } catch (err) {
    showToast(err.message);
  }
}

document
  .getElementById("export-csv")
  .addEventListener("click", () => downloadExport("csv"));
document
  .getElementById("export-pdf")
  .addEventListener("click", () => downloadExport("pdf"));

// Init
loadMe();
loadWorkouts();