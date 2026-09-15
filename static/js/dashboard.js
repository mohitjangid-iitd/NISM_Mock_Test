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
// Payment / Subscription
// ============================================================================

async function startSubscription() {
  const btn = document.getElementById("subscribe-btn");
  btn.disabled = true;
  btn.textContent = "Processing...";

  try {
    const res = await api("/create-order", { method: "POST" });
    if (!res.ok) {
      alert("Could not start payment. Please try again.");
      btn.disabled = false;
      btn.textContent = "Subscribe";
      return;
    }

    const order = await res.json();

    const options = {
      key: order.key_id,
      amount: order.amount,
      currency: order.currency,
      name: "NISM Mock Test",
      description: "Subscription unlock",
      order_id: order.order_id,
      handler: async function (response) {
        // response contains razorpay_payment_id, razorpay_order_id, razorpay_signature
        await verifyPayment(response);
      },
      modal: {
        // Runs if the user closes the popup without paying.
        ondismiss: function () {
          btn.disabled = false;
          btn.textContent = "Subscribe";
        },
      },
      prefill: {
        name: document.getElementById("welcome-email").textContent,
      },
      theme: {
        color: "#2563eb",
      },
    };

    const rzp = new Razorpay(options);

    // Runs if the payment itself fails (declined card, etc) — popup stays
    // open on Razorpay's side but we still want to know.
    rzp.on("payment.failed", function () {
      alert("Payment failed. Please try again.");
      btn.disabled = false;
      btn.textContent = "Subscribe";
    });

    rzp.open();
  } catch (e) {
    alert("Something went wrong. Please try again.");
    btn.disabled = false;
    btn.textContent = "Subscribe";
  }
}

async function verifyPayment(response) {
  try {
    const res = await api("/verify-payment", {
      method: "POST",
      body: JSON.stringify({
        razorpay_order_id: response.razorpay_order_id,
        razorpay_payment_id: response.razorpay_payment_id,
        razorpay_signature: response.razorpay_signature,
      }),
    });

    if (!res.ok) {
      alert("Payment verification failed. If money was deducted, it will be refunded — please contact support.");
      return;
    }

    // Success — reload dashboard data so the banner and test cards unlock.
    await loadDashboard();
  } catch (e) {
    alert("Payment verification failed. If money was deducted, it will be refunded — please contact support.");
  }
}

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
    document.getElementById("subscribe-btn").addEventListener("click", startSubscription);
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
