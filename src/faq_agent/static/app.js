(() => {
  /* Interactive Top Banner Canvas (Atmospheric washes + Orange mouse trails) */
  const prefersReducedMotion =
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function initBannerCanvas() {
    const canvas = document.getElementById("banner-canvas");
    const host = document.querySelector(".hero-banner-bg");
    if (!canvas || !host) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let width = 0;
    let height = 0;

    const resize = () => {
      const rect = host.getBoundingClientRect();
      width = Math.max(1, Math.floor(rect.width));
      height = Math.max(1, Math.floor(rect.height));
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    resize();
    window.addEventListener("resize", resize);

    const trailPoints = [];
    const sparks = [];
    let lastSample = null;
    const MAX_AGE_MS = 1150;

    const spawnSparkBurst = (x, y, count) => {
      const now = performance.now();
      for (let i = 0; i < count; i += 1) {
        const angle = -Math.PI * 0.15 - Math.random() * Math.PI * 0.7 + (Math.random() - 0.5) * 1.1;
        const speed = 0.55 + Math.random() * 1.35;
        sparks.push({
          x: x + (Math.random() - 0.5) * 16,
          y: y + (Math.random() - 0.5) * 16,
          vx: Math.cos(angle) * speed,
          vy: Math.sin(angle) * speed - 0.25,
          born: now,
          lifeMs: 700 + Math.random() * 650,
          size: 1.5 + Math.random() * 2.1,
        });
      }
      if (sparks.length > 140) sparks.splice(0, sparks.length - 140);
    };

    const pushSample = (x, y, strength = 1.0) => {
      trailPoints.push({ x, y, born: performance.now(), radius: 54, strength });
      if (trailPoints.length > 140) trailPoints.splice(0, trailPoints.length - 140);
      if (Math.random() < 0.3) {
        sparks.push({
          x: x + (Math.random() - 0.5) * 18,
          y: y + (Math.random() - 0.5) * 18,
          vx: (Math.random() - 0.5) * 0.75,
          vy: -0.4 - Math.random() * 0.95,
          born: performance.now(),
          lifeMs: 680 + Math.random() * 620,
          size: 1.5 + Math.random() * 2.1,
        });
        if (sparks.length > 140) sparks.splice(0, sparks.length - 140);
      }
    };

    window.addEventListener(
      "pointerdown",
      (evt) => {
        if (prefersReducedMotion) return;
        pushSample(evt.clientX, evt.clientY, 1.35);
        spawnSparkBurst(evt.clientX, evt.clientY, 10);
      },
      { passive: true }
    );

    window.addEventListener(
      "pointermove",
      (evt) => {
        const x = evt.clientX;
        const y = evt.clientY;
        if (lastSample) {
          const dx = x - lastSample.x;
          const dy = y - lastSample.y;
          const steps = Math.min(10, Math.max(1, Math.floor(Math.hypot(dx, dy) / 16)));
          for (let i = 1; i <= steps; i += 1) {
            const t = i / steps;
            pushSample(lastSample.x + dx * t, lastSample.y + dy * t, 0.92);
          }
        } else {
          pushSample(x, y, 1.0);
        }
        lastSample = { x, y };

        document.querySelectorAll(".liquid-glass").forEach((panel) => {
          const pr = panel.getBoundingClientRect();
          if (!pr.width || !pr.height) return;
          panel.style.setProperty("--glass-mx", `${(((x - pr.left) / pr.width) * 100).toFixed(1)}%`);
          panel.style.setProperty("--glass-my", `${(((y - pr.top) / pr.height) * 100).toFixed(1)}%`);
        });
      },
      { passive: true }
    );

    const drawFrame = (now) => {
      ctx.globalCompositeOperation = "source-over";
      ctx.fillStyle = "#070709";
      ctx.fillRect(0, 0, width, height);

      const t = prefersReducedMotion ? 0 : now * 0.00022;
      const washes = [
        { x: width * (0.24 + 0.06 * Math.sin(t)), y: height * 0.42, r: Math.max(width, height) * 0.42, inner: "rgba(33, 52, 128, 0.36)" },
        { x: width * (0.52 + 0.05 * Math.cos(t * 0.85)), y: height * 0.36, r: Math.max(width, height) * 0.36, inner: "rgba(74, 34, 108, 0.28)" },
        { x: width * (0.76 + 0.05 * Math.sin(t * 1.2)), y: height * 0.48, r: Math.max(width, height) * 0.34, inner: "rgba(154, 58, 18, 0.24)" },
      ];

      ctx.globalCompositeOperation = "lighter";
      for (const w of washes) {
        const g = ctx.createRadialGradient(w.x, w.y, 0, w.x, w.y, w.r);
        g.addColorStop(0, w.inner);
        g.addColorStop(1, "rgba(7, 7, 9, 0)");
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.arc(w.x, w.y, w.r, 0, Math.PI * 2);
        ctx.fill();
      }

      for (let i = trailPoints.length - 1; i >= 0; i -= 1) {
        const pt = trailPoints[i];
        const age = now - pt.born;
        if (age >= MAX_AGE_MS) {
          trailPoints.splice(i, 1);
          continue;
        }
        const life = 1 - age / MAX_AGE_MS;
        const ease = life * life;
        const r = pt.radius + (1 - life) * 56;
        const grad = ctx.createRadialGradient(pt.x, pt.y, 0, pt.x, pt.y, r);
        grad.addColorStop(0, `rgba(255, 168, 92, ${(0.34 * ease * pt.strength).toFixed(3)})`);
        grad.addColorStop(0.4, `rgba(249, 115, 22, ${(0.24 * ease * pt.strength).toFixed(3)})`);
        grad.addColorStop(1, "rgba(7, 7, 9, 0)");
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, r, 0, Math.PI * 2);
        ctx.fill();
      }

      for (let i = sparks.length - 1; i >= 0; i -= 1) {
        const sp = sparks[i];
        const age = now - sp.born;
        if (age >= sp.lifeMs) {
          sparks.splice(i, 1);
          continue;
        }
        sp.x += sp.vx;
        sp.y += sp.vy;
        sp.vx *= 0.99;
        sp.vy -= 0.008;
        const life = 1 - age / sp.lifeMs;
        const alpha = life * life * 0.9;

        const halo = ctx.createRadialGradient(sp.x, sp.y, 0, sp.x, sp.y, sp.size * 3.2);
        halo.addColorStop(0, `rgba(249, 115, 22, ${(alpha * 0.48).toFixed(3)})`);
        halo.addColorStop(1, "rgba(7, 7, 9, 0)");
        ctx.fillStyle = halo;
        ctx.beginPath();
        ctx.arc(sp.x, sp.y, sp.size * 3.2, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = `rgba(255, 226, 184, ${alpha.toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(sp.x, sp.y, sp.size, 0, Math.PI * 2);
        ctx.fill();
      }

      if (!prefersReducedMotion || trailPoints.length > 0 || sparks.length > 0) requestAnimationFrame(drawFrame);
    };

    requestAnimationFrame(drawFrame);
  }

  initBannerCanvas();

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

  const chatStream = document.getElementById("chat-stream");
  const chatForm = document.getElementById("chat-form");
  const chatInput = document.getElementById("chat-input");
  const pendingBadge = document.getElementById("pending-badge");
  const pendingDraftsList = document.getElementById("pending-drafts-list");
  const publishedBox = document.getElementById("published-box");
  const reviewerInput = document.getElementById("reviewer-name");
  const evalKpiGrid = document.getElementById("eval-kpi-grid");
  const evalResultsList = document.getElementById("eval-results-list");
  const docsFileList = document.getElementById("docs-file-list");
  const rulesPreview = document.getElementById("rules-preview");
  const docCountPill = document.getElementById("doc-count-pill");
  const railDocsCount = document.getElementById("rail-docs-count");
  const reloadStatusLabel = document.getElementById("reload-status-label");

  let activeEvalFilter = "all";
  let cachedEvalData = null;

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function switchTab(tabName) {
    document.querySelectorAll(".rail-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tab === tabName);
    });
    document.querySelectorAll(".view-pane").forEach((pane) => {
      pane.classList.toggle("active", pane.id === `tab-${tabName}`);
    });
    if (tabName === "approval") loadDrafts();
    if (tabName === "eval") loadEval();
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
              <details class="citation-details" open>
                <summary>${escapeHtml(c.doc_file)} § ${escapeHtml(c.section)} (L${c.start_line}-L${c.end_line})</summary>
                <p class="citation-quote">${escapeHtml(c.quote)}</p>
              </details>
            `
              )
              .join("")}
          </div>`
        : "";

    row.innerHTML = `
      <span class="mascot-orb mascot-sm" aria-hidden="true">
        <span class="mascot-dots"></span>
        <span class="mascot-sheen"></span>
        <svg class="mascot-eyes" viewBox="0 0 64 28" fill="none">
          <path d="M12 22 L19 6 L26 20 L19 16 Z" fill="#FFFFFF" />
          <path d="M38 20 L45 6 L52 22 L45 16 Z" fill="#FFFFFF" />
        </svg>
      </span>
      <div class="assistant-content">
        <div class="msg-meta">VeriDesk Assistant · ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</div>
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
        queueBtn.textContent = "Queued ✓";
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
    switchTab("chat");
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
  }

  async function reloadDocs() {
    if (reloadStatusLabel) reloadStatusLabel.textContent = "Reloading";
    const res = await fetch("/api/reload", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    });
    if (res.ok) {
      await loadDocsInfo();
      if (reloadStatusLabel) reloadStatusLabel.textContent = "Reloaded";
      setTimeout(() => {
        if (reloadStatusLabel) reloadStatusLabel.textContent = "Reload";
      }, 1500);
    } else if (reloadStatusLabel) {
      reloadStatusLabel.textContent = "Reload";
    }
  }

  async function loadDrafts() {
    const res = await fetch("/api/drafts");
    if (!res.ok) return;
    const data = await res.json();
    const pending = (data.drafts || []).filter((d) => d.status === "pending");
    pendingBadge.textContent = String(pending.length);

    if (pending.length === 0) {
      pendingDraftsList.innerHTML = `<div class="sub-card"><p>No pending drafts.</p></div>`;
    } else {
      pendingDraftsList.innerHTML = pending
        .map(
          (d) => `
        <div class="sub-card" data-draft-id="${escapeHtml(d.draft_id)}">
          <div class="pill-strip">
            <span class="pill pill-pii">Draft #${escapeHtml(d.draft_id)}</span>
            ${d.refused ? '<span class="pill pill-refused">Refused</span>' : '<span class="pill pill-grounded">Grounded</span>'}
          </div>
          <h4>${escapeHtml(d.sanitized_query)}</h4>
          <p style="margin-bottom:8px;">${escapeHtml(d.answer)}</p>
          <input class="input-sm draft-note-input" type="text" placeholder="Optional reviewer note..." style="margin-bottom:8px;" />
          <div style="display:flex; gap:8px;">
            <button class="btn-primary-sm btn-approve" type="button">Approve &amp; Publish</button>
            <button class="btn-secondary-sm btn-reject" type="button">Reject</button>
          </div>
        </div>
      `
        )
        .join("");

      pendingDraftsList.querySelectorAll("[data-draft-id]").forEach((card) => {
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

    publishedBox.textContent = data.published_markdown || "No approved FAQ entries published yet.";
  }

  function renderEval() {
    if (!cachedEvalData || !cachedEvalData.summary) {
      evalKpiGrid.innerHTML = "";
      evalResultsList.innerHTML = `<div class="sub-card"><p>Run python3 run.py eval first.</p></div>`;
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
      <div class="sub-card">
        <div class="pill-strip">
          <span class="pill ${r.passed ? "pill-grounded" : "pill-fail"}">${r.passed ? "PASS" : "FAIL"}</span>
          <span class="pill pill-pii">${escapeHtml(r.id)} · ${escapeHtml(r.category)}</span>
        </div>
        <h4>${escapeHtml(r.question)}</h4>
        <p>${escapeHtml(r.notes)}</p>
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
    if (docCountPill) docCountPill.textContent = `${docs.length} Docs Indexed`;
    if (railDocsCount) railDocsCount.textContent = String(docs.length);
    docsFileList.innerHTML = docs.map((name) => `<div class="doc-item">Doc/${escapeHtml(name)}</div>`).join("");
  }

  async function loadRulesPreview() {
    const res = await fetch("/api/rules");
    if (!res.ok) return;
    const data = await res.json();
    rulesPreview.textContent = data.content || "No _RULES_FOR_ADDING_DATA.md found.";
  }

  document.querySelectorAll(".rail-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
  document.querySelectorAll(".prompt-chip").forEach((chip) => {
    chip.addEventListener("click", () => askQuestion(chip.dataset.prompt || ""));
  });
  document.getElementById("btn-orb-create").addEventListener("click", () => {
    switchTab("chat");
    chatInput.focus();
  });
  document.getElementById("btn-orb-reload").addEventListener("click", reloadDocs);
  document.getElementById("btn-modal-reload").addEventListener("click", reloadDocs);
  document.getElementById("btn-orb-approve").addEventListener("click", () => switchTab("approval"));
  document.getElementById("btn-show-rules").addEventListener("click", loadRulesPreview);
  document.getElementById("btn-refresh-eval").addEventListener("click", loadEval);

  document.querySelectorAll(".eval-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll(".eval-chip").forEach((c) => c.classList.remove("active"));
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
  loadEval();
})();
