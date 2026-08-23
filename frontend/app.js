const API = ""; // same-origin

let state = {
  sessionId: null,
  role: null,
  accountId: null,
  userName: null,
};

// ---------------- Login screen ----------------

const rolePicker = document.getElementById("rolePicker");
const accountField = document.getElementById("accountField");
const accountSelect = document.getElementById("accountSelect");
const userNameInput = document.getElementById("userNameInput");
const loginBtn = document.getElementById("loginBtn");

let selectedRole = "customer";

rolePicker.addEventListener("click", (e) => {
  const btn = e.target.closest(".role-btn");
  if (!btn) return;
  [...rolePicker.children].forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
  selectedRole = btn.dataset.role;
  accountField.style.display = selectedRole === "customer" ? "block" : "none";
});

async function loadAccounts() {
  const res = await fetch(`${API}/api/accounts`);
  const accounts = await res.json();
  accountSelect.innerHTML = accounts
    .map((a) => `<option value="${a.account_id}">${a.account_name} (${a.account_id})</option>`)
    .join("");
}
loadAccounts();

loginBtn.addEventListener("click", async () => {
  loginBtn.disabled = true;
  loginBtn.textContent = "Signing in…";
  try {
    const body = {
      role: selectedRole,
      account_id: selectedRole === "customer" ? accountSelect.value : null,
      user_name: userNameInput.value.trim() || (selectedRole === "customer" ? "Customer" : "Staff"),
    };
    const res = await fetch(`${API}/api/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    state.sessionId = data.session_id;
    state.role = data.role;
    state.accountId = data.account_id;
    state.userName = data.user_name;
    enterApp();
  } catch (err) {
    alert("Login failed: " + err.message);
  } finally {
    loginBtn.disabled = false;
    loginBtn.textContent = "Enter console";
  }
});

// ---------------- App shell ----------------

const loginScreen = document.getElementById("loginScreen");
const app = document.getElementById("app");
const sessionCard = document.getElementById("sessionCard");
const insightsTab = document.getElementById("insightsTab");
const chatSub = document.getElementById("chatSub");
const exampleRow = document.getElementById("exampleRow");

const ROLE_LABEL = { customer: "Customer", support_agent: "Support Agent", manager: "Manager" };

const EXAMPLES = {
  customer: [
    "Can I cancel ORD-1001 without a cancellation fee? Explain why.",
    "My pickup was 3 hours late due to the carrier's fault — do I get a service credit?",
    "Why does my order still show BOOKED after the driver picked it up?",
  ],
  support_agent: [
    "Can Northstar cancel ORD-1001 without a cancellation fee? Explain why.",
    "A LumenWorks pickup is 3 hours late, carrier fault. Should they get a service credit?",
    "Summarize open tickets for ACCT-001 and flag anything breaching SLA.",
  ],
  manager: [
    "Show me tickets that need manager approval for a service credit.",
    "Escalate TKT-505 as a P1 security incident.",
    "What's our exposure on the LumenWorks bulk upload issue?",
  ],
};

function enterApp() {
  loginScreen.style.display = "none";
  app.classList.add("visible");

  sessionCard.innerHTML = `
    <div class="row"><span>Role</span><b>${ROLE_LABEL[state.role]}</b></div>
    ${state.accountId ? `<div class="row"><span>Account</span><b>${state.accountId}</b></div>` : ""}
    <div class="row"><span>User</span><b>${escapeHtml(state.userName)}</b></div>
    <div style="margin-top:8px;"><span class="badge">SESSION ${state.sessionId.slice(0, 8)}</span></div>
  `;

  insightsTab.style.display = state.role === "customer" ? "none" : "flex";
  chatSub.textContent =
    state.role === "customer"
      ? "Ask about your account, orders, policies, or agreement."
      : "Investigate any account: orders, tickets, agreements, and policies.";

  exampleRow.innerHTML = EXAMPLES[state.role]
    .map((q) => `<div class="example-chip">${escapeHtml(q)}</div>`)
    .join("");
  exampleRow.querySelectorAll(".example-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      chatInput.value = chip.textContent;
      sendMessage();
    });
  });

  addAssistantMessage(
    state.role === "customer"
      ? "Hi! I'm ParcelPilot's support assistant. Ask me about your orders, cancellations, service credits, or your agreement."
      : `Hi ${state.userName.split(" ")[0]}, I'm the internal ops assistant. Ask about any account, order, or ticket, and I can prepare escalations, ticket updates, or follow-up tasks (with your confirmation).`
  );
}

document.getElementById("logoutLink").addEventListener("click", () => {
  location.reload();
});

// nav tabs
document.querySelectorAll(".nav-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".nav-tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    document.getElementById(`view-${tab.dataset.view}`).classList.add("active");
    if (tab.dataset.view === "insights") loadInsights();
  });
});

// ---------------- Chat ----------------

const chatScroll = document.getElementById("chatScroll");
const chatInput = document.getElementById("chatInput");
const sendBtn = document.getElementById("sendBtn");

function escapeHtml(str) {
  return String(str).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function addUserMessage(text) {
  const div = document.createElement("div");
  div.className = "msg user";
  div.innerHTML = `<div class="msg-bubble">${escapeHtml(text)}</div>`;
  chatScroll.appendChild(div);
  chatScroll.scrollTop = chatScroll.scrollHeight;
}

function addAssistantMessage(text, steps = []) {
  const div = document.createElement("div");
  div.className = "msg assistant";
  const stripHtml = steps.length ? renderToolStrip(steps) : "";
  div.innerHTML = `${stripHtml}<div class="msg-bubble">${escapeHtml(text)}</div>`;
  chatScroll.appendChild(div);
  wireToolChips(div);
  chatScroll.scrollTop = chatScroll.scrollHeight;
}

const TOOL_ICON = {
  search_documents: "📄",
  query_operational_data: "🗂️",
  calculate: "🧮",
  propose_action: "✋",
  confirm_action: "✅",
};

function renderToolStrip(steps) {
  const chips = steps
    .map((s, i) => {
      const icon = TOOL_ICON[s.tool_name] || "🔧";
      return `<div class="tool-chip ${s.is_error ? "error" : ""}" data-idx="${i}">${icon} ${s.tool_name}</div>`;
    })
    .join("");
  const details = steps
    .map(
      (s, i) => `<div class="tool-detail" data-idx="${i}">
INPUT:  ${JSON.stringify(s.tool_input, null, 2)}

OUTPUT: ${JSON.stringify(s.tool_output, null, 2)}
</div>`
    )
    .join("");
  return `<div class="tool-strip">${chips}</div>${details}`;
}

function wireToolChips(container) {
  container.querySelectorAll(".tool-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const idx = chip.dataset.idx;
      const detail = container.querySelector(`.tool-detail[data-idx="${idx}"]`);
      if (detail) detail.classList.toggle("open");
    });
  });
}

let sending = false;

async function sendMessage() {
  const text = chatInput.value.trim();
  if (!text || sending) return;
  chatInput.value = "";
  addUserMessage(text);

  sending = true;
  sendBtn.disabled = true;
  const typingDiv = document.createElement("div");
  typingDiv.className = "msg assistant typing-indicator";
  typingDiv.textContent = "thinking…";
  chatScroll.appendChild(typingDiv);
  chatScroll.scrollTop = chatScroll.scrollHeight;

  try {
    const res = await fetch(`${API}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: state.sessionId, message: text }),
    });
    typingDiv.remove();
    if (!res.ok) {
      const errText = await res.text();
      addAssistantMessage(`⚠️ Something went wrong: ${errText}`);
      return;
    }
    const data = await res.json();
    addAssistantMessage(data.reply, data.steps);
  } catch (err) {
    typingDiv.remove();
    addAssistantMessage(`⚠️ Network error: ${err.message}`);
  } finally {
    sending = false;
    sendBtn.disabled = false;
  }
}

sendBtn.addEventListener("click", sendMessage);
chatInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});

// ---------------- Insights ----------------

const insightsScroll = document.getElementById("insightsScroll");

async function loadInsights() {
  insightsScroll.innerHTML = `<div class="empty-state">Loading…</div>`;
  try {
    const res = await fetch(`${API}/api/insights`);
    const data = await res.json();
    renderInsights(data);
  } catch (err) {
    insightsScroll.innerHTML = `<div class="empty-state">Failed to load insights: ${escapeHtml(err.message)}</div>`;
  }
}

function renderInsights(data) {
  const kpis = `
    <div class="kpi-row">
      <div class="kpi-card breach"><div class="kpi-value">${data.breached_count}</div><div class="kpi-label">SLA breached</div></div>
      <div class="kpi-card risk"><div class="kpi-value">${data.at_risk_count}</div><div class="kpi-label">At risk</div></div>
      <div class="kpi-card recurring"><div class="kpi-value">${data.recurring_count}</div><div class="kpi-label">Recurring issue</div></div>
      <div class="kpi-card cross"><div class="kpi-value">${data.cross_customer_count}</div><div class="kpi-label">Cross-customer</div></div>
    </div>
  `;

  const cards = data.tickets
    .map((t) => {
      const warnings = [];
      if (t.conflicting_historical_resolution) {
        warnings.push(
          `⚠️ A past ticket on this account gave a resolution that conflicts with current docs: "${escapeHtml(
            t.conflicting_historical_resolution
          )}"`
        );
      }
      if (t.known_issue) {
        warnings.push(`🔗 Matches known issue ${t.known_issue}: ${escapeHtml(t.known_issue_title)}`);
      }
      return `
      <div class="ticket-card state-${t.sla_state}">
        <div class="ticket-top">
          <div>
            <div class="ticket-id">${t.ticket_id} · ${escapeHtml(t.account_name || t.account_id)}</div>
            <div class="ticket-subject">${escapeHtml(t.subject)}</div>
          </div>
        </div>
        <div class="ticket-meta">
          <span class="pill sev-${t.inferred_severity}">${t.inferred_severity}</span>
          <span class="pill state-${t.sla_state}">${t.sla_state.replace("_", " ")} · ${t.elapsed_minutes}m / ${t.sla_target_minutes}m target</span>
          <span class="pill">SLA source: ${escapeHtml(t.sla_source)}</span>
          ${t.recurring_for_account ? `<span class="pill" style="color:var(--violet); border-color:var(--violet);">recurring</span>` : ""}
        </div>
        ${warnings.map((w) => `<div class="warn-note">${w}</div>`).join("")}
      </div>
    `;
    })
    .join("");

  insightsScroll.innerHTML = kpis + (cards || `<div class="empty-state">No open tickets.</div>`);
}
