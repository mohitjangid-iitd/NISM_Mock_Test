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
    window.location.href = "/login";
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
// State
// ============================================================================

const DURATION_MS = 2 * 60 * 60 * 1000; // 2 hours
const STORAGE_KEY = `nism_test_${TEST_NO}_state`;

let questions = [];      // from API, ordered by question_no_in_test
let answers = [];        // parallel array: "A"/"B"/"C"/"D"/null
let status = [];         // parallel array: not-visited | not-answered | answered | marked | marked-answered
let currentIndex = 0;
let startTime = null;
let timerInterval = null;

function loadSavedState(count) {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed.answers) || parsed.answers.length !== count) return null;
    return parsed;
  } catch {
    return null;
  }
}

function persistState() {
  sessionStorage.setItem(
    STORAGE_KEY,
    JSON.stringify({ answers, status, startTime })
  );
}

function clearSavedState() {
  sessionStorage.removeItem(STORAGE_KEY);
}

// ============================================================================
// Init
// ============================================================================

async function init() {
  const res = await api(`/test/${TEST_NO}/questions`);
  if (!res.ok) {
    document.getElementById("q-text").textContent = "Failed to load test. Please go back to your dashboard.";
    return;
  }
  const data = await res.json();
  questions = data.test_details || [];

  const saved = loadSavedState(questions.length);
  if (saved) {
    answers = saved.answers;
    status = saved.status;
    startTime = saved.startTime;
  } else {
    answers = new Array(questions.length).fill(null);
    status = new Array(questions.length).fill("not-visited");
    startTime = Date.now();
    persistState();
  }

  // If time had already run out (e.g. page refreshed after expiry), auto-submit immediately.
  if (Date.now() - startTime >= DURATION_MS) {
    autoSubmit();
    return;
  }

  renderPalette();
  goToQuestion(currentIndex);
  startTimer();
}

// ============================================================================
// Timer
// ============================================================================

function startTimer() {
  updateTimerDisplay();
  timerInterval = setInterval(() => {
    const remaining = DURATION_MS - (Date.now() - startTime);
    if (remaining <= 0) {
      clearInterval(timerInterval);
      autoSubmit();
      return;
    }
    updateTimerDisplay();
  }, 1000);
}

function updateTimerDisplay() {
  const remaining = Math.max(0, DURATION_MS - (Date.now() - startTime));
  const totalSeconds = Math.floor(remaining / 1000);
  const h = String(Math.floor(totalSeconds / 3600)).padStart(2, "0");
  const m = String(Math.floor((totalSeconds % 3600) / 60)).padStart(2, "0");
  const s = String(totalSeconds % 60).padStart(2, "0");

  const timerEl = document.getElementById("timer");
  timerEl.textContent = `${h}:${m}:${s}`;
  timerEl.classList.toggle("low", totalSeconds < 300); // last 5 minutes
}

// ============================================================================
// Rendering
// ============================================================================

function goToQuestion(index) {
  currentIndex = index;

  if (status[index] === "not-visited") {
    status[index] = "not-answered";
  }

  const q = questions[index];
  document.getElementById("q-index").textContent = `Question ${index + 1} of ${questions.length}`;
  document.getElementById("q-text").textContent = q.question;

  const optionsContainer = document.getElementById("options-container");
  optionsContainer.innerHTML = "";

  const options = [
    { key: "A", text: q.option_A },
    { key: "B", text: q.option_B },
    { key: "C", text: q.option_C },
    { key: "D", text: q.option_D },
  ];

  options.forEach((opt) => {
    const row = document.createElement("label");
    row.className = "option-row" + (answers[index] === opt.key ? " selected" : "");
    row.innerHTML = `
      <input type="radio" name="option" value="${opt.key}" ${answers[index] === opt.key ? "checked" : ""} />
      <span><strong>${opt.key}.</strong> ${escapeHtml(opt.text)}</span>
    `;
    row.querySelector("input").addEventListener("change", () => selectAnswer(opt.key));
    optionsContainer.appendChild(row);
  });

  document.getElementById("prev-btn").disabled = index === 0;
  renderPalette();
  persistState();
}

function selectAnswer(key) {
  answers[currentIndex] = key;
  status[currentIndex] = status[currentIndex].startsWith("marked") ? "marked-answered" : "answered";
  goToQuestion(currentIndex); // re-render to reflect selection + palette color
}

function renderPalette() {
  const palette = document.getElementById("q-palette");
  palette.innerHTML = "";
  questions.forEach((_, i) => {
    const box = document.createElement("div");
    box.className = `q-box ${status[i]}` + (i === currentIndex ? " current" : "");
    box.textContent = i + 1;
    box.addEventListener("click", () => goToQuestion(i));
    palette.appendChild(box);
  });
}

// ============================================================================
// Action buttons
// ============================================================================

document.getElementById("prev-btn").addEventListener("click", () => {
  if (currentIndex > 0) goToQuestion(currentIndex - 1);
});

document.getElementById("save-next-btn").addEventListener("click", () => {
  // Clicking "Save & Next" finalizes this question -- this is the
  // explicit "unmark" action: it drops any marked-for-review flag and
  // sets status purely based on whether an answer is selected.
  status[currentIndex] = answers[currentIndex] ? "answered" : "not-answered";

  if (currentIndex < questions.length - 1) {
    goToQuestion(currentIndex + 1);
  } else {
    renderPalette();
    persistState();
  }
});

document.getElementById("clear-btn").addEventListener("click", () => {
  answers[currentIndex] = null;
  status[currentIndex] = status[currentIndex].startsWith("marked") ? "marked" : "not-answered";
  goToQuestion(currentIndex);
});

document.getElementById("mark-btn").addEventListener("click", () => {
  status[currentIndex] = answers[currentIndex] ? "marked-answered" : "marked";
  if (currentIndex < questions.length - 1) {
    goToQuestion(currentIndex + 1);
  } else {
    renderPalette();
    persistState();
  }
});

// ============================================================================
// Submit
// ============================================================================

const submitModalOverlay = document.getElementById("submit-modal-overlay");

document.getElementById("submit-test-btn").addEventListener("click", () => {
  const counts = { answered: 0, marked: 0, notAnswered: 0, notVisited: 0 };
  status.forEach((s) => {
    if (s === "answered" || s === "marked-answered") counts.answered++;
    if (s === "marked" || s === "marked-answered") counts.marked++;
    if (s === "not-answered") counts.notAnswered++;
    if (s === "not-visited") counts.notVisited++;
  });

  document.getElementById("stat-answered").textContent = counts.answered;
  document.getElementById("stat-marked").textContent = counts.marked;
  document.getElementById("stat-not-answered").textContent = counts.notAnswered;
  document.getElementById("stat-not-visited").textContent = counts.notVisited;

  submitModalOverlay.classList.add("show");
});

document.getElementById("submit-cancel-btn").addEventListener("click", () => {
  submitModalOverlay.classList.remove("show");
});

document.getElementById("submit-confirm-btn").addEventListener("click", () => {
  submitModalOverlay.classList.remove("show");
  doSubmit();
});

async function doSubmit() {
  if (timerInterval) clearInterval(timerInterval);

  // The backend expects a plain JSON array matching question order,
  // with null for anything left unanswered -- it already treats null
  // as "skipped" (0 marks, no penalty), so no extra handling needed here.
  const res = await api(`/test/${TEST_NO}/submit`, {
    method: "POST",
    body: JSON.stringify(answers),
  });

  if (!res.ok) {
    alert("Failed to submit test. Please try again.");
    startTimer(); // resume timer if submit failed
    return;
  }

  clearSavedState();
  window.removeEventListener("beforeunload", beforeUnloadHandler);
  window.location.href = `/test/${TEST_NO}/result`;
}

function autoSubmit() {
  alert("Time's up! Submitting your test automatically.");
  doSubmit();
}

// Warn on accidental tab close/navigation while test is in progress.
function beforeUnloadHandler(e) {
  e.preventDefault();
  e.returnValue = "";
}
window.addEventListener("beforeunload", beforeUnloadHandler);

init();
