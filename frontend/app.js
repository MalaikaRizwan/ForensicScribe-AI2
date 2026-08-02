// ---------- Toast notifications ----------
function toast(msg, type = "info") {
  const colors = { info: "bg-navy-700 border-cyan-400/30", error: "bg-red-900/80 border-red-500/40",
                    success: "bg-emerald-900/80 border-emerald-500/40" };
  const el = document.createElement("div");
  el.className = `glass ${colors[type]} border px-4 py-3 rounded-lg shadow-lg text-sm max-w-sm animate-[fadeIn_0.2s]`;
  el.textContent = msg;
  document.getElementById("toast-container").appendChild(el);
  setTimeout(() => el.remove(), 4500);
}

// ---------- Simple hash router ----------
const routes = {};
function route(pattern, handler) { routes[pattern] = handler; }

function matchRoute(hash) {
  for (const pattern in routes) {
    const paramNames = [];
    const regexStr = pattern.replace(/:([^/]+)/g, (_, name) => { paramNames.push(name); return "([^/]+)"; });
    const match = hash.match(new RegExp(`^${regexStr}$`));
    if (match) {
      const params = {};
      paramNames.forEach((name, i) => (params[name] = match[i + 1]));
      return { handler: routes[pattern], params };
    }
  }
  return null;
}

async function render() {
  const hash = window.location.hash.slice(1) || "/";
  const app = document.getElementById("app");

  const publicRoutes = ["/login", "/register"];
  if (!Api.isLoggedIn() && !publicRoutes.includes(hash)) {
    window.location.hash = "#/login";
    return;
  }

  const matched = matchRoute(hash);
  if (!matched) {
    app.innerHTML = `<div class="p-10 text-center text-slate-400">Page not found.</div>`;
    return;
  }
  try {
    await matched.handler(app, matched.params);
  } catch (e) {
    console.error(e);
    toast(e.message || "Something went wrong", "error");
  }
}
window.addEventListener("hashchange", render);
window.addEventListener("DOMContentLoaded", render);

// ---------- Shell (nav + layout) ----------
function shell(contentHtml, activeKey = "") {
  const nav = [
    { key: "dashboard", label: "Dashboard", href: "#/", icon: "📊" },
    { key: "cases", label: "Cases", href: "#/cases", icon: "🗂️" },
    { key: "audit", label: "Audit Trail", href: "#/audit", icon: "🔒" },
    { key: "system", label: "System Readiness", href: "#/system", icon: "⚙️" },
  ];
  const username = localStorage.getItem("fs_username") || "";
  const role = localStorage.getItem("fs_role") || "";

  return `
  <div class="flex min-h-screen">
    <aside class="w-60 bg-navy-900 border-r border-white/5 flex flex-col shrink-0">
      <div class="px-5 py-6 border-b border-white/5">
        <div class="text-cyan-400 font-bold text-lg tracking-tight">ForensicScribe <span class="text-white">AI</span></div>
        <div class="text-xs text-slate-500 mt-0.5">NCCIA Digital Forensics</div>
      </div>
      <nav class="flex-1 px-3 py-4 space-y-1">
        ${nav.map(n => `
          <a href="${n.href}" class="flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition
            ${activeKey === n.key ? "bg-navy-700 text-cyan-400" : "text-slate-400 hover:bg-navy-800 hover:text-slate-200"}">
            <span>${n.icon}</span>${n.label}
          </a>`).join("")}
      </nav>
      <div class="px-5 py-4 border-t border-white/5 text-xs">
        <div class="text-slate-300 font-medium">${username}</div>
        <div class="text-slate-500 uppercase tracking-wide">${role}</div>
        <button onclick="doLogout()" class="mt-2 text-cyan-400 hover:text-cyan-300">Sign out</button>
      </div>
    </aside>
    <main class="flex-1 overflow-y-auto max-h-screen">${contentHtml}</main>
  </div>`;
}

function doLogout() {
  Api.logout();
  window.location.hash = "#/login";
}

// ---------- Login ----------
route("/login", async (app) => {
  app.innerHTML = `
  <div class="min-h-screen flex items-center justify-center bg-navy-950 relative overflow-hidden">
    <div class="absolute inset-0 opacity-20" style="background: radial-gradient(circle at 30% 20%, #22337f, transparent 60%), radial-gradient(circle at 80% 80%, #0e3a45, transparent 50%);"></div>
    <div class="glass relative z-10 w-full max-w-sm p-8 rounded-2xl">
      <div class="text-center mb-6">
        <div class="text-cyan-400 font-bold text-2xl">ForensicScribe <span class="text-white">AI</span></div>
        <div class="text-xs text-slate-500 mt-1">NCCIA Digital Forensics · Audio Intelligence</div>
      </div>
      <div id="login-error" class="hidden text-red-400 text-sm mb-3"></div>
      <form id="login-form" class="space-y-3">
        <input name="username" placeholder="Username" required
          class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:border-cyan-400/50" />
        <input name="password" type="password" placeholder="Password" required
          class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:border-cyan-400/50" />
        <button type="submit"
          class="w-full bg-cyan-500 hover:bg-cyan-400 text-navy-950 font-semibold rounded-lg py-2.5 text-sm transition">
          Sign in
        </button>
      </form>
      <div class="text-center text-xs text-slate-500 mt-4">
        No account? <a href="#/register" class="text-cyan-400 hover:underline">Register</a>
      </div>
    </div>
  </div>`;

  document.getElementById("login-form").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await Api.login(fd.get("username"), fd.get("password"));
      localStorage.setItem("fs_token", res.access_token);
      localStorage.setItem("fs_role", res.role);
      localStorage.setItem("fs_username", fd.get("username"));
      window.location.hash = "#/";
    } catch (err) {
      const el = document.getElementById("login-error");
      el.textContent = err.message;
      el.classList.remove("hidden");
    }
  };
});

route("/register", async (app) => {
  app.innerHTML = `
  <div class="min-h-screen flex items-center justify-center bg-navy-950">
    <div class="glass w-full max-w-sm p-8 rounded-2xl">
      <div class="text-center mb-6">
        <div class="text-cyan-400 font-bold text-2xl">Create Account</div>
      </div>
      <div id="reg-error" class="hidden text-red-400 text-sm mb-3"></div>
      <form id="reg-form" class="space-y-3">
        <input name="full_name" placeholder="Full name" class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2.5 text-sm" />
        <input name="username" placeholder="Username" required class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2.5 text-sm" />
        <input name="password" type="password" placeholder="Password" required class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2.5 text-sm" />
        <select name="role" class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2.5 text-sm">
          <option value="examiner">Examiner</option>
          <option value="administrator">Administrator</option>
          <option value="reviewer">Reviewer</option>
          <option value="viewer">Read-only Viewer</option>
        </select>
        <button type="submit" class="w-full bg-cyan-500 hover:bg-cyan-400 text-navy-950 font-semibold rounded-lg py-2.5 text-sm">
          Register & sign in
        </button>
      </form>
      <div class="text-center text-xs text-slate-500 mt-4">
        <a href="#/login" class="text-cyan-400 hover:underline">Back to login</a>
      </div>
    </div>
  </div>`;

  document.getElementById("reg-form").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await Api.register({
        username: fd.get("username"), password: fd.get("password"),
        role: fd.get("role"), full_name: fd.get("full_name"),
      });
      localStorage.setItem("fs_token", res.access_token);
      localStorage.setItem("fs_role", res.role);
      localStorage.setItem("fs_username", fd.get("username"));
      window.location.hash = "#/";
    } catch (err) {
      const el = document.getElementById("reg-error");
      el.textContent = err.message;
      el.classList.remove("hidden");
    }
  };
});

// ---------- Dashboard ----------
route("/", async (app) => {
  app.innerHTML = shell(`<div class="p-8"><div class="skeleton h-40 rounded-xl"></div></div>`, "dashboard");
  const cases = await Api.listCases();
  const recentCases = cases.slice(0, 6);

  const content = `
    <div class="p-8">
      <h1 class="text-2xl font-semibold text-white mb-1">Dashboard</h1>
      <p class="text-slate-500 text-sm mb-6">Overview of cases and investigative activity</p>

      <div class="grid grid-cols-4 gap-4 mb-8">
        ${statCard("Total Cases", cases.length, "🗂️")}
        ${statCard("Open Cases", cases.filter(c => c.status === "open").length, "📂")}
        ${statCard("Archived", cases.filter(c => c.status === "archived").length, "📦")}
        ${statCard("This Session", "Live", "🟢")}
      </div>

      <div class="glass rounded-xl p-5">
        <div class="flex items-center justify-between mb-4">
          <h2 class="font-semibold text-white">Recent Cases</h2>
          <a href="#/cases" class="text-cyan-400 text-sm hover:underline">View all →</a>
        </div>
        ${recentCases.length === 0 ? emptyState("No cases yet", "Create your first case to get started.", "#/cases")
          : `<div class="space-y-2">${recentCases.map(c => caseRow(c)).join("")}</div>`}
      </div>
    </div>`;
  app.innerHTML = shell(content, "dashboard");
});

function statCard(label, value, icon) {
  return `<div class="glass rounded-xl p-4">
    <div class="text-2xl mb-2">${icon}</div>
    <div class="text-2xl font-bold text-white">${value}</div>
    <div class="text-xs text-slate-500 mt-1">${label}</div>
  </div>`;
}

function emptyState(title, subtitle, ctaHref) {
  return `<div class="text-center py-10">
    <div class="text-3xl mb-2">🗂️</div>
    <div class="text-slate-300 font-medium">${title}</div>
    <div class="text-slate-500 text-sm mt-1 mb-4">${subtitle}</div>
    <a href="${ctaHref}" class="inline-block bg-cyan-500 hover:bg-cyan-400 text-navy-950 font-semibold rounded-lg px-4 py-2 text-sm">
      + New Case
    </a>
  </div>`;
}

function caseRow(c) {
  const statusColor = { open: "text-emerald-400", archived: "text-slate-500", closed: "text-amber-400" }[c.status] || "text-slate-400";
  return `<a href="#/cases/${c.id}" class="flex items-center justify-between px-4 py-3 rounded-lg hover:bg-navy-800 transition group">
    <div>
      <div class="text-slate-200 font-medium group-hover:text-cyan-400">${escapeHtml(c.title)}</div>
      <div class="text-xs text-slate-500">${c.fir_number || "No FIR number"} · ${c.examiner || "Unassigned"}</div>
    </div>
    <span class="text-xs font-medium uppercase ${statusColor}">${c.status}</span>
  </a>`;
}

function escapeHtml(str) {
  if (!str) return "";
  const d = document.createElement("div");
  d.textContent = str;
  return d.innerHTML;
}

// ---------- Cases list ----------
route("/cases", async (app) => {
  app.innerHTML = shell(`<div class="p-8"><div class="skeleton h-64 rounded-xl"></div></div>`, "cases");
  const cases = await Api.listCases();

  const content = `
    <div class="p-8">
      <div class="flex items-center justify-between mb-6">
        <div>
          <h1 class="text-2xl font-semibold text-white">Cases</h1>
          <p class="text-slate-500 text-sm">${cases.length} case(s)</p>
        </div>
        <button onclick="openNewCaseModal()" class="bg-cyan-500 hover:bg-cyan-400 text-navy-950 font-semibold rounded-lg px-4 py-2.5 text-sm">
          + New Case
        </button>
      </div>
      <div class="glass rounded-xl divide-y divide-white/5">
        ${cases.length === 0 ? emptyState("No cases yet", "Create your first case to get started.", "#/cases")
          : cases.map(c => `<div class="px-2">${caseRow(c)}</div>`).join("")}
      </div>
    </div>
    <div id="modal-root"></div>`;
  app.innerHTML = shell(content, "cases");
});

function openNewCaseModal() {
  const root = document.getElementById("modal-root");
  root.innerHTML = `
  <div class="fixed inset-0 bg-black/60 flex items-center justify-center z-40" onclick="if(event.target===this) this.remove()">
    <div class="glass rounded-xl p-6 w-full max-w-md">
      <h3 class="text-lg font-semibold text-white mb-4">New Case</h3>
      <form id="new-case-form" class="space-y-3">
        <input name="title" placeholder="Case title *" required class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2 text-sm" />
        <input name="fir_number" placeholder="FIR number" class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2 text-sm" />
        <input name="investigating_officer" placeholder="Investigating officer" class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2 text-sm" />
        <input name="examiner" placeholder="Examiner" class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2 text-sm" />
        <textarea name="description" placeholder="Description" rows="3" class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2 text-sm"></textarea>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" onclick="document.getElementById('modal-root').innerHTML=''" class="px-4 py-2 text-sm text-slate-400 hover:text-slate-200">Cancel</button>
          <button type="submit" class="px-4 py-2 text-sm bg-cyan-500 hover:bg-cyan-400 text-navy-950 font-semibold rounded-lg">Create</button>
        </div>
      </form>
    </div>
  </div>`;
  document.getElementById("new-case-form").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = Object.fromEntries(fd.entries());
    try {
      const c = await Api.createCase(payload);
      toast("Case created", "success");
      window.location.hash = `#/cases/${c.id}`;
    } catch (err) {
      toast(err.message, "error");
    }
  };
}

// ---------- Case detail (evidence list + upload) ----------
route("/cases/:id", async (app, { id }) => {
  app.innerHTML = shell(`<div class="p-8"><div class="skeleton h-64 rounded-xl"></div></div>`, "cases");
  const c = await Api.getCase(id);

  const content = `
    <div class="p-8 max-w-4xl">
      <a href="#/cases" class="text-cyan-400 text-sm hover:underline">← All cases</a>
      <div class="flex items-center justify-between mt-2 mb-6">
        <div>
          <h1 class="text-2xl font-semibold text-white">${escapeHtml(c.title)}</h1>
          <p class="text-slate-500 text-sm">${c.fir_number || "No FIR number"} · ${c.investigating_officer || "—"} · Examiner: ${c.examiner || "—"}</p>
        </div>
      </div>

      <div class="glass rounded-xl p-5 mb-6">
        <h2 class="font-semibold text-white mb-3">Upload Evidence</h2>
        <div id="upload-zone" class="border-2 border-dashed border-white/10 rounded-lg p-8 text-center cursor-pointer hover:border-cyan-400/40 transition">
          <input type="file" id="file-input" class="hidden" accept=".wav,.mp3,.m4a,.aac,.flac,.ogg,.mp4,.mov,.mkv,.webm" />
          <div class="text-3xl mb-2">📁</div>
          <div class="text-slate-300 text-sm">Click or drag audio/video file here</div>
          <div class="text-slate-500 text-xs mt-1">WAV, MP3, M4A, MP4, MOV, MKV, and more</div>
        </div>
        <div id="upload-progress" class="hidden mt-3">
          <div class="h-2 bg-navy-800 rounded-full overflow-hidden">
            <div id="upload-bar" class="h-full bg-cyan-400 transition-all" style="width:0%"></div>
          </div>
        </div>
      </div>

      <div class="glass rounded-xl p-5">
        <h2 class="font-semibold text-white mb-3">Evidence Items</h2>
        <div id="evidence-list" class="text-slate-500 text-sm">Loading…</div>
      </div>
    </div>
    <div id="modal-root"></div>`;
  app.innerHTML = shell(content, "cases");

  document.getElementById("upload-zone").onclick = () => document.getElementById("file-input").click();
  document.getElementById("file-input").onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const progressWrap = document.getElementById("upload-progress");
    const bar = document.getElementById("upload-bar");
    progressWrap.classList.remove("hidden");
    try {
      const result = await Api.uploadEvidence(id, file, (pct) => (bar.style.width = pct + "%"));
      toast(`Uploaded. SHA-256: ${result.sha256_original.slice(0, 16)}…`, "success");
      renderEvidenceList(id);
    } catch (err) {
      toast(err.message, "error");
    } finally {
      progressWrap.classList.add("hidden");
    }
  };

  await renderEvidenceList(id);
});

// Evidence list is tracked client-side per-case in localStorage for this local demo
// (Phase 1's API scope covers single-evidence GET; add a "list by case" endpoint
// server-side for a shared multi-examiner deployment).
async function renderEvidenceList(caseId) {
  const container = document.getElementById("evidence-list");
  if (!container) return;
  const key = `fs_evidence_${caseId}`;
  const ids = JSON.parse(localStorage.getItem(key) || "[]");
  if (ids.length === 0) {
    container.innerHTML = `<div class="text-slate-500 text-sm py-6 text-center">No evidence uploaded yet.</div>`;
    return;
  }
  const items = await Promise.all(ids.map((eid) => Api.getEvidence(eid).catch(() => null)));
  container.innerHTML = items.filter(Boolean).map(ev => `
    <a href="#/evidence/${ev.id}" class="flex items-center justify-between px-4 py-3 rounded-lg hover:bg-navy-800 transition group">
      <div>
        <div class="text-slate-200 font-medium group-hover:text-cyan-400">${escapeHtml(ev.original_filename)}</div>
        <div class="text-xs text-slate-500 font-mono">${ev.sha256_original.slice(0, 24)}…</div>
      </div>
      <span class="text-xs font-medium uppercase ${statusBadgeColor(ev.processing_status)}">${ev.processing_status}</span>
    </a>`).join("");
}

function statusBadgeColor(status) {
  return { completed: "text-emerald-400", failed: "text-red-400", queued: "text-amber-400",
           processing: "text-cyan-400", uploaded: "text-slate-400" }[status] || "text-slate-400";
}

// Remember uploaded evidence ids per case (see note above)
const _origUpload = Api.uploadEvidence;
Api.uploadEvidence = async (caseId, file, onProgress) => {
  const result = await _origUpload(caseId, file, onProgress);
  const key = `fs_evidence_${caseId}`;
  const ids = JSON.parse(localStorage.getItem(key) || "[]");
  ids.push(result.id);
  localStorage.setItem(key, JSON.stringify(ids));
  return result;
};

// ---------- Evidence / processing / transcript workspace ----------
route("/evidence/:id", async (app, { id }) => {
  app.innerHTML = shell(`<div class="p-8"><div class="skeleton h-96 rounded-xl"></div></div>`, "cases");
  const ev = await Api.getEvidence(id);

  if (ev.processing_status === "uploaded" || ev.processing_status === "failed") {
    renderProcessingSetup(app, ev);
  } else if (ev.processing_status === "completed") {
    renderTranscriptWorkspace(app, ev);
  } else {
    renderProcessingProgress(app, ev);
  }
});

function evidenceHeader(ev) {
  return `
    <a href="#/cases/${ev.case_id}" class="text-cyan-400 text-sm hover:underline">← Back to case</a>
    <div class="flex items-center justify-between mt-2 mb-6">
      <div>
        <h1 class="text-xl font-semibold text-white">${escapeHtml(ev.original_filename)}</h1>
        <div class="text-xs text-slate-500 font-mono mt-1">SHA-256: ${ev.sha256_original}</div>
      </div>
      <button onclick="checkIntegrity('${ev.id}')" class="text-xs bg-navy-800 hover:bg-navy-700 border border-white/10 rounded-lg px-3 py-2">
        🛡️ Verify Integrity
      </button>
    </div>`;
}

async function checkIntegrity(evidenceId) {
  try {
    const res = await Api.verifyIntegrity(evidenceId);
    toast(res.matches ? "Integrity verified — hash matches ✓" : "⚠️ INTEGRITY MISMATCH DETECTED", res.matches ? "success" : "error");
  } catch (err) {
    toast(err.message, "error");
  }
}

function renderProcessingSetup(app, ev) {
  const content = `
    <div class="p-8 max-w-2xl">
      ${evidenceHeader(ev)}
      ${ev.processing_status === "failed" ? `<div class="glass border border-red-500/30 rounded-xl p-4 mb-4 text-sm text-red-300">Previous processing attempt failed. Adjust settings if needed and try again.</div>` : ""}
      <div class="glass rounded-xl p-6">
        <h2 class="font-semibold text-white mb-4">Processing Settings</h2>
        <form id="proc-form" class="space-y-4">
          <div>
            <label class="text-sm text-slate-300 block mb-1">Language</label>
            <select name="language" class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2 text-sm">
              <option value="auto">Auto-detect</option>
              <option value="en">English</option>
              <option value="ur">Urdu</option>
            </select>
            <p class="text-xs text-slate-500 mt-1">Auto-detect works well for single-language recordings; force a language if it's mixed/code-switched and misdetecting.</p>
          </div>
          <div>
            <label class="text-sm text-slate-300 block mb-1">Model size</label>
            <select name="model_size" class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2 text-sm">
              <option value="large-v3">Large v3 (most accurate, slower)</option>
              <option value="medium">Medium (balanced)</option>
              <option value="small">Small (fastest, less accurate)</option>
            </select>
          </div>
          <div>
            <label class="text-sm text-slate-300 block mb-1">Device</label>
            <select name="device" class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2 text-sm">
              <option value="auto">Auto-detect (use GPU if available)</option>
              <option value="cpu">CPU only</option>
            </select>
          </div>
          <div>
            <label class="text-sm text-slate-300 block mb-1">Number of speakers</label>
            <input name="num_speakers" type="number" min="1" placeholder="Leave blank to auto-detect"
              class="w-full bg-navy-800 border border-white/10 rounded-lg px-3 py-2 text-sm" />
          </div>
          <button type="submit" class="w-full bg-cyan-500 hover:bg-cyan-400 text-navy-950 font-semibold rounded-lg py-2.5 text-sm">
            Start Processing
          </button>
        </form>
      </div>
    </div>`;
  app.innerHTML = shell(content, "cases");

  document.getElementById("proc-form").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const settings = {
      language: fd.get("language"), model_size: fd.get("model_size"), device: fd.get("device"),
      num_speakers: fd.get("num_speakers") ? parseInt(fd.get("num_speakers")) : null,
    };
    try {
      await Api.startProcessing(ev.id, settings);
      toast("Processing started", "success");
      window.location.hash = `#/evidence/${ev.id}`;
      setTimeout(render, 100);
    } catch (err) {
      toast(err.message, "error");
    }
  };
}

const STAGE_LABELS = {
  queued: "Queued", inspecting_media: "Inspecting media", extracting_audio: "Extracting audio",
  hashing: "Calculating hash", transcribing: "Transcribing speech", diarizing: "Separating speakers",
  aligning: "Aligning transcript", saving_results: "Saving results", completed: "Completed",
};

function renderProcessingProgress(app, ev) {
  const content = `
    <div class="p-8 max-w-2xl">
      ${evidenceHeader(ev)}
      <div class="glass rounded-xl p-8 text-center">
        <div class="text-4xl mb-4 pulse-soft">⚙️</div>
        <div id="stage-label" class="text-slate-200 font-medium">Checking status…</div>
        <div class="w-full bg-navy-800 rounded-full h-2 mt-4 overflow-hidden">
          <div class="bg-cyan-400 h-full pulse-soft" style="width: 60%"></div>
        </div>
        <div id="error-box" class="hidden mt-4 text-sm text-red-300 text-left glass border border-red-500/30 rounded-lg p-3"></div>
        <button id="retry-btn" class="hidden mt-4 bg-navy-800 hover:bg-navy-700 border border-white/10 rounded-lg px-4 py-2 text-sm">
          Retry
        </button>
      </div>
    </div>`;
  app.innerHTML = shell(content, "cases");
  pollJob(ev);
}

async function pollJob(ev) {
  const jobId = sessionStorage.getItem(`fs_job_${ev.id}`);
  const label = document.getElementById("stage-label");
  const poll = async () => {
    try {
      let status;
      if (jobId) {
        status = await Api.jobStatus(jobId);
        if (label) label.textContent = STAGE_LABELS[status.progress_stage] || status.status;
        if (status.status === "completed") {
          window.location.hash = `#/evidence/${ev.id}`;
          setTimeout(render, 200);
          return;
        }
        if (status.status === "failed") {
          const box = document.getElementById("error-box");
          const retryBtn = document.getElementById("retry-btn");
          if (box) { box.textContent = status.error_message || "Processing failed."; box.classList.remove("hidden"); }
          if (retryBtn) {
            retryBtn.classList.remove("hidden");
            retryBtn.onclick = async () => { await Api.retryJob(jobId); pollJob(ev); };
          }
          return;
        }
      } else {
        const fresh = await Api.getEvidence(ev.id);
        if (fresh.processing_status === "completed") { window.location.hash = `#/evidence/${ev.id}`; setTimeout(render, 200); return; }
        if (fresh.processing_status === "failed") { if (label) label.textContent = "Processing failed. Go back and retry."; return; }
      }
      setTimeout(poll, 2500);
    } catch (e) {
      setTimeout(poll, 4000);
    }
  };
  poll();
}

const _origStart = Api.startProcessing;
Api.startProcessing = async (evidenceId, settings) => {
  const res = await _origStart(evidenceId, settings);
  sessionStorage.setItem(`fs_job_${evidenceId}`, res.job_id);
  return res;
};

// ---------- Transcript workspace ----------
let wavesurfer = null;
let currentSegments = [];

async function renderTranscriptWorkspace(app, ev) {
  const [segments, speakers] = await Promise.all([Api.getSegments(ev.id), Api.getSpeakers(ev.id)]);
  currentSegments = segments;

  const speakerColors = ["#3fd6e8", "#f5a623", "#a78bfa", "#34d399", "#f472b6", "#60a5fa"];
  const speakerColorMap = {};
  speakers.forEach((s, i) => (speakerColorMap[s.id] = speakerColors[i % speakerColors.length]));

  const content = `
    <div class="p-8">
      ${evidenceHeader(ev)}

      <div class="grid grid-cols-3 gap-4 mb-4">
        ${speakers.map(s => `
          <div class="glass rounded-lg p-3 flex items-center gap-3">
            <span class="w-3 h-3 rounded-full shrink-0" style="background:${speakerColorMap[s.id]}"></span>
            <div class="flex-1 min-w-0">
              <input value="${escapeHtml(s.label)}" data-speaker-id="${s.id}"
                class="speaker-rename-input bg-transparent border-none text-sm text-slate-200 w-full focus:outline-none focus:underline" />
              <div class="text-xs text-slate-500">${s.turn_count} turns · ${s.total_speaking_seconds.toFixed(1)}s</div>
            </div>
          </div>`).join("")}
      </div>

      <div class="glass rounded-xl p-4 mb-4">
        <div id="waveform"></div>
        <div class="flex items-center gap-3 mt-3">
          <button id="play-btn" class="bg-cyan-500 hover:bg-cyan-400 text-navy-950 rounded-full w-9 h-9 flex items-center justify-center">▶</button>
          <select id="speed-select" class="bg-navy-800 border border-white/10 rounded-lg px-2 py-1 text-xs">
            <option value="1">1x</option><option value="1.25">1.25x</option><option value="1.5">1.5x</option><option value="0.75">0.75x</option>
          </select>
          <span id="time-display" class="text-xs text-slate-500 font-mono">00:00 / 00:00</span>
          <div class="flex-1"></div>
          <input id="search-box" placeholder="Search transcript…" class="bg-navy-800 border border-white/10 rounded-lg px-3 py-1.5 text-sm w-56" />
        </div>
      </div>

      <div class="grid grid-cols-3 gap-4">
        <div class="col-span-2 glass rounded-xl p-4 max-h-[60vh] overflow-y-auto" id="segments-container">
          ${segments.map(s => segmentRow(s, speakerColorMap)).join("")}
        </div>
        <div class="glass rounded-xl p-4 space-y-3">
          <h3 class="font-semibold text-white text-sm">Export</h3>
          <div class="grid grid-cols-2 gap-2">
            ${["txt", "json", "docx", "pdf", "srt", "vtt"].map(fmt => `
              <a href="${Api.exportUrl(ev.id, fmt, "ai")}" target="_blank"
                class="text-center text-xs bg-navy-800 hover:bg-navy-700 border border-white/10 rounded-lg py-2 uppercase">
                ${fmt}
              </a>`).join("")}
          </div>
          <p class="text-xs text-slate-500">Exports use the current AI/working version. Verified-only export available once segments are verified.</p>
        </div>
      </div>
    </div>`;
  app.innerHTML = shell(content, "cases");

  wavesurfer = WaveSurfer.create({
    container: "#waveform",
    waveColor: "#22337f",
    progressColor: "#3fd6e8",
    cursorColor: "#3fd6e8",
    height: 64,
  });

  const playBtn = document.getElementById("play-btn");
  const timeDisplay = document.getElementById("time-display");
  const waveformEl = document.getElementById("waveform");
  waveformEl.classList.add("opacity-40");

  // Auth-protected media endpoint -> fetch as a blob and load into WaveSurfer via object URL.
  Api.streamEvidenceBlob(ev.id)
    .then((blob) => {
      const url = URL.createObjectURL(blob);
      wavesurfer.load(url);
    })
    .catch((err) => {
      toast(`Could not load audio for playback: ${err.message}`, "error");
    });

  wavesurfer.on("ready", () => {
    waveformEl.classList.remove("opacity-40");
    timeDisplay.textContent = `00:00 / ${fmtTime(wavesurfer.getDuration())}`;
  });
  wavesurfer.on("play", () => (playBtn.textContent = "⏸"));
  wavesurfer.on("pause", () => (playBtn.textContent = "▶"));
  wavesurfer.on("audioprocess", () => updatePlayhead(wavesurfer.getCurrentTime(), wavesurfer.getDuration()));
  wavesurfer.on("seeking", (currentTime) => updatePlayhead(currentTime, wavesurfer.getDuration()));

  function updatePlayhead(currentTime, duration) {
    timeDisplay.textContent = `${fmtTime(currentTime)} / ${fmtTime(duration || 0)}`;
    document.querySelectorAll(".segment-row").forEach((row) => {
      const start = parseFloat(row.dataset.start);
      const end = parseFloat(row.dataset.end);
      const isActive = currentTime >= start && currentTime < end;
      row.classList.toggle("segment-active", isActive);
      if (isActive) row.scrollIntoView({ block: "nearest", behavior: "smooth" });
    });
  }

  playBtn.onclick = () => wavesurfer.playPause();
  document.getElementById("speed-select").onchange = (e) => wavesurfer.setPlaybackRate(parseFloat(e.target.value));

  // Keyboard shortcuts: space = play/pause, arrows = skip 5s
  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "INPUT" || e.target.isContentEditable) return;
    if (e.code === "Space") { e.preventDefault(); wavesurfer.playPause(); }
    if (e.code === "ArrowRight") wavesurfer.skip(5);
    if (e.code === "ArrowLeft") wavesurfer.skip(-5);
  });

  document.querySelectorAll(".speaker-rename-input").forEach(input => {
    input.onblur = async () => {
      try {
        await Api.renameSpeaker(input.dataset.speakerId, input.value);
        toast("Speaker renamed", "success");
      } catch (err) { toast(err.message, "error"); }
    };
  });

  document.getElementById("search-box").oninput = (e) => {
    const q = e.target.value.toLowerCase();
    document.querySelectorAll(".segment-row").forEach(row => {
      row.style.display = row.dataset.text.includes(q) ? "" : "none";
    });
  };

  wireSegmentActions(ev.id);
}

function segmentRow(s, colorMap) {
  const confClass = s.confidence == null ? "" : s.confidence < 0.35 ? "confidence-critical" : s.confidence < 0.6 ? "confidence-low" : "";
  return `
  <div class="segment-row group px-3 py-2.5 rounded-lg hover:bg-navy-800 transition border-l-3 border-transparent"
       data-segment-id="${s.id}" data-start="${s.start}" data-end="${s.end}" data-text="${escapeHtml(s.text).toLowerCase()}">
    <div class="flex items-center gap-2 text-xs text-slate-500 mb-1">
      <span class="font-mono cursor-pointer hover:text-cyan-400 seek-link">[${fmtTime(s.start)} - ${fmtTime(s.end)}]</span>
      <span class="font-medium" style="color:${colorMap[s.speaker_id] || "#94a3b8"}">${escapeHtml(s.speaker_label || "Unknown")}</span>
      ${s.is_verified ? '<span class="text-emerald-400">✓ verified</span>' : s.is_corrected ? '<span class="text-amber-400">✎ corrected</span>' : ""}
    </div>
    <div class="text-slate-200 text-sm segment-text ${confClass}" contenteditable="false">${escapeHtml(s.text)}</div>
    <div class="flex gap-2 mt-1.5 opacity-0 group-hover:opacity-100">
      <button class="edit-btn text-xs text-slate-500 hover:text-cyan-400">Edit</button>
      <button class="verify-btn text-xs text-slate-500 hover:text-emerald-400">Verify</button>
      <button class="history-btn text-xs text-slate-500 hover:text-slate-300">History</button>
    </div>
  </div>`;
}

function fmtTime(seconds) {
  const total = Math.round(seconds);
  const m = Math.floor(total / 60).toString().padStart(2, "0");
  const s = (total % 60).toString().padStart(2, "0");
  return `${m}:${s}`;
}

function wireSegmentActions() {
  document.querySelectorAll(".seek-link").forEach(el => {
    el.onclick = () => {
      const row = el.closest(".segment-row");
      const start = parseFloat(row.dataset.start);
      if (wavesurfer && wavesurfer.getDuration()) wavesurfer.seekTo(start / wavesurfer.getDuration());
    };
  });

  document.querySelectorAll(".edit-btn").forEach(btn => {
    btn.onclick = async () => {
      const row = btn.closest(".segment-row");
      const textEl = row.querySelector(".segment-text");
      const segId = row.dataset.segmentId;
      if (textEl.contentEditable === "true") {
        const reason = prompt("Reason for this correction (required):");
        if (!reason) return;
        try {
          await Api.correctSegment(segId, textEl.textContent.trim(), reason);
          textEl.contentEditable = "false";
          toast("Segment corrected", "success");
        } catch (err) { toast(err.message, "error"); }
      } else {
        textEl.contentEditable = "true";
        textEl.focus();
      }
    };
  });

  document.querySelectorAll(".verify-btn").forEach(btn => {
    btn.onclick = async () => {
      const row = btn.closest(".segment-row");
      const segId = row.dataset.segmentId;
      const note = prompt("Certification note (optional):") || "";
      try {
        await Api.verifySegment(segId, note);
        toast("Segment verified", "success");
        window.location.reload();
      } catch (err) { toast(err.message, "error"); }
    };
  });

  document.querySelectorAll(".history-btn").forEach(btn => {
    btn.onclick = async () => {
      const row = btn.closest(".segment-row");
      const segId = row.dataset.segmentId;
      try {
        const revisions = await Api.getRevisions(segId);
        showRevisionModal(revisions);
      } catch (err) { toast(err.message, "error"); }
    };
  });
}

function showRevisionModal(revisions) {
  const root = document.body;
  const modal = document.createElement("div");
  modal.className = "fixed inset-0 bg-black/60 flex items-center justify-center z-40";
  modal.onclick = (e) => { if (e.target === modal) modal.remove(); };
  modal.innerHTML = `
    <div class="glass rounded-xl p-6 w-full max-w-lg max-h-[70vh] overflow-y-auto">
      <h3 class="text-lg font-semibold text-white mb-4">Revision History</h3>
      ${revisions.length === 0 ? '<p class="text-slate-500 text-sm">No corrections yet — this is the original AI transcript.</p>' :
        revisions.map(r => `
          <div class="border-l-2 border-cyan-400/30 pl-3 mb-3">
            <div class="text-xs text-slate-500">${new Date(r.created_at).toLocaleString()} · ${escapeHtml(r.editor)}</div>
            <div class="text-sm text-red-300 line-through">${escapeHtml(r.old_text)}</div>
            <div class="text-sm text-emerald-300">${escapeHtml(r.new_text)}</div>
            <div class="text-xs text-slate-500 mt-0.5">Reason: ${escapeHtml(r.reason)}</div>
          </div>`).join("")}
    </div>`;
  root.appendChild(modal);
}

// ---------- Audit trail ----------
route("/audit", async (app) => {
  app.innerHTML = shell(`<div class="p-8"><div class="skeleton h-64 rounded-xl"></div></div>`, "audit");
  const [events, chain] = await Promise.all([Api.auditLog(), Api.verifyChain()]);

  const content = `
    <div class="p-8">
      <div class="flex items-center justify-between mb-6">
        <h1 class="text-2xl font-semibold text-white">Audit Trail</h1>
        <span class="text-sm px-3 py-1.5 rounded-full ${chain.valid ? "bg-emerald-900/50 text-emerald-400" : "bg-red-900/50 text-red-400"}">
          ${chain.valid ? "✓ Chain verified" : "⚠ Chain broken"} (${chain.checked_entries} entries)
        </span>
      </div>
      <p class="text-xs text-slate-500 mb-4">${chain.note}</p>
      <div class="glass rounded-xl divide-y divide-white/5">
        ${events.map(e => `
          <div class="px-4 py-3">
            <div class="flex items-center justify-between">
              <span class="text-sm text-slate-200 font-medium">${e.action_type}</span>
              <span class="text-xs text-slate-500">${new Date(e.timestamp).toLocaleString()}</span>
            </div>
            <div class="text-xs text-slate-500">${e.username} · ${e.entity_type} ${e.entity_id ? `#${e.entity_id.slice(0,8)}` : ""}</div>
            ${e.reason ? `<div class="text-xs text-slate-400 mt-1">${escapeHtml(e.reason)}</div>` : ""}
          </div>`).join("")}
      </div>
    </div>`;
  app.innerHTML = shell(content, "audit");
});

// ---------- System readiness ----------
route("/system", async (app) => {
  app.innerHTML = shell(`<div class="p-8"><div class="skeleton h-64 rounded-xl"></div></div>`, "system");
  const checks = await Api.systemReadiness();

  const rows = [
    ["FFmpeg", checks.ffmpeg],
    ["Database", checks.database],
    ["Storage writable", checks.storage_writable],
    ["Free disk space", `${checks.free_disk_gb} GB`],
    ["CUDA / GPU available", checks.cuda_available],
    ["GPU name", checks.gpu_name || "—"],
    ["faster-whisper installed", checks.faster_whisper_installed],
    ["pyannote.audio installed", checks.pyannote_installed],
    ["HuggingFace token configured", checks.hf_token_configured],
  ];

  const content = `
    <div class="p-8 max-w-xl">
      <h1 class="text-2xl font-semibold text-white mb-6">System Readiness</h1>
      <div class="glass rounded-xl divide-y divide-white/5">
        ${rows.map(([label, val]) => `
          <div class="flex items-center justify-between px-4 py-3">
            <span class="text-sm text-slate-300">${label}</span>
            <span class="text-sm font-medium ${val === true ? "text-emerald-400" : val === false ? "text-red-400" : "text-slate-300"}">
              ${val === true ? "✓ Ready" : val === false ? "✗ Missing" : val}
            </span>
          </div>`).join("")}
      </div>
      ${!checks.pyannote_installed || !checks.hf_token_configured ? `
        <div class="glass border border-amber-500/30 rounded-xl p-4 mt-4 text-sm text-amber-300">
          Speaker diarization isn't fully configured yet. Transcription-only processing will still work.
          See the backend README's "One-time setup" section for HuggingFace token steps.
        </div>` : ""}
    </div>`;
  app.innerHTML = shell(content, "system");
});
