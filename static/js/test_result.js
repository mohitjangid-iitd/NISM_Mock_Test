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

document.getElementById("back-to-dashboard").addEventListener("click", () => {
  window.location.href = "/dashboard";
});

const clearConfirmOverlay = document.getElementById("clear-confirm-overlay");

document.getElementById("clear-response-btn").addEventListener("click", () => {
  clearConfirmOverlay.classList.add("show");
});

document.getElementById("clear-cancel-btn").addEventListener("click", () => {
  clearConfirmOverlay.classList.remove("show");
});

document.getElementById("clear-confirm-btn").addEventListener("click", async () => {
  clearConfirmOverlay.classList.remove("show");
  const res = await api(`/clear_test_response?test_no=${TEST_NO}`, { method: "DELETE" });
  if (!res.ok) {
    alert("Failed to clear response. Please try again.");
    return;
  }
  window.location.href = "/dashboard";
});

function renderSummary(attempt, testDetails) {
  let correct = 0, incorrect = 0, skipped = 0;
  testDetails.forEach((q, i) => {
    const submitted = attempt.answer_submitted[i];
    if (!submitted) skipped++;
    else if (submitted === q.answer) correct++;
    else incorrect++;
  });

  const cards = document.querySelectorAll("#result-summary .value");
  cards[0].textContent = attempt.score;
  cards[1].textContent = correct;
  cards[2].textContent = incorrect;
  cards[3].textContent = skipped;

  document.getElementById("attempt-date").textContent = attempt.attempt_date
    ? `Submitted on ${attempt.attempt_date}`
    : "";
}

function renderQuestion(q, index, submittedAnswer) {
  const isSkipped = !submittedAnswer;
  const isCorrect = submittedAnswer === q.answer;

  const tag = isSkipped
    ? `<span class="tag skipped">Skipped</span>`
    : isCorrect
      ? `<span class="tag correct">Correct</span>`
      : `<span class="tag incorrect">Incorrect</span>`;

  const options = [
    { key: "A", text: q.option_A },
    { key: "B", text: q.option_B },
    { key: "C", text: q.option_C },
    { key: "D", text: q.option_D },
  ];

  const optionsHtml = options
    .map((opt) => {
      let cls = "opt-line";
      if (opt.key === q.answer) cls += " correct-answer";
      else if (opt.key === submittedAnswer) cls += " wrong-selected";

      let suffix = "";
      if (opt.key === q.answer) suffix = " &mdash; correct answer";
      else if (opt.key === submittedAnswer) suffix = " &mdash; your answer";

      return `<div class="${cls}"><strong>${opt.key}.</strong> ${escapeHtml(opt.text)}${suffix}</div>`;
    })
    .join("");

  const explanation = q.explanation
    ? `<div class="explanation"><strong>Explanation:</strong> ${escapeHtml(q.explanation)}</div>`
    : "";

  const card = document.createElement("div");
  card.className = "q-review-card";
  card.innerHTML = `
    <div class="q-num">Question ${index + 1}${tag}</div>
    <div class="q-text">${escapeHtml(q.question)}</div>
    ${optionsHtml}
    ${explanation}
  `;
  return card;
}

async function loadResult() {
  const res = await api(`/test/${TEST_NO}/result-data`);
  if (!res.ok) {
    document.getElementById("questions-review").innerHTML =
      `<div class="empty-state">Failed to load result, or this test hasn't been attempted yet.</div>`;
    return;
  }

  const data = await res.json();
  const { test_details: testDetails, attempt } = data;

  if (!attempt) {
    document.getElementById("questions-review").innerHTML =
      `<div class="empty-state">This test hasn't been submitted yet.</div>`;
    return;
  }

  renderSummary(attempt, testDetails);

  const container = document.getElementById("questions-review");
  container.innerHTML = "";
  testDetails.forEach((q, i) => {
    container.appendChild(renderQuestion(q, i, attempt.answer_submitted[i]));
  });
}

loadResult();
