const API = window.location.origin + "/api";

function authHeaders(extra = {}) {
  const k = sessionStorage.getItem("hld_api_key");
  return k ? { ...extra, "X-API-Key": k } : extra;
}
// fetch wrapper: adds X-API-Key and asks for the key once if the server says 401
async function api(path, opts = {}, retried = false) {
  const res = await fetch(API + path, { ...opts, headers: authHeaders(opts.headers || {}) });
  if (res.status === 401 && !retried) {
    const k = prompt("This server requires an API key:");
    if (k) { sessionStorage.setItem("hld_api_key", k); return api(path, opts, true); }
  }
  return res;
}
let conversationId = null;
const sessionId = crypto.randomUUID();

const chatWindow = document.getElementById("chat-window");
const input = document.getElementById("user-input");
const sendBtn = document.getElementById("send-btn");
const agentStatus = document.getElementById("agent-status");
const docStats = document.getElementById("doc-stats");

input.addEventListener("input", () => {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 140) + "px";
});
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
});
sendBtn.addEventListener("click", sendMessage);
document.querySelectorAll(".chip").forEach((b) =>
  b.addEventListener("click", () => { input.value = b.dataset.q; sendMessage(); })
);
document.getElementById("btn-refresh").addEventListener("click", loadStats);

function esc(s) {
  return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}

function estimateHtml(e) {
  const n = (x) => Number(x).toFixed(1);
  const rows = e.items.map((i) => `<tr><td>${esc(i.task)}</td><td>${esc(i.role)}</td><td>${n(i.optimistic)}</td><td>${n(i.likely)}</td><td>${n(i.pessimistic)}</td><td><strong>${n(i.expected)}</strong></td></tr>`).join("");
  const roles = Object.entries(e.by_role).map(([r, d]) => `${esc(r)}: ${n(d)}`).join(" · ");
  return `<div class="estimate"><div class="est-total">Estimated effort: <strong>${n(e.total_expected)} ${esc(e.unit)}</strong> <span>(likely range ${n(e.range_low)}–${n(e.range_high)})</span></div>`
    + `<table><thead><tr><th>Work item</th><th>Role</th><th>Opt</th><th>Likely</th><th>Pess</th><th>Expected</th></tr></thead><tbody>${rows}</tbody>`
    + `<tfoot><tr><td colspan="2">Total</td><td>${n(e.total_optimistic)}</td><td></td><td>${n(e.total_pessimistic)}</td><td><strong>${n(e.total_expected)}</strong></td></tr></tfoot></table>`
    + `<div class="meta">By role: ${roles}</div>`
    + (e.elapsed_weeks != null ? `<div class="meta">With ${e.team_size} people: about ${e.elapsed_weeks} weeks elapsed (assumes even parallel work)</div>` : "")
    + (e.confidence ? `<div class="meta">Confidence: ${esc(e.confidence)}</div>` : "")
    + `<div class="meta">${esc(e.method)}. Indicative only: validate with the delivery team.</div></div>`;
}

function addMessage(text, isUser=false, sources=[], localHits=[], latency=null, estimate=null) {
  const div = document.createElement("div");
  div.className = `message ${isUser ? "user" : "bot"}`;
  const avatar = document.createElement("div");
  avatar.className = "avatar";
  avatar.textContent = isUser ? "👤" : "🤖";
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  let html = esc(text).replace(/\*\*(.+?)\*\*/g,"<strong>$1</strong>").replace(/\n/g,"<br>");
  bubble.innerHTML = `<p>${html}</p>`;
  if (estimate) bubble.innerHTML += estimateHtml(estimate);
  if (sources?.length) {
    bubble.innerHTML += `<div class="meta"><strong>Sources:</strong> ${sources.map(esc).join(", ")}</div>`;
  }
  if (localHits?.length) {
    const names = localHits.map(h => h.filename || h.chunk_id).slice(0,5);
    bubble.innerHTML += `<div class="local-hits">Local hybrid hits: ${names.map(esc).join(", ")}</div>`;
  }
  if (latency != null && !isUser) {
    bubble.innerHTML += `<div class="meta">Latency: ${latency} ms</div>`;
  }
  div.appendChild(avatar); div.appendChild(bubble);
  chatWindow.appendChild(div);
  chatWindow.scrollTop = chatWindow.scrollHeight;
}

function showTyping() {
  const d = document.createElement("div");
  d.className = "message bot typing"; d.id = "typing";
  d.innerHTML = `<div class="avatar">🤖</div><div class="bubble">Searching local registry + M365 agent…</div>`;
  chatWindow.appendChild(d);
  chatWindow.scrollTop = chatWindow.scrollHeight;
}
function hideTyping() { document.getElementById("typing")?.remove(); }

async function sendMessage() {
  const text = input.value.trim();
  if (!text) return;
  input.value = ""; input.style.height = "auto";
  sendBtn.disabled = true;
  addMessage(text, true);
  showTyping();
  try {
    const res = await api("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: text,
        session_id: sessionId,
        conversation_id: conversationId,
        user_id: "web-user",
        include_local_context: true,
        mode: document.getElementById("est-toggle").checked ? "estimate" : "auto",
        team_size: parseInt(document.getElementById("est-team").value) || null,
      }),
    });
    const data = await res.json();
    hideTyping();
    if (data.conversation_id) conversationId = data.conversation_id;
    addMessage(data.answer || "No response", false, data.sources || [], data.local_hits || [], data.latency_ms, data.estimate || null);
  } catch (e) {
    hideTyping();
    addMessage("Backend unreachable. Is the server running?", false);
    console.error(e);
  }
  sendBtn.disabled = false;
  input.focus();
}

async function loadHealth() {
  try {
    const r = await fetch(`${API}/health`);
    const d = await r.json();
    if (d.agent_configured) {
      agentStatus.textContent = "● Agent Connected";
      agentStatus.className = "status-badge ok";
    } else {
      agentStatus.textContent = "● Agent Not Configured";
      agentStatus.className = "status-badge err";
    }
  } catch {
    agentStatus.textContent = "● Backend Offline";
    agentStatus.className = "status-badge err";
  }
}

async function loadStats() {
  try {
    const r = await api("/stats");
    const d = await r.json();
    docStats.innerHTML = `
      <div><strong>${d.documents}</strong> documents</div>
      <div><strong>${d.chunks}</strong> chunks</div>
      <div><strong>${d.queries}</strong> queries</div>
      <div style="margin-top:6px;font-size:0.8rem">Systems: ${(d.systems||[]).slice(0,4).join(", ") || "—"}</div>
    `;
  } catch { docStats.textContent = "Unable to load stats"; }
}

async function loadDocs() {
  const list = document.getElementById("doc-list");
  try {
    const r = await api("/documents?limit=30");
    const d = await r.json();
    if (!d.items.length) { list.textContent = "No documents yet. Upload an HLD above."; return; }
    list.innerHTML = "";
    d.items.forEach((doc) => {
      const row = document.createElement("div");
      row.className = "doc-row";
      row.innerHTML = `<div><strong>${esc(doc.filename)}</strong><br><small>${esc(doc.version ? "v" + doc.version : "no version")} · ${esc(doc.system || "no system")} · ${doc.chunk_count} sections</small></div>`;
      const del = document.createElement("button");
      del.textContent = "✕"; del.title = "Delete";
      del.onclick = async () => {
        if (!confirm(`Delete ${doc.filename}?`)) return;
        await api(`/documents/${doc.doc_id}`, { method: "DELETE" });
        loadDocs(); loadStats();
      };
      row.appendChild(del); list.appendChild(row);
    });
  } catch { list.textContent = "Unable to load documents"; }
}

async function uploadDoc() {
  const f = document.getElementById("up-file").files[0];
  const st = document.getElementById("up-status");
  if (!f) { st.textContent = "Choose a file first."; return; }
  const q = new URLSearchParams();
  for (const k of ["version", "system", "component"]) {
    const v = document.getElementById("up-" + k).value.trim();
    if (v) q.set(k, v);
  }
  const fd = new FormData(); fd.append("file", f);
  st.textContent = "Uploading and indexing…";
  document.getElementById("btn-upload").disabled = true;
  try {
    const r = await api("/documents/upload?" + q.toString(), { method: "POST", body: fd });
    const d = await r.json();
    if (!r.ok) st.textContent = "✖ " + (d.detail || "Upload failed");
    else if (d.duplicate) st.textContent = "Already indexed: " + d.filename;
    else st.textContent = `✔ ${d.filename}: ${d.chunk_count} sections indexed` + (d.warning ? ` (${d.warning})` : "");
    document.getElementById("up-file").value = "";
    loadDocs(); loadStats();
  } catch { st.textContent = "✖ Backend unreachable"; }
  document.getElementById("btn-upload").disabled = false;
}
document.getElementById("btn-upload").addEventListener("click", uploadDoc);

loadHealth();
loadStats();
loadDocs();
input.focus();