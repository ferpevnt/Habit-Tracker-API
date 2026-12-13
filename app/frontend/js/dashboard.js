/* ============================================================
   Dashboard page logic
   ============================================================ */

const state = {
  period: "week",
  year: new Date().getFullYear(),
};

const els = {
  greeting: document.getElementById("greeting"),
  greetingSub: document.getElementById("greeting-sub"),
  periodTabs: document.getElementById("period-tabs"),

  totalHabits: document.getElementById("stat-total-habits"),
  activeHabits: document.getElementById("stat-active-habits"),
  totalCompletions: document.getElementById("stat-total-completions"),
  completionRate: document.getElementById("stat-completion-rate"),
  totalCategories: document.getElementById("stat-total-categories"),

  bestHabit: document.getElementById("best-habit"),
  worstHabit: document.getElementById("worst-habit"),

  weekdaysChart: document.getElementById("weekdays-chart"),
  weekdaysLabel: document.getElementById("weekdays-period-label"),

  heatmap: document.getElementById("heatmap"),
  heatmapYear: document.getElementById("heatmap-year-label"),

  byCategory: document.getElementById("by-category"),
  byCategoryLabel: document.getElementById("by-category-period-label"),

  logoutBtn: document.getElementById("logout-btn"),
};

/* ---------- Helpers ---------- */
function fmtPercent(value) {
  return `${Math.round((value || 0) * 100)}%`;
}

function fmtNumber(value) {
  return (value ?? 0).toLocaleString();
}

function escapeHtml(str) {
  return String(str ?? "").replace(
    /[&<>"']/g,
    (s) =>
      ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      })[s],
  );
}

function handleError(err) {
  console.error(err);
}

/* ---------- Auth guard + greeting ---------- */
async function loadUser() {
  const user = await api("/auth/me");
  els.greeting.textContent = `Welcome back, ${user.name}`;
  els.greetingSub.textContent = `Member since ${new Date(user.created_at).toLocaleDateString()}`;
  return user;
}

/* ---------- Overview ---------- */
async function loadOverview() {
  const data = await api(`/stats/overview?period=${state.period}`);

  els.totalHabits.textContent = fmtNumber(data.total_habits);
  els.activeHabits.textContent = fmtNumber(data.active_habits);
  els.totalCompletions.textContent = fmtNumber(data.total_completions);
  els.completionRate.textContent = fmtPercent(data.completion_rate);
  els.totalCategories.textContent = fmtNumber(data.total_categories);

  renderHabitMini(els.bestHabit, data.best_habit, "No data yet");
  renderHabitMini(els.worstHabit, data.worst_habit, "Nothing to fix — nice!");
}

function renderHabitMini(container, habit, emptyText) {
  if (!habit) {
    container.innerHTML = `<span class="muted">${emptyText}</span>`;
    return;
  }
  container.innerHTML = `
    <div class="habit-mini">
      <span class="habit-mini-emoji">${habit.emoji || "•"}</span>
      <div>
        <div class="habit-mini-title">${escapeHtml(habit.title)}</div>
        <div class="habit-mini-meta">
          ${fmtPercent(habit.completion_rate)} · ${fmtNumber(habit.completions)} completions
        </div>
      </div>
    </div>
  `;
}

/* ---------- Weekdays ---------- */
async function loadWeekdays() {
  const data = await api(`/stats/weekdays?period=${state.period}`);
  els.weekdaysLabel.textContent = state.period;

  const max = Math.max(1, ...data.map((d) => d.completions));
  const names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

  els.weekdaysChart.innerHTML = data
    .map((d, i) => {
      const heightPct = (d.completions / max) * 100;
      return `
      <div class="weekday-col" title="${d.weekday}: ${d.completions} (rate ${fmtPercent(d.rate)})">
        <span class="weekday-count">${d.completions}</span>
        <div class="weekday-bar-wrap">
          <div class="weekday-bar" style="height:${heightPct}%"></div>
        </div>
        <span class="weekday-label">${names[i] || d.weekday}</span>
      </div>
    `;
    })
    .join("");
}

/* ---------- Heatmap ---------- */
async function loadHeatmap() {
  const data = await api(`/stats/heatmap?year=${state.year}`);
  els.heatmapYear.textContent = data.year;

  const cells = data.days
    .map(
      (d) => `
    <div class="heatmap-cell level-${d.level}" title="${d.date}: ${d.count}"></div>
  `,
    )
    .join("");

  els.heatmap.innerHTML = cells;
}

/* ---------- By-category ---------- */
async function loadByCategory() {
  const data = await api(`/stats/by-category?period=${state.period}`);
  els.byCategoryLabel.textContent = state.period;

  const rows = data.categories
    .map(
      (c) => `
    <div class="category-row">
      <span class="category-emoji">${c.emoji || "•"}</span>
      <span class="category-name">${escapeHtml(c.name)}</span>
      <span class="category-meta">
        ${fmtNumber(c.habits_count)} habits · ${fmtNumber(c.completions)} done
      </span>
      <span class="category-rate">${fmtPercent(c.completion_rate)}</span>
    </div>
  `,
    )
    .join("");

  const unc = data.uncategorized;
  const uncBlock = `
    <div class="uncategorized-block">
      <div class="category-row">
        <span class="category-emoji">•</span>
        <span class="category-name muted">Uncategorized</span>
        <span class="category-meta">
          ${fmtNumber(unc.habits_count)} habits · ${fmtNumber(unc.completions)} done
        </span>
        <span class="category-rate">${fmtPercent(unc.completion_rate)}</span>
      </div>
    </div>
  `;

  els.byCategory.innerHTML =
    (rows || '<div class="muted">No categories yet.</div>') + uncBlock;
}

/* ---------- Period switching ---------- */
els.periodTabs.addEventListener("click", (e) => {
  const btn = e.target.closest(".period-tab");
  if (!btn) return;
  const period = btn.dataset.period;
  if (period === state.period) return;

  state.period = period;
  els.periodTabs.querySelectorAll(".period-tab").forEach((t) => {
    t.classList.toggle("active", t.dataset.period === period);
  });

  loadOverview().catch(handleError);
  loadWeekdays().catch(handleError);
  loadByCategory().catch(handleError);
});

/* ---------- Logout ---------- */
els.logoutBtn.addEventListener("click", async () => {
  try {
    await api("/auth/logout", { method: "POST" });
  } catch {}
  window.location.href = "index.html";
});

/* ---------- Init ---------- */
(async function init() {
  try {
    await loadUser();
  } catch {
    return;
  }

  await Promise.all([
    loadOverview().catch(handleError),
    loadWeekdays().catch(handleError),
    loadHeatmap().catch(handleError),
    loadByCategory().catch(handleError),
  ]);
})();
