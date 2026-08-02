const Api = (() => {
  function token() {
    return localStorage.getItem("fs_token");
  }

  async function request(path, { method = "GET", body, formData, isBlob } = {}) {
    const headers = {};
    const t = token();
    if (t) headers["Authorization"] = `Bearer ${t}`;
    let payload = undefined;

    if (formData) {
      payload = formData;
    } else if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      payload = JSON.stringify(body);
    }

    const res = await fetch(`${API_BASE}${path}`, { method, headers, body: payload });

    if (res.status === 401) {
      localStorage.removeItem("fs_token");
      window.location.hash = "#/login";
      throw new Error("Session expired, please log in again.");
    }

    if (!res.ok) {
      let detail = res.statusText;
      try {
        const err = await res.json();
        detail = err.detail || JSON.stringify(err);
      } catch (_) {}
      throw new Error(detail);
    }

    if (isBlob) return res.blob();
    if (res.status === 204) return null;
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) return res.json();
    return res.text();
  }

  return {
    login: (username, password) => {
      const form = new URLSearchParams();
      form.append("username", username);
      form.append("password", password);
      return fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: form,
      }).then(async (res) => {
        if (!res.ok) throw new Error("Invalid username or password");
        return res.json();
      });
    },
    register: (payload) => request("/auth/register", { method: "POST", body: payload }),

    listCases: (q) => request(`/cases${q ? `?q=${encodeURIComponent(q)}` : ""}`),
    createCase: (payload) => request("/cases", { method: "POST", body: payload }),
    getCase: (id) => request(`/cases/${id}`),

    uploadEvidence: (caseId, file, onProgress) => {
      const form = new FormData();
      form.append("file", file);
      return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", `${API_BASE}/evidence/${caseId}/upload`);
        xhr.setRequestHeader("Authorization", `Bearer ${token()}`);
        xhr.upload.onprogress = (e) => {
          if (e.lengthComputable && onProgress) onProgress(Math.round((e.loaded / e.total) * 100));
        };
        xhr.onload = () => {
          if (xhr.status >= 200 && xhr.status < 300) resolve(JSON.parse(xhr.responseText));
          else reject(new Error(xhr.responseText || "Upload failed"));
        };
        xhr.onerror = () => reject(new Error("Network error during upload"));
        xhr.send(form);
      });
    },
    getEvidence: (id) => request(`/evidence/${id}`),
    streamEvidenceBlob: (id) => request(`/evidence/${id}/stream`, { isBlob: true }),
    verifyIntegrity: (id) => request(`/evidence/${id}/verify-integrity`, { method: "POST" }),

    startProcessing: (evidenceId, settings) =>
      request(`/processing/${evidenceId}/start`, { method: "POST", body: settings }),
    jobStatus: (jobId) => request(`/processing/${jobId}/status`),
    retryJob: (jobId) => request(`/processing/${jobId}/retry`, { method: "POST" }),

    getSegments: (evidenceId) => request(`/transcript/${evidenceId}/segments`),
    getSpeakers: (evidenceId) => request(`/transcript/${evidenceId}/speakers`),
    renameSpeaker: (speakerId, newLabel) =>
      request(`/transcript/speaker/${speakerId}/rename`, { method: "PATCH", body: { new_label: newLabel } }),
    correctSegment: (segId, newText, reason) =>
      request(`/transcript/segment/${segId}/correct`, { method: "PATCH", body: { new_text: newText, reason } }),
    getRevisions: (segId) => request(`/transcript/segment/${segId}/revisions`),
    verifySegment: (segId, note) =>
      request(`/transcript/segment/${segId}/verify`, { method: "POST", body: { certification_note: note } }),
    reopenSegment: (segId, newText, reason) =>
      request(`/transcript/segment/${segId}/reopen`, { method: "POST", body: { new_text: newText, reason } }),

    exportUrl: (evidenceId, fmt, version) =>
      `${API_BASE}/export/${evidenceId}/${fmt}?version=${version}`,
    exportBlob: (evidenceId, fmt, version) =>
      request(`/export/${evidenceId}/${fmt}?version=${version}`, { isBlob: true }),

    auditLog: (entityId) => request(`/audit${entityId ? `?entity_id=${entityId}` : ""}`),
    verifyChain: () => request("/audit/verify-chain"),

    systemReadiness: () => request("/system/readiness"),

    currentRole: () => localStorage.getItem("fs_role"),
    isLoggedIn: () => !!token(),
    logout: () => {
      localStorage.removeItem("fs_token");
      localStorage.removeItem("fs_role");
      localStorage.removeItem("fs_username");
    },
  };
})();
