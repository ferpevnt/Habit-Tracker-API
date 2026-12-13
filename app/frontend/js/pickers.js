/* ============================================================
   Reusable emoji & color pickers
   Usage:
     initEmojiPicker(containerEl, inputEl, initialEmoji?)
     initColorPicker(containerEl, inputEl, initialColor?)
   ============================================================ */

function initEmojiPicker(container, input, initial = "") {
  container.addEventListener("click", (e) => {
    const btn = e.target.closest(".emoji-option");
    if (!btn) return;
    selectEmoji(container, input, btn.dataset.emoji);
  });

  // sync selection when user types custom emoji
  input.addEventListener("input", () => {
    container.querySelectorAll(".emoji-option").forEach((btn) => {
      btn.classList.toggle("selected", btn.dataset.emoji === input.value);
    });
  });

  if (initial) selectEmoji(container, input, initial);
}

function selectEmoji(container, input, emoji) {
  input.value = emoji || "";
  container.querySelectorAll(".emoji-option").forEach((btn) => {
    btn.classList.toggle("selected", btn.dataset.emoji === emoji);
  });
}

function initColorPicker(container, input, initial = "#8b5cf6") {
  container.addEventListener("click", (e) => {
    const btn = e.target.closest(".color-option");
    if (!btn) return;
    selectColor(container, input, btn.dataset.color);
  });

  // sync selection when user picks custom color via native input
  input.addEventListener("input", () => {
    container.querySelectorAll(".color-option").forEach((btn) => {
      btn.classList.toggle("selected", btn.dataset.color === input.value);
    });
  });

  selectColor(container, input, initial);
}

function selectColor(container, input, color) {
  input.value = color || "#8b5cf6";
  container.querySelectorAll(".color-option").forEach((btn) => {
    btn.classList.toggle("selected", btn.dataset.color === color);
  });
}
