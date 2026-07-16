const loginBtn = document.getElementById("login-btn");
const errorBox = document.getElementById("error-box");
const usernameInput = document.getElementById("username");
const passwordInput = document.getElementById("password");

function showError(message) {
  errorBox.textContent = message;
  errorBox.classList.add("show");
}

function clearError() {
  errorBox.textContent = "";
  errorBox.classList.remove("show");
}

const loginForm = document.getElementById("login-form");
const togglePasswordBtn = document.getElementById("toggle-password");

async function handleLogin(e) {
  if (e) e.preventDefault();
  clearError();

  const username = usernameInput.value.trim();
  const password = passwordInput.value;

  if (!username || !password) {
    showError("Username and password are required");
    return;
  }

  loginBtn.disabled = true;
  loginBtn.textContent = "Logging in...";

  try {
    const res = await fetch("/admin/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ username, password }),
    });

    if (res.ok) {
      window.location.replace("/admin");
      return;
    }

    const data = await res.json().catch(() => ({}));
    showError(data.detail || "Login failed. Please try again.");
  } catch (err) {
    showError("Network error. Please check your connection.");
  } finally {
    loginBtn.disabled = false;
    loginBtn.textContent = "Log in";
  }
}

loginForm.addEventListener("submit", handleLogin);

togglePasswordBtn.addEventListener("click", () => {
  const isPassword = passwordInput.type === "password";
  passwordInput.type = isPassword ? "text" : "password";
  togglePasswordBtn.textContent = isPassword ? "Hide" : "Show";
});
