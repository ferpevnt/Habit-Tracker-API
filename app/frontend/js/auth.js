/* ============================================================
   Auth page logic (index.html)
   ============================================================ */

const tabs = document.querySelectorAll(".auth-tab");
const loginForm = document.getElementById("login-form");
const signupForm = document.getElementById("signup-form");
const loginError = document.getElementById("login-error");
const signupError = document.getElementById("signup-error");
const loginSubmit = document.getElementById("login-submit");
const signupSubmit = document.getElementById("signup-submit");
const passwordInput = document.getElementById("signup-password");
const confirmInput = document.getElementById("signup-confirm");
const hints = document.querySelectorAll("#password-hints span");

/* ---------- Tab switching ---------- */
function switchTab(tabName) {
  tabs.forEach((t) => {
    const isActive = t.dataset.tab === tabName;
    t.classList.toggle("active", isActive);
    t.setAttribute("aria-selected", isActive ? "true" : "false");
  });

  loginForm.classList.toggle("hidden", tabName !== "login");
  signupForm.classList.toggle("hidden", tabName !== "signup");

  loginError.textContent = "";
  signupError.textContent = "";
}

tabs.forEach((tab) => {
  tab.addEventListener("click", () => switchTab(tab.dataset.tab));
});

/* ---------- Password strength hints ---------- */
const rules = {
  upper: /[A-Z]/,
  lower: /[a-z]/,
  digit: /[0-9]/,
  special: /[!@#$%^&*(),.?":{}|<>]/,
};

passwordInput.addEventListener("input", () => {
  const value = passwordInput.value;
  hints.forEach((hint) => {
    const rule = hint.dataset.rule;
    const ok = rules[rule].test(value);
    hint.classList.toggle("ok", ok);
  });
});

/* ---------- Helpers ---------- */
function setLoading(button, isLoading, loadingText = "Loading...") {
  if (isLoading) {
    button.dataset.originalText = button.textContent;
    button.textContent = loadingText;
    button.disabled = true;
  } else {
    button.textContent = button.dataset.originalText || button.textContent;
    button.disabled = false;
  }
}

async function parseError(response) {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) {
      return data.detail.map((e) => e.msg).join(", ");
    }
    return "Something went wrong";
  } catch {
    return "Something went wrong";
  }
}

/* ---------- Login submit ---------- */
loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  loginError.textContent = "";

  const email = document.getElementById("login-email").value.trim();
  const password = document.getElementById("login-password").value;

  if (!email || !password) {
    loginError.textContent = "Please fill in all fields.";
    return;
  }

  setLoading(loginSubmit, true, "Signing in...");

  try {
    const response = await fetch(`${API_BASE}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ email, password }),
    });

    if (!response.ok) {
      loginError.textContent = await parseError(response);
      return;
    }

    window.location.href = "dashboard.html";
  } catch (err) {
    loginError.textContent = "Network error. Is the backend running?";
  } finally {
    setLoading(loginSubmit, false);
  }
});

/* ---------- Signup submit ---------- */
signupForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  signupError.textContent = "";

  const name = document.getElementById("signup-name").value.trim();
  const email = document.getElementById("signup-email").value.trim();
  const password = passwordInput.value;
  const confirm = confirmInput.value;

  if (!name || !email || !password || !confirm) {
    signupError.textContent = "Please fill in all fields.";
    return;
  }

  if (password !== confirm) {
    signupError.textContent = "Passwords do not match.";
    return;
  }

  setLoading(signupSubmit, true, "Creating account...");

  try {
    const response = await fetch(`${API_BASE}/auth/signup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        name,
        email,
        password,
        confirm_password: confirm,
      }),
    });

    if (!response.ok) {
      signupError.textContent = await parseError(response);
      return;
    }

    signupForm.reset();
    hints.forEach((h) => h.classList.remove("ok"));
    document.getElementById("login-email").value = email;
    switchTab("login");
    loginError.textContent = "Account created. Please sign in.";
    loginError.classList.add("is-success");
    setTimeout(() => loginError.classList.remove("is-success"), 4000);
  } catch (err) {
    signupError.textContent = "Network error. Is the backend running?";
  } finally {
    setLoading(signupSubmit, false);
  }
});
