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

async function handleLogin() {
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
    // credentials: "include" is required so the browser accepts and stores
    // the Set-Cookie headers (access_token, refresh_token, role) that
    // _set_auth_cookies() sends back on success.
    const res = await fetch("/admin/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ username, password }),
    });

    if (res.ok) {
      // NOTE: this expects the backend's /admin/login to return a plain
      // JSONResponse({"status": "ok"}) on success, not a RedirectResponse.
      // See the fix discussed separately for auth.py.
      window.location.href = "/admin/panel";
      return;
    }

    // FastAPI's HTTPException body looks like: {"detail": "..."}
    const data = await res.json().catch(() => ({}));
    showError(data.detail || "Login failed. Please try again.");
  } catch (err) {
    showError("Network error. Please check your connection.");
  } finally {
    loginBtn.disabled = false;
    loginBtn.textContent = "Log in";
  }
}

loginBtn.addEventListener("click", handleLogin);

// Allow submitting with Enter key from either field
[usernameInput, passwordInput].forEach((input) => {
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") handleLogin();
  });
});
