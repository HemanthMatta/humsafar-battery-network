const token = localStorage.getItem("token");
if (!token) location.href = "index.html";

const LOGO = '<span class="brand"><svg viewBox="0 0 40 24" aria-hidden="true"><rect x="1" y="3" width="32" height="18" rx="3" fill="none" stroke="currentColor" stroke-width="2.5"/><rect x="34" y="9" width="4" height="6" rx="1" fill="currentColor"/><path d="M19 5l-6 8h5l-2 6 8-9h-5z" fill="currentColor"/></svg><b>EXIDE</b></span>';
const PAGES = [["dashboard.html", "Dashboard"], ["stock.html", "Stock"], ["new-bill.html", "New bill"], ["register.html", "Register battery", ["MANDAL", "SUB"]],
  ["bills.html", "Bills"], ["points.html", "Points", ["STATE", "MANDAL", "SUB"]], ["rewards.html", "Rewards", ["STATE", "MANDAL", "SUB"]],
  ["redemptions.html", "Redemptions", ["ADMIN"]], ["programme.html", "Programme", ["ADMIN"]], ["track.html", "Track serial"]];
const LEVELS = { ADMIN: "Exide admin", STATE: "State dealer", MANDAL: "Mandal dealer", SUB: "Sub dealer", SHOP: "Shop", CUSTOMER: "Customer" };

async function api(path, opts = {}) {
  const res = await fetch(path, { ...opts, headers: { "Content-Type": "application/json", Authorization: "Bearer " + token } });
  if (res.status === 401) { localStorage.removeItem("token"); location.href = "index.html"; throw new Error("Session expired"); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed");
  return data;
}

const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const money = (n) => "\u20B9" + Number(n).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const day = (s) => String(s).slice(0, 10).split("-").reverse().join("-");

function table(rows, cols) {
  if (!rows.length) return '<div class="empty">Nothing here yet.</div>';
  const head = cols.map((c) => `<th>${c[0]}</th>`).join("");
  const body = rows.map((r) => "<tr>" + cols.map((c) => `<td class="${c[2] || ""}">${c[3] ? c[3](r) : esc(r[c[1]])}</td>`).join("") + "</tr>").join("");
  return `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}

function notice(el, msg, ok = false) { el.textContent = msg; el.className = "msg show " + (ok ? "ok" : "bad"); }

async function init(active) {
  const me = await api("/api/me");
  const links = PAGES.filter((p) => !p[2] || p[2].includes(me.level)).map((p) => `<a href="${p[0]}" class="${p[0] === active ? "on" : ""}">${p[0] === "stock.html" && me.level === "ADMIN" ? "Factory stock" : p[1]}</a>`).join("");
  document.getElementById("top").innerHTML = `${LOGO}<nav class="nav">${links}</nav><span class="who-chip"><b>${esc(me.name)}</b><small>${LEVELS[me.level]}</small></span><button class="ghost" id="logout">Log out</button>`;
  document.getElementById("logout").onclick = () => { localStorage.removeItem("token"); location.href = "index.html"; };
  return me;
}
