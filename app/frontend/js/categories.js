/* ============================================================
   Categories page logic
   ============================================================ */

const state = {
  categories: [],
  editingId: null,
};

const els = {
  list: document.getElementById("categories-list"),
  newBtn: document.getElementById("new-category-btn"),
  logoutBtn: document.getElementById("logout-btn"),

  modal: document.getElementById("category-modal"),
  modalTitle: document.getElementById("modal-title"),
  modalClose: document.getElementById("modal-close"),
  modalCancel: document.getElementById("modal-cancel"),

  form: document.getElementById("category-form"),
  name: document.getElementById("category-name"),
  emoji: document.getElementById("category-emoji"),
  color: document.getElementById("category-color"),
  emojiPicker: document.getElementById("emoji-picker"),
  colorPicker: document.getElementById("color-picker"),
  error: document.getElementById("category-error"),
  submit: document.getElementById("category-submit"),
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
  els.list.innerHTML = '<div class="muted">Loading…</div>';

  try {
    state.categories = await api("/categories/");

    const counts = await Promise.all(
      state.categories.map((c) =>
        api(`/categories/${c.id}/habits`)
          .then((data) => (Array.isArray(data.habits) ? data.habits.length : 0))
          .catch(() => 0),
      ),
    );
    state.categories.forEach((c, i) => {
      c.habits_count = counts[i];
    });

    renderCategories();
  } catch (err) {
    els.list.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

function renderCategories() {
  if (!state.categories.length) {
    els.list.innerHTML = `
      <div class="empty-state">
        <div class="empty-state-icon">◇</div>
        <p>No categories yet.</p>
        <button class="btn btn-primary mt-4" onclick="document.getElementById('new-category-btn').click()">
          Create your first category
        </button>
      </div>
    `;
    return;
  }

  els.list.innerHTML = `<div class="category-grid">${state.categories.map(renderCategoryCard).join("")}</div>`;
  bindActions();
}

function renderCategoryCard(c) {
  const colorDot = c.color
    ? `<span class="color-dot" style="background:${c.color}"></span>`
    : "";

  return `
    <div class="category-card" data-id="${c.id}">
      <div class="category-card-header">
        <div class="category-card-emoji">${c.emoji || "•"}</div>
        <div>
          <div class="category-card-name">${escapeHtml(c.name)}</div>
          <div class="category-card-meta">
            ${colorDot}${c.habits_count} habit${c.habits_count === 1 ? "" : "s"}
          </div>
        </div>
      </div>

      <div class="category-card-actions">
        <button class="btn btn-outline btn-sm" data-action="edit">Edit</button>
        <button class="btn btn-danger btn-sm" data-action="delete">Delete</button>
      </div>
    </div>
  `;
}

function bindActions() {
  els.list.querySelectorAll(".category-card").forEach((card) => {
    const id = Number(card.dataset.id);

    card.querySelectorAll("[data-action]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const action = btn.dataset.action;
        try {
          if (action === "edit") {
            openModal(id);
          } else if (action === "delete") {
            const cat = state.categories.find((c) => c.id === id);
            const ok = confirm(
              `Delete category "${cat?.name ?? ""}"? Habits will be unlinked, not deleted.`,
            );
            if (!ok) return;
            await api(`/categories/${id}`, { method: "DELETE" });
            await loadCategories();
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

  if (id !== null) {
    const cat = state.categories.find((c) => c.id === id);
    if (!cat) return;
    els.modalTitle.textContent = "Edit category";
    els.name.value = cat.name || "";
    els.emoji.value = cat.emoji || "";
    els.color.value = cat.color || "#8b5cf6";

    selectEmoji(els.emojiPicker, els.emoji, cat.emoji || "");
    selectColor(els.colorPicker, els.color, cat.color || "#8b5cf6");
  } else {
    els.modalTitle.textContent = "New category";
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
    name: els.name.value.trim(),
    emoji: els.emoji.value.trim() || null,
    color: els.color.value.trim(),
  };

  if (!payload.name) {
    els.error.textContent = "Name is required.";
    return;
  }

  setLoading(els.submit, true);

  try {
    if (state.editingId === null) {
      await api("/categories/", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    } else {
      await api(`/categories/${state.editingId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
    }
    closeModal();
    await loadCategories();
  } catch (err) {
    els.error.textContent = err.message;
  } finally {
    setLoading(els.submit, false);
  }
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
})();
