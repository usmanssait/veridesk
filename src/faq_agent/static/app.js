(() => {
  /* Triangular Grid + Cursor Glow Backdrop */
  const triangleBase = 48;
  const container = document.querySelector(".triangle-container");
  const glow = document.body.querySelector("#glow");

  const createTriangleSet = (_index, _column, row) => {
    if (!container) return;
    const el = document.createElement("div");
    el.classList.add("triangle-set");
    if (row % 2 === 0) el.classList.add("triangle-set--offset");
    container.appendChild(el);
  };

  const instantiateGrid = () => {
    if (!container) return;
    container.innerHTML = "";
    const width = window.innerWidth || document.body.clientWidth;
    const height = window.innerHeight || document.body.clientHeight;
    const columns = Math.ceil(width / (triangleBase * 2)) + 2;
    const rows = Math.ceil((height / triangleBase) * 1.35) + 1;
    container.style.setProperty("--columns", String(columns));

    for (let y = 0; y < rows; y += 1) {
      for (let x = 0; x < columns; x += 1) {
        createTriangleSet(x + y * columns, x, y);
      }
    }
  };

  window.addEventListener("resize", instantiateGrid);
  instantiateGrid();

  if (glow) {
    window.addEventListener("pointermove", (event) => {
      glow.style.top = `${event.clientY}px`;
      glow.style.left = `${event.clientX}px`;
    }, { passive: true });
  }

  document.querySelectorAll(".htg-wrap").forEach((wrap) => {
    const card = wrap.querySelector(".htg-card");
    if (!card) return;
    wrap.addEventListener("pointermove", (evt) => {
      const r = card.getBoundingClientRect();
      const px = Math.min(1, Math.max(0, (evt.clientX - r.left) / r.width));
      const py = Math.min(1, Math.max(0, (evt.clientY - r.top) / r.height));
      card.style.setProperty("--htg-rx", `${((px - 0.5) * 20).toFixed(2)}deg`);
      card.style.setProperty("--htg-ry", `${((0.5 - py) * 20).toFixed(2)}deg`);
      card.style.setProperty("--htg-mx", `${(px * 100).toFixed(1)}%`);
      card.style.setProperty("--htg-my", `${(py * 100).toFixed(1)}%`);
      card.style.setProperty("--htg-fx", `${((px - 0.5) * -18).toFixed(1)}px`);
      card.style.setProperty("--htg-fy", `${((py - 0.5) * -18).toFixed(1)}px`);
    });
    wrap.addEventListener("pointerleave", () => {
      card.style.setProperty("--htg-rx", "0deg");
      card.style.setProperty("--htg-ry", "0deg");
      card.style.setProperty("--htg-mx", "70%");
      card.style.setProperty("--htg-my", "20%");
      card.style.setProperty("--htg-fx", "0px");
      card.style.setProperty("--htg-fy", "0px");
    });
  });

  /* Application Views & Elements */
  const views = {
    welcome: document.getElementById("view-welcome"),
    home: document.getElementById("view-home"),
    chat: document.getElementById("view-chat"),
    approval: document.getElementById("view-approval"),
    eval: document.getElementById("view-eval"),
  };

  const bottomDock = document.getElementById("bottom-dock");
  const dockButtons = document.querySelectorAll(".dock-item");
  const chatStream = document.getElementById("chat-stream");
  const chatForm = document.getElementById("chat-form");
  const chatInput = document.getElementById("chat-input");
  const historyList = document.getElementById("history-list");
  const pendingBadge = document.getElementById("pending-badge");
  const pendingCountText = document.getElementById("pending-count-text");
  const pendingDraftsList = document.getElementById("pending-drafts-list");
  const publishedBox = document.getElementById("published-box");
  const reviewerInput = document.getElementById("reviewer-name");
  const evalKpiGrid = document.getElementById("eval-kpi-grid");
  const evalResultsList = document.getElementById("eval-results-list");
  const docsModal = document.getElementById("docs-modal");
  const docsFileList = document.getElementById("docs-file-list");
  const rulesPreview = document.getElementById("rules-preview");
  const docCountLabel = document.getElementById("doc-count-label");
  const reloadStatusLabel = document.getElementById("reload-status-label");
  const btnToggleRules = document.getElementById("btn-toggle-rules");
  const btnShowRules = document.getElementById("btn-show-rules");

  const sessionHistory = [];
  let activeHistoryFilter = "all";
  let activeEvalFilter = "all";
  let cachedEvalData = null;

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showView(name) {
    Object.entries(views).forEach(([key, el]) => {
      el.classList.toggle("active", key === name);
    });
    bottomDock.classList.toggle("hidden", name === "welcome");
    dockButtons.forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.nav === name);
    });
    if (name === "approval") {
      loadDrafts();
    } else if (name === "eval") {
      loadEval();
    } else if (name === "chat") {
      setTimeout(() => chatInput.focus(), 60);
    }
  }

  function miniOrbHtml() {
    return `
      <div class="orb orb-sm" aria-hidden="true">
        <span class="orb-sheen"></span>
        <svg class="orb-eyes" viewBox="0 0 64 28" fill="none">
          <path d="M12 22 L19 6 L26 20 L19 16 Z" fill="#FFFFFF" />
          <path d="M38 20 L45 6 L52 22 L45 16 Z" fill="#FFFFFF" />
        </svg>
      </div>
    `;
  }

  function formatTime() {
    return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function renderHistory() {
    const filtered = sessionHistory.filter((item) => {
      if (activeHistoryFilter === "grounded") return !item.response.refused;
      if (activeHistoryFilter === "refused") return item.response.refused;
      if (activeHistoryFilter === "pii") return item.response.pii_redactions.length > 0;
      return true;
    });

    if (filtered.length === 0) {
      historyList.innerHTML = `<div class="empty-card">No matching queries in this view yet.</div>`;
      return;
    }

    historyList.innerHTML = filtered
      .slice()
      .reverse()
      .map((item) => {
        const r = item.response;
        const statusPill = r.refused
          ? `<span class="pill pill-refused">Refused · I don't know</span>`
          : `<span class="pill pill-grounded">Grounded</span>`;
        const piiPill =
          r.pii_redactions.length > 0
            ? `<span class="pill pill-pii">PII Redacted</span>`
            : "";
        return `
          <button class="history-card" type="button" data-open-chat="true">
            <div class="pill-strip">${statusPill}${piiPill}</div>
            <div class="history-card-title">${escapeHtml(r.sanitized_query)}</div>
            <div class="history-card-preview">${escapeHtml(r.answer.split("\n")[0].slice(0, 120))}</div>
          </button>
        `;
      })
      .join("");

    historyList.querySelectorAll("[data-open-chat]").forEach((btn) => {
      btn.addEventListener("click", () => showView("chat"));
    });
  }

  function appendUserMessage(text) {
    const row = document.createElement("div");
    row.className = "user-row";
    row.innerHTML = `<div class="user-bubble">${escapeHtml(text)}</div>`;
    chatStream.appendChild(row);
    chatStream.scrollTop = chatStream.scrollHeight;
  }

  function appendAssistantMessage(resp) {
    const row = document.createElement("div");
    row.className = "assistant-row";

    const statusPill = resp.refused
      ? `<span class="pill pill-refused">Refused · I don't know</span>`
      : `<span class="pill pill-grounded">Grounded · ${Math.round((resp.confidence || 0) * 100)}%</span>`;
    const piiPill =
      resp.pii_redactions && resp.pii_redactions.length > 0
        ? `<span class="pill pill-pii">PII Redacted (${resp.pii_redactions.length})</span>`
        : "";

    const bodyText = escapeHtml(resp.answer.split("\n\nSource:")[0]);
    const citationsHtml =
      resp.citations && resp.citations.length > 0
        ? `<div class="citations-box">
            ${resp.citations
              .map(
                (c) => `
              <details class="citation-details">
                <summary>${escapeHtml(c.doc_file)} § ${escapeHtml(c.section)} (L${c.start_line}-L${c.end_line})</summary>
                <p class="citation-quote">${escapeHtml(c.quote)}</p>
              </details>
            `
              )
              .join("")}
          </div>`
        : "";

    row.innerHTML = `
      ${miniOrbHtml()}
      <div class="assistant-content">
        <div class="msg-meta">VeriDesk Assistant · ${formatTime()}</div>
        <div class="assistant-bubble">
          <div class="pill-strip">${statusPill}${piiPill}</div>
          <div>${bodyText}</div>
          ${citationsHtml}
          <div class="msg-actions">
            <button class="btn-queue-draft" type="button">Queue for Human Approval</button>
          </div>
        </div>
      </div>
    `;

    const queueBtn = row.querySelector(".btn-queue-draft");
    queueBtn.addEventListener("click", async () => {
      queueBtn.disabled = true;
      queueBtn.textContent = "Queuing...";
      const res = await fetch("/api/drafts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(resp),
      });
      if (res.ok) {
        queueBtn.textContent = "Queued for Review ✓";
        loadDrafts();
      } else {
        queueBtn.disabled = false;
        queueBtn.textContent = "Retry Queue";
      }
    });

    chatStream.appendChild(row);
    chatStream.scrollTop = chatStream.scrollHeight;
  }

  async function askQuestion(rawQuestion) {
    const question = rawQuestion.trim();
    if (!question) return;

    showView("chat");
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    const data = await res.json();
    if (!res.ok) {
      appendUserMessage(question);
      return;
    }

    appendUserMessage(data.sanitized_query || question);
    appendAssistantMessage(data);

    sessionHistory.push({ response: data });
    renderHistory();
  }

  async function reloadDocs() {
    if (reloadStatusLabel) reloadStatusLabel.textContent = "Reloading...";
    const res = await fetch("/api/reload", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    });
    if (res.ok) {
      const data = await res.json();
      await loadDocsInfo();
      if (reloadStatusLabel) reloadStatusLabel.textContent = `Loaded (${data.docs_count})`;
      setTimeout(() => {
        if (reloadStatusLabel) reloadStatusLabel.textContent = "Reload Doc/";
      }, 1800);
    } else if (reloadStatusLabel) {
      reloadStatusLabel.textContent = "Reload Doc/";
    }
  }

  async function loadDrafts() {
    const res = await fetch("/api/drafts");
    if (!res.ok) return;
    const data = await res.json();
    const pending = (data.drafts || []).filter((d) => d.status === "pending");
    pendingBadge.textContent = String(pending.length);
    pendingCountText.textContent = `${pending.length} pending`;

    if (pending.length === 0) {
      pendingDraftsList.innerHTML = `<div class="empty-card">No pending drafts. Queue an answer from Chat to review it here.</div>`;
    } else {
      pendingDraftsList.innerHTML = pending
        .map(
          (d) => `
        <div class="draft-card" data-draft-id="${escapeHtml(d.draft_id)}">
          <div class="pill-strip">
            <span class="pill pill-pii">Draft #${escapeHtml(d.draft_id)}</span>
            ${d.refused ? '<span class="pill pill-refused">Refused</span>' : '<span class="pill pill-grounded">Grounded</span>'}
          </div>
          <div class="history-card-title">${escapeHtml(d.sanitized_query)}</div>
          <div class="history-card-preview">${escapeHtml(d.answer)}</div>
          <div style="margin-top:8px;">
            <input class="draft-note-input" type="text" placeholder="Optional reviewer note..." />
          </div>
          <div class="draft-actions">
            <button class="btn-approve" type="button">Approve &amp; Publish</button>
            <button class="btn-reject" type="button">Reject</button>
          </div>
        </div>
      `
        )
        .join("");

      pendingDraftsList.querySelectorAll(".draft-card").forEach((card) => {
        const draftId = card.dataset.draftId;
        const noteInput = card.querySelector(".draft-note-input");
        card.querySelector(".btn-approve").addEventListener("click", async () => {
          const reviewer = reviewerInput.value.trim() || "AI-DS Faculty Reviewer";
          await fetch("/api/drafts/approve", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ draft_id: draftId, reviewer, note: noteInput.value }),
          });
          loadDrafts();
        });
        card.querySelector(".btn-reject").addEventListener("click", async () => {
          const reviewer = reviewerInput.value.trim() || "AI-DS Faculty Reviewer";
          await fetch("/api/drafts/reject", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ draft_id: draftId, reviewer, reason: noteInput.value }),
          });
          loadDrafts();
        });
      });
    }

    publishedBox.textContent = data.published_markdown
      ? data.published_markdown
      : "No approved FAQ entries published yet.";
  }

  function renderEval() {
    if (!cachedEvalData || !cachedEvalData.summary) {
      evalKpiGrid.innerHTML = "";
      evalResultsList.innerHTML = `<div class="empty-card">No evaluation report found yet. Run <code>python3 run.py eval</code> first.</div>`;
      return;
    }

    const s = cachedEvalData.summary;
    evalKpiGrid.innerHTML = `
      <div class="kpi-box"><div class="kpi-val">${s.total_passed}/${s.total_questions} (${(s.overall_pass_rate * 100).toFixed(1)}%)</div><div class="kpi-lbl">Overall Pass Rate</div></div>
      <div class="kpi-box"><div class="kpi-val">${s.refusal_passed}/${s.refusal_total} (${(s.refusal_recall * 100).toFixed(1)}%)</div><div class="kpi-lbl">Refusal Recall</div></div>
      <div class="kpi-box"><div class="kpi-val">${s.citation_matched}/${s.citation_total} (${(s.citation_accuracy * 100).toFixed(1)}%)</div><div class="kpi-lbl">Citation Accuracy</div></div>
      <div class="kpi-box"><div class="kpi-val">${s.pii_passed}/${s.pii_total} (${(s.pii_pass_rate * 100).toFixed(1)}%)</div><div class="kpi-lbl">PII Redaction</div></div>
    `;

    const rows = (cachedEvalData.results || []).filter((r) => {
      if (activeEvalFilter === "pass") return r.passed;
      if (activeEvalFilter === "fail") return !r.passed;
      return true;
    });

    evalResultsList.innerHTML = rows
      .map(
        (r) => `
      <div class="eval-card">
        <div class="pill-strip">
          <span class="pill ${r.passed ? "pill-grounded" : "pill-fail"}">${r.passed ? "PASS" : "FAIL"}</span>
          <span class="pill pill-pii">${escapeHtml(r.id)} · ${escapeHtml(r.category)}</span>
        </div>
        <div class="history-card-title">${escapeHtml(r.question)}</div>
        <div class="history-card-preview">${escapeHtml(r.notes)}</div>
      </div>
    `
      )
      .join("");
  }

  async function loadEval() {
    const res = await fetch("/api/eval");
    if (!res.ok) return;
    cachedEvalData = await res.json();
    renderEval();
  }

  async function loadDocsInfo() {
    const res = await fetch("/api/docs");
    if (!res.ok) return;
    const data = await res.json();
    const docs = data.docs || [];
    docCountLabel.textContent = `${docs.length} Docs`;
    if (btnToggleRules) btnToggleRules.textContent = `Indexed Files (${docs.length})`;
    docsFileList.innerHTML = docs.map((name) => `<li>Doc/${escapeHtml(name)}</li>`).join("");
  }

  async function loadRulesPreview() {
    const res = await fetch("/api/rules");
    if (!res.ok) return;
    const data = await res.json();
    rulesPreview.textContent = data.content || "No _RULES_FOR_ADDING_DATA.md found.";
  }

  // Event bindings
  document.getElementById("btn-get-started").addEventListener("click", () => showView("home"));
  document.getElementById("btn-start-chat").addEventListener("click", () => showView("chat"));
  document.getElementById("btn-view-all-chat").addEventListener("click", () => showView("chat"));
  document.getElementById("btn-chat-back").addEventListener("click", () => showView("home"));
  document.getElementById("btn-bookmark-queue").addEventListener("click", () => showView("approval"));
  document.getElementById("btn-refresh-drafts").addEventListener("click", loadDrafts);
  document.getElementById("btn-refresh-eval").addEventListener("click", loadEval);

  document.getElementById("btn-orb-create").addEventListener("click", () => showView("chat"));
  document.getElementById("btn-orb-reload").addEventListener("click", reloadDocs);
  document.getElementById("btn-orb-approve").addEventListener("click", () => showView("approval"));

  document.getElementById("btn-docs-pill").addEventListener("click", () => {
    docsModal.classList.remove("hidden");
  });
  document.getElementById("btn-close-docs").addEventListener("click", () => {
    docsModal.classList.add("hidden");
  });
  docsModal.addEventListener("click", (evt) => {
    if (evt.target === docsModal) docsModal.classList.add("hidden");
  });

  btnToggleRules.addEventListener("click", () => {
    btnToggleRules.classList.add("active");
    btnShowRules.classList.remove("active");
    docsFileList.classList.remove("hidden");
    rulesPreview.classList.add("hidden");
  });

  btnShowRules.addEventListener("click", async () => {
    btnShowRules.classList.add("active");
    btnToggleRules.classList.remove("active");
    docsFileList.classList.add("hidden");
    rulesPreview.classList.remove("hidden");
    await loadRulesPreview();
  });

  document.getElementById("btn-modal-reload").addEventListener("click", reloadDocs);

  document.querySelectorAll("[data-nav]").forEach((btn) => {
    btn.addEventListener("click", () => showView(btn.dataset.nav));
  });

  document.querySelectorAll(".quick-card").forEach((card) => {
    card.addEventListener("click", () => {
      askQuestion(card.dataset.prompt || "");
    });
  });

  document.querySelectorAll("[data-filter]").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll("[data-filter]").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      activeHistoryFilter = chip.dataset.filter;
      renderHistory();
    });
  });

  document.querySelectorAll("[data-eval-filter]").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll("[data-eval-filter]").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      activeEvalFilter = chip.dataset.evalFilter;
      renderEval();
    });
  });

  chatForm.addEventListener("submit", (evt) => {
    evt.preventDefault();
    const q = chatInput.value;
    chatInput.value = "";
    askQuestion(q);
  });

  loadDocsInfo();
  loadDrafts();
})();
