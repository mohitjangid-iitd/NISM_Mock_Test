// ============================================================================
// Shared helper
// ============================================================================

async function api(url, options = {}) {
  const res = await fetch(url, {
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  if (res.status === 401) {
    window.location.replace("/login");
    throw new Error("Session expired");
  }

  return res;
}

function escapeHtml(str) {
  if (str == null) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

// ============================================================================
// Logout
// ============================================================================

document.getElementById("logout-btn").addEventListener("click", async () => {
  try {
    // redirect: "manual" avoids following the backend's redirect (which
    // would otherwise retry with the same DELETE method against a GET-only
    // page route). Cookies still get cleared regardless.
    await fetch("/auth/logout", {
      method: "DELETE",
      credentials: "include",
      redirect: "manual",
    });
  } catch (e) {
    // ignore -- we navigate either way
  }
  window.location.replace("/login");
});

// ============================================================================
// Dashboard data
// ============================================================================

const statusBanner = document.getElementById("status-banner");
const testGrid = document.getElementById("test-grid");

function renderStatusBanner(user) {
  if (user.is_paid) {
    const expiry = user.subscription_end_date
      ? `Active until ${escapeHtml(user.subscription_end_date)}`
      : "Active subscription";
    statusBanner.innerHTML = `
      <div class="status-banner paid">
        <span>${expiry}</span>
      </div>
    `;
  } else {
    statusBanner.innerHTML = `
      <div class="status-banner unpaid">
        <span>Subscribe to unlock mock tests</span>
        <button id="subscribe-btn">Subscribe</button>
      </div>
    `;
    // Placeholder — no payment flow exists yet, this just points at where
    // one will eventually hook in.
    document.getElementById("subscribe-btn").addEventListener("click", () => {
      alert("Subscription flow coming soon!");
    });
  }
}

function renderTestCard(test, isPaid) {
  const card = document.createElement("div");
  card.className = `test-card ${!isPaid ? "locked" : ""}`;

  if (test.attempted) {
    card.innerHTML = `
      <h3>Test ${test.test_no}</h3>
      <div class="status-line attempted">Attempted &middot; Score: ${test.score ?? "—"}</div>
      <button class="result-btn" ${!isPaid ? "disabled" : ""}>View Result</button>
    `;
    if (isPaid) {
      card.querySelector("button").addEventListener("click", () => {
        window.location.href = `/test/${test.test_no}/result`;
      });
    }
  } else {
    card.innerHTML = `
      <h3>Test ${test.test_no}</h3>
      <div class="status-line">Not attempted</div>
      <button class="start-btn" ${!isPaid ? "disabled" : ""}>Start Test</button>
    `;
    if (isPaid) {
      card.querySelector("button").addEventListener("click", () => {
        window.location.href = `/test/${test.test_no}`;
      });
    }
  }

  return card;
}

async function loadDashboard() {
  const res = await api("/get_dashboard_data");
  if (!res.ok) {
    testGrid.innerHTML = `<div class="empty-state">Failed to load dashboard</div>`;
    return;
  }

  const data = await res.json();
  const { user, tests } = data;

  document.getElementById("welcome-name").textContent = `Welcome, ${user.name || "there"}`;
  document.getElementById("welcome-email").textContent = user.email || "";

  renderStatusBanner(user);

  testGrid.innerHTML = "";
  if (!tests || tests.length === 0) {
    testGrid.innerHTML = `<div class="empty-state">No tests available yet</div>`;
    return;
  }

  tests.forEach((t) => testGrid.appendChild(renderTestCard(t, user.is_paid)));
}

loadDashboard();
