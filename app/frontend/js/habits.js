/* ============================================================
   Habits page logic
   ============================================================ */

const state = {
  habits: [],
  categories: [],
  editingId: null,
  filters: {
    category_id: "",
    include_archived: false,
    sort: "created_desc",
  },
};

const els = {
  list: document.getElementById("habits-list"),
  newBtn: document.getElementById("new-habit-btn"),
  logoutBtn: document.getElementById("logout-btn"),

  filterCategory: document.getElementById("filter-category"),
  filterArchived: document.getElementById("filter-archived"),
  filterSort: document.getElementById("filter-sort"),

  modal: document.getElementById("habit-modal"),
  modalTitle: document.getElementById("modal-title"),
  modalClose: document.getElementById("modal-close"),
  modalCancel: document.getElementById("modal-cancel"),

  form: document.getElementById("habit-form"),
  title: document.getElementById("habit-title"),
  description: document.getElementById("habit-description"),
  emoji: document.getElementById("habit-emoji"),
  color: document.getElementById("habit-color"),
  emojiPicker: document.getElementById("emoji-picker"),
  colorPicker: document.getElementById("color-picker"),
  category: document.getElementById("habit-category"),
  frequency: document.getElementById("habit-frequency"),
  reminder: document.getElementById("habit-reminder"),
  error: document.getElementById("habit-error"),
  submit: document.getElementById("habit-submit"),
};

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

function setLoading(button, loading, text = "Saving…") {
  if (loading) {
    button.dataset.original = button.textContent;
    button.textContent = text;
    button.disabled = true;
  } else {
    button.textContent = button.dataset.original || button.textContent;
    button.disabled = false;
  }
}

initEmojiPicker(els.emojiPicker, els.emoji, "");
initColorPicker(els.colorPicker, els.color, "#8b5cf6");

async function loadCategories() {
  state.categories = await api("/categories/");

  els.filterCategory.innerHTML =
    '<option value="">All categories</option>' +
    state.categories
      .map((c) => `<option value="${c.id}">${escapeHtml(c.name)}</option>`)
      .join("");

  els.category.innerHTML =
    '<option value="">No category</option>' +
    state.categories
      .map((c) => `<option value="${c.id}">${escapeHtml(c.name)}</option>`)
      .join("");
}

async function loadHabits() {
  const params = new URLSearchParams();
  if (state.filters.category_id)
    params.set("category_id", state.filters.category_id);
  if (state.filters.include_archived) params.set("include_archived", "true");
  if (state.filters.sort) params.set("sort", state.filters.sort);

  els.list.innerHTML = '<div class="muted">Loading…</div>';

  try {
    state.habits = await api(`/habits/?${params.toString()}`);
    renderHabits();
  } catch (err) {
    els.list.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

function renderHabits() {
  if (!state.habits.length) {
    els.list.innerHTML = `
      <div class="empty-state">
        <div class="empty-state-icon">◇</div>
        <p>No habits yet.</p>
        <button class="btn btn-primary mt-4" onclick="document.getElementById('new-habit-btn').click()">
          Create your first habit
        </button>
      </div>
    `;
    return;
  }

  els.list.innerHTML = `<div class="habit-list">${state.habits.map(renderHabitItem).join("")}</div>`;
  bindHabitActions();
}

function renderHabitItem(h) {
  const archived = !!h.archived_at;
  const done = h.is_completed_today > 0;

  const categoryBadge = h.category_name
    ? `<span class="badge badge-purple">${escapeHtml(h.category_emoji || "")} ${escapeHtml(h.category_name)}</span>`
    : "";

  const archivedBadge = archived
    ? '<span class="badge badge-pink">Archived</span>'
    : "";

  return `
    <div class="habit-item ${archived ? "is-archived" : ""}" data-id="${h.id}">
      <button class="complete-btn ${done ? "is-done" : ""}" data-action="toggle-complete" ${archived ? "disabled" : ""}>
        ${done ? "✓" : ""}
      </button>

      <div class="habit-main">
        <div class="habit-title-row">
          <span class="habit-emoji">${h.emoji || "•"}</span>
          <span class="habit-title">${escapeHtml(h.title)}</span>
          ${categoryBadge}
          ${archivedBadge}
        </div>
        ${h.description ? `<div class="habit-desc">${escapeHtml(h.description)}</div>` : ""}
        <div class="habit-meta">
          <span>🎯 <strong>${h.target_frequency}</strong>/week</span>
          <span>✅ <strong>${h.completions_this_week}</strong> this week</span>
          <span>🔥 <strong>${h.current_streak}</strong> streak</span>
          <span>🏆 <strong>${h.longest_streak}</strong> best</span>
          ${h.reminder_time ? `<span>⏰ ${h.reminder_time}</span>` : ""}
        </div>
      </div>

      <div class="habit-actions">
        ${
          archived
            ? `<button class="icon-btn" data-action="restore" title="Restore">↺</button>`
            : `<button class="icon-btn" data-action="edit" title="Edit">✎</button>
             <button class="icon-btn danger" data-action="archive" title="Archive">🗑</button>`
        }
      </div>
    </div>
  `;
}

function bindHabitActions() {
  els.list.querySelectorAll(".habit-item").forEach((item) => {
    const id = Number(item.dataset.id);

    item.querySelectorAll("[data-action]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const action = btn.dataset.action;
        try {
          if (action === "toggle-complete") {
            const habit = state.habits.find((h) => h.id === id);
            const done = habit.is_completed_today > 0;
            await api(`/habits/${id}/complete`, {
              method: done ? "DELETE" : "POST",
              body: done ? undefined : JSON.stringify({ note: null }),
            });
            await loadHabits();
          } else if (action === "edit") {
            openModal(id);
          } else if (action === "archive") {
            await api(`/habits/${id}`, { method: "DELETE" });
            await loadHabits();
          } else if (action === "restore") {
            await api(`/habits/${id}/restore`, { method: "POST" });
            await loadHabits();
          }
        } catch (err) {
          alert(err.message);
        }
      });
    });
  });
}

function openModal(id = null) {
  state.editingId = id;
  els.error.textContent = "";
  els.form.reset();

  selectEmoji(els.emojiPicker, els.emoji, "");
  selectColor(els.colorPicker, els.color, "#8b5cf6");
  els.frequency.value = 7;
  els.category.value = "";

  if (id !== null) {
    const habit = state.habits.find((h) => h.id === id);
    if (!habit) return;
    els.modalTitle.textContent = "Edit habit";
    els.title.value = habit.title || "";
    els.description.value = habit.description || "";
    els.emoji.value = habit.emoji || "";
    els.color.value = habit.color || "#8b5cf6";
    els.category.value = habit.category_id || "";
    els.frequency.value = habit.target_frequency || 7;
    els.reminder.value = habit.reminder_time || "";

    selectEmoji(els.emojiPicker, els.emoji, habit.emoji || "");
    selectColor(els.colorPicker, els.color, habit.color || "#8b5cf6");
  } else {
    els.modalTitle.textContent = "New habit";
  }

  els.modal.classList.remove("hidden");
}

function closeModal() {
  els.modal.classList.add("hidden");
  state.editingId = null;
}

els.newBtn.addEventListener("click", () => openModal(null));
els.modalClose.addEventListener("click", closeModal);
els.modalCancel.addEventListener("click", closeModal);
els.modal.addEventListener("click", (e) => {
  if (e.target === els.modal) closeModal();
});

els.form.addEventListener("submit", async (e) => {
  e.preventDefault();
  els.error.textContent = "";

  const payload = {
    title: els.title.value.trim(),
    description: els.description.value.trim() || null,
    emoji: els.emoji.value.trim() || null,
    color: els.color.value.trim(),
    category_id: els.category.value ? Number(els.category.value) : null,
    target_frequency: Number(els.frequency.value),
    reminder_time: els.reminder.value.trim() || null,
  };

  if (!payload.title) {
    els.error.textContent = "Title is required.";
    return;
  }

  setLoading(els.submit, true);

  try {
    if (state.editingId === null) {
      await api("/habits/", { method: "POST", body: JSON.stringify(payload) });
    } else {
      await api(`/habits/${state.editingId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
    }
    closeModal();
    await loadHabits();
  } catch (err) {
    els.error.textContent = err.message;
  } finally {
    setLoading(els.submit, false);
  }
});

els.filterCategory.addEventListener("change", () => {
  state.filters.category_id = els.filterCategory.value;
  loadHabits();
});
els.filterArchived.addEventListener("change", () => {
  state.filters.include_archived = els.filterArchived.value === "true";
  loadHabits();
});
els.filterSort.addEventListener("change", () => {
  state.filters.sort = els.filterSort.value;
  loadHabits();
});

els.logoutBtn.addEventListener("click", async () => {
  try {
    await api("/auth/logout", { method: "POST" });
  } catch {}
  window.location.href = "index.html";
});

(async function init() {
  try {
    await api("/auth/me");
  } catch {
    return;
  }
  await loadCategories();
  await loadHabits();
})();
