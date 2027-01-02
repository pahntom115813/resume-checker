(function () {
  "use strict";

  const SAMPLE_RESUME = `Aarav Sharma
aarav.sharma@example.com | +91 98765 43210 | linkedin.com/in/aarav-sharma | github.com/aaravsharma

SUMMARY
Final-year B.Tech Computer Science student passionate about backend engineering and machine learning. Seeking a Software Engineer Internship.

EDUCATION
B.Tech in Computer Science & Engineering, ABC Institute of Technology (2022 - 2026)
CGPA: 8.6 / 10.0

TECHNICAL SKILLS
Python, C++, SQL, JavaScript, React, FastAPI, Docker, Git, PostgreSQL, Pandas, Scikit-learn, Linux

PROJECTS
Smart Campus Attendance App (Jan 2025 - Apr 2025)
- Built a REST API with FastAPI and PostgreSQL serving 450+ students and reducing roll-call time by 60%.
- Worked on face recognition pipeline using Python and OpenCV.
- Containerized backend with Docker and automated tests using Pytest.

Personal Finance Dashboard (Aug 2024 - Nov 2024)
- Responsible for creating React charts and CSV import features for tracking monthly expenses.
- I helped my friends track budgets easily and improved page load speed by 35%.

INTERNSHIP EXPERIENCE
Software Engineering Intern, FinEdge Labs (May 2025 - Jul 2025)
- Optimized SQL reporting queries, cutting dashboard load latency from 4.2s to 1.1s.
- Fixed bugs and participated in Agile sprint planning with a 5-member team.

CERTIFICATIONS & ACHIEVEMENTS
- AWS Cloud Practitioner Essentials (2024)
- Winner, Smart India Campus Hackathon (2024)`;

  const SAMPLE_JD = `Software Engineer Intern (Backend & Python)
We are looking for a Computer Science student or fresher strong in Python, SQL, REST APIs, and Git.
Responsibilities:
- Design, build, and test scalable backend microservices using FastAPI or Django.
- Optimize PostgreSQL or MongoDB queries for performance and reliability.
- Deploy services with Docker and CI/CD pipelines (GitHub Actions) on AWS or GCP.
- Collaborate in an Agile team with strong communication and problem-solving skills.
Bonus: Redis, Kubernetes, Pytest, Machine Learning basics.`;

  const state = {
    mode: "auto",
    parsed: null,
    result: null,
    activeTab: "priority",
  };

  const hasNative = () => typeof window.AndroidBridge === "object" && window.AndroidBridge !== null;
  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  function switchView(name) {
    for (const v of ["scan", "results", "export"]) {
      $("view-" + v).classList.toggle("hidden", v !== name);
    }
    document.querySelectorAll(".nav-btn").forEach(b => b.classList.toggle("active", b.dataset.view === name));
    window.scrollTo(0, 0);
  }

  function showStatus(msg, kind) {
    const el = $("scan-status");
    if (!msg) { el.classList.add("hidden"); return; }
    el.textContent = msg;
    el.className = "status-banner " + (kind || "info");
  }

  function setParsed(meta) {
    state.parsed = meta;
    const chip = $("file-chip");
    if (meta && meta.text && meta.text.trim().length >= 10) {
      const kb = meta.sizeBytes ? ` (${(meta.sizeBytes / 1024).toFixed(1)} KB)` : "";
      chip.innerHTML = `<span>${esc(meta.filename)}${esc(kb)}${meta.usedOcr ? " • OCR" : ""}</span><span>Ready</span>`;
      chip.classList.remove("hidden");
      $("btn-analyze").disabled = false;
      showStatus(meta.warnings && meta.warnings.length ? meta.warnings[0] : "", meta.warnings && meta.warnings.length ? "" : "");
    } else {
      chip.classList.add("hidden");
      $("btn-analyze").disabled = true;
      showStatus(meta && meta.error ? meta.error : "Could not extract enough text from this file.", "error");
    }
  }

  function scoreClass(v) { return v >= 75 ? "good" : v >= 50 ? "mid" : "low"; }
  function barColor(v) { return v >= 75 ? "#10b981" : v >= 50 ? "#f59e0b" : "#ef4444"; }
  function grade(v) { return v >= 85 ? "Grade A" : v >= 72 ? "Grade B" : v >= 55 ? "Grade C" : "Grade D"; }

  function runAnalysis() {
    if (!state.parsed || !state.parsed.text) return;
    $("scan-loader").classList.remove("hidden");
    setTimeout(() => {
      const jdText = $("jd-input").value || "";
      state.result = window.ResumeAnalyzer.analyze(state.parsed.text, state.mode, state.parsed, jdText);
      $("scan-loader").classList.add("hidden");
      state.activeTab = "priority";
      renderResults();
      switchView("results");
    }, 60);
  }

  function renderResults() {
    const r = state.result;
    if (!r) return;
    $("results-empty").classList.add("hidden");
    $("results-content").classList.remove("hidden");
    $("export-empty").classList.add("hidden");
    $("export-actions").classList.remove("hidden");

    const modeTag = r.info.isStudent ? "Student / Fresher" : "Experienced";
    $("res-heading").textContent = r.info.name || r.meta.filename || "Resume";
    $("res-meta").textContent = `${modeTag} | ${r.meta.filename} (${(r.meta.fileType || "").toUpperCase()}, ${r.meta.pageCount || 1} page(s))${r.meta.usedOcr ? " | OCR" : ""}`;

    const warnHtml = (r.meta.warnings || []).map(w => `<div class="status-banner">${esc(w)}</div>`).join("");
    $("res-warnings").innerHTML = warnHtml;

    const s = r.scores;
    const errCount = r.issues.filter(i => i.severity === "error").length;
    const tiles = [
      { cls: scoreClass(s.overall) + " wide", num: s.overall + "%", lbl: "Overall Score", sub: grade(s.overall) },
      { cls: scoreClass(s.quality), num: s.quality + "%", lbl: "Quality", sub: `${errCount} error(s)` },
      { cls: scoreClass(s.completeness), num: s.completeness + "%", lbl: "Completeness", sub: `${r.info.wordCount} words` },
      { cls: scoreClass(s.ats), num: s.ats + "%", lbl: "ATS Ready", sub: `${s.atsPassed}/${s.atsTotal} passed` },
      r.matchData ? { cls: scoreClass(s.jobMatch), num: s.jobMatch + "%", lbl: "Job Match", sub: "TF-IDF local" } : null,
    ].filter(Boolean);
    $("score-grid").innerHTML = tiles.map(t => `<div class="score-tile ${t.cls}"><div class="score-num">${t.num}</div><div class="score-lbl">${t.lbl}</div><div class="score-sub">${t.sub}</div></div>`).join("");

    const tabs = [
      { id: "priority", label: "Priority" },
      r.matchData ? { id: "match", label: `Match (${r.matchData.matchScore}%)` } : null,
      { id: "issues", label: `Problems (${r.issues.length})` },
      { id: "rewrites", label: "Rewrites" },
      { id: "skills", label: "Skills" },
      { id: "ats", label: "ATS" },
      { id: "strengths", label: "Strengths" },
    ].filter(Boolean);

    $("tabs-bar").innerHTML = tabs.map(t => `<button type="button" class="tab-pill ${t.id === state.activeTab ? "active" : ""}" data-tab="${t.id}">${esc(t.label)}</button>`).join("");
    $("tabs-bar").querySelectorAll(".tab-pill").forEach(btn => {
      btn.addEventListener("click", () => { state.activeTab = btn.dataset.tab; renderResults(); });
    });

    $("tab-panel").innerHTML = renderTabPanel(r, state.activeTab);
    $("raw-preview").textContent = r.text.slice(0, 6000) + (r.text.length > 6000 ? "\n\n...[truncated]" : "");
  }

  function renderChips(items, cls, emptyMsg) {
    if (!items || !items.length) return `<p class="muted" style="margin:4px 0;">${esc(emptyMsg)}</p>`;
    return `<div class="chip-wrap">${items.map(x => `<span class="chip ${cls}">${esc(x)}</span>`).join("")}</div>`;
  }

  function renderTabPanel(r, tab) {
    if (tab === "priority") {
      const p = r.feedback.priorityActions;
      const cards = p.length
        ? p.map((a, idx) => `<div class="issue-card ${a.impact === "HIGH" ? "" : "warning"}"><div class="issue-cat">#${idx + 1} ${a.impact} IMPACT - ${esc(a.title)}</div><div>${esc(a.detail)}</div></div>`).join("")
        : `<div class="card"><div class="ok-tag">No high-priority issues found.</div></div>`;
      const bars = [
        ["Quality", r.scores.quality],
        ["Completeness", r.scores.completeness],
        ["ATS Readiness", r.scores.ats],
        r.matchData ? ["Job Match", r.matchData.matchScore] : null,
      ].filter(Boolean).map(([lbl, val]) => `<div class="bar-row"><div class="bar-head"><span>${lbl}</span><span>${val}%</span></div><div class="bar-track"><div class="bar-fill" style="width:${val}%;background:${barColor(val)};"></div></div></div>`).join("");
      return `<div class="card"><h3 class="card-title">Top Fixes</h3>${cards}</div><div class="card"><h3 class="card-title">Breakdown</h3>${bars}</div>`;
    }
    if (tab === "match" && r.matchData) {
      const m = r.matchData;
      return `<div class="card"><h3 class="card-title">Matched Skills (${m.matchedSkills.length})</h3>${renderChips(m.matchedSkills, "green", "No matches yet.")}</div>`
        + `<div class="card"><h3 class="card-title">Missing JD Skills (${m.missingSkills.length})</h3>${renderChips(m.missingSkills, "red", "All detected skills covered.")}</div>`
        + `<div class="card"><h3 class="card-title">Missing JD Keywords</h3>${renderChips(m.missingKeywords, "amber", "None missing.")}</div>`;
    }
    if (tab === "issues") {
      if (!r.issues.length) return `<div class="card ok-tag">No problems found.</div>`;
      return `<div class="card"><h3 class="card-title">All Problems (${r.issues.length})</h3>`
        + r.issues.map(i => `<div class="issue-card ${i.severity}"><div class="issue-cat">${i.severity.toUpperCase()} - ${esc(i.category)}</div><div>${esc(i.message)}</div>${i.evidence ? `<div class="issue-fix"><em>Found:</em> ${esc(i.evidence)}</div>` : ""}${i.fix ? `<div class="issue-fix"><strong>Fix:</strong> ${esc(i.fix)}</div>` : ""}</div>`).join("")
        + `</div>`;
    }
    if (tab === "rewrites") {
      const rws = r.feedback.bulletRewrites;
      if (!rws.length) return `<div class="card ok-tag">Your bullets already start strong and include numbers.</div>`;
      return `<div class="card"><h3 class="card-title">Bullet Rewrites</h3><p class="muted" style="margin-top:0;">Formula: Action Verb + What You Built + Tool + Result</p>`
        + rws.map(x => `<div class="rewrite-card"><div class="rw-meta">${esc(x.reason)} | Try: ${esc(x.suggestedVerbs)}</div><div><strong>Before:</strong> ${esc(x.original)}</div><div class="rw-after"><strong>Suggested:</strong> ${esc(x.better)}</div></div>`).join("")
        + `</div>`;
    }
    if (tab === "skills") {
      return `<div class="card"><h3 class="card-title">Technical & Domain Skills (${r.info.skills.length})</h3>${renderChips(r.info.skills, "blue", "None detected.")}</div>`
        + `<div class="card"><h3 class="card-title">Soft Skills (${r.info.softSkills.length})</h3>${renderChips(r.info.softSkills, "purple", "None detected.")}</div>`
        + `<div class="card"><h3 class="card-title">Strong Action Verbs (${r.info.strongVerbsFound.length})</h3>${renderChips(r.info.strongVerbsFound, "green", "None detected.")}</div>`;
    }
    if (tab === "ats") {
      const checks = r.feedback.atsChecklist.map(c => `<div class="check-row"><span>${esc(c.label)}</span><span class="${c.ok ? "ok-tag" : "bad-tag"}">${c.ok ? "PASS" : "FIX"}</span></div>`).join("");
      const secs = Object.entries(r.info.sections).map(([k, ok]) => `<div class="check-row"><span>${esc(k)}</span><span class="${ok ? "ok-tag" : "muted"}">${ok ? "Found" : "Missing"}</span></div>`).join("");
      return `<div class="card"><h3 class="card-title">ATS Checklist</h3>${checks}</div><div class="card"><h3 class="card-title">Sections Found</h3>${secs}</div>`;
    }
    return `<div class="card"><h3 class="card-title">Strengths</h3>${r.feedback.positives.map(p => `<div class="check-row"><span>${esc(p)}</span><span class="ok-tag">OK</span></div>`).join("")}</div>`;
  }

  function buildTxtReport(r) {
    const lines = [
      "RESUME CHECKER REPORT",
      "----------------------------------------",
      `File: ${r.meta.filename}`,
      `Mode: ${r.info.isStudent ? "Student / Fresher" : "Experienced"}`,
      `Overall: ${r.scores.overall}% (Quality ${r.scores.quality}%, Completeness ${r.scores.completeness}%, ATS ${r.scores.ats}%)`,
      r.matchData ? `Job Match: ${r.matchData.matchScore}%` : "",
      "",
      "PRIORITY FIXES:",
      ...r.feedback.priorityActions.map((a, i) => `  ${i + 1}. [${a.impact}] ${a.title}: ${a.detail}`),
      "",
      "ALL ISSUES:",
      ...r.issues.map(i => `  [${i.severity.toUpperCase()}] ${i.category}: ${i.message}${i.fix ? " | Fix: " + i.fix : ""}`),
      "",
      "BULLET REWRITES:",
      ...r.feedback.bulletRewrites.flatMap(b => [`  BEFORE: ${b.original}`, `  SUGGESTED: ${b.better}`, ""]),
    ];
    return lines.filter(l => l !== "").join("\n");
  }

  function buildHtmlReport(r) {
    return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Resume Report</title>
<style>body{font-family:system-ui,sans-serif;max-width:760px;margin:24px auto;padding:0 16px;color:#0f172a}h1{color:#4f46e5}li{margin-bottom:8px}</style></head>
<body><h1>Resume Checker Report</h1><p>File: <b>${esc(r.meta.filename)}</b> | Overall: <b>${r.scores.overall}%</b> | Quality: ${r.scores.quality}% | Completeness: ${r.scores.completeness}% | ATS: ${r.scores.ats}%</p>
<h2>Issues (${r.issues.length})</h2><ul>${r.issues.map(i => `<li><b>[${i.severity.toUpperCase()}] ${esc(i.category)}:</b> ${esc(i.message)} ${i.fix ? "<i>Fix: " + esc(i.fix) + "</i>" : ""}</li>`).join("")}</ul>
<h2>Bullet Rewrites</h2><ul>${r.feedback.bulletRewrites.map(b => `<li><b>Before:</b> ${esc(b.original)}<br><b>Suggested:</b> ${esc(b.better)}</li>`).join("")}</ul></body></html>`;
  }

  function exportReport(kind) {
    const r = state.result;
    if (!r) return;
    let filename = "resume_report.txt", mime = "text/plain", content = "";
    if (kind === "txt") content = buildTxtReport(r);
    else if (kind === "html") { filename = "resume_report.html"; mime = "text/html"; content = buildHtmlReport(r); }
    else { filename = "resume_report.json"; mime = "application/json"; content = JSON.stringify(r, null, 2); }

    if (hasNative() && window.AndroidBridge.shareReport) {
      window.AndroidBridge.shareReport(filename, mime, content);
      return;
    }
    const blob = new Blob([content], { type: mime });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  // Fallback browser text extraction for previewing in Chrome/WebView
  function readBrowserFile(file, cb) {
    const ext = (file.name.split(".").pop() || "").toLowerCase();
    const reader = new FileReader();
    reader.onload = () => {
      let text = String(reader.result || "");
      if (ext === "html" || ext === "htm") {
        const doc = new DOMParser().parseFromString(text, "text/html");
        doc.querySelectorAll("script,style").forEach(n => n.remove());
        text = doc.body ? doc.body.innerText : text;
      } else if (ext === "rtf") {
        text = text.replace(/\\[a-zA-Z]+-?\d* ?/g, " ").replace(/[{}]/g, "");
      } else if (ext === "json") {
        try { text = JSON.stringify(JSON.parse(text), null, 2); } catch (_) {}
      } else if (["pdf","docx","doc","odt","pptx","png","jpg","jpeg","webp","bmp","tif","tiff"].includes(ext)) {
        cb({ text: "", filename: file.name, fileType: ext, sizeBytes: file.size, error: `Native Android parser handles .${ext} (PDF/DOCX/OCR). On browser preview, try .txt/.md/.html or Load Sample.` });
        return;
      }
      cb({ text, filename: file.name, fileType: ext, sizeBytes: file.size, pageCount: 1, usedOcr: false, hasTables: ext === "csv", hasMultiColumn: false, hasHeaderFooterText: false, warnings: [], error: "" });
    };
    reader.readAsText(file);
  }

  // Callback invoked from Kotlin MainActivity after SAF pick / camera OCR
  window.onNativeFileParsed = function (payloadJson) {
    try {
      const meta = typeof payloadJson === "string" ? JSON.parse(payloadJson) : payloadJson;
      $("scan-loader").classList.add("hidden");
      setParsed(meta);
    } catch (e) {
      $("scan-loader").classList.add("hidden");
      showStatus("Failed to read parsed result: " + e, "error");
    }
  };

  window.onNativeJdParsed = function (payloadJson) {
    try {
      const meta = typeof payloadJson === "string" ? JSON.parse(payloadJson) : payloadJson;
      if (meta && meta.text) {
        $("jd-input").value = meta.text;
        showStatus(`Attached JD: ${meta.filename}`, "info");
      } else if (meta && meta.error) {
        showStatus(meta.error, "error");
      }
    } catch (_) {}
  };

  window.onNativeBusy = function (msg) {
    const el = $("scan-loader");
    el.textContent = msg || "Reading file locally...";
    el.classList.remove("hidden");
  };

  // Wire UI
  document.querySelectorAll(".nav-btn").forEach(b => b.addEventListener("click", () => switchView(b.dataset.view)));
  document.querySelectorAll(".seg-btn").forEach(b => b.addEventListener("click", () => {
    document.querySelectorAll(".seg-btn").forEach(x => x.classList.remove("active"));
    b.classList.add("active");
    state.mode = b.dataset.mode;
    if (state.result) runAnalysis();
  }));

  $("btn-pick-file").addEventListener("click", () => {
    if (hasNative()) window.AndroidBridge.pickResumeFile();
    else $("browser-file-input").click();
  });
  $("btn-scan-camera").addEventListener("click", () => {
    if (hasNative()) window.AndroidBridge.scanFromCamera();
    else showStatus("Camera OCR runs inside the Android APK. Try Load Sample here to preview.", "info");
  });
  $("btn-pick-jd").addEventListener("click", () => {
    if (hasNative()) window.AndroidBridge.pickJdFile();
    else $("browser-jd-input").click();
  });
  $("browser-file-input").addEventListener("change", e => {
    const f = e.target.files[0];
    if (f) readBrowserFile(f, setParsed);
  });
  $("browser-jd-input").addEventListener("change", e => {
    const f = e.target.files[0];
    if (f) readBrowserFile(f, meta => { if (meta.text) $("jd-input").value = meta.text; else showStatus(meta.error, "error"); });
  });
  $("btn-sample").addEventListener("click", () => {
    $("jd-input").value = SAMPLE_JD;
    setParsed({ text: SAMPLE_RESUME, filename: "sample_student_resume.txt", fileType: "txt", sizeBytes: SAMPLE_RESUME.length, pageCount: 1, usedOcr: false, hasTables: false, hasMultiColumn: false, hasHeaderFooterText: false, warnings: [], error: "" });
    runAnalysis();
  });
  $("btn-analyze").addEventListener("click", runAnalysis);
  $("btn-export-txt").addEventListener("click", () => exportReport("txt"));
  $("btn-export-html").addEventListener("click", () => exportReport("html"));
  $("btn-export-json").addEventListener("click", () => exportReport("json"));
})();
