// ============================================================================
// Shared helpers
// ============================================================================

// Wrapper around fetch that always sends cookies and redirects to login
// if the session has expired (401 from require_role).
async function api(url, options = {}) {
  const res = await fetch(url, {
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  if (res.status === 401) {
    window.location.replace("/admin/login");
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
// Tabs
// ============================================================================

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-content").forEach((c) => c.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");

    if (btn.dataset.tab === "users" && !usersLoadedOnce) {
      loadUsers();
    }
    if (btn.dataset.tab === "payments" && !paymentsLoadedOnce) {
      loadPayments();
    }
  });
});

// ============================================================================
// Logout
// ============================================================================

document.getElementById("logout-btn").addEventListener("click", async () => {
  try {
    // redirect: "manual" avoids the browser trying to follow the backend's
    // 307 redirect with the same DELETE method (which would 405, since
    // /admin/login is GET-only). Cookies still get cleared regardless,
    // since Set-Cookie is processed by the browser before JS sees the response.
    await fetch("/auth/logout", {
      method: "DELETE",
      credentials: "include",
      redirect: "manual",
    });
  } catch (e) {
    // ignore -- we navigate either way
  }
  window.location.replace("/admin/login");
});

// ============================================================================
// QUESTIONS TAB
// ============================================================================

const questionsTbody = document.getElementById("questions-tbody");
const loadMoreBtn = document.getElementById("load-more-btn");
const PAGE_SIZE = 20;
let lastLoadedId = 0;
let activeFilters = { chapter: null, test_no: null };

function renderQuestionRow(q) {
  const tr = document.createElement("tr");
  tr.dataset.id = q.id;
  tr.innerHTML = `
    <td>${q.id}</td>
    <td class="truncate">${escapeHtml(q.question)}</td>
    <td>${q.chapter ?? "&mdash;"}</td>
    <td>${q.test_no ?? ""}</td>
    <td>${q.question_no_in_test ?? ""}</td>
    <td class="row-actions">
      <button class="icon-btn edit-q-btn">Edit</button>
      <button class="icon-btn danger delete-q-btn">Delete</button>
    </td>
  `;
  tr.querySelector(".edit-q-btn").addEventListener("click", () => openQuestionModal(q.id));
  tr.querySelector(".delete-q-btn").addEventListener("click", () => deleteQuestion(q.id));
  return tr;
}

function buildQuestionsUrl() {
  const params = new URLSearchParams({ start_id: lastLoadedId });
  // chapter and test_no can legitimately be 0 (test_no = 0 means "show
  // unassigned questions, i.e. test_no IS NULL"), so check against null
  // instead of using truthy checks.
  if (activeFilters.chapter !== null) params.set("chapter", activeFilters.chapter);
  if (activeFilters.test_no !== null) params.set("test_no", activeFilters.test_no);
  return `/get_questions?${params.toString()}`;
}

async function loadQuestions(reset = false) {
  if (reset) {
    lastLoadedId = 0;
    questionsTbody.innerHTML = "";
  }

  const res = await api(buildQuestionsUrl());
  if (!res.ok) {
    questionsTbody.innerHTML = `<tr><td colspan="6" class="empty-state">Failed to load questions</td></tr>`;
    return;
  }

  const all = await res.json();
  const page = all.slice(0, PAGE_SIZE);

  if (reset) questionsTbody.innerHTML = "";
  if (page.length === 0 && reset) {
    questionsTbody.innerHTML = `<tr><td colspan="6" class="empty-state">No questions match</td></tr>`;
    loadMoreBtn.style.display = "none";
    return;
  }

  page.forEach((q) => questionsTbody.appendChild(renderQuestionRow(q)));

  if (page.length > 0) {
    lastLoadedId = page[page.length - 1].id;
  }
  // If the API returned more than one page's worth, there's likely more to load.
  loadMoreBtn.style.display = all.length > PAGE_SIZE ? "inline-block" : "none";
}

loadMoreBtn.addEventListener("click", () => loadQuestions(false));

// --- Filters (chapter, test_no) ---

document.getElementById("apply-filter-btn").addEventListener("click", () => {
  const chapterInput = document.getElementById("chapter-filter-input");
  const testNoInput = document.getElementById("test-no-filter-input");

  const chapterVal = chapterInput.value.trim();
  const testNoVal = testNoInput.value.trim();

  // Chapter can't go below 1, test no can't go below 0. Clamp and write the
  // clamped value back into the box so the user sees what was actually applied.
  let chapter = null;
  if (chapterVal !== "") {
    chapter = Math.max(1, Number(chapterVal));
    chapterInput.value = chapter;
  }

  let testNo = null;
  if (testNoVal !== "") {
    testNo = Math.max(0, Number(testNoVal));
    testNoInput.value = testNo;
  }

  // NOTE: test_no = 0 is a valid, meaningful filter (unassigned questions),
  // so we check against null rather than using a truthy check.
  activeFilters = { chapter, test_no: testNo };
  document.getElementById("clear-filter-btn").style.display =
    activeFilters.chapter !== null || activeFilters.test_no !== null ? "inline-block" : "none";
  loadQuestions(true);
});

document.getElementById("chapter-filter-input").addEventListener("input", (e) => {
  if (e.target.value !== "" && Number(e.target.value) < 1) e.target.value = "1";
});

document.getElementById("test-no-filter-input").addEventListener("input", (e) => {
  if (e.target.value !== "" && Number(e.target.value) < 0) e.target.value = "0";
});

document.getElementById("clear-filter-btn").addEventListener("click", () => {
  activeFilters = { chapter: null, test_no: null };
  document.getElementById("chapter-filter-input").value = "";
  document.getElementById("test-no-filter-input").value = "";
  document.getElementById("clear-filter-btn").style.display = "none";
  loadQuestions(true);
});

// --- Add / Edit modal ---

const questionModalOverlay = document.getElementById("question-modal-overlay");
const questionModalTitle = document.getElementById("question-modal-title");
const questionModalError = document.getElementById("question-modal-error");

const qFields = {
  id: document.getElementById("q-id"),
  question: document.getElementById("q-question"),
  option_A: document.getElementById("q-option-a"),
  option_B: document.getElementById("q-option-b"),
  option_C: document.getElementById("q-option-c"),
  option_D: document.getElementById("q-option-d"),
  answer: document.getElementById("q-answer"),
  chapter: document.getElementById("q-chapter"),
  explanation: document.getElementById("q-explanation"),
  test_no: document.getElementById("q-test-no"),
  question_no_in_test: document.getElementById("q-question-no"),
};

function clearQuestionForm() {
  Object.values(qFields).forEach((el) => (el.value = ""));
  qFields.answer.value = "A";
  questionModalError.classList.remove("show");
}

function openQuestionModal(id = null) {
  clearQuestionForm();
  if (id) {
    questionModalTitle.textContent = "Edit Question";
    api(`/get_question?id=${id}`)
      .then((res) => res.json())
      .then((q) => {
        qFields.id.value = q.id;
        qFields.question.value = q.question || "";
        qFields.option_A.value = q.option_A || "";
        qFields.option_B.value = q.option_B || "";
        qFields.option_C.value = q.option_C || "";
        qFields.option_D.value = q.option_D || "";
        qFields.answer.value = q.answer || "A";
        qFields.chapter.value = q.chapter ?? "";
        qFields.explanation.value = q.explanation || "";
        qFields.test_no.value = q.test_no ?? "";
        qFields.question_no_in_test.value = q.question_no_in_test ?? "";
      });
  } else {
    questionModalTitle.textContent = "Add Question";
  }
  questionModalOverlay.classList.add("show");
}

document.getElementById("add-question-btn").addEventListener("click", () => openQuestionModal());
document.getElementById("question-modal-cancel").addEventListener("click", () => {
  questionModalOverlay.classList.remove("show");
});

document.getElementById("question-modal-save").addEventListener("click", async () => {
  const id = qFields.id.value;

  if (!qFields.question.value.trim()) {
    questionModalError.textContent = "Question text is required";
    questionModalError.classList.add("show");
    return;
  }

  const payload = {
    question: qFields.question.value.trim(),
    option_A: qFields.option_A.value.trim(),
    option_B: qFields.option_B.value.trim(),
    option_C: qFields.option_C.value.trim(),
    option_D: qFields.option_D.value.trim(),
    answer: qFields.answer.value,
    explanation: qFields.explanation.value.trim() || null,
    chapter: qFields.chapter.value ? Number(qFields.chapter.value) : null,
    test_no: qFields.test_no.value ? Number(qFields.test_no.value) : null,
    question_no_in_test: qFields.question_no_in_test.value
      ? Number(qFields.question_no_in_test.value)
      : null,
  };

  let res;
  if (id) {
    res = await api("/update_question", {
      method: "PATCH",
      body: JSON.stringify({ id: Number(id), ...payload }),
    });
  } else {
    res = await api("/add_question", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    questionModalError.textContent = data.detail || "Failed to save question";
    questionModalError.classList.add("show");
    return;
  }

  questionModalOverlay.classList.remove("show");
  loadQuestions(true);
});

async function deleteQuestion(id) {
  if (!confirm(`Delete question #${id}? This cannot be undone.`)) return;

  const res = await api(`/delete_question?id=${id}`, { method: "DELETE" });
  if (!res.ok) {
    alert("Failed to delete question");
    return;
  }
  document.querySelector(`#questions-tbody tr[data-id="${id}"]`)?.remove();
}

// ============================================================================
// USERS TAB
// ============================================================================

const usersTbody = document.getElementById("users-tbody");
let usersLoadedOnce = false;
let allUsers = []; // full list from API, filters applied on top of this in-memory

function formatExpiry(dateStr) {
  if (!dateStr) return "&mdash;";
  const isExpired = new Date(dateStr) < new Date();
  const label = escapeHtml(dateStr);
  return isExpired
    ? `<span style="color: var(--danger);">${label} (expired)</span>`
    : label;
}

function isUserExpired(user) {
  return !!(user.subscription_end_date && new Date(user.subscription_end_date) < new Date());
}

function renderUserRow(user) {
  const tr = document.createElement("tr");
  tr.dataset.id = user.id;
  tr.innerHTML = `
    <td>${escapeHtml(user.name)}</td>
    <td>${escapeHtml(user.email)}</td>
    <td>
      <label class="switch">
        <input type="checkbox" class="paid-toggle" ${user.is_paid ? "checked" : ""} />
        <span class="slider"></span>
      </label>
    </td>
    <td>${formatExpiry(user.subscription_end_date)}</td>
    <td class="row-actions">
      <button class="icon-btn view-attempts-btn">Attempts</button>
      <button class="icon-btn danger delete-user-btn">Delete</button>
    </td>
  `;

  tr.querySelector(".paid-toggle").addEventListener("change", (e) =>
    toggleIsPaid(user.id, e.target.checked, e.target)
  );
  tr.querySelector(".view-attempts-btn").addEventListener("click", () => showAttempts(user.id));
  tr.querySelector(".delete-user-btn").addEventListener("click", () => deleteUser(user.id, user.name));

  return tr;
}

function renderUsersList(users) {
  usersTbody.innerHTML = "";
  if (users.length === 0) {
    usersTbody.innerHTML = `<tr><td colspan="5" class="empty-state">No users match</td></tr>`;
    return;
  }
  users.forEach((u) => usersTbody.appendChild(renderUserRow(u)));
}

function applyUserFilters() {
  const search = document.getElementById("user-search-input").value.trim().toLowerCase();
  const paidFilter = document.getElementById("user-paid-filter").value;
  const expiredFilter = document.getElementById("user-expired-filter").value;

  const filtered = allUsers.filter((u) => {
    if (search) {
      const haystack = `${u.name || ""} ${u.email || ""}`.toLowerCase();
      if (!haystack.includes(search)) return false;
    }
    if (paidFilter === "paid" && !u.is_paid) return false;
    if (paidFilter === "unpaid" && u.is_paid) return false;
    if (expiredFilter === "expired" && !isUserExpired(u)) return false;
    if (expiredFilter === "active" && isUserExpired(u)) return false;
    return true;
  });

  renderUsersList(filtered);
}

document.getElementById("user-search-input").addEventListener("input", applyUserFilters);
document.getElementById("user-paid-filter").addEventListener("change", applyUserFilters);
document.getElementById("user-expired-filter").addEventListener("change", applyUserFilters);

async function loadUsers() {
  const res = await api("/get_all_users");
  if (!res.ok) {
    usersTbody.innerHTML = `<tr><td colspan="5" class="empty-state">Failed to load users</td></tr>`;
    return;
  }
  const data = await res.json();
  allUsers = data.users || [];
  usersLoadedOnce = true;
  applyUserFilters();
}

async function toggleIsPaid(userId, isPaid, checkboxEl) {
  const res = await api(`/update_is_paid_info?user_id=${userId}&is_paid=${isPaid}`, {
    method: "PATCH",
  });
  if (!res.ok) {
    alert("Failed to update subscription status");
    checkboxEl.checked = !isPaid; // revert on failure
    return;
  }
  const user = allUsers.find((u) => u.id === userId);
  if (user) user.is_paid = isPaid;
}

async function deleteUser(userId, name) {
  if (!confirm(`Delete user "${name || userId}"? This cannot be undone.`)) return;

  const res = await api(`/delete_user?user_id=${userId}`, { method: "DELETE" });
  if (!res.ok) {
    alert("Failed to delete user");
    return;
  }
  allUsers = allUsers.filter((u) => u.id !== userId);
  document.querySelector(`#users-tbody tr[data-id="${userId}"]`)?.remove();
}

// --- Attempts modal ---

const attemptsModalOverlay = document.getElementById("attempts-modal-overlay");
const attemptsList = document.getElementById("attempts-list");

async function showAttempts(userId) {
  attemptsList.textContent = "Loading...";
  attemptsModalOverlay.classList.add("show");

  // NOTE: relies on GET /get_user_attempts?user_id=... returning
  // {"attempted_tests": [...]}, wrapping the existing
  // get_list_of_attempted_tests() DB function.
  const res = await api(`/get_user_attempts?user_id=${userId}`);
  if (!res.ok) {
    attemptsList.textContent = "Failed to load attempts";
    return;
  }
  const data = await res.json();
  const tests = data.attempted_tests || [];
  attemptsList.textContent = tests.length ? `Test No: ${tests.join(", ")}` : "No tests attempted yet";
}

document.getElementById("attempts-modal-close").addEventListener("click", () => {
  attemptsModalOverlay.classList.remove("show");
});

// ============================================================================
// PAYMENTS TAB
// ============================================================================

const paymentsTbody = document.getElementById("payments-tbody");
let paymentsLoadedOnce = false;
let allPayments = []; // full list from API, filters applied on top of this in-memory

function formatPaise(paise) {
  return `₹${(paise / 100).toFixed(2)}`;
}

function formatDateTime(dateStr) {
  if (!dateStr) return "&mdash;";
  return escapeHtml(dateStr);
}

function userLabelFor(userId) {
  const user = allUsers.find((u) => u.id === userId);
  return user ? escapeHtml(user.email || user.name || `#${userId}`) : `#${userId}`;
}

function renderPaymentRow(p) {
  const tr = document.createElement("tr");
  tr.innerHTML = `
    <td class="truncate">${escapeHtml(p.order_id)}</td>
    <td class="truncate">${p.payment_id ? escapeHtml(p.payment_id) : "&mdash;"}</td>
    <td>${userLabelFor(p.user_id)}</td>
    <td>${formatPaise(p.amount)}</td>
    <td>
      <span style="color: ${p.status === "paid" ? "var(--success, green)" : "var(--muted)"};">
        ${escapeHtml(p.status)}
      </span>
    </td>
    <td>${formatDateTime(p.created_at)}</td>
  `;
  return tr;
}

function renderPaymentsList(payments) {
  paymentsTbody.innerHTML = "";
  if (payments.length === 0) {
    paymentsTbody.innerHTML = `<tr><td colspan="6" class="empty-state">No payment orders match</td></tr>`;
    return;
  }
  payments.forEach((p) => paymentsTbody.appendChild(renderPaymentRow(p)));
}

function applyPaymentFilters() {
  const search = document.getElementById("payment-search-input").value.trim().toLowerCase();
  const statusFilter = document.getElementById("payment-status-filter").value;

  const filtered = allPayments.filter((p) => {
    if (statusFilter !== "all" && p.status !== statusFilter) return false;
    if (search) {
      const user = allUsers.find((u) => u.id === p.user_id);
      const haystack = `${p.order_id} ${p.payment_id || ""} ${user?.email || ""}`.toLowerCase();
      if (!haystack.includes(search)) return false;
    }
    return true;
  });

  renderPaymentsList(filtered);
}

document.getElementById("payment-search-input").addEventListener("input", applyPaymentFilters);
document.getElementById("payment-status-filter").addEventListener("change", applyPaymentFilters);

async function loadPayments() {
  // Payments only carry user_id, not name/email — load users too (if not
  // already loaded) so we can show something readable in the User column.
  if (!usersLoadedOnce) {
    await loadUsers();
  }

  const res = await api("/get_all_payment_orders");
  if (!res.ok) {
    paymentsTbody.innerHTML = `<tr><td colspan="6" class="empty-state">Failed to load payments</td></tr>`;
    return;
  }
  const data = await res.json();
  allPayments = data.payment_orders || [];
  paymentsLoadedOnce = true;
  applyPaymentFilters();
}

// ============================================================================
// Init
// ============================================================================

loadQuestions(true);
