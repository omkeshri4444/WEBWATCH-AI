const $ = id => document.getElementById(id);
const el = (tag, text, className) => Object.assign(document.createElement(tag), { textContent: text, ...(className ? { className } : {}) });
const freqLabel = mins => ({ 1: "Every minute", 60: "Hourly", 1440: "Daily" }[mins] || `Every ${mins} min`);

function say(text, isError = false) {
  const m = $("msg");
  m.textContent = text;
  m.className = text ? (isError ? "error" : "ok") : "";
}

function updatePlaceholder() {
  $("q").placeholder = $("type").value === "url" ? "https://example.com or demo" : "engineering scholarships in India";
}

function errorText(data) {
  if (!data) return "Request failed";
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail) && data.detail.length) {
    return data.detail.map(d => (d.msg || "").replace(/^Value error,\s*/i, "")).filter(Boolean).join("; ") || "Invalid input";
  }
  return "Request failed";
}

async function api(path, method = "GET", body) {
  const r = await fetch("/api" + path, { method,
    headers: { "Content-Type": "application/json" }, body: body && JSON.stringify(body) });
  if (!r.ok) {
    const data = await r.json().catch(() => null);
    throw new Error(errorText(data));
  }
  return r.json();
}

function button(label, action) {
  const b = el("button", label);
  b.type = "button";
  b.onclick = async () => {
    b.disabled = true;
    try { await action(); } catch (e) { say(e.message, true); }
    try { await load(); } catch (e) { say(e.message, true); }
    finally { if (b.isConnected) b.disabled = false; }
  };
  return b;
}

async function load() {
  const [watches, alerts] = await Promise.all([api("/watches"), api("/alerts")]);
  $("watches").replaceChildren(...(watches.length ? watches.map(w => {
    const li = el("li", w.query_or_url);
    const meta = el("small", `${w.type === "url" ? "Page URL" : "Topic"} · ${freqLabel(w.frequency)}`, "meta");
    const status = w.last_error
      ? el("small", w.last_error, "error")
      : el("small", w.last_checked
        ? "Last checked " + new Date(w.last_checked).toLocaleString() : "Not checked yet");
    li.append(meta, status,
      button("Check now", async () => {
        const res = await api(`/watches/${w.id}/check`, "POST");
        say(res.baseline ? "Baseline saved (0 alerts)." : `${res.new} new alert(s).`);
      }),
      button("Delete", async () => {
        await api(`/watches/${w.id}`, "DELETE");
        say("Watch deleted.");
      }));
    return li;
  }) : [el("li", "No watches yet.", "empty")]));

  $("alerts").replaceChildren(...(alerts.length ? alerts.map(a => {
    const li = el("li", a.summary);
    if (!a.read_status) li.className = "unread";
    let source;
    if (/^https?:/.test(a.source_url || "")) {
      source = el("a", "Open source");
      source.href = a.source_url;
      source.target = "_blank";
      source.rel = "noopener";
    } else if (a.source_url === "demo") {
      source = el("span", "Local demo page", "meta");
    } else {
      source = el("span", a.source_url || "Unknown source", "meta");
    }
    li.append(el("small", new Date(a.created_at).toLocaleString()), source, " ");
    if (!a.read_status) li.append(button("Mark as read", async () => {
      await api(`/alerts/${a.id}/read`, "POST");
      say("Marked as read.");
    }));
    return li;
  }) : [el("li", "No alerts yet.", "empty")]));
}

$("type").onchange = updatePlaceholder;
updatePlaceholder();

$("form").onsubmit = async e => {
  e.preventDefault();
  const submit = $("form").querySelector("button");
  submit.disabled = true;
  try {
    await api("/watches", "POST", { type: $("type").value, query_or_url: $("q").value, frequency: +$("freq").value });
    $("q").value = "";
    say("Watch added. Select Check now to save the baseline.");
    await load();
  } catch (err) {
    say(err.message, true);
  } finally {
    submit.disabled = false;
  }
};
load().catch(e => say(e.message, true));
setInterval(() => load().catch(() => {}), 30000);
